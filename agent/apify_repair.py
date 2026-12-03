"""Una tantum: rilegge gratis l'ultimo risultato Apify e completa gli annunci ImmoScout24 già salvati."""
import httpx

from . import config
from .config import Settings
from .geocode import Geocoder
from .rents import resolve
from .sources.immoscout_apify import ACTOR, to_raw
from .store import Store

s = Settings()
if s.apify_token:
    r = httpx.get(f"https://api.apify.com/v2/acts/{ACTOR}/runs/last/dataset/items",
                  params={"token": s.apify_token, "limit": 500}, timeout=60)
    items = r.json() if r.status_code == 200 else []
    store = Store(config.DATA_DIR / "listings.json")
    geo = Geocoder(config.DATA_DIR / "geocache.json")
    fixed = 0
    for item in items:
        raw = to_raw(item) if isinstance(item, dict) else None
        if not raw or raw.id not in store.listings:
            continue
        l = store.listings[raw.id]
        l.description = raw.text[:2500]
        l.area_m2 = raw.area_m2 or l.area_m2
        l.rent_eur = raw.rent_eur
        l.address = raw.address
        rr = resolve({}, raw.text, l.area_m2, raw.rent_eur, None)
        l.rent_cold_eur, l.service_charges_eur, l.rent_warm_eur, l.vat_extra = rr.cold, rr.charges, rr.warm, rr.vat_extra
        l.price_per_m2 = round(rr.cold / l.area_m2, 1) if rr.cold and l.area_m2 else None
        if "provisionsfrei" in raw.text:
            l.commission = False
        l.lat, l.lng, l.location_precise = geo.locate(l.id, l.address, l.postal_code)
        l.analysis_version = 1  # così l'AI lo rilegge con i dati completi
        fixed += 1
    store.save(store.meta.get("last_run", {}))
    geo.save()
    print("annunci completati:", fixed)
