"""Una tantum: salva 2 annunci dell'ultimo giro Apify (gratis, non rilancia il lettore) per vedere i campi."""
import json

import httpx

from . import config
from .config import Settings
from .sources.immoscout_apify import ACTOR

s = Settings()
if s.apify_token:
    r = httpx.get(
        f"https://api.apify.com/v2/acts/{ACTOR}/runs/last/dataset/items",
        params={"token": s.apify_token, "limit": 40},
        timeout=60,
    )
    items = [i for i in r.json() if isinstance(i, dict) and i.get("expose_id")] if r.status_code == 200 else []
    out = config.DATA_DIR / "debug" / "is24_sample.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(items[:3], ensure_ascii=False, indent=1, default=str))
    print(r.status_code, len(items))
