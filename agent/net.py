"""Client HTTP gentile: un browser normale, pause tra le richieste, nessun retry aggressivo."""
from __future__ import annotations

import logging
import random
import time

from collections import Counter
from urllib.parse import urlparse

import httpx

log = logging.getLogger(__name__)

# Diagnostica del giro: finisce in data/listings.json, così si vede cosa è successo
DIAG: dict = {"http": Counter(), "notes": []}


def record(url: str, status: int | str) -> None:
    DIAG["http"][f"{urlparse(url).netloc} {status}"] += 1


def note(msg: str) -> None:
    if len(DIAG["notes"]) < 60:
        DIAG["notes"].append(msg[:300])

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.6",
}

_client: httpx.Client | None = None
_last_request = 0.0


def client() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(headers=HEADERS, timeout=25, follow_redirects=True)
    return _client


_PAGE_CACHE: dict[str, httpx.Response] = {}


def polite_get(url: str, min_delay: float = 2.0, cache: bool = False, **kwargs) -> httpx.Response | None:
    """GET con pausa tra le richieste. Restituisce None se la pagina non è raggiungibile.
    Con cache=True la stessa pagina letta per un progetto si riusa per l'altro nello stesso giro."""
    global _last_request
    if cache and url in _PAGE_CACHE:
        return _PAGE_CACHE[url]
    wait = min_delay + random.uniform(0, 1.2) - (time.monotonic() - _last_request)
    if wait > 0:
        time.sleep(wait)
    try:
        r = client().get(url, **kwargs)
        _last_request = time.monotonic()
        record(url, r.status_code)
        if r.status_code != 200:
            log.warning("HTTP %s per %s", r.status_code, url)
            return None
        if cache and len(_PAGE_CACHE) < 600:
            _PAGE_CACHE[url] = r
        return r
    except httpx.HTTPError as e:
        _last_request = time.monotonic()
        record(url, type(e).__name__)
        log.warning("Errore di rete per %s: %s", url, e)
        return None


def probe(url: str, min_delay: float = 2.0) -> tuple[int | str, str, str]:
    """Come polite_get ma restituisce sempre (stato, url finale, testo), anche per 404/410."""
    global _last_request
    wait = min_delay + random.uniform(0, 1.2) - (time.monotonic() - _last_request)
    if wait > 0:
        time.sleep(wait)
    try:
        r = client().get(url)
        _last_request = time.monotonic()
        record(url, r.status_code)
        return r.status_code, str(r.url), r.text
    except httpx.HTTPError as e:
        _last_request = time.monotonic()
        record(url, type(e).__name__)
        return type(e).__name__, url, ""
