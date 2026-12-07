"""Tipo di offerta e uso sportivo: regole fisse (sempre disponibili), l'AI le raffina.

Si esclude un annuncio SOLO per motivi chiari. Un prezzo mancante non è mai un motivo.
"""
from __future__ import annotations

import re

EXCLUDE = {
    "vendita": "In vendita, non in affitto",
    "cerco": "Annuncio di chi cerca un locale",
    "postazione_coworking": "Postazione in coworking, non un locale intero",
    "affitto_a_ore": "Affitto a ore o a giornata",
}

_SALE = re.compile(r"\b(zu verkaufen|verkaufe|kaufpreis|kapitalanlage|rendite|vermietet\w*\s+(gewerbe|einheit|objekt))", re.I)
_WANTED = re.compile(r"\b(suche[n]?\s+(eine?n?\s+|nach\s+)?(gewerbe|laden|r[äa]um|fläche|büro|immobilie|location|objekt)|(fläche|laden|raum|räume|location|immobilie|objekt)\s+gesucht)", re.I)
_COWORK = re.compile(r"coworking|co-working|schreibtisch|desk\b|arbeitsplatz|arbeitsplätze|büroinsel|teambüro|flex[\s-]?office|business\s?center", re.I)
_HOURLY = re.compile(r"stundenweise|tageweise|pro stunde|/\s*std\b|€\s*/\s*h\b|stunden(miete|preis)|per hour|hourly", re.I)

_SPORT_NO = re.compile(
    r"kein\w*\s+(sport|fitness|lärm|musik|tanz)|nicht\s+(für|geeignet für)\s+(sport|fitness|lärm|musik)"
    r"|lärm\w*\s+(nutzung|gewerbe)\w*\s+(ausgeschlossen|nicht)|nur\s+(ruhiges|stilles)\s+gewerbe",
    re.I,
)
_SPORT_YES = re.compile(
    r"(sport|fitness|tanz|yoga|pilates|kurs|bewegung|training)\w*[^.|]{0,40}(möglich|geeignet|erlaubt|denkbar)"
    r"|(ideal|geeignet|perfekt)\s+für\s+[^.|]{0,30}(sport|fitness|tanz|yoga|pilates|kurse)"
    r"|(ehemalig\w*|bisherig\w*|derzeit\w*)\s+[^.|]{0,20}(fitness|tanz|yoga|sport|pilates)"
    r"|nutzung\s+als\s+[^.|]{0,20}(sport|fitness|tanz|yoga)",
    re.I,
)


def offer_type_by_rules(title: str, text: str) -> str:
    t = f"{title} | {text[:1500]}"
    if _WANTED.search(t):
        return "cerco"
    if _SALE.search(t) and not re.search(r"kaltmiete|warmmiete|zu vermieten|zur miete", t, re.I):
        return "vendita"
    if _HOURLY.search(t):
        return "affitto_a_ore"
    if _COWORK.search(title) or (_COWORK.search(t) and re.search(r"pro\s+(platz|arbeitsplatz|person)", t, re.I)):
        return "postazione_coworking"
    return "affitto_locale"


def sport_use_by_rules(text: str) -> str:
    if _SPORT_NO.search(text or ""):
        return "escluso"
    if _SPORT_YES.search(text or ""):
        return "possibile"
    return "non_detto"


def excluded_reason(offer_type: str | None) -> str | None:
    return EXCLUDE.get(offer_type or "")
