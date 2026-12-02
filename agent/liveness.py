"""Controlla se gli annunci salvati sono ancora online. Non cancella mai niente: segna solo "chiuso"."""
from __future__ import annotations

import logging
import re

from selectolax.lexbor import LexborHTMLParser

from .models import Listing
from .net import note, probe

log = logging.getLogger(__name__)

GONE_TEXT = re.compile(
    r"nicht mehr verfügbar|wurde gelöscht|wurde deaktiviert|anzeige ist abgelaufen|"
    r"nicht mehr online|existiert nicht mehr|bereits vermietet|leider nicht mehr",
    re.I,
)


def is_gone(status: int | str, final_url: str, text: str, listing: Listing) -> bool | None:
    """True = chiuso, False = ancora online, None = non si può sapere (sito bloccato, errore di rete)."""
    if status in (404, 410):
        return True
    if not isinstance(status, int) or status != 200:
        return None
    if listing.id.startswith("ka-"):
        ad_id = listing.id[3:]
        if not re.search(rf"/{re.escape(ad_id)}(?:-|$|\?)", final_url):  # rimandato alla ricerca: annuncio tolto
            return True
    # Solo titolo e intestazione della pagina: le stesse frasi compaiono anche altrove nel sito
    tree = LexborHTMLParser(text or "")
    head = " ".join(
        n.text(separator=" ") for n in tree.css("title, h1") if n is not None
    )
    og = tree.css_first('meta[property="og:title"]')
    if og:
        head += " " + (og.attributes.get("content") or "")
    return bool(GONE_TEXT.search(head))


def _title(text: str) -> str:
    n = LexborHTMLParser(text or "").css_first("title")
    return (n.text() if n else "")[:90]


def check(listings: list[Listing], seen_ids: set[str], limit: int, apply: bool = True) -> dict:
    """Apre la pagina degli annunci attivi non rivisti in questo giro (i più vecchi prima)."""
    todo = [l for l in listings if l.active and l.id not in seen_ids]
    todo.sort(key=lambda l: l.last_seen or "")
    closed = checked = unknown = 0
    for listing in todo[:limit]:
        status, final_url, text = probe(listing.url)
        verdict = is_gone(status, final_url, text, listing)
        checked += 1
        if verdict is True:
            closed += 1
            note(f"Chiuso? {listing.id}: stato {status}, url finale {final_url[:110]}, titolo {_title(text)!r}")
            if apply:
                listing.active = False
                log.info("Chiuso: %s (%s)", listing.title, listing.url)
        elif verdict is None:
            unknown += 1
    return {"checked": checked, "closed": closed, "unknown": unknown}
