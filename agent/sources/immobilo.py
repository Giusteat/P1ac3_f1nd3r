"""immobilo: aggregatore (ohne-makler, wohnglueck, regionalimmobilien24, ...), schede già nell'HTML."""
from __future__ import annotations

import logging
import re
from urllib.parse import urlparse

from selectolax.lexbor import LexborHTMLParser

from ..config import Profile
from ..models import RawListing
from ..net import note, polite_get
from ..parsing import AREA_RE, EURO_RE, clean_ws, find_plz, parse_german_number

log = logging.getLogger(__name__)

BASE = "https://www.immobilo.de/mieten/gewerbe"
SEARCHES = [
    f"{kind}/{area}"
    for kind in ("einzelhandel", "buero", "praxis", "halle", "gastronomie")
    for area in ("berlin-pankow", "berlin-mitte", "berlin-friedrichshain-kreuzberg")
]


def parse_results(html: str) -> list[RawListing]:
    tree = LexborHTMLParser(html)
    out: list[RawListing] = []
    seen: set[str] = set()
    for card in tree.css("div.card"):
        links = card.css('a[href^="/immobilien/"]')
        if not links:
            continue
        href = links[0].attributes.get("href", "").split("?")[0]
        m = re.search(r"-([A-Z0-9]{5,8})$", href)
        if not m or m.group(1) in seen:
            continue
        seen.add(m.group(1))
        text = clean_ws(card.text(separator=" "))
        title = max((clean_ws(a.text()) for a in links), key=len, default="")
        if not title:
            t = re.sub(r"^(Top|Premium|Neu|\d+/\d+|\s)+", "", text)
            title = t.split(" Merken")[0][:120]
        origin = None
        q = card.css_first('a[itemprop="clickout"]')
        if q:
            origin = urlparse(q.attributes.get("href", "")).netloc.removeprefix("www.") or None
        area = None
        am = AREA_RE.search(text.replace("m 2", "m²"))
        if am:
            area = parse_german_number(am.group(1))
        pm = EURO_RE.search(text)
        rent = parse_german_number(pm.group(0).replace("€", "")) if pm else None
        warm = "Warmmiete" in text
        addr = re.search(
            r"(?<![\wäöüß])((?!NK\b)[A-ZÄÖÜ][\wäöüß.\-]+(?:[ \-][\wäöüß.\-]+)*\.?\s\d+[a-z]?(?:-\d+)?),\s*(1\d{4})\s+Berlin", text
        )
        img = card.css_first("img")
        image = (img.attributes.get("data-src") or img.attributes.get("src")) if img else None
        out.append(
            RawListing(
                id=f"imo-{m.group(1)}",
                url="https://www.immobilo.de" + href,
                source=f"{origin} (via immobilo)" if origin else "immobilo",
                title=title,
                text=(text + (" | Warmmiete" if warm else ""))[:2500],
                postal_code=find_plz(text),
                area_m2=area if area and area >= 5 else None,
                rent_eur=rent,
                address=f"{addr.group(1)}, {addr.group(2)} Berlin" if addr else None,
                image=image if image and image.startswith("http") else None,
            )
        )
    return out


def collect(profile: Profile, known_ids: set[str], pages: int = 3) -> list[RawListing]:
    allowed = profile.all_postal_codes
    found: dict[str, RawListing] = {}
    for search in SEARCHES:
        for page in range(1, pages + 1):
            url = f"{BASE}/{search}" + (f"?page={page}" if page > 1 else "")
            r = polite_get(url, min_delay=3)
            if r is None:
                break
            results = parse_results(r.text)
            if not results:
                if page == 1:
                    note(f"immobilo {search}: 0 schede lette")
                break
            kept = [x for x in results if x.postal_code in allowed]
            for item in kept:
                found.setdefault(item.id, item)
            log.info("immobilo %s p.%d: %d annunci, %d nei CAP", search, page, len(results), len(kept))
            if len(results) < 10:
                break
    return list(found.values())
