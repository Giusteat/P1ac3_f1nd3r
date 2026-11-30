"""Kleinanzeigen: categoria Gewerbeimmobilien, solo affitti, tutta Berlino.

Legge le pagine dei risultati, tiene gli annunci con i CAP del profilo
e poi apre la pagina di ciascun annuncio nuovo per avere il testo completo.
"""
from __future__ import annotations

import logging
from urllib.parse import quote

from selectolax.lexbor import LexborHTMLParser as HTMLParser, LexborNode as Node

from ..config import DATA_DIR, Profile
from ..models import RawListing
from ..net import note, polite_get
from ..parsing import clean_ws, find_area, find_plz, find_rent, parse_german_number

log = logging.getLogger(__name__)

BASE = "https://www.kleinanzeigen.de"
BERLIN = "k0c277l3331"  # c277 = Gewerbeimmobilien, l3331 = Berlin
RENT_ONLY = "+gewerbeimmobilien.art_s:mieten"


def search_url(query: str, page: int = 1) -> str:
    page_part = f"seite:{page}/" if page > 1 else ""
    return f"{BASE}/s-gewerbeimmobilien/mieten/berlin/{page_part}{quote(query)}/{BERLIN}{RENT_ONLY}"


def _text(node: Node | None) -> str:
    return clean_ws(node.text(separator=" ")) if node else ""


def parse_results(html: str) -> list[RawListing]:
    """Estrae le schede dalla pagina dei risultati."""
    tree = HTMLParser(html)
    out: list[RawListing] = []
    for art in tree.css("article.aditem"):
        ad_id = art.attributes.get("data-adid")
        href = art.attributes.get("data-href")
        if not ad_id or not href:
            continue
        title = _text(art.css_first("h2 a, .text-module-begin a, a.ellipsis"))
        location = _text(art.css_first(".aditem-main--top--left"))
        price = _text(art.css_first(".aditem-main--middle--price-shipping--price, .aditem-main--middle--price"))
        desc = _text(art.css_first(".aditem-main--middle--description"))
        tags = " ".join(_text(t) for t in art.css(".simpletag, .text-module-end span"))
        whole = _text(art)

        img = art.css_first(".imagebox img, .aditem-image img")
        image = None
        if img:
            image = img.attributes.get("src") or (img.attributes.get("srcset") or "").split(" ")[0] or None

        out.append(
            RawListing(
                id=f"ka-{ad_id}",
                url=href if href.startswith("http") else BASE + href,
                source="Kleinanzeigen",
                title=title,
                text=" | ".join(x for x in [title, location, price, tags, desc] if x),
                postal_code=find_plz(location) or find_plz(whole),
                area_m2=find_area(tags) or find_area(title) or find_area(desc),
                rent_eur=parse_german_number(price) if "€" in price else None,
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
    description = _text(tree.css_first("#viewad-description-text"))
    price = _text(tree.css_first("#viewad-price"))
    street = _text(tree.css_first("#street-address"))
    locality = _text(tree.css_first("#viewad-locality"))
    img = tree.css_first("#viewad-image, .galleryimage-element img")
    return {
        "description": description,
        "details": details,
        "price": price,
        "address": clean_ws(f"{street} {locality}") or None,
        "image": img.attributes.get("src") if img else None,
    }


def collect(profile: Profile, pages: int, known_ids: set[str], max_new: int) -> list[RawListing]:
    allowed = profile.all_postal_codes
    found: dict[str, RawListing] = {}
    for q in profile.kleinanzeigen_queries:
        for page in range(1, pages + 1):
            r = polite_get(search_url(q, page))
            if r is None:
                break
            results = parse_results(r.text)
            if not results:
                if page == 1:
                    dump = DATA_DIR / "debug" / "kleinanzeigen.html"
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
    for item in new:
        r = polite_get(item.url)
        if r is None:
            continue
        d = parse_detail(r.text)
        extra = " | ".join(d["details"])
        item.text = " | ".join(x for x in [item.text, d["price"], extra, d["description"]] if x)
        item.address = d["address"]
        item.image = d["image"] or item.image
        item.area_m2 = item.area_m2 or find_area(extra) or find_area(d["description"])
        item.rent_eur = item.rent_eur or find_rent(d["price"])
    # Ritorna anche i già noti, così l'agente aggiorna la data "visto l'ultima volta"
    return list(found.values())
