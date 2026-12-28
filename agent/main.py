"""Place Finder: un giro completo dell'agente.

    python -m agent.main                # tutti i profili attivi
    python -m agent.main --profile pole
    python -m agent.main --no-web       # solo Kleinanzeigen
"""
from __future__ import annotations

import argparse
import logging

from . import notify
from .analyze import AIAnalyzer, rule_score
from . import config
from .config import Profile, Settings, load_profiles
from .geocode import Geocoder
from . import liveness
from .classify import excluded_reason, offer_type_by_rules, pastry_facts_by_rules, sport_use_by_rules
from .kind import kind_of
from .rents import resolve as resolve_rents
from .models import Listing, RawListing
from .net import DIAG, note
from .sources import immobilo, immoscout_apify, immowelt, kleinanzeigen, web
from .store import Store, now_iso

log = logging.getLogger("place-finder")


def _as_int(v) -> int:
    """Il punteggio dell'AI a volte arriva come testo ("72", "72/100", "thirty"): mai far fallire il giro."""
    try:
        return int(float(str(v).split("/")[0]))
    except (TypeError, ValueError):
        return 50


def build_listing(raw: RawListing, profile: Profile, analysis: dict, by: str) -> Listing:
    a = analysis
    plz = a.get("postal_code") if a.get("postal_code") in profile.all_postal_codes else raw.postal_code
    area = a.get("area_m2") or raw.area_m2
    rent = a.get("rent_eur") or raw.rent_eur
    rents = resolve_rents(a, raw.text, area, rent, a.get("rent_type"))
    rent = rents.cold or rents.warm or rent
    return Listing(
        id=raw.id,
        url=raw.url,
        source=raw.source,
        title=(a.get("title_it") or raw.title or "Annuncio senza titolo")[:120],
        profile=profile.id,
        kind=kind_of(raw.title, raw.text),
        title_original=raw.title,
        postal_code=plz,
        district=profile.district_for(plz),
        address=a.get("address") or raw.address,
        area_m2=area,
        rent_eur=rent,
        rent_type=a.get("rent_type"),
        rent_cold_eur=rents.cold,
        service_charges_eur=rents.charges,
        rent_warm_eur=rents.warm,
        vat_extra=rents.vat_extra,
        price_per_m2=round(rent / area, 1) if rent and area else None,
        available_from=a.get("available_from"),
        floor=a.get("floor"),
        ceiling_height_m=a.get("ceiling_height_m"),
        commission=a.get("commission"),
        image=raw.image,
        description=raw.text[:2500],
        score=_as_int(a.get("score")),
        verdict=a.get("verdict") or "forse",
        summary=a.get("summary"),
        pros=list(a.get("pros") or [])[:4],
        cons=list(a.get("cons") or [])[:4],
        questions_de=list(a.get("questions_de") or [])[:4],
        contact_message_de=a.get("contact_message_de"),
        analyzed_by=by,
        analysis_version=3 if by.startswith("ai:") else 1,
        first_seen=now_iso(),
        last_seen=now_iso(),
    )


VALID_OFFER = {"affitto_locale", "cessione_attivita", "vendita", "cerco", "postazione_coworking", "affitto_a_ore", "altro"}
VALID_SPORT = {"possibile", "escluso", "non_detto"}


def evaluate(raw: RawListing, profile: Profile, ai: AIAnalyzer) -> tuple[dict, str]:
    result = ai.analyze(raw, profile)
    if result is not None:
        return result, f"ai:{result.get('_model')}"
    return rule_score(raw, profile), "regole"


PASTRY_BOOL = ("kitchen", "gastro_license", "exhaust", "grease_trap", "three_phase", "shopfront", "outdoor")


def _num(v) -> float | None:
    try:
        return float(v) if v is not None and str(v).strip() != "" else None
    except (TypeError, ValueError):
        return None


def classify(listing: Listing, analysis: dict | None, profile: Profile | None = None) -> None:
    """Tipo di offerta, motivo di esclusione e uso sportivo: AI se c'è, altrimenti regole."""
    original = listing.title_original or listing.description.split(" | ", 1)[0]
    a = analysis or {}
    offer_ai = a.get("offer_type") if isinstance(a.get("offer_type"), str) else None
    offer = offer_ai if offer_ai in VALID_OFFER else offer_type_by_rules(original, listing.description or "")
    # Sicurezza: l'AI può escludere solo se anche il testo lo conferma o se è chiaramente vendita/cerco/coworking/ore
    listing.offer_type = offer
    listing.excluded_reason = excluded_reason(offer, profile.exclude_offer_types if profile else None)
    if listing.profile == "pasticceria":
        rules = pastry_facts_by_rules(f"{original} | {listing.description}")
        for k in PASTRY_BOOL:
            v = a.get(k)
            setattr(listing, k, v if isinstance(v, bool) else rules[k])
        for k in ("ablose_eur", "hourly_eur"):
            setattr(listing, k, _num(a.get(k)) or rules[k])
    sport_ai = a.get("sport_use") if isinstance(a.get("sport_use"), str) else None
    sport = sport_ai if sport_ai in VALID_SPORT else None
    rules_sport = sport_use_by_rules(listing.description or "")
    listing.sport_use = sport if sport and sport != "non_detto" else rules_sport


def run_profile(profile: Profile, settings: Settings, store: Store, ai: AIAnalyzer, geo: Geocoder, use_web: bool,
                is24: list[RawListing] | None = None) -> dict:
    store.set_profile(profile)
    known = store.ids(profile.id)
    raws: list[RawListing] = []
    raws += kleinanzeigen.collect(profile, settings.kleinanzeigen_pages, known, settings.max_new_per_run)
    for source in (immowelt, immobilo):
        try:
            raws += source.collect(profile, known)
        except Exception as e:  # noqa: BLE001 - una fonte rotta non deve fermare il giro
            log.warning("Fonte %s non riuscita: %s", source.__name__, e)
            from .net import note
            note(f"Fonte {source.__name__.rsplit('.', 1)[-1]}: errore {type(e).__name__}: {e}"[:200])
    if is24 is None:
        is24 = immoscout_apify.collect_urls(profile.immoscout_urls, settings.apify_token, settings.apify_every_hours, settings.apify_max_usd)
    raws += [x for x in is24 if x.postal_code in profile.all_postal_codes]
    if use_web and settings.web_discovery:
        raws += web.collect(profile, known, max_new=10)

    new: list[Listing] = []
    seen = 0
    ai_used = 0
    seen_ids: set[str] = set()
    for raw in raws:
        existing = store.get(profile.id, raw.id)
        if existing:
            # annunci immobilo salvati prima: ora puntano direttamente al sito d'origine
            if existing.url != raw.url and "immobilo.de" in existing.url and "immobilo.de" not in raw.url:
                existing.url, existing.source = raw.url, raw.source
            store.touch(existing)
            seen_ids.add(raw.id)
            seen += 1
            continue
        if raw.postal_code not in profile.all_postal_codes:
            continue
        if not profile.matches(raw.title, raw.text):
            continue
        if len(new) >= settings.max_new_total:
            break
        dup = store.find_duplicate(profile.id, raw.postal_code, raw.area_m2, raw.rent_eur)
        if dup:
            log.info("Doppione di %s: %s", dup.id, raw.url)
            store.merge_duplicate(dup, raw)
            store.touch(dup)
            seen_ids.add(dup.id)
            continue
        # Oltre la quota AI del giro l'annuncio entra subito con i dati letti dalla pagina;
        # l'AI lo completa nei giri successivi
        try:
            if ai_used < settings.max_new_per_run:
                analysis, by = evaluate(raw, profile, ai)
                ai_used += 1
            else:
                analysis, by = rule_score(raw, profile), "regole"
            try:
                listing = build_listing(raw, profile, analysis, by)
                classify(listing, analysis if by.startswith("ai:") else None, profile)
            except Exception as e:  # noqa: BLE001 - risposta AI strana: si ripiega sulle regole
                note_error(f"Analisi AI scartata per {raw.id}", e)
                analysis, by = rule_score(raw, profile), "regole"
                listing = build_listing(raw, profile, analysis, by)
                classify(listing, None, profile)
            listing.lat, listing.lng, listing.location_precise = geo.locate(listing.id, listing.address, listing.postal_code)
            store.add(listing)
            new.append(listing)
        except Exception as e:  # noqa: BLE001 - un annuncio problematico non ferma il giro
            note_error(f"Annuncio saltato {raw.id}", e)
        log.info("Nuovo: [%s] %s (%s)", listing.score, listing.title, by)

    # Se l'AI è disponibile, migliora gli annunci valutati solo a regole
    upgraded = 0
    # Rivalutazioni a ogni giro: prima gli annunci esclusi (per non perdere niente), poi i più recenti
    budget = max(20, settings.max_new_per_run - ai_used)
    stale = [x for x in store.of(profile.id)
             if x.active and (x.analyzed_by == "regole" or x.analysis_version < 3)]
    stale.sort(key=lambda x: x.first_seen or "", reverse=True)
    stale.sort(key=lambda x: 0 if (x.score == 0 or x.excluded_reason) else 1)  # ordinamento stabile
    for listing in stale:
        if budget <= 0 or not ai.enabled:
            break
        raw = RawListing(
            id=listing.id, url=listing.url, source=listing.source, title=listing.title,
            text=listing.description, postal_code=listing.postal_code,
            area_m2=listing.area_m2, rent_eur=listing.rent_eur, address=listing.address, image=listing.image,
        )
        result = ai.analyze(raw, profile)
        budget -= 1
        if result is None:
            break
        try:
            better = build_listing(raw, profile, result, f"ai:{result.get('_model')}")
            better.first_seen, better.last_seen, better.active = listing.first_seen, listing.last_seen, listing.active
            better.also_on, better.source, better.url = listing.also_on, listing.source, listing.url
            classify(better, result, profile)
        except Exception as e:  # noqa: BLE001
            note_error(f"Rivalutazione saltata {listing.id}", e)
            listing.analysis_version = 3  # non riprovare all'infinito sullo stesso annuncio
            continue
        better.lat, better.lng, better.location_precise = geo.locate(better.id, better.address, better.postal_code)
        if not better.location_precise and listing.lat:
            better.lat, better.lng = listing.lat, listing.lng
        store.add(better)
        upgraded += 1

    # Annunci non ricomparsi nelle ricerche: si apre la loro pagina per sapere se sono chiusi
    alive = liveness.check(
        store.of(profile.id),
        seen_ids | {x.id for x in new},
        limit=settings.liveness_checks,
        apply=settings.liveness_apply,
    )

    return {"profile": profile.id, "found": len(raws), "new": len(new), "seen_again": seen,
            "upgraded_by_ai": upgraded, "liveness": alive, "_new": new}


def note_error(what: str, e: Exception) -> None:
    import traceback
    tb = traceback.extract_tb(e.__traceback__)
    where = f"{tb[-1].filename.rsplit('/', 1)[-1]}:{tb[-1].lineno}" if tb else "?"
    log.warning("%s: %s %s (%s)", what, type(e).__name__, e, where)
    note(f"{what}: {type(e).__name__}: {str(e)[:120]} ({where})")


def main() -> None:
    parser = argparse.ArgumentParser(description="Place Finder: cerca locali commerciali a Berlino")
    parser.add_argument("--profile", help="esegui solo questo profilo (es. pole)")
    parser.add_argument("--no-web", action="store_true", help="salta la ricerca sul web")
    parser.add_argument("--no-notify", action="store_true")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = Settings()
    store = Store(config.DATA_DIR / "listings.json")
    geo = Geocoder(config.DATA_DIR / "geocache.json")
    ai = AIAnalyzer(settings)
    log.info("AI: %s", f"attiva ({settings.model})" if ai.enabled else "non configurata, uso le regole")

    stats, fresh = [], []
    profiles = load_profiles(args.profile)
    # ImmoScout24 (a pagamento con credito gratuito): una sola lettura per tutte le ricerche dei progetti
    urls = list(dict.fromkeys(u for p in profiles for u in p.immoscout_urls))
    try:
        is24 = immoscout_apify.collect_urls(urls, settings.apify_token, settings.apify_every_hours, settings.apify_max_usd)
    except Exception as e:  # noqa: BLE001
        note_error("ImmoScout24 non riuscito", e)
        is24 = []
    for profile in profiles:
        log.info("== Profilo %s ==", profile.name)
        try:
            s = run_profile(profile, settings, store, ai, geo, use_web=not args.no_web, is24=is24)
            fresh += s.pop("_new")
            stats.append(s)
        except Exception as e:  # noqa: BLE001 - si salva quello che c'è e si registra l'errore
            note_error(f"Profilo {profile.id} interrotto", e)
            stats.append({"profile": profile.id, "error": f"{type(e).__name__}: {e}"[:200]})

    # Campi calcolati per tutti (anche gli annunci salvati prima che esistessero)
    profiles_by_id = {p.id: p for p in load_profiles(None)}
    for listing in store.listings.values():
        original = listing.title_original or listing.description.split(" | ", 1)[0]
        listing.kind = kind_of(original, listing.description)
        if listing.offer_type is None:
            classify(listing, None, profiles_by_id.get(listing.profile))  # le regole subito; l'AI rivede al giro successivo
        if listing.rent_cold_eur is None and listing.rent_warm_eur is None:
            r = resolve_rents({}, listing.description, listing.area_m2, listing.rent_eur, listing.rent_type)
            listing.rent_cold_eur, listing.service_charges_eur = r.cold, r.charges
            listing.rent_warm_eur, listing.vat_extra = r.warm, r.vat_extra

    expired = store.expire_old()
    run = {"at": now_iso(), "profiles": stats, "expired": expired, "ai_calls": ai.calls,
           "ai_model": ai.model if ai.calls else None, "ai_configured": bool(settings.llm_token),
           "http": dict(DIAG["http"]), "notes": DIAG["notes"]}
    store.save(run)
    geo.save()
    log.info("Fatto: %s", run)

    if not args.no_notify:
        worth = sorted([x for x in fresh if (x.score or 0) >= settings.notify_min_score], key=lambda x: -(x.score or 0))
        n = notify.send(settings.telegram_token, settings.telegram_chat_id, worth, settings.site_url)
        if n:
            log.info("Inviate %d notifiche Telegram", n)


if __name__ == "__main__":
    main()
