"""Valutazione di un annuncio: con l'AI gratuita di Groq, oppure a regole."""
from __future__ import annotations

import json
import logging
import re
import time

import httpx

from .config import Profile, Settings
from .net import note
from .models import RawListing
from .parsing import find_ceiling

log = logging.getLogger(__name__)

SYSTEM = """Sei un agente immobiliare esperto di Berlino che aiuta una persona a trovare un locale commerciale in affitto.
Ricevi il testo di un annuncio (di solito in tedesco) e i requisiti del progetto.
Rispondi SOLO con un oggetto JSON valido, senza testo prima o dopo, con queste chiavi:
{
  "offer_type": "affitto_locale"|"cessione_attivita"|"vendita"|"cerco"|"postazione_coworking"|"affitto_a_ore"|"altro",
      // affitto_locale = un locale intero in affitto mensile (anche se il prezzo manca o è "su richiesta");
      // cessione_attivita = si subentra in un'attività con buonuscita, ma il locale resta in affitto;
      // vendita = l'immobile si compra; cerco = chi scrive cerca un locale;
      // postazione_coworking = scrivanie o postazioni in uno spazio condiviso;
      // affitto_a_ore = sala affittata a ore o a giornata, senza contratto per il locale intero
  "sport_use": "possibile"|"escluso"|"non_detto", // possibile = l'annuncio dice che sport/danza/fitness/corsi vanno bene o il locale lo era già; escluso = vieta sport, musica o rumore; altrimenti non_detto
  "title_it": str,              // titolo breve e chiaro in italiano, max 70 caratteri
  "address": str|null,          // via e numero se presenti
  "postal_code": str|null,
  "area_m2": number|null,       // superficie totale
  "rent_eur": number|null,      // affitto mensile in euro (il principale indicato)
  "rent_type": "kalt"|"warm"|null,
  "rent_cold_eur": number|null, // affitto freddo (Kaltmiete / Nettokaltmiete), al mese
  "service_charges_eur": number|null, // spese (Nebenkosten/Betriebskosten) al mese in euro; se date in €/m² moltiplica per la superficie
  "rent_warm_eur": number|null, // affitto caldo (Warmmiete / inkl. Nebenkosten) solo se scritto o calcolabile
  "vat_extra": bool|null,       // true se l'affitto è "zzgl. MwSt/USt" (IVA da aggiungere), false se dice esplicitamente senza IVA
  "available_from": str|null,
  "floor": str|null,            // in italiano: "piano terra", "seminterrato", "1° piano", "ultimo piano", "cortile interno"
  "ceiling_height_m": number|null,
  "commission": bool|null,      // true se c'è provvigione per l'inquilino
  "score": int,                 // 0-100: quanto è adatto al progetto
  "verdict": "top"|"buono"|"forse"|"no",
  "summary": str,               // 1-2 frasi in italiano, concrete
  "pros": [str],                // max 4, in italiano, brevi
  "cons": [str],                // max 4, in italiano, brevi (includi le incognite importanti)
  "questions_de": [str],        // max 4 domande in tedesco da fare al proprietario
  "contact_message_de": str     // messaggio breve e cordiale in tedesco per chiedere una visita, firmato "[Name]"
}
Regole per il punteggio: sii severo e onesto. Se un dato critico manca (es. altezza del soffitto) non inventarlo: abbassa un po' il punteggio e mettilo tra i contro e tra le domande.
top >= 80, buono 60-79, forse 40-59, no < 40.
Un prezzo mancante o "su richiesta" NON rende l'annuncio diverso da affitto_locale. Una superficie molto grande non lo rende diverso da affitto_locale. In dubbio usa affitto_locale."""


def _user_prompt(raw: RawListing, profile: Profile) -> str:
    return f"""PROGETTO: {profile.name}
Zone e CAP ammessi: {json.dumps(profile.postal_codes, ensure_ascii=False)}
{f"Superficie: minimo {profile.area_min} m², ideale {profile.area_ideal} m², massimo {profile.area_max} m²" if profile.area_min else "Superficie: nessuna preferenza"}
Affitto massimo: {profile.max_rent_eur} €/mese
Requisiti:
{profile.requirements}

{("ALTRE CHIAVI DA AGGIUNGERE AL JSON PER QUESTO PROGETTO:" + chr(10) + profile.ai_extra) if profile.ai_extra else ""}

ANNUNCIO ({raw.source}) {raw.url}
Titolo: {raw.title}
Dati già estratti: CAP={raw.postal_code}, m²={raw.area_m2}, affitto={raw.rent_eur}
Testo:
{raw.text[:3500]}"""


def _extract_json(content: str) -> dict:
    content = content.strip()
    content = re.sub(r"^```(?:json)?|```$", "", content, flags=re.M).strip()
    start, end = content.find("{"), content.rfind("}")
    return json.loads(content[start : end + 1])


class AIAnalyzer:
    """Chiama un'API compatibile OpenAI (di default Groq, gratis). Si spegne da sola se le quote finiscono."""

    def __init__(self, settings: Settings):
        self.s = settings
        self.enabled = bool(settings.llm_token)
        self.model = settings.model
        self.calls = 0

    def _call(self, model: str, raw: RawListing, profile: Profile) -> httpx.Response | None:
        body = {
            "model": model,
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": _user_prompt(raw, profile)},
            ],
        }
        if "gpt-oss" in model:
            body["reasoning_effort"] = "low"  # meno token "di ragionamento", più quota per gli annunci
        for attempt in range(2):
            try:
                r = httpx.post(
                    self.s.llm_url,
                    headers={"Authorization": f"Bearer {self.s.llm_token}", "Content-Type": "application/json"},
                    json=body,
                    timeout=90,
                )
            except httpx.HTTPError as e:
                log.warning("AI non raggiungibile (%s): %s", model, e)
                note(f"AI {model}: {type(e).__name__}")
                return None
            if r.status_code == 429 and attempt == 0:
                headers = getattr(r, "headers", {}) or {}
                try:
                    wait = float(headers.get("retry-after", "0"))
                except ValueError:
                    wait = 0
                if 0 < wait <= 70:
                    log.info("Limite al minuto raggiunto, aspetto %.0fs", wait)
                    time.sleep(wait + 1)
                    continue
            return r
        return r

    def analyze(self, raw: RawListing, profile: Profile) -> dict | None:
        if not self.enabled:
            return None
        for model in dict.fromkeys((self.model, self.s.fallback_model)):
            r = self._call(model, raw, profile)
            if r is None:
                continue
            if r.status_code != 200:
                log.warning("AI %s ha risposto %s: %s", model, r.status_code, r.text[:200])
                note(f"AI {model}: HTTP {r.status_code} {r.text[:160]}")
                continue
            try:
                data = _extract_json(r.json()["choices"][0]["message"]["content"])
            except (KeyError, IndexError, TypeError, ValueError) as e:
                log.warning("Risposta AI non leggibile: %s", e)
                note(f"AI {model}: risposta non leggibile ({type(e).__name__}): {r.text[:250]}")
                continue
            self.calls += 1
            self.model = model
            data["_model"] = model
            time.sleep(self.s.llm_delay_s)  # resta sotto il limite di token al minuto
            return data
        log.warning("AI disattivata per questo giro: uso il punteggio a regole")
        note("AI disattivata per questo giro")
        self.enabled = False
        return None


# ---------------------------------------------------------------------------
# Punteggio a regole: gratis, sempre disponibile, meno raffinato
# ---------------------------------------------------------------------------

GOOD = {
    r"loft": ("Loft: spazi aperti e soffitti alti", 8),
    r"altbau": ("Altbau: soffitti di solito alti", 6),
    r"hohe?n? decken|deckenh(ö|oe)he": ("Soffitti alti citati", 8),
    r"gewerbehof|fabrik|remise|halle": ("Gewerbehof / ex fabbrica: meno vicini disturbati", 8),
    r"tanz|yoga|pilates|sport|fitness|bewegung": ("Già usato o pensato per sport/danza", 10),
    r"musikschule|proberaum": ("Ex spazio musicale: probabile isolamento acustico", 6),
    r"erdgeschoss|\beg\b|ebenerdig|souterrain": ("Piano terra o seminterrato", 5),
    r"hinterhof|innenhof|ruhig": ("Nel cortile, più tranquillo", 4),
    r"atelier|studio": ("Studio/atelier: spazio aperto", 5),
    r"parkett|dielen": ("Pavimento in legno", 3),
    r"dusche": ("C'è una doccia", 5),
    r"provisionsfrei|ohne makler": ("Senza provvigione", 3),
}
BAD = {
    r"zu verkaufen|kaufpreis|verkaufe|rendite|kapitalanlage": ("Sembra una vendita, non un affitto", 40),
    r"\bsuchen? (eine?n? |nach )?(gewerbe|laden|r(ä|a)um|fläche|büro|immobilie|location|objekt)|(fläche|laden|raum|räume|location|immobilie|objekt) gesucht": ("Sembra un annuncio 'cerco'", 40),
    r"coworking|schreibtisch|arbeitsplatz": ("Posto in coworking, non un locale", 35),
    r"döner|imbiss|späti|shisha": ("Cessione di attività gastronomica", 20),
    r"ablöse|abstand": ("C'è una buonuscita da pagare", 8),
    r"wohnung|wohnfläche": ("Potrebbe essere un'abitazione", 10),
}


PASTRY_GOOD = {
    r"gastro\w*|café|cafe|bistro|restaurant|imbiss|bäcker|backstube|konditor|patisserie": ("Già pensato per la gastronomia", 12),
    r"fettabscheider": ("Separatore di grassi presente", 8),
    r"abluft|dunstabzug|lüftungsanlage": ("Cappa / scarico fumi citato", 8),
    r"starkstrom|drehstrom|kraftstrom|400\s?v": ("Corrente trifase", 5),
    r"schaufenster|ladenlokal|verkaufsfläche": ("Vetrina / spazio vendita", 6),
    r"terrasse|außenfläche|außenbereich|freisitz": ("Spazio esterno", 3),
    r"erdgeschoss|\beg\b|ebenerdig": ("Piano terra", 5),
    r"provisionsfrei|ohne makler": ("Senza provvigione", 3),
}
PASTRY_BAD = {
    r"zu verkaufen|kaufpreis|verkaufe|rendite|kapitalanlage": ("Sembra una vendita, non un affitto", 40),
    r"\bsuchen? (eine?n? |nach )?(gewerbe|laden|r(ä|a)um|fläche|büro|immobilie|location|objekt)|(fläche|laden|raum|räume|location|immobilie|objekt) gesucht": ("Sembra un annuncio 'cerco'", 40),
    r"coworking|schreibtisch|arbeitsplatz": ("Posto in coworking, non un locale", 35),
    r"keine gastro|gastronomie (ist )?(nicht|ausgeschlossen)|kein\w* geruch": ("Il proprietario esclude la gastronomia", 30),
    r"obergeschoss|\d\.\s?og\b": ("Ai piani alti: difficile per un laboratorio", 8),
}


def _rule_score_pastry(raw: RawListing, profile: Profile) -> dict:
    text = f"{raw.title} {raw.text}".lower()
    score, pros, cons = 45, [], []
    text_no_neg = re.sub(r"kein\w*\s+[\w-]+", " ", text)
    for pattern, (label, pts) in PASTRY_GOOD.items():
        if re.search(pattern, text_no_neg):
            score += pts
            pros.append(label)
    for pattern, (label, pts) in PASTRY_BAD.items():
        if re.search(pattern, text):
            score -= pts
            cons.append(label)
    if re.search(r"abl(ö|oe)se|übernahme|nachfolger", text):
        cons.append("Cessione: c'è una buonuscita da capire")
    if not re.search(r"küche|backstube|gastro", text):
        cons.append("Cucina e impianti da verificare")
    if raw.rent_eur and profile.max_rent_eur and raw.rent_eur > profile.max_rent_eur:
        score -= 15
        cons.append(f"Sopra il budget: {raw.rent_eur:,.0f} €".replace(",", "."))
    if not raw.rent_eur:
        cons.append("Affitto non indicato")
    score = max(0, min(100, score))
    verdict = "top" if score >= 80 else "buono" if score >= 60 else "forse" if score >= 40 else "no"
    return {
        "score": score, "verdict": verdict, "summary": None, "pros": pros[:4], "cons": cons[:4],
        "questions_de": [
            "Ist eine gastronomische Nutzung (Konditorei / Café) genehmigt oder möglich?",
            "Sind Abluftanlage, Fettabscheider und Starkstrom vorhanden?",
            "Gibt es eine Ablöse, und was ist darin enthalten?",
            "Wie hoch sind die Nebenkosten und ab wann ist die Fläche frei?",
        ],
        "contact_message_de": (
            "Guten Tag,\n\nich interessiere mich für Ihre Fläche und suche Räume für eine kleine Konditorei "
            "(Produktion und Verkauf, eventuell mit Café). Wäre eine Besichtigung möglich? Mich interessieren besonders "
            "die vorhandene Küchentechnik (Abluft, Fettabscheider, Starkstrom) und ob eine gastronomische Nutzung "
            "genehmigt ist.\n\nViele Grüße\n[Name]"
        ),
    }


def rule_score(raw: RawListing, profile: Profile) -> dict:
    if profile.id == "pasticceria":
        return _rule_score_pastry(raw, profile)
    text = f"{raw.title} {raw.text}".lower()
    score, pros, cons = 45, [], []
    for pattern, (label, pts) in GOOD.items():
        if re.search(pattern, text):
            score += pts
            pros.append(label)
    if re.search(r"kein\w*\s+(sport|lärm|musik|fitness|tanz)", text):
        score -= 30
        cons.append("Il proprietario esclude sport o rumore")
    # "keine Gastro, kein Späti" non deve contare come cessione di attività
    text_no_neg = re.sub(r"kein\w*\s+[\w-]+", " ", text)
    for pattern, (label, pts) in BAD.items():
        if re.search(pattern, text_no_neg):
            score -= pts
            cons.append(label)

    area, rent = raw.area_m2, raw.rent_eur
    if area:
        if profile.area_min and area < profile.area_min:
            score -= 20 if area < profile.area_min * 0.75 else 8
            cons.append(f"Piccolo: {area:.0f} m²")
        elif profile.area_max and area > profile.area_max:
            score -= 10
            cons.append(f"Molto grande: {area:.0f} m²")
        else:
            score += 8
            pros.append(f"Metratura giusta: {area:.0f} m²")
    else:
        cons.append("Metratura non indicata")
    if rent:
        if profile.max_rent_eur and rent > profile.max_rent_eur:
            score -= 15
            cons.append(f"Sopra il budget: {rent:,.0f} €".replace(",", "."))
        if area:
            ppm = rent / area
            if ppm <= 18:
                score += 8
                pros.append(f"Prezzo buono: {ppm:.1f} €/m²".replace(".", ","))
            elif ppm > 30:
                score -= 8
                cons.append(f"Caro: {ppm:.1f} €/m²".replace(".", ","))
    else:
        cons.append("Affitto non indicato")

    ceiling = find_ceiling(raw.text)
    if ceiling:
        if ceiling >= 3.2:
            score += 10
            pros.append(f"Soffitto {ceiling:.2f} m".replace(".", ","))
        elif ceiling < 2.8:
            score -= 20
            cons.append(f"Soffitto basso: {ceiling:.2f} m".replace(".", ","))
    else:
        cons.append("Altezza del soffitto da verificare")

    score = max(0, min(100, score))
    verdict = "top" if score >= 80 else "buono" if score >= 60 else "forse" if score >= 40 else "no"
    return {
        "score": score,
        "verdict": verdict,
        "summary": None,
        "pros": pros[:4],
        "cons": cons[:4],
        "ceiling_height_m": ceiling,
        "questions_de": [
            "Wie hoch ist die Decke (lichte Raumhöhe)?",
            "Ist eine Nutzung als Sport-/Tanzstudio mit Musik möglich?",
            "Wie hoch sind die Nebenkosten?",
            "Ab wann ist die Fläche verfügbar?",
        ],
        "contact_message_de": (
            "Guten Tag,\n\nich interessiere mich für Ihre Gewerbefläche und suche Räume für ein kleines "
            "Pole-Dance- und Fitnessstudio (Kurse mit Musik, tagsüber und abends). "
            "Wäre eine Besichtigung möglich? Mich interessieren besonders die Deckenhöhe "
            "und ob eine Nutzung als Sportstudio möglich ist.\n\nViele Grüße\n[Name]"
        ),
    }
