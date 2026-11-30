"""Notifiche Telegram (gratis) per gli annunci nuovi che valgono la pena."""
from __future__ import annotations

import html
import logging

import httpx

from .models import Listing

log = logging.getLogger(__name__)

EMOJI = {"top": "🔥", "buono": "✅", "forse": "🤔", "no": "❌"}


def format_message(listing: Listing, site_url: str | None) -> str:
    bits = [
        f"{EMOJI.get(listing.verdict or '', '•')} <b>{html.escape(listing.title)}</b>",
        f"Punteggio {listing.score}/100 · {html.escape(listing.district or '')} {listing.postal_code or ''}",
    ]
    facts = []
    if listing.area_m2:
        facts.append(f"{listing.area_m2:.0f} m²")
    if listing.rent_eur:
        facts.append(f"{listing.rent_eur:,.0f} €/mese".replace(",", "."))
    if listing.ceiling_height_m:
        facts.append(f"soffitto {listing.ceiling_height_m:.2f} m".replace(".", ","))
    if facts:
        bits.append(" · ".join(facts))
    if listing.summary:
        bits.append(html.escape(listing.summary))
    bits.append(f'<a href="{html.escape(listing.url)}">Apri l\'annuncio</a>')
    if site_url:
        bits.append(f'<a href="{html.escape(site_url)}#/l/{listing.id}">Apri nell\'app</a>')
    return "\n".join(bits)


def send(token: str | None, chat_id: str | None, listings: list[Listing], site_url: str | None) -> int:
    if not token or not chat_id or not listings:
        return 0
    sent = 0
    for listing in listings[:10]:
        try:
            r = httpx.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={
                    "chat_id": chat_id,
                    "text": format_message(listing, site_url),
                    "parse_mode": "HTML",
                    "disable_web_page_preview": False,
                },
                timeout=20,
            )
            if r.status_code == 200:
                sent += 1
            else:
                log.warning("Telegram ha risposto %s: %s", r.status_code, r.text[:200])
        except httpx.HTTPError as e:
            log.warning("Telegram non raggiungibile: %s", e)
    return sent
