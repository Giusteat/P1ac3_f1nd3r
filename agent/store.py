"""Il "database": un file JSON nel repository, letto anche dall'app."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from .config import Profile
from .models import Listing

# Riserva: un annuncio che non si riesce né a rivedere né a controllare da 60 giorni viene segnato chiuso
EXPIRE_AFTER_DAYS = 60


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class Store:
    def __init__(self, path: Path):
        self.path = path
        raw = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        self.meta: dict = raw.get("meta", {})
        self.profiles: dict = raw.get("profiles", {})
        self.listings: dict[str, Listing] = {
            d["id"]: Listing.from_dict(d) for d in raw.get("listings", [])
        }

    def ids(self) -> set[str]:
        return set(self.listings)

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

    def add(self, listing: Listing) -> None:
        self.listings[listing.id] = listing

    def touch(self, listing_id: str) -> None:
        listing = self.listings[listing_id]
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
