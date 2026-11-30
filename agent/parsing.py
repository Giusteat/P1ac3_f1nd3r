"""Piccole funzioni per leggere numeri e dati dagli annunci tedeschi."""
from __future__ import annotations

import re

PLZ_RE = re.compile(r"\b(1[0-4]\d{3})\b")  # CAP di Berlino: 10xxx-14xxx
AREA_RE = re.compile(r"(\d{1,4}(?:[.,]\d{1,2})?)\s*(?:m²|m2|qm|quadratmeter)", re.I)
EURO_RE = re.compile(r"(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?\s*(?:€|eur\b|euro\b)", re.I)
CEILING_RE = re.compile(
    r"(?:decken|raum)h(?:ö|oe)he[^0-9]{0,25}(\d[.,]\d{1,2})\s*m"
    r"|(\d[.,]\d{1,2})\s*m(?:eter)?\s*(?:hohe?n?\s*)?(?:decken|raumh)",
    re.I,
)


def parse_german_number(text: str | None) -> float | None:
    """'2.505' -> 2505, '139,14' -> 139.14, '1.200,50' -> 1200.5"""
    if not text:
        return None
    t = text.strip().replace(" ", "")
    m = re.search(r"\d[\d.,]*", t)
    if not m:
        return None
    s = m.group(0).rstrip(".,")
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def find_plz(text: str, allowed: list[str] | None = None) -> str | None:
    for m in PLZ_RE.finditer(text or ""):
        if allowed is None or m.group(1) in allowed:
            return m.group(1)
    return None


def find_area(text: str) -> float | None:
    values = [parse_german_number(m.group(1)) for m in AREA_RE.finditer(text or "")]
    values = [v for v in values if v and 5 <= v <= 5000]
    return values[0] if values else None


def find_rent(text: str) -> float | None:
    for m in EURO_RE.finditer(text or ""):
        v = parse_german_number(m.group(0).replace("€", ""))
        if v and 150 <= v <= 60000:
            return v
    return None


def find_ceiling(text: str) -> float | None:
    for m in CEILING_RE.finditer(text or ""):
        raw = m.group(1) or m.group(2)
        v = parse_german_number(raw)
        if v and 2.0 <= v <= 12:
            return v
    return None


def clean_ws(text: str | None) -> str:
    return re.sub(r"\s+", " ", text or "").strip()
