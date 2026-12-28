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
_TAKEOVER = re.compile(r"\b(ablöse|abstandszahlung|übernahme|nachfolger\w*|inventar\w*\s+(wird\s+)?(übernommen|übergeben|abgegeben)|geschäftsaufgabe|laufende[nrs]?\s+(betrieb|geschäft))", re.I)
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
    if _TAKEOVER.search(t) and not re.search(r"kein\w*\s+ablöse|ablösefrei|ohne\s+ablöse", t, re.I):
        return "cessione_attivita"
    if _COWORK.search(title) or (_COWORK.search(t) and re.search(r"pro\s+(platz|arbeitsplatz|person)", t, re.I)):
        return "postazione_coworking"
    return "affitto_locale"


def sport_use_by_rules(text: str) -> str:
    if _SPORT_NO.search(text or ""):
        return "escluso"
    if _SPORT_YES.search(text or ""):
        return "possibile"
    return "non_detto"


def excluded_reason(offer_type: str | None, exclude: list[str] | None = None) -> str | None:
    if exclude is not None and (offer_type or "") not in exclude:
        return None
    return EXCLUDE.get(offer_type or "")


# ---------- Pasticceria: impianti letti dal testo (l'AI li raffina) ----------

def _yes_no(text: str, yes: str, *, neg_window: int = 25) -> bool | None:
    m = re.search(yes, text, re.I)
    if not m:
        return None
    before = re.split(r"[.,;|!\n]", text[max(0, m.start() - neg_window):m.start()])[-1].lower()
    return not re.search(r"\bkein\w*|\bohne\b|nicht\s+vorhanden|\bno\b", before)


def pastry_facts_by_rules(text: str) -> dict:
    t = text or ""
    out = {
        "kitchen": _yes_no(t, r"gastro[-\s]?küche|großküche|profiküche|gewerbeküche|produktionsküche|backstube|küche\s+(vorhanden|ist vorhanden)|voll ausgestattete\w* küche|einbauküche|kochstelle|mietküche"),
        "gastro_license": _yes_no(t, r"gastronomie\w*\s*(genehmigt|zugelassen|konzession)|gaststätten\w*erlaubnis|konzession\s+vorhanden|gastronomische\s+nutzung\s+(möglich|genehmigt|zulässig)|gastro\w*\s+(erlaubt|möglich)|für\s+gastronomie\s+geeignet"),
        "exhaust": _yes_no(t, r"abluft\w*|dunstabzug\w*|lüftungsanlage|abzugshaube"),
        "grease_trap": _yes_no(t, r"fettabscheider"),
        "three_phase": _yes_no(t, r"starkstrom|drehstrom|kraftstrom|400\s?v|380\s?v|cee[-\s]?anschluss"),
        "shopfront": _yes_no(t, r"schaufenster\w*|fensterfront|ladenfront|verkaufsfläche|straßenfront|direkt\s+an\s+der\s+straße"),
        "outdoor": _yes_no(t, r"terrasse|außenfläche|aussenfläche|außenbereich|aussenbereich|außensitz\w*|garten|freisitz|schanigarten"),
    }
    m = re.search(r"abl(?:ö|oe)se\w*[^0-9€]{0,30}(\d{1,3}(?:[.\s]\d{3})+|\d+)\s*(?:€|eur|euro|,-)", t, re.I) or \
        re.search(r"(\d{1,3}(?:[.\s]\d{3})+|\d{4,})\s*(?:€|eur|euro)[^.|]{0,25}abl(?:ö|oe)se", t, re.I)
    out["ablose_eur"] = float(re.sub(r"[.\s]", "", m.group(1))) if m else None
    h = re.search(r"(\d{1,3}(?:,\d{1,2})?)\s*(?:€|eur|euro)\s*(?:/|pro|je)\s*(?:std|stunde|h)\b", t, re.I)
    out["hourly_eur"] = float(h.group(1).replace(",", ".")) if h else None
    return out
