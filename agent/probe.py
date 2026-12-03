"""Giro di prova delle fonti candidate: salva stato, titolo e un pezzo di pagina in data/debug/probe/."""
from __future__ import annotations

import json
import re

from selectolax.lexbor import LexborHTMLParser

from . import config
from .net import probe

CANDIDATES = {
    "immobilo_laden_pankow": "https://www.immobilo.de/mieten/einzelhandel/berlin-pankow",
    "immobilo_laden_mitte": "https://www.immobilo.de/mieten/einzelhandel/berlin-mitte",
    "immobilo_laden_fhain": "https://www.immobilo.de/mieten/einzelhandel/berlin-friedrichshain-kreuzberg",
    "immobilo_buero_mitte": "https://www.immobilo.de/mieten/buero/berlin-mitte",
    "trovit_gewerbe": "https://de.trovit.com/immobilien/mieten-gewerbe-land-berlin",
    "immowelt_gewerbe": "https://www.immowelt.de/gewerbeimmobilien/berlin",
    "immowelt_laeden": "https://www.immowelt.de/gewerbeliste/berlin/laeden/mk/mieten",
    "ohne_makler": "https://www.ohne-makler.net/immobilien/gewerbe-mieten/berlin/",
    "wohnglueck": "https://wohnglueck.de/immobilien/berlin/gewerbe/mieten",
    "immonet_laden_pberg": "https://www.immonet.de/berlin/prenzlauer-berg-laden-einzelhandel.html",
}


def main() -> None:
    out_dir = config.DATA_DIR / "debug" / "probe"
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {}
    for name, url in CANDIDATES.items():
        status, final_url, text = probe(url, min_delay=3)
        tree = LexborHTMLParser(text or "")
        title = tree.css_first("title")
        summary[name] = {
            "url": url,
            "status": status,
            "final_url": final_url,
            "bytes": len(text),
            "title": title.text()[:120] if title else None,
            "euro_signs": text.count("€"),
            "plz_10xxx": len(set(re.findall(r"\b10[0-9]{3}\b", text))),
            "next_data": "__NEXT_DATA__" in text,
            "ld_json": text.count("application/ld+json"),
        }
        (out_dir / f"{name}.html").write_text(text[:1_500_000], encoding="utf-8")
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False))
    print(json.dumps(summary, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
