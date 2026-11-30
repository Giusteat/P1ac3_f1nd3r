"""Caricamento dei profili di ricerca e impostazioni generali."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PROFILES_DIR = ROOT / "profiles"
DATA_DIR = ROOT / "data"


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
    active: bool = True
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
        active=raw.get("active", True),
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
    # GitHub Models: gratis, nelle Actions basta il GITHUB_TOKEN con "models: read"
    llm_token: str | None = field(default_factory=lambda: os.getenv("KIEZ_LLM_TOKEN") or os.getenv("GITHUB_TOKEN"))
    llm_url: str = _env("KIEZ_LLM_URL", "https://models.github.ai/inference/chat/completions")
    model: str = _env("KIEZ_MODEL", "openai/gpt-4.1-mini")
    fallback_model: str = _env("KIEZ_FALLBACK_MODEL", "openai/gpt-4o-mini")
    # Limiti per restare dentro le quote gratuite (circa 150 richieste AI al giorno)
    max_new_per_run: int = _env_int("KIEZ_MAX_NEW", 25)
    kleinanzeigen_pages: int = _env_int("KIEZ_KA_PAGES", 2)
    web_discovery: bool = field(default_factory=lambda: os.getenv("KIEZ_WEB_DISCOVERY", "1") == "1")
    telegram_token: str | None = _env("TELEGRAM_BOT_TOKEN")
    telegram_chat_id: str | None = _env("TELEGRAM_CHAT_ID")
    notify_min_score: int = _env_int("KIEZ_NOTIFY_MIN_SCORE", 60)
    site_url: str | None = _env("KIEZ_SITE_URL")
