"""Kleinanzeigen: categoria Gewerbeimmobilien, solo affitti, tutta Berlino.

Legge le pagine dei risultati, tiene gli annunci con i CAP del profilo
e poi apre la pagina di ciascun annuncio nuovo per avere il testo completo.
"""
from __future__ import annotations

import json
import logging
import re
from urllib.parse import quote

from selectolax.lexbor import LexborHTMLParser as HTMLParser, LexborNode as Node

from .. import config
from ..config import Profile
from ..models import RawListing
from ..net import note, polite_get
from ..parsing import AREA_RE, EURO_RE, clean_ws, find_area, find_plz, find_rent, parse_german_number

log = logging.getLogger(__name__)

BASE = "https://www.kleinanzeigen.de"
BERLIN = "k0c277l3331"  # c277 = Gewerbeimmobilien, l3331 = Berlin
RENT_ONLY = "+gewerbeimmobilien.art_s:mieten"


def search_url(query: str, page: int = 1) -> str:
    page_part = f"seite:{page}/" if page > 1 else ""
    return f"{BASE}/s-gewerbeimmobilien/mieten/berlin/{page_part}{quote(query)}/{BERLIN}{RENT_ONLY}"


def _text(node: Node | None) -> str:
    return clean_ws(node.text(separator=" ")) if node else ""


def _ld_json(node: Node) -> dict:
    for sc in node.css('script[type="application/ld+json"]'):
        try:
            data = json.loads(sc.text())
        except ValueError:
            continue
        if isinstance(data, dict):
            return data
    return {}


def parse_results(html: str) -> list[RawListing]:
    """Estrae le schede dalla pagina dei risultati (vecchio e nuovo layout del sito)."""
    tree = HTMLParser(html)
    out: list[RawListing] = []
    seen: set[str] = set()
    for art in tree.css("article[data-adid]"):
        ad_id = art.attributes.get("data-adid")
        href = art.attributes.get("data-href") or ""
        if not ad_id or ad_id in seen:
            continue
        if not href:
            a = art.css_first('a[href*="/s-anzeige/"]')
            href = a.attributes.get("href", "") if a else ""
        if not href:
            continue
        seen.add(ad_id)
        ld = _ld_json(art)
        for sc in art.css("script, style"):
            sc.decompose()

        title = _text(art.css_first("h2, h3")) or clean_ws(ld.get("title")) or _text(art.css_first("a.ellipsis"))
        whole = _text(art)
        desc = clean_ws(ld.get("description")) or _text(art.css_first(".aditem-main--middle--description"))

        # I dati (m², prezzo) stanno dopo titolo e anteprima: si leggono dalla coda del testo
        tail = whole
        if title and title in whole:
            tail = whole.split(title, 1)[1]
        areas = [m for m in AREA_RE.finditer(tail) if (parse_german_number(m.group(1)) or 0) >= 5]
        area = parse_german_number(areas[-1].group(1)) if areas else None
        after_area = tail[areas[-1].end():] if areas else tail
        price_m = EURO_RE.search(after_area) or EURO_RE.search(tail)
        rent = None
        if price_m:
            value = parse_german_number(price_m.group(0).replace("€", ""))
            per_sqm = re.match(r"\s*/\s*(m²|m2|qm)", price_m.string[price_m.end():price_m.end() + 8])
            if per_sqm or (value and value < 60 and area):
                rent = round(value * area) if value and area else None  # prezzo al m²
            else:
                rent = value

        img = art.css_first("img")
        image = ld.get("contentUrl") or (img.attributes.get("src") if img else None)

        out.append(
            RawListing(
                id=f"ka-{ad_id}",
                url=href if href.startswith("http") else BASE + href,
                source="Kleinanzeigen",
                title=title,
                text=" | ".join(x for x in [title, desc, tail[:600]] if x),
                postal_code=find_plz(whole),
                area_m2=area,
                rent_eur=rent,
                image=image,
            )
        )
    return out


def parse_detail(html: str) -> dict:
    """Dalla pagina dell'annuncio: descrizione completa, dettagli, indirizzo."""
    tree = HTMLParser(html)
    details = []
    for li in tree.css("li.addetailslist--detail"):
        details.append(_text(li))
    description = _text(tree.css_first("#viewad-description-text, [data-testid*=description], [id*=description]"))
    if not description:
        og = tree.css_first('meta[property="og:description"], meta[name="description"]')
        description = clean_ws(og.attributes.get("content")) if og else ""
    if not description:
        for sc in tree.css('script[type="application/ld+json"]'):
            try:
                data = json.loads(sc.text())
            except ValueError:
                continue
            if isinstance(data, dict) and len(str(data.get("description") or "")) > len(description):
                description = clean_ws(str(data["description"]))
    price = _text(tree.css_first("#viewad-price"))
    street = _text(tree.css_first("#street-address"))
    locality = _text(tree.css_first("#viewad-locality"))
    img = tree.css_first("#viewad-image, .galleryimage-element img")
    if img is None:
        og_img = tree.css_first('meta[property="og:image"]')
        img_src = og_img.attributes.get("content") if og_img else None
    else:
        img_src = img.attributes.get("src")
    return {
        "description": description,
        "details": details,
        "price": price,
        "address": clean_ws(f"{street} {locality}") or None,
        "image": img_src,
    }


def collect(profile: Profile, pages: int, known_ids: set[str], max_new: int) -> list[RawListing]:
    allowed = profile.all_postal_codes
    found: dict[str, RawListing] = {}
    for q in profile.kleinanzeigen_queries:
        for page in range(1, pages + 1):
            r = polite_get(search_url(q, page), cache=True)
            if r is None:
                break
            results = parse_results(r.text)
            if not results:
                if page == 1:
                    dump = config.DATA_DIR / "debug" / "kleinanzeigen.html"
                    if not dump.exists():
                        dump.parent.mkdir(parents=True, exist_ok=True)
                        dump.write_text(r.text, encoding="utf-8")
                    title = HTMLParser(r.text).css_first("title")
                    note(f"Kleinanzeigen '{q}': 0 schede lette, titolo pagina: {_text(title)[:80]!r}, {len(r.text)} byte")
                break
            kept = [x for x in results if x.postal_code in allowed]
            for item in kept:
                found.setdefault(item.id, item)
            log.info("Kleinanzeigen '%s' p.%d: %d annunci, %d nei CAP", q, page, len(results), len(kept))

    new = [x for x in found.values() if x.id not in known_ids][:max_new]
    dumped = False
    for item in new:
        r = polite_get(item.url, cache=True)
        if r is None:
            continue
        if not dumped and config.DEBUG_DUMP:
            dump = config.DATA_DIR / "debug" / "kleinanzeigen_annuncio.html"
            dump.parent.mkdir(parents=True, exist_ok=True)
            dump.write_text(r.text, encoding="utf-8")
            dumped = True
        d = parse_detail(r.text)
        extra = " | ".join(d["details"])
        item.text = " | ".join(x for x in [item.text, d["price"], extra, d["description"]] if x)
        item.address = d["address"]
        item.image = d["image"] or item.image
        item.area_m2 = item.area_m2 or find_area(extra) or find_area(d["description"])
        item.rent_eur = item.rent_eur or find_rent(d["price"])
    # Ritorna anche i già noti, così l'agente aggiorna la data "visto l'ultima volta"
    return list(found.values())
