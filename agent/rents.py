"""Affitto freddo, spese, caldo e IVA: dal testo dell'annuncio e dalla risposta dell'AI."""
from __future__ import annotations

import re
from dataclasses import dataclass

from .parsing import parse_german_number

_NUM = r"(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)"
_PER_SQM = r"(\s*/\s*(?:m²|m2|qm))?"
_COLD2 = re.compile(r"(?:nettokaltmiete|kaltmiete|nettomiete)[^0-9€]{0,20}" + _NUM + r"\s*(?:€|eur)" + _PER_SQM, re.I)
_WARM = re.compile(r"(?:warmmiete|bruttowarmmiete|gesamtmiete|miete\s*\(warm\)|inkl\.?\s*nebenkosten)[^0-9€]{0,20}" + _NUM + r"\s*(?:€|eur)" + _PER_SQM, re.I)
_CHARGES = re.compile(r"(?:nebenkosten|betriebskosten|nk-?vorauszahlung)[^0-9€]{0,20}" + _NUM + r"\s*(?:€|eur)(\s*/\s*(?:m²|m2|qm))?", re.I)
_VAT = re.compile(r"zzgl\.?\s*(?:der\s*)?(?:gesetzl\w*\s*)?(?:mwst|ust|umsatzsteuer|19\s*%)|\+\s*(?:mwst|ust)|plus\s*19\s*%|netto\s*zzgl", re.I)


@dataclass
class Rents:
    cold: float | None = None
    charges: float | None = None
    warm: float | None = None
    vat_extra: bool | None = None


def _monthly(m: re.Match | None, area: float | None) -> float | None:
    """Importo mensile: se è scritto al m² lo moltiplica per la superficie; cifre troppo piccole non sono affitti."""
    if not m:
        return None
    v = parse_german_number(m.group(1))
    if v is None:
        return None
    if m.group(2):
        return round(v * area) if area else None
    return v if v >= 150 else None


def from_text(text: str, area: float | None) -> Rents:
    t = text or ""
    r = Rents()
    r.cold = _monthly(_COLD2.search(t), area)
    r.warm = _monthly(_WARM.search(t), area)
    m = _CHARGES.search(t)
    if m:
        v = parse_german_number(m.group(1))
        if v is not None and m.group(2) and area:  # €/m²
            v = round(v * area)
        r.charges = v
    if _VAT.search(t):
        r.vat_extra = True
    return r


def _num(v) -> float | None:
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if f > 0 else None


def resolve(ai: dict, text: str, area: float | None, rent: float | None, rent_type: str | None) -> Rents:
    """Combina AI, testo e il vecchio campo unico. Il caldo si calcola se ci sono freddo e spese."""
    t = from_text(text, area)
    out = Rents(
        cold=_num(ai.get("rent_cold_eur")) or t.cold,
        charges=_num(ai.get("service_charges_eur")) or t.charges,
        warm=_num(ai.get("rent_warm_eur")) or t.warm,
        vat_extra=ai.get("vat_extra") if isinstance(ai.get("vat_extra"), bool) else t.vat_extra,
    )
    # Il vecchio campo unico: di solito negli annunci commerciali è il freddo
    if rent and not out.cold and not out.warm:
        if rent_type == "warm":
            out.warm = rent
        else:
            out.cold = rent
    if out.cold and out.charges and not out.warm:
        out.warm = round(out.cold + out.charges, 2)
    if out.cold and out.warm and out.warm < out.cold:  # dati incoerenti: meglio non mostrare il caldo
        out.warm = None
    return out
