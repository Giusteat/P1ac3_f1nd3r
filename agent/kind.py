"""Il tipo di locale in poche parole, ricavato dal titolo originale (regola fissa, niente AI)."""
from __future__ import annotations

import re

# parola chiave (tedesco) -> etichetta italiana; vince quella che compare prima nel titolo
KINDS: list[tuple[str, str]] = [
    (r"\btanz|\byoga|pilates|kursraum|bewegungsraum|sportraum|fitness", "Studio di danza/yoga"),
    (r"gewerbefläche|gewerberäume|gewerbeeinheit|gewerbe\b|gewerberaum", "Superficie commerciale"),
    (r"friseur|nagelstudio|kosmetik|beauty", "Salone di bellezza"),
    (r"\bloft", "Loft"),
    (r"atelier", "Atelier"),
    (r"werkstatt", "Laboratorio"),
    (r"\bhalle|lagerfläche|lagerraum|\blager\b", "Capannone / magazzino"),
    (r"gastro|restaurant|caf[eé]|\bbar\b|imbiss|kneipe|bistro|sushi|pizzeria|döner", "Locale gastronomico"),
    (r"praxis", "Studio professionale"),
    (r"büro|office", "Ufficio"),
    (r"laden|einzelhandel|geschäft|shop|store|verkaufsfläche|showroom|boutique", "Negozio"),
    (r"proberaum|musik", "Sala prove / musica"),
    (r"studio", "Studio"),
]
DEFAULT = "Superficie commerciale"


def kind_of(title: str | None, text: str | None = "") -> str:
    for source in (title or "", (text or "")[:400]):
        low = source.lower()
        hits = [(m.start(), label) for pattern, label in KINDS for m in [re.search(pattern, low)] if m]
        if hits:
            return min(hits)[1]
    return DEFAULT
