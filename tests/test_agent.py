import json
from pathlib import Path

import pytest

from agent import main as main_mod
from agent.analyze import rule_score
from agent.config import ROOT, load_profile
from agent.geocode import Geocoder
from agent.models import RawListing
from agent.parsing import find_area, find_ceiling, find_plz, parse_german_number
from agent.sources import kleinanzeigen
from agent.store import Store

FIX = Path(__file__).parent / "fixtures"
PROFILE = load_profile(ROOT / "profiles" / "pole.yaml")


def test_german_numbers():
    assert parse_german_number("2.505 €") == 2505
    assert parse_german_number("139,14 m²") == 139.14
    assert parse_german_number("1.200,50") == 1200.5
    assert parse_german_number("VB") is None


def test_find_helpers():
    assert find_plz("Lage: 10405 Berlin") == "10405"
    assert find_plz("13597 Spandau", PROFILE.all_postal_codes) is None
    assert find_area("ca. 115 m² Fläche") == 115
    assert find_ceiling("Deckenhöhe ca. 3,40 m") == 3.4
    assert find_ceiling("4,20 m hohe Decken") == 4.2


def test_search_url():
    url = kleinanzeigen.search_url("hohe decken", 2)
    assert url.startswith("https://www.kleinanzeigen.de/s-gewerbeimmobilien/mieten/berlin/seite:2/hohe%20decken/")


def test_parse_results():
    items = kleinanzeigen.parse_results((FIX / "ka_results.html").read_text())
    assert [i.id for i in items] == ["ka-3500521792", "ka-3519991360", "ka-3333333333"]
    first = items[0]
    assert first.postal_code == "10405"
    assert first.area_m2 == 169.99
    assert first.rent_eur == 1615
    assert first.image and first.image.startswith("https://img.kleinanzeigen.de")
    assert first.url.startswith("https://www.kleinanzeigen.de/s-anzeige/")


def test_parse_detail():
    d = kleinanzeigen.parse_detail((FIX / "ka_detail.html").read_text())
    assert "Deckenhöhe" in d["description"]
    assert d["address"].startswith("Greifswalder Straße 80")
    assert any("Erdgeschoss" in x for x in d["details"])


def test_rule_score_prefers_good_space():
    good = RawListing(id="a", url="u", source="t", title="Loft im Gewerbehof, Erdgeschoss",
                      text="Deckenhöhe 3,60 m, ideal für Yoga und Tanz, Dusche vorhanden", area_m2=130, rent_eur=2200)
    bad = RawListing(id="b", url="u", source="t", title="Büroplatz im Coworking",
                     text="Schreibtisch zu vermieten", area_m2=8, rent_eur=250)
    g, b = rule_score(good, PROFILE), rule_score(bad, PROFILE)
    assert g["score"] >= 80 and g["verdict"] == "top"
    assert b["score"] < 40 and b["verdict"] == "no"


def test_full_run_offline(tmp_path, monkeypatch):
    """Un giro completo con la rete finta: trova, filtra per CAP, valuta, salva."""
    results = (FIX / "ka_results.html").read_text()
    detail = (FIX / "ka_detail.html").read_text()

    class Resp:
        def __init__(self, text):
            self.text = text

    def fake_get(url, **kw):
        if "/s-anzeige/" in url:
            return Resp(detail)
        return Resp(results) if "seite:" not in url else None

    monkeypatch.setattr(kleinanzeigen, "polite_get", fake_get)
    from agent import liveness
    from agent.sources import immobilo, immowelt
    monkeypatch.setattr(immowelt, "polite_get", lambda url, **kw: None)
    monkeypatch.setattr(immobilo, "polite_get", lambda url, **kw: None)
    monkeypatch.setattr(liveness, "probe", lambda url: (200, url, "<title>ok</title>"))
    monkeypatch.setattr(main_mod.Geocoder, "_nominatim", lambda self, q: [52.53, 13.42])
    monkeypatch.setattr("agent.config.DATA_DIR", tmp_path)
    monkeypatch.setattr("sys.argv", ["x", "--profile", "pole", "--no-web", "--no-notify"])
    for var in ("GROQ_API_KEY", "KIEZ_LLM_TOKEN", "TELEGRAM_BOT_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("KIEZ_KA_PAGES", "1")

    main_mod.main()
    data = json.loads((tmp_path / "listings.json").read_text())
    ids = {x["id"] for x in data["listings"]}
    assert ids == {"ka-3500521792", "ka-3519991360"}  # Spandau scartato
    best = data["listings"][0]
    assert best["id"] == "ka-3500521792"
    assert best["ceiling_height_m"] == 3.4
    assert best["location_precise"] is True
    assert best["district"] == "Prenzlauer Berg"
    assert data["profiles"]["pole"]["name"].startswith("Studio")

    # Secondo giro: niente doppioni, solo "visto di nuovo"
    main_mod.main()
    data2 = json.loads((tmp_path / "listings.json").read_text())
    assert len(data2["listings"]) == 2
    assert data2["meta"]["last_run"]["profiles"][0]["seen_again"] == 2

    # Tutti i progetti insieme: la pasticceria prende solo gli annunci che parlano di gastronomia
    monkeypatch.setattr("sys.argv", ["x", "--no-web", "--no-notify"])
    main_mod.main()
    data3 = json.loads((tmp_path / "listings.json").read_text())
    assert set(data3["profiles"]) == {"pole", "pasticceria"}
    assert all("error" not in p for p in data3["meta"]["last_run"]["profiles"])
    assert {x["profile"] for x in data3["listings"]} <= {"pole", "pasticceria"}


def test_duplicate_detection(tmp_path):
    store = Store(tmp_path / "l.json")
    from agent.models import Listing
    store.add(Listing(id="ka-1", url="u", source="Kleinanzeigen", title="t", profile="pole",
                      postal_code="10245", area_m2=113, rent_eur=2250))
    assert store.find_duplicate("pole", "10245", 113.5, 2260).id == "ka-1"
    assert store.find_duplicate("pole", "10245", 150, 2260) is None


def test_ai_analyzer_parses_and_falls_back(monkeypatch):
    from agent import analyze
    from agent.config import Settings

    calls = []

    class R:
        def __init__(self, code, payload):
            self.status_code, self._p, self.text = code, payload, str(payload)

        def json(self):
            return self._p

    def fake_post(url, headers, json, timeout):
        calls.append(json["model"])
        if json["model"] == "first":
            return R(429, {})
        content = '```json\n{"is_rental_offer": true, "score": 83, "verdict": "top", "summary": "ok"}\n```'
        return R(200, {"choices": [{"message": {"content": content}}]})

    monkeypatch.setattr(analyze.httpx, "post", fake_post)
    monkeypatch.setattr(analyze.time, "sleep", lambda s: None)
    monkeypatch.setenv("KIEZ_LLM_TOKEN", "x")
    monkeypatch.setenv("KIEZ_MODEL", "first")
    monkeypatch.setenv("KIEZ_FALLBACK_MODEL", "second")
    monkeypatch.setenv("KIEZ_LLM_DELAY", "0")
    ai = analyze.AIAnalyzer(Settings())
    raw = RawListing(id="a", url="u", source="t", title="t", text="t")
    out = ai.analyze(raw, PROFILE)
    assert out["score"] == 83 and out["_model"] == "second"
    assert calls == ["first", "second"]


def test_parse_results_new_layout():
    """Layout reale di Kleinanzeigen (novembre 2026)."""
    items = {i.id: i for i in kleinanzeigen.parse_results((FIX / "ka_results_2026.html").read_text())}
    assert set(items) == {"ka-3355551399", "ka-3555339137", "ka-3583181931"}
    a = items["ka-3555339137"]
    assert (a.postal_code, a.area_m2, a.rent_eur) == ("10435", 140.0, 2296.0)
    assert a.title.startswith("Attraktives Friseur")
    assert a.image and a.image.startswith("https://img.kleinanzeigen.de")
    # prezzo indicato al m²: diventa affitto mensile
    b = items["ka-3583181931"]
    assert b.postal_code == "10243" and b.area_m2 == 330.0 and b.rent_eur == round(23.5 * 330)


def test_kind_of():
    from agent.kind import kind_of
    assert kind_of("Helles, geräumiges Ladengeschäft") == "Negozio"
    assert kind_of("Ca. 115 m² charmante Laden-/Büro-/Praxisfläche") == "Negozio"
    assert kind_of("Gewerbefläche im Arnimkiez / Prenzlauer Berg 179 m²") == "Superficie commerciale"
    assert kind_of("60 m² Gewerbe in der Greifswalder Straße", "Keine Gastro, kein Späti") == "Superficie commerciale"
    assert kind_of("Kursraum für Yoga, Pilates, Personal Training") == "Studio di danza/yoga"
    assert kind_of("Loft im Erdgeschoss, Strelitzer Straße 2") == "Loft"
    assert kind_of("Kontorhaus", "Ladenfläche in Mitte") == "Negozio"
    assert kind_of("Provisionsfrei!") == "Superficie commerciale"


def test_rents():
    from agent.rents import from_text, resolve
    r = from_text("Nettokaltmiete 1.615 € zzgl. Nebenkosten 400 € zzgl. MwSt", 170)
    assert (r.cold, r.charges, r.vat_extra) == (1615, 400, True)
    r = from_text("Kaltmiete: 2.000 EUR, Nebenkosten 5,00 €/m²", 100)
    assert (r.cold, r.charges) == (2000, 500)
    assert from_text("Warmmiete 1.200 €", 50).warm == 1200
    assert from_text("Kaltmiete 32,00 €/m²", 40).cold == 1280
    assert from_text("Kaltmiete 32 €", 40).cold is None
    x = resolve({}, "Kaltmiete 1.000 € Nebenkosten 300 €", 80, None, None)
    assert (x.cold, x.charges, x.warm) == (1000, 300, 1300)
    # vecchio campo unico senza indicazioni: trattato come freddo
    y = resolve({}, "Laden zu vermieten", 80, 1500, None)
    assert (y.cold, y.warm) == (1500, None)
    z = resolve({"rent_cold_eur": 2544, "rent_warm_eur": 2944, "vat_extra": False}, "", 167, None, None)
    assert (z.cold, z.warm, z.vat_extra) == (2544, 2944, False)


def test_liveness(monkeypatch):
    from agent import liveness
    from agent.models import Listing
    mk = lambda i, url: Listing(id=i, url=url, source="Kleinanzeigen", title=i, profile="pole", last_seen="2026-11-01T00:00:00+00:00")
    gone404 = mk("ka-1", "https://www.kleinanzeigen.de/s-anzeige/x/1-277-1")
    redirected = mk("ka-2", "https://www.kleinanzeigen.de/s-anzeige/x/2-277-1")
    alive = mk("ka-3", "https://www.kleinanzeigen.de/s-anzeige/x/3-277-1")
    blocked = mk("web-4", "https://www.immobilienscout24.de/expose/4")
    seen = mk("ka-5", "https://www.kleinanzeigen.de/s-anzeige/x/5-277-1")
    answers = {
        gone404.url: (404, gone404.url, ""),
        redirected.url: (200, "https://www.kleinanzeigen.de/s-gewerbeimmobilien/berlin/c277l3331", "<html>"),
        alive.url: (200, alive.url, "<html><title>Laden</title><h1>Laden</h1><p>Ähnliche Anzeige nicht mehr verfügbar</p></html>"),
        blocked.url: (403, blocked.url, ""),
    }
    monkeypatch.setattr(liveness, "probe", lambda url: answers[url])
    out = liveness.check([gone404, redirected, alive, blocked, seen], seen_ids={"ka-5"}, limit=10)
    assert out == {"checked": 4, "closed": 2, "unknown": 1}
    assert (gone404.active, redirected.active, alive.active, blocked.active, seen.active) == (False, False, True, True, True)


def test_immowelt_and_immobilo():
    from agent.sources import immobilo, immowelt
    iw = {i.id: i for i in immowelt.parse_results((FIX / "immowelt_2026.html").read_text())}
    a = iw["iw-33a09ba8-b5d2-4c29-abac-c1e16b5c9431"]
    assert (a.postal_code, a.area_m2, a.rent_eur, a.address) == ("10405", 112.5, 2362.0, "Winsstraße 42, 10405 Berlin")
    k = iw["iw-9fd45a4a-d504-4516-b2de-e9474626d686"]  # prezzo al m²: 18 € x 112,7 m²
    assert k.rent_eur == round(18 * 112.7) and k.address == "Kuglerstraße 9, 10439 Berlin"
    imo = {i.id: i for i in immobilo.parse_results((FIX / "immobilo_2026.html").read_text())}
    b = imo["imo-BM3BN7"]
    assert (b.postal_code, b.area_m2, b.rent_eur, b.address) == ("10961", 79.0, 1900.0, "Gneisenaustr. 2, 10961 Berlin")
    assert b.source == "ohne-makler"
    assert b.url == "https://www.ohne-makler.net/immobilie/194562/"  # diretto alla fonte, senza utm


def test_immoscout_apify_mapping(tmp_path, monkeypatch):
    from agent.rents import resolve
    from agent.sources import immoscout_apify as is24
    item = {"expose_id": "123456", "listing_url": "https://www.immobilienscout24.de/expose/123456",
            "title": "Loft im Hinterhof", "rent_cold": 2400, "rent_total": 2850, "ancillary_costs": 450,
            "usable_area": 140, "zip_code": "10437", "address_line_1": "Kastanienallee 12", "floor": 0,
            "pictures": [{"web_url": "https://pictures.immobilienscout24.de/x.jpg"}]}
    raw = is24.to_raw(item)
    assert (raw.id, raw.postal_code, raw.area_m2, raw.rent_eur) == ("is24-123456", "10437", 140, 2400)
    assert raw.address == "Kastanienallee 12, 10437 Berlin"
    r = resolve({}, raw.text, raw.area_m2, raw.rent_eur, None)
    assert (r.cold, r.charges, r.warm) == (2400, 450, 2850)
    # senza token non chiama niente
    assert is24.collect(PROFILE, None, 24, 0.15) == []
    # una volta al giorno
    monkeypatch.setattr("agent.config.DATA_DIR", tmp_path)
    assert is24._due(24) is True
    is24._mark_run(3)
    assert is24._due(24) is False


def test_immoscout_commercial_rent():
    import json as _json
    from agent.rents import resolve
    from agent.sources.immoscout_apify import to_raw
    items = _json.loads((FIX / "is24_apify_2026.json").read_text())
    raw = to_raw(items[0])  # ufficio Oppelner Straße 30: 785 € + 210 € di spese
    assert (raw.rent_eur, raw.area_m2, raw.address) == (785, 39.65, "Oppelner Straße 30, 10997 Berlin")
    r = resolve({}, raw.text, raw.area_m2, raw.rent_eur, None)
    assert (r.cold, r.charges, r.warm) == (785, 210, 995)
    assert "provisionsfrei" in raw.text and "Etage EG" in raw.text
    per_sqm = to_raw({"expose_id": "1", "listing_url": "u", "rent_cold": 0, "main_floor_space": 127.5,
                      "attributes": {"obj_rentPerMonth": "32"}, "zip_code": "10117"})
    assert per_sqm.rent_eur == round(32 * 127.5)


def test_merge_duplicate_prefers_immoscout(tmp_path):
    from agent.models import Listing
    store = Store(tmp_path / "l.json")
    ka = Listing(id="ka-1", url="https://www.kleinanzeigen.de/s-anzeige/x/1", source="Kleinanzeigen", title="t",
                 profile="pole", postal_code="10245", area_m2=113, rent_eur=2250)
    store.add(ka)
    is24 = RawListing(id="is24-9", url="https://www.immobilienscout24.de/expose/9", source="ImmoScout24", title="t",
                      text="Kaltmiete 2250 € | Nebenkosten 300 €", postal_code="10245", area_m2=113.5,
                      rent_eur=2260, address="Boxhagener Str. 1, 10245 Berlin")
    dup = store.find_duplicate("pole", is24.postal_code, is24.area_m2, is24.rent_eur)
    store.merge_duplicate(dup, is24)
    assert (ka.source, ka.url) == ("ImmoScout24", "https://www.immobilienscout24.de/expose/9")
    assert ka.also_on == [{"source": "Kleinanzeigen", "url": "https://www.kleinanzeigen.de/s-anzeige/x/1"}]
    assert ka.address == "Boxhagener Str. 1, 10245 Berlin" and "Nebenkosten 300" in ka.description


def test_classify_rules():
    from agent.classify import excluded_reason, offer_type_by_rules, sport_use_by_rules
    assert offer_type_by_rules("Spazio flessibile con alti soffitti", "1.900 m², Preis auf Anfrage") == "affitto_locale"
    assert offer_type_by_rules("Tanzstudio", "stundenweise zu vermieten") == "affitto_a_ore"
    assert offer_type_by_rules("4er-Büroinsel im Loft", "Coworking, 24/7") == "postazione_coworking"
    assert offer_type_by_rules("Suche Gewerberaum in Mitte", "") == "cerco"
    assert offer_type_by_rules("Ladenlokal", "Nachmieter gesucht, Kaltmiete 2.000 €") == "affitto_locale"
    assert offer_type_by_rules("Gewerbeeinheit", "Kaufpreis 586.000 €") == "vendita"
    assert excluded_reason("affitto_locale") is None and excluded_reason("vendita")
    assert sport_use_by_rules("Keine Gastro, kein Lärm") == "escluso"
    assert sport_use_by_rules("Ideal für Yoga, Pilates oder Tanzkurse") == "possibile"
    assert sport_use_by_rules("Ehemaliges Fitnessstudio im EG") == "possibile"
    assert sport_use_by_rules("Helle Fläche im Erdgeschoss") == "non_detto"


def test_pastry_profile_and_rules():
    from agent.config import load_profiles
    from agent.classify import excluded_reason, offer_type_by_rules, pastry_facts_by_rules
    profiles = {p.id: p for p in load_profiles(None)}
    pa = profiles["pasticceria"]
    assert pa.short == "Pasticceria" and pa.area_min is None
    assert excluded_reason("affitto_a_ore", pa.exclude_offer_types) is None      # cucine a ore: tenute
    assert excluded_reason("affitto_a_ore", profiles["pole"].exclude_offer_types)  # palestra: escluse
    assert excluded_reason("vendita", pa.exclude_offer_types)
    assert pa.matches("Café zu übergeben", "") and not pa.matches("Büro 3. OG", "mit Teeküche")
    assert offer_type_by_rules("Café", "Nachfolger gesucht, Ablöse 30.000 €") == "cessione_attivita"
    assert offer_type_by_rules("Laden", "ablösefrei, Kaltmiete 2.000 €") == "affitto_locale"
    f = pastry_facts_by_rules("Gastroküche, Fettabscheider vorhanden, kein Starkstrom. Große Schaufensterfront. Ablöse 35.000 €")
    assert f["kitchen"] and f["grease_trap"] and f["three_phase"] is False and f["shopfront"] and f["ablose_eur"] == 35000
    assert f["exhaust"] is None and f["outdoor"] is None
    assert pastry_facts_by_rules("Mietküche 25 € pro Stunde")["hourly_eur"] == 25


def test_store_keeps_one_entry_per_project(tmp_path):
    from agent.models import Listing
    store = Store(tmp_path / "l.json")
    store.add(Listing(id="is24-1", url="u", source="ImmoScout24", title="t", profile="pole"))
    store.add(Listing(id="is24-1", url="u", source="ImmoScout24", title="t", profile="pasticceria"))
    assert len(store.listings) == 2 and store.ids("pole") == {"is24-1"}
    store.save({})
    again = Store(tmp_path / "l.json")
    assert again.get("pasticceria", "is24-1") is not None and again.get("pole", "is24-1") is not None
