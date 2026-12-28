"""Il "database": un file JSON nel repository, letto anche dall'app."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import Profile
from .models import Listing

# Riserva: un annuncio che non si riesce né a rivedere né a controllare da 60 giorni viene segnato chiuso
EXPIRE_AFTER_DAYS = 60

# Più basso = più affidabile come link principale (dati più completi, un clic in meno)
SOURCE_RANK = {"ImmoScout24": 0, "Immowelt": 1, "Immonet": 1, "Kleinanzeigen": 2, "immobilo": 9}


def source_rank(source: str) -> int:
    return SOURCE_RANK.get(source, 5)


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Store:
    def __init__(self, path: Path):
        self.path = path
        raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.meta: dict = raw.get("meta", {})
        self.profiles: dict = raw.get("profiles", {})
        # Lo stesso annuncio può valere per più progetti: una voce per progetto, chiave "progetto/id"
        self.listings: dict[str, Listing] = {}
        for d in raw.get("listings", []):
            x = Listing.from_dict(d)
            self.listings[self.key(x.profile, x.id)] = x

    @staticmethod
    def key(profile: str, listing_id: str) -> str:
        return f"{profile}/{listing_id}"

    def ids(self, profile: str | None = None) -> set[str]:
        return {x.id for x in self.listings.values() if profile is None or x.profile == profile}

    def get(self, profile: str, listing_id: str) -> Listing | None:
        return self.listings.get(self.key(profile, listing_id))

    def of(self, profile: str) -> list[Listing]:
        return [x for x in self.listings.values() if x.profile == profile]

    def find_duplicate(self, profile: str, plz: str | None, area: float | None, rent: float | None) -> Listing | None:
        """Stesso locale pubblicato su più portali: stesso CAP, m² e affitto quasi uguali."""
        if not (plz and area):
            return None
        for other in self.listings.values():
            if other.profile != profile or other.postal_code != plz or not other.area_m2:
                continue
            if abs(other.area_m2 - area) / area > 0.03:
                continue
            if rent and other.rent_eur and abs(other.rent_eur - rent) / rent > 0.05:
                continue
            return other
        return None

    def merge_duplicate(self, keep: Listing, raw) -> None:
        """Stesso locale trovato su un altro sito: il sito migliore diventa il link principale,
        gli altri restano in "anche su", e i dati mancanti si completano."""
        new_link = {"source": raw.source, "url": raw.url}
        if source_rank(raw.source) < source_rank(keep.source):
            old = {"source": keep.source, "url": keep.url}
            keep.source, keep.url = raw.source, raw.url
            new_link = old
        if new_link["url"] != keep.url and all(x["url"] != new_link["url"] for x in keep.also_on):
            keep.also_on.append(new_link)
        keep.address = keep.address or raw.address
        keep.image = keep.image or raw.image
        keep.area_m2 = keep.area_m2 or raw.area_m2
        if keep.rent_cold_eur is None and keep.rent_warm_eur is None and raw.rent_eur:
            keep.rent_eur = raw.rent_eur
        if raw.text and raw.text[:200] not in keep.description:
            keep.description = (keep.description + " || " + raw.text)[:5000]
            keep.analysis_version = 1  # l'AI lo rilegge con le informazioni in più

    def add(self, listing: Listing) -> None:
        self.listings[self.key(listing.profile, listing.id)] = listing

    def touch(self, listing: Listing) -> None:
        listing.last_seen = now_iso()
        listing.active = True

    def expire_old(self) -> int:
        limit = datetime.now(timezone.utc) - timedelta(days=EXPIRE_AFTER_DAYS)
        n = 0
        for listing in self.listings.values():
            if listing.active and listing.last_seen and datetime.fromisoformat(listing.last_seen) < limit:
                listing.active = False
                n += 1
        return n

    def set_profile(self, p: Profile) -> None:
        self.profiles[p.id] = {
            "name": p.name,
            "short": p.short,
            "postal_codes": p.postal_codes,
            "area_m2": {"min": p.area_min, "ideal": p.area_ideal, "max": p.area_max},
            "max_rent_eur": p.max_rent_eur,
        }

    def save(self, run_stats: dict) -> None:
        self.meta = {"updated_at": now_iso(), "last_run": run_stats}
        ordered = sorted(
            self.listings.values(),
            key=lambda x: (not x.active, -(x.score or 0), x.first_seen or ""),
        )
        payload = {
            "meta": self.meta,
            "profiles": self.profiles,
            "listings": [x.to_dict() for x in ordered],
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
