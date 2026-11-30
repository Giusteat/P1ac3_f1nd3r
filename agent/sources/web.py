"""Scoperta sul resto del web (gratis): ricerca DuckDuckGo HTML, poi pagine di dettaglio.

Tiene solo link che sembrano pagine di un singolo annuncio sui portali noti.
Se un portale blocca la lettura, l'annuncio viene valutato con titolo e anteprima.
Funziona "al meglio possibile": se la ricerca non risponde, l'agente va avanti.
"""
from __future__ import annotations

import hashlib
import logging
import re
from urllib.parse import parse_qs, unquote, urlparse

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from ..config import Profile
from ..models import RawListing
from ..net import client, note, polite_get, record
from ..parsing import clean_ws, find_area, find_plz, find_rent

log = logging.getLogger(__name__)

# dominio -> (nome, pattern di una pagina di dettaglio)
PORTALS = {
    "immowelt.de": ("Immowelt", re.compile(r"/expose/")),
    "immonet.de": ("Immonet", re.compile(r"/expose/")),
    "immobilienscout24.de": ("ImmoScout24", re.compile(r"/expose/\d+")),
    "wohnglueck.de": ("wohnglueck", re.compile(r"/property/\d+")),
    "immobilo.de": ("immobilo", re.compile(r"/expose|/angebot")),
    "engelvoelkers.com": ("Engel & Völkers", re.compile(r"/exposes?/")),
    "von-poll.com": ("von Poll", re.compile(r"/expose/")),
    "gastro-immobilien.de": ("Gastro-Immobilien", re.compile(r"/objekt")),
    "gsg.de": ("GSG Gewerbehöfe", re.compile(r"/objekt|/gewerbeflaeche")),
}


def _portal(url: str):
    host = urlparse(url).netloc.lower().removeprefix("www.")
    for domain, (name, pattern) in PORTALS.items():
        if host.endswith(domain) and pattern.search(url):
            return name
    return None


def ddg_search(query: str) -> list[tuple[str, str, str]]:
    """(url, titolo, anteprima) dalla versione HTML di DuckDuckGo."""
    try:
        r = client().post("https://html.duckduckgo.com/html/", data={"q": query, "kl": "de-de"})
    except Exception as e:  # noqa: BLE001
        log.warning("Ricerca web non riuscita: %s", e)
        note(f"Ricerca web: {type(e).__name__}")
        return []
    record("https://html.duckduckgo.com/html/", r.status_code)
    if r.status_code != 200:
        log.warning("Ricerca web: HTTP %s", r.status_code)
        return []
    tree = HTMLParser(r.text)
    out = []
    for res in tree.css(".result"):
        a = res.css_first("a.result__a")
        if not a:
            continue
        href = a.attributes.get("href") or ""
        if "uddg=" in href:
            href = unquote(parse_qs(urlparse(href).query).get("uddg", [href])[0])
        snippet = clean_ws(res.css_first(".result__snippet").text() if res.css_first(".result__snippet") else "")
        out.append((href, clean_ws(a.text()), snippet))
    return out


def _page_text(html: str) -> tuple[str, str | None]:
    tree = HTMLParser(html)
    for sel in ("script", "style", "nav", "footer", "header", "noscript"):
        for n in tree.css(sel):
            n.decompose()
    og = tree.css_first('meta[property="og:image"]')
    image = og.attributes.get("content") if og else None
    body = tree.body.text(separator=" ") if tree.body else ""
    return clean_ws(body)[:6000], image


def collect(profile: Profile, known_ids: set[str], max_new: int) -> list[RawListing]:
    allowed = profile.all_postal_codes
    seen_urls: set[str] = set()
    found: list[RawListing] = []
    for q in profile.web_search_queries:
        for url, title, snippet in ddg_search(q):
            source = _portal(url)
            if not source or url in seen_urls:
                continue
            seen_urls.add(url)
            lid = "web-" + hashlib.sha1(url.split("?")[0].encode()).hexdigest()[:10]
            if lid in known_ids:
                found.append(RawListing(id=lid, url=url, source=source, title=title, text=snippet))
                continue
            if len([f for f in found if f.id not in known_ids]) >= max_new:
                continue
            text, image = f"{title} | {snippet}", None
            r = polite_get(url, min_delay=2.5)
            if r is not None:
                page, image = _page_text(r.text)
                text = f"{title} | {page}"
            plz = find_plz(text, allowed)
            if not plz:
                continue
            found.append(
                RawListing(
                    id=lid, url=url, source=source, title=title, text=text,
                    postal_code=plz, area_m2=find_area(text), rent_eur=find_rent(text), image=image,
                )
            )
    log.info("Web: %d annunci nei CAP", len(found))
    return found
