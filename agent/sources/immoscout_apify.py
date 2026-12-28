"""ImmoScout24 tramite Apify (lettore "clearpath/immoscout24-api-pro").

ImmoScout24 blocca i server di GitHub, Apify no. Piano gratuito Apify: 5 $ al mese.
Per restarci dentro: un giro al giorno, solo annunci nuovi (monitorMode), tetto di spesa per giro.
"""
from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone

import httpx

from .. import config
from ..config import Profile
from ..models import RawListing
from ..net import note

log = logging.getLogger(__name__)

ACTOR = "clearpath~immoscout24-api-pro"
STATE = "apify_state.json"


def _due(every_hours: int) -> bool:
    path = config.DATA_DIR / STATE
    if not path.exists():
        return True
    last = json.loads(path.read_text()).get("last_run")
    if not last:
        return True
    return datetime.now(timezone.utc) - datetime.fromisoformat(last) >= timedelta(hours=every_hours) - timedelta(minutes=30)


def _state() -> dict:
    path = config.DATA_DIR / STATE
    return json.loads(path.read_text()) if path.exists() else {}


def _mark_run(count: int, baseline_urls: list[str] | None = None) -> None:
    path = config.DATA_DIR / STATE
    state = _state()
    done = set(state.get("baseline_urls") or [])
    done.update(baseline_urls or [])
    path.write_text(json.dumps({
        "last_run": datetime.now(timezone.utc).isoformat(),
        "last_count": count,
        "baseline_urls": sorted(done),
    }, indent=1))


def _num(v):
    try:
        f = float(v)
        return f if f > 0 else None
    except (TypeError, ValueError):
        return None


def _euro(text) -> float | None:
    """'€2,200' / '2.200 €' / '€18.50/m²' -> numero (formato inglese o tedesco)."""
    if text in (None, ""):
        return None
    t = str(text).replace("\xa0", " ")
    m = re.search(r"\d[\d.,]*", t)
    if not m:
        return None
    n = m.group(0)
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", n):      # 2,200 o 2,200.50
        n = n.replace(",", "")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", n):    # 2.200 o 2.200,50
        n = n.replace(".", "").replace(",", ".")
    else:
        n = n.replace(",", ".")
    try:
        return float(n)
    except ValueError:
        return None


def _costs(item: dict, area: float | None) -> tuple[float | None, float | None]:
    """Affitto e spese mensili dalla lista "costs" (etichette in inglese o tedesco)."""
    rent = charges = None
    for c in item.get("costs") or []:
        if not isinstance(c, dict):
            continue
        label = str(c.get("label") or "").lower()
        text = str(c.get("text") or "")
        value = _euro(text)
        if value is None:
            continue
        per_sqm = "m²" in text or "/m2" in text or "per m" in label or "pro m" in label
        if per_sqm:
            value = round(value * area) if area else None
        if value is None:
            continue
        if any(w in label for w in ("additional", "nebenkosten", "service", "ancillary")):
            charges = charges or value
        elif any(w in label for w in ("rent", "miete", "price", "preis")) and "deposit" not in label:
            rent = rent or value
    return rent, charges


def to_raw(item: dict) -> RawListing | None:
    expose = item.get("expose_id") or item.get("id")
    url = item.get("listing_url") or (f"https://www.immobilienscout24.de/expose/{expose}" if expose else None)
    if not expose or not url:
        return None
    attrs = item.get("attributes") or {}
    extra = item.get("additional_attributes") or {}
    # Per i locali commerciali l'affitto sta in "obj_rentPerMonth" (rent_cold vale 0)
    area = next(
        (v for v in (_num(item.get(k)) for k in ("size", "usable_area", "main_floor_space", "total_area"))
         if v),
        None,
    ) or next((v for v in (_num(attrs.get(k)) for k in ("obj_salesArea", "obj_mainFloorSpace", "obj_totalArea")) if v), None)
    cost_rent, cost_charges = _costs(item, area)
    cold = _num(item.get("rent_cold")) or _num(attrs.get("obj_rentPerMonth")) or _euro(extra.get("rent_m")) or cost_rent
    if cold and cold < 100 and area:  # affitto indicato al m² (es. 32 €/m²)
        cold = round(cold * area)
    total = _num(item.get("rent_total"))
    charges = _num(item.get("ancillary_costs")) or _num(attrs.get("obj_serviceCharge"))
    if charges and charges < 30 and area:  # spese indicate al m²
        charges = round(charges * area)
    charges = charges or cost_charges
    floor = item.get("floor") or item.get("number_of_floors") or attrs.get("obj_numberOfFloors")
    commission = extra.get("commission_for_the_tenant") or ("No" if attrs.get("obj_courtage") == "n" else None)
    parts = [str(item.get("title") or "")]
    if cold:
        parts.append(f"Kaltmiete {cold:.0f} €")
    if charges:
        parts.append(f"Nebenkosten {charges:.0f} €")
    if total:
        parts.append(f"Warmmiete {total:.0f} €")
    if floor not in (None, ""):
        parts.append(f"Etage {floor}")
    if item.get("available_from"):
        parts.append(f"Verfügbar ab {item['available_from']}")
    if commission:
        parts.append("provisionsfrei" if str(commission).lower() in ("no", "nein", "n") else "Provision für Mieter")
    if item.get("deposit_costs"):
        parts.append(f"Kaution {item['deposit_costs']}")
    for key in ("description", "furnishing_description", "location_description", "further_notes"):
        if item.get(key):
            parts.append(str(item[key]))
    pics = item.get("pictures") or []
    image = None
    if pics and isinstance(pics[0], dict):
        image = pics[0].get("web_url") or pics[0].get("full_url") or pics[0].get("preview_url")
    zip_code = str(item.get("zip_code") or "") or None
    street = str(item.get("address_line_1") or "")
    has_street = bool(street) and any(c.isdigit() for c in street) and not street[:5].isdigit()
    return RawListing(
        id=f"is24-{expose}",
        url=url,
        source="ImmoScout24",
        title=str(item.get("title") or "Annuncio ImmoScout24"),
        text=" | ".join(p for p in parts if p)[:4000],
        postal_code=zip_code,
        area_m2=area,
        rent_eur=cold or total,
        address=f"{street}, {zip_code} Berlin" if has_street and zip_code else None,
        image=image,
    )


def collect(profile: Profile, token: str | None, every_hours: int, max_usd: float) -> list[RawListing]:
    allowed = profile.all_postal_codes
    return [x for x in collect_urls(profile.immoscout_urls, token, every_hours, max_usd) if x.postal_code in allowed]


def collect_urls(urls: list[str], token: str | None, every_hours: int, max_usd: float) -> list[RawListing]:
    """Tutte le ricerche di tutti i progetti in una lettura sola (il filtro per CAP lo fa ogni progetto)."""
    if not token:
        return []
    if not urls or not _due(every_hours):
        return []
    # Ogni ricerca nuova scarica una volta gli annunci già pubblicati; poi solo le novità.
    state = _state()
    done = set(state.get("baseline_urls") or [])
    if state.get("baseline_done") and not done:  # vecchio formato: le prime due ricerche erano già fatte
        done = {u for u in urls if "einzelhandel-mieten" in u or "buero-mieten" in u}
    fresh = [u for u in urls if u not in done]
    known = [u for u in urls if u in done]
    items: list = []
    for batch, baseline in ((fresh, True), (known, False)):
        if not batch:
            continue
        try:
            r = httpx.post(
                f"https://api.apify.com/v2/acts/{ACTOR}/run-sync-get-dataset-items",
                params={"token": token, "timeout": 300, "maxTotalChargeUsd": max_usd * 2 if baseline else max_usd},
                json={"startUrls": batch, "monitorMode": not baseline, "pageLimit": 3 if baseline else 2},
                timeout=330,
            )
        except httpx.HTTPError as e:
            note(f"Apify/ImmoScout24: {type(e).__name__}")
            continue
        if r.status_code not in (200, 201):
            note(f"Apify/ImmoScout24: HTTP {r.status_code} {r.text[:160]}")
            continue
        try:
            got = r.json()
        except ValueError:
            note("Apify/ImmoScout24: risposta non leggibile")
            continue
        items += got
        if baseline:
            per_url = {u: sum(1 for i in got if isinstance(i, dict) and i.get("source_url", "").startswith(u.split("?")[0])) for u in batch}
            note(f"Apify/ImmoScout24 prime letture: {json.dumps({u.split('/')[-1][:40]: n for u, n in per_url.items()})}")
    if not items:
        _mark_run(0, fresh)
        return []
    listings = [i for i in items if isinstance(i, dict) and (i.get("expose_id") or i.get("listing_url"))]
    _mark_run(len(listings), fresh)
    if items and not listings and isinstance(items[0], dict):
        note(f"Apify/ImmoScout24: nessun annuncio; chiavi: {sorted(items[0])[:15]}")
    out = [x for x in (to_raw(i) for i in listings) if x]
    log.info("ImmoScout24 (Apify): %d annunci nuovi", len(out))
    note(f"ImmoScout24 (Apify): {len(out)} annunci nuovi")
    return out
