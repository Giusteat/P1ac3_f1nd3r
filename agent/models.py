"""Il formato di un annuncio, condiviso tra agente e app."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Listing:
    id: str                      # es. "ka-3500521792" o "web-1a2b3c4d"
    url: str
    source: str                  # "Kleinanzeigen", "Immowelt", ...
    title: str
    profile: str                 # id del profilo ("pole", "cafe")
    kind: str | None = None               # tipo di locale breve, es. "Negozio"
    title_original: str | None = None     # titolo come scritto nell'annuncio
    postal_code: str | None = None
    district: str | None = None
    address: str | None = None
    area_m2: float | None = None
    rent_eur: float | None = None
    rent_type: str | None = None          # "kalt" | "warm" | None
    rent_cold_eur: float | None = None    # affitto freddo
    service_charges_eur: float | None = None  # spese (Nebenkosten)
    rent_warm_eur: float | None = None    # affitto caldo (freddo + spese)
    vat_extra: bool | None = None         # True se l'annuncio dice "zzgl. MwSt"
    price_per_m2: float | None = None
    available_from: str | None = None
    floor: str | None = None
    ceiling_height_m: float | None = None
    commission: bool | None = None
    image: str | None = None
    also_on: list[dict] = field(default_factory=list)   # [{"source": ..., "url": ...}] stesso locale su altri siti
    description: str = ""
    lat: float | None = None
    lng: float | None = None
    location_precise: bool = False        # True se geocodificato dall'indirizzo
    # Valutazione dell'agente
    score: int | None = None
    verdict: str | None = None            # "top" | "buono" | "forse" | "no"
    summary: str | None = None
    pros: list[str] = field(default_factory=list)
    cons: list[str] = field(default_factory=list)
    questions_de: list[str] = field(default_factory=list)
    contact_message_de: str | None = None
    analyzed_by: str | None = None        # "ai:<modello>" | "regole"
    analysis_version: int = 1             # 3 = estrae freddo/spese/caldo/IVA, tipo di offerta, uso sportivo
    offer_type: str | None = None         # affitto_locale | cessione_attivita | vendita | cerco | postazione_coworking | affitto_a_ore | altro
    excluded_reason: str | None = None    # motivo chiaro per nasconderlo (mai il prezzo mancante)
    sport_use: str | None = None          # possibile | escluso | non_detto
    # Pasticceria: impianti e condizioni (None = non detto)
    kitchen: bool | None = None           # cucina o impianti gastro presenti
    gastro_license: bool | None = None    # uso gastronomico già autorizzato
    exhaust: bool | None = None           # cappa / scarico fumi (Abluft)
    grease_trap: bool | None = None       # separatore di grassi (Fettabscheider)
    three_phase: bool | None = None       # corrente trifase (Starkstrom)
    shopfront: bool | None = None         # vetrina su strada
    outdoor: bool | None = None           # spazio esterno / terrazza
    ablose_eur: float | None = None       # buonuscita
    hourly_eur: float | None = None       # prezzo a ore (cucine condivise)
    # Ciclo di vita
    first_seen: str | None = None
    last_seen: str | None = None
    active: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Listing":
        known = {f for f in cls.__dataclass_fields__}
        return cls(**{k: v for k, v in d.items() if k in known})


@dataclass
class RawListing:
    """Quello che una fonte trova, prima dell'analisi."""
    id: str
    url: str
    source: str
    title: str
    text: str                    # tutto il testo utile (descrizione + dettagli)
    postal_code: str | None = None
    area_m2: float | None = None
    rent_eur: float | None = None
    address: str | None = None
    image: str | None = None
