"""Immowelt (anche Immonet, che ora rimanda qui): pagine di ricerca con le schede già nell'HTML."""
from __future__ import annotations

import logging
import re

from selectolax.lexbor import LexborHTMLParser

from ..config import Profile
from ..models import RawListing
from ..net import note, polite_get
from ..parsing import AREA_RE, EURO_RE, clean_ws, find_plz, parse_german_number

log = logging.getLogger(__name__)

BASE = "https://www.immowelt.de/suche/mieten"
# Tipi di immobile (slug) e zone: Berlino intera, poi filtro per CAP
# Indirizzi completi delle ricerche (Berlino intera, poi filtro per CAP). Gli indirizzi "vecchi"
# di Immowelt rimandano a quelli nuovi; l'agente registra nel giro quali rispondono.
SEARCHES = [
    "https://www.immowelt.de/suche/mieten/ladenflaechen/berlin/berlin-10115/ad08de8634",
    "https://www.immowelt.de/suche/berlin/buero-praxisflaechen/mieten",
    "https://www.immowelt.de/suche/berlin/bueros/mieten",
    "https://www.immowelt.de/suche/berlin/gastronomie-hotels/mieten",
    "https://www.immowelt.de/suche/mieten/hallen-industrieflaechen/berlin/berlin-10115/ad08de8634",
    "https://www.immowelt.de/suche/berlin/sonstige-gewerbeimmobilien/mieten",
    "https://www.immowelt.de/suche/mieten/ladenflaechen/berlin-10115/prenzlauer-berg-10407/nbh2de91302099",
    "https://www.immowelt.de/suche/mieten/ladenflaechen/berlin-10115/friedrichshain-10247/nbh2de91302026",
]


def parse_results(html: str) -> list[RawListing]:
    tree = LexborHTMLParser(html)
    out: list[RawListing] = []
    for card in tree.css('[data-testid="serp-core-classified-card-testid"]'):
        a = card.css_first('a[href*="/expose/"]')
        if not a:
            continue
        href = a.attributes.get("href") or ""
        m = re.search(r"/expose/([\w-]+)", href)
        if not m:
            continue
        text = clean_ws(card.text(separator=" "))
        title_attr = a.attributes.get("title") or ""
        # "Laden zur Miete - Berlin - 4.300 € - 82 m² Verkaufsfläche"
        kind_label = title_attr.split(" - ")[0] if title_attr else ""
        areas = [parse_german_number(x.group(1)) for x in AREA_RE.finditer(text)]
        area = next((v for v in areas if v and v >= 5), None)
        rent = None
        pm = EURO_RE.search(text)
        if pm:
            value = parse_german_number(pm.group(0).replace("€", ""))
            per_sqm = text[pm.end():pm.end() + 6].lstrip().startswith("/m")
            rent = round(value * area) if (per_sqm and value and area) else (None if per_sqm else value)
        addr = re.search(
            r"([A-ZÄÖÜ][\wäöüß.\-]+(?:[ \-][\wäöüß.\-]+)*\s\d+[a-z]?(?:-\d+)?),\s*[^,()]+,\s*Berlin\s*\((1\d{4})\)", text
        )
        img = card.css_first("img")
        image = img.attributes.get("src") if img else None
        if image:
            image = re.sub(r"\?h=\d+$", "?w=525&h=394", image)
        title = clean_ws(text.split("€", 1)[-1])[:90] if not kind_label else kind_label
        out.append(
            RawListing(
                id=f"iw-{m.group(1)}",
                url=href.split("?")[0],
                source="Immowelt",
                title=title_attr or title,
                text=text[:2500],
                postal_code=find_plz(text),
                area_m2=area,
                rent_eur=rent,
                address=re.sub(r"^\w*fläche\s+", "", f"{addr.group(1)}, {addr.group(2)} Berlin") if addr else None,
                image=image,
            )
        )
    return out


def collect(profile: Profile, known_ids: set[str], pages: int = 3) -> list[RawListing]:
    allowed = profile.all_postal_codes
    found: dict[str, RawListing] = {}
    for search in SEARCHES:
        total = kept_total = 0
        for page in range(1, pages + 1):
            sep = "&" if "?" in search else "?"
            url = search + (f"{sep}page={page}" if page > 1 else "")
            r = polite_get(url, min_delay=3)
            if r is None:
                break
            results = parse_results(r.text)
            if not results:
                break
            kept = [x for x in results if x.postal_code in allowed]
            for item in kept:
                found.setdefault(item.id, item)
            total += len(results)
            kept_total += len(kept)
            if len(results) < 10:
                break
        short = search.replace("https://www.immowelt.de/suche/", "")[:60]
        note(f"Immowelt {short}: {total} annunci, {kept_total} nei CAP")
    return list(found.values())
