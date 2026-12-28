"""Caricamento dei profili di ricerca e impostazioni generali."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PROFILES_DIR = ROOT / "profiles"
DATA_DIR = ROOT / "data"
# Salva una pagina di esempio in data/debug (solo per capire cambi di layout dei siti)
DEBUG_DUMP = os.getenv("KIEZ_DEBUG_DUMP") == "1"


@dataclass
class Profile:
    id: str
    name: str
    postal_codes: dict[str, list[str]]
    area_min: float | None
    area_ideal: float | None
    area_max: float | None
    max_rent_eur: float | None
    kleinanzeigen_queries: list[str]
    web_search_queries: list[str]
    requirements: str
    immoscout_urls: list[str] = field(default_factory=list)
    active: bool = True
    short: str | None = None
    # tipi di offerta nascosti (in "Esclusi"); di default vendite, "cerco", coworking e affitti a ore
    exclude_offer_types: list[str] = field(default_factory=lambda: ["vendita", "cerco", "postazione_coworking", "affitto_a_ore"])
    # se c'è, un annuncio entra nel progetto solo se contiene almeno una di queste parole
    match_keywords: list[str] = field(default_factory=list)
    # campi in più che l'AI deve restituire per questo progetto
    ai_extra: str = ""
    _plz_to_district: dict[str, str] = field(default_factory=dict, repr=False)

    def __post_init__(self) -> None:
        self._plz_to_district = {
            plz: district for district, codes in self.postal_codes.items() for plz in codes
        }

    def district_for(self, plz: str | None) -> str | None:
        return self._plz_to_district.get(plz or "")

    @property
    def all_postal_codes(self) -> list[str]:
        return list(self._plz_to_district)

    def matches(self, title: str, text: str) -> bool:
        """Parole chiave del progetto (es. gastro per la pasticceria). Senza parole chiave va bene tutto."""
        if not self.match_keywords:
            return True
        t = f"{title} {text}".lower()
        return any(k in t for k in self.match_keywords)


def load_profile(path: Path) -> Profile:
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    area = raw.get("area_m2") or {}
    return Profile(
        id=raw["id"],
        name=raw.get("name", raw["id"]),
        postal_codes={k: [str(c) for c in v] for k, v in raw["postal_codes"].items()},
        area_min=area.get("min"),
        area_ideal=area.get("ideal"),
        area_max=area.get("max"),
        max_rent_eur=raw.get("max_rent_eur"),
        kleinanzeigen_queries=raw.get("kleinanzeigen_queries", []),
        web_search_queries=raw.get("web_search_queries", []),
        requirements=raw.get("requirements", ""),
        immoscout_urls=raw.get("immoscout_urls", []),
        active=raw.get("active", True),
        short=raw.get("short"),
        **({"exclude_offer_types": raw["exclude_offer_types"]} if "exclude_offer_types" in raw else {}),
        match_keywords=[k.lower() for k in raw.get("match_keywords", [])],
        ai_extra=raw.get("ai_extra", ""),
    )


def load_profiles(only: str | None = None) -> list[Profile]:
    profiles = [load_profile(p) for p in sorted(PROFILES_DIR.glob("*.yaml"))]
    if only:
        return [p for p in profiles if p.id == only]
    return [p for p in profiles if p.active]


def _env(name: str, default: str | None = None):
    return field(default_factory=lambda: os.getenv(name) or default)


def _env_int(name: str, default: int):
    return field(default_factory=lambda: int(os.getenv(name) or default))


@dataclass
class Settings:
    """Tutto si configura con variabili d'ambiente (nelle Actions: secrets e variables)."""
    # Groq: piano gratuito senza carta di credito (chiave da console.groq.com).
    # Qualsiasi API compatibile OpenAI funziona cambiando KIEZ_LLM_URL e KIEZ_MODEL.
    llm_token: str | None = field(default_factory=lambda: os.getenv("KIEZ_LLM_TOKEN") or os.getenv("GROQ_API_KEY"))
    llm_url: str = _env("KIEZ_LLM_URL", "https://api.groq.com/openai/v1/chat/completions")
    model: str = _env("KIEZ_MODEL", "openai/gpt-oss-120b")
    fallback_model: str = _env("KIEZ_FALLBACK_MODEL", "openai/gpt-oss-20b")
    # Pausa tra le chiamate AI: il piano gratuito ha pochi token al minuto
    llm_delay_s: int = _env_int("KIEZ_LLM_DELAY", 20)
    # Annunci nuovi valutati per giro (4 giri al giorno restano nelle quote gratuite)
    max_new_per_run: int = _env_int("KIEZ_MAX_NEW", 15)
    # Annunci nuovi aggiunti per giro in tutto (quelli oltre la quota AI entrano con i dati della pagina)
    max_new_total: int = _env_int("KIEZ_MAX_NEW_TOTAL", 150)
    kleinanzeigen_pages: int = _env_int("KIEZ_KA_PAGES", 2)
    # Pagine di annunci da ricontrollare a ogni giro per sapere se sono stati chiusi
    liveness_checks: int = _env_int("KIEZ_LIVENESS_CHECKS", 40)
    # Segna davvero come chiusi gli annunci tolti (KIEZ_LIVENESS_APPLY=0 per registrare soltanto)
    liveness_apply: bool = field(default_factory=lambda: os.getenv("KIEZ_LIVENESS_APPLY", "1") == "1")
    apify_token: str | None = _env("APIFY_TOKEN")
    apify_every_hours: int = _env_int("KIEZ_APIFY_EVERY_HOURS", 24)
    apify_max_usd: float = field(default_factory=lambda: float(os.getenv("KIEZ_APIFY_MAX_USD") or 0.15))
    web_discovery: bool = field(default_factory=lambda: os.getenv("KIEZ_WEB_DISCOVERY", "1") == "1")
    telegram_token: str | None = _env("TELEGRAM_BOT_TOKEN")
    telegram_chat_id: str | None = _env("TELEGRAM_CHAT_ID")
    notify_min_score: int = _env_int("KIEZ_NOTIFY_MIN_SCORE", 60)
    site_url: str | None = _env("KIEZ_SITE_URL")
