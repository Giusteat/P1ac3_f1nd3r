"""Coordinate per la mappa: Nominatim (OpenStreetMap, gratis) con cache, oppure centro del CAP."""
from __future__ import annotations

import hashlib
import json
import logging
import time
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

# Centro approssimativo di ogni CAP: usato quando l'indirizzo non c'è
PLZ_CENTROIDS = {
    "10115": (52.5320, 13.3847), "10117": (52.5150, 13.3880), "10119": (52.5300, 13.4060),
    "10178": (52.5220, 13.4080), "10179": (52.5120, 13.4180),
    "10405": (52.5330, 13.4250), "10407": (52.5370, 13.4430), "10409": (52.5480, 13.4380),
    "10435": (52.5380, 13.4100), "10437": (52.5440, 13.4170), "10439": (52.5510, 13.4100),
    "10243": (52.5130, 13.4370), "10245": (52.5020, 13.4620), "10247": (52.5160, 13.4640),
    "10249": (52.5250, 13.4460),
}


class Geocoder:
    def __init__(self, cache_path: Path):
        self.cache_path = cache_path
        self.cache: dict[str, list[float] | None] = (
            json.loads(cache_path.read_text()) if cache_path.exists() else {}
        )
        self._last = 0.0

    def save(self) -> None:
        self.cache_path.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1))

    def _nominatim(self, query: str) -> list[float] | None:
        if query in self.cache:
            return self.cache[query]
        wait = 1.1 - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        try:
            r = httpx.get(
                "https://nominatim.openstreetmap.org/search",
                params={"q": query, "format": "json", "limit": 1, "countrycodes": "de"},
                headers={"User-Agent": "place-finder/1.0 (progetto privato, github)"},
                timeout=20,
            )
            self._last = time.monotonic()
            hits = r.json() if r.status_code == 200 else []
        except (httpx.HTTPError, ValueError) as e:
            log.warning("Geocoding non riuscito per %s: %s", query, e)
            return None
        result = [float(hits[0]["lat"]), float(hits[0]["lon"])] if hits else None
        self.cache[query] = result
        return result

    def locate(self, listing_id: str, address: str | None, plz: str | None) -> tuple[float | None, float | None, bool]:
        """(lat, lng, preciso?)"""
        if address and plz and any(ch.isdigit() for ch in address.replace(plz, "")):
            hit = self._nominatim(f"{address}, {plz} Berlin")
            if hit:
                return hit[0], hit[1], True
        if plz in PLZ_CENTROIDS:
            lat, lng = PLZ_CENTROIDS[plz]
            # piccolo spostamento stabile, così i segnaposto dello stesso CAP non si sovrappongono
            h = hashlib.md5(listing_id.encode()).digest()
            return lat + (h[0] - 128) / 128 * 0.0035, lng + (h[1] - 128) / 128 * 0.0055, False
        return None, None, False
