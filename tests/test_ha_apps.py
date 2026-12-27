"""Grocy im Portal öffnen."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import web as aio
import pytest

from custom_components.kiraportal.konten import Konto

from .conftest import Besucher, benutzer

PFAD = "/api/hassio_ingress/geheime-marke/"


@pytest.fixture
async def grocy(hass, portal, mama, aiohttp_server):
    """Ein nachgebauter Supervisor mit Grocy und einer zweiten App, die niemanden etwas angeht."""
    gesehen = []

    async def ingress(r: aio.Request) -> aio.StreamResponse:
        gesehen.append(SimpleNamespace(pfad=r.path_qs, kopf=dict(r.headers), kekse=dict(r.cookies), art=r.method, inhalt=await r.read()))
        if r.cookies.get("ingress_session") != "sitzung-" + mama.id:
            return aio.Response(status=401)
        if r.path.endswith("/weg"):
            return aio.Response(status=302, headers={"Location": PFAD + "stockoverview"})
        antwort = aio.Response(text="<h1>Grocy</h1>" * 100, content_type="text/html", headers={"X-Frame-Options": "DENY"})
        antwort.set_cookie("grocy_session", "abc")
        return antwort

    app = aio.Application()
    app.router.add_route("*", "/ingress/{marke}/{rest:.*}", ingress)
    server = await aiohttp_server(app)
    hass.config.components.add("hassio")
    info = SimpleNamespace(state="started", ingress_entry=PFAD.rstrip("/"))
    client = SimpleNamespace(
        addons=SimpleNamespace(
            list=AsyncMock(return_value=[SimpleNamespace(slug="core_ssh"), SimpleNamespace(slug="a0d7b954_grocy")]), addon_info=AsyncMock(return_value=info)
        ),
        ingress=SimpleNamespace(create_session=AsyncMock(side_effect=lambda o: "sitzung-" + o.user_id)),
    )
    with patch("custom_components.kiraportal.ha_apps._supervisor", return_value=client), patch.dict("os.environ", {"SUPERVISOR": f"127.0.0.1:{server.port}"}):
        await portal.aendern({"aktiv": ["geraete", "grocy"], "benutzer": {mama.id: {"an": True, "seiten": ["grocy"], "geraete": []}}})
        yield SimpleNamespace(gesehen=gesehen, client=client, info=info)


async def test_grocy_oeffnen(portal, grocy, web, mama) -> None:
    async with web.s.get(PFAD) as r:
        assert r.status == 401
    assert not grocy.gesehen
    await web.rein()
    assert (await web.ruf("grocy"))[1]["pfad"] == PFAD
    grocy.gesehen.clear()
    async with web.s.get(PFAD + "stock?a=1&a=2", headers={"X-Forwarded-For": "6.6.6.6", "X-Remote-User-Name": "admin"}) as r:
        assert r.status == 200
        assert "Grocy" in await r.text()
        assert r.headers["X-Frame-Options"] == "SAMEORIGIN"
        assert "default-src" not in r.headers["Content-Security-Policy"]
    g = grocy.gesehen[0]
    assert g.pfad == "/ingress/geheime-marke/stock?a=1&a=2"
    assert g.kopf["X-Ingress-Path"] == PFAD.rstrip("/")
    assert "6.6.6.6" not in str(g.kopf)
    assert "X-Remote-User-Name" not in g.kopf
    assert g.kekse == {"ingress_session": "sitzung-" + mama.id}  # die Anmeldung am Portal bleibt hier
    async with web.s.post(PFAD + "api/objects", data=b"x" * 50_000, headers={"Origin": f"http://127.0.0.1:{portal.einst['port']}"}) as r:
        assert r.status == 200
    assert (len(grocy.gesehen[1].inhalt), grocy.gesehen[1].kekse["grocy_session"]) == (50_000, "abc")
    async with web.s.get(PFAD + "weg", allow_redirects=False) as r:
        assert (r.status, r.headers["Location"]) == (302, PFAD + "stockoverview")
    assert grocy.client.ingress.create_session.await_count == 1


async def test_nur_grocy_und_nur_mit_freigabe(hass, portal, grocy, web, mama, anmeldung) -> None:
    await web.rein()
    port = portal.einst["port"]
    for falsch in ("/api/hassio_ingress/andere/", PFAD + "%2e%2e/andere/", PFAD + "..%2fandere/x"):
        async with web.s.get(aio_url(port, falsch)) as r:
            assert r.status == 404, falsch
    async with web.s.post(PFAD + "x", data=b"1", headers={"Origin": "https://boese.example"}) as r:
        assert r.status == 403
    assert not grocy.gesehen
    papa = await benutzer(hass, anmeldung, "papa")
    await portal.aendern({"benutzer": {**portal.einst["benutzer"], papa.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    b = Besucher(port)
    assert (await b.rein("papa", "geheim-papa"))[0] == 200
    assert (await b.ruf("grocy"))[0] == 403
    async with b.s.get(PFAD) as r:
        assert r.status == 404
    await b.s.close()
    await portal.aendern({"aktiv": ["geraete"]})
    async with web.s.get(PFAD) as r:
        assert r.status == 401
    assert not grocy.gesehen


def aio_url(port: int, pfad: str):
    from yarl import URL  # noqa: PLC0415

    return URL(f"http://127.0.0.1:{port}{pfad}", encoded=True)


async def test_grocy_fehlt_oder_steht(hass, portal, grocy, web, hass_ws_client) -> None:
    await web.rein()
    grocy.info.state = "stopped"
    portal.ha_apps._stand.clear()
    assert "läuft gerade nicht" in (await web.ruf("grocy"))[1]["fehler"]
    async with web.s.get(PFAD) as r:
        assert r.status == 404
    grocy.client.addons.list.return_value = []
    portal.ha_apps._stand.clear()
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "kiraportal/lesen"})
    assert "nicht installiert" in (await ws.receive_json())["result"]["app_fehler"]["grocy"]
    hass.config.components.remove("hassio")
    portal.ha_apps._stand.clear()
    assert "keine Apps" in (await web.ruf("grocy"))[1]["fehler"]
    assert (await web.ruf("start"))[0] == 200


PRODUKT = {
    "active": 1, "product_group_id": 1, "location_id": 1, "qu_id_stock": 1, "qu_id_purchase": 2, "quick_consume_amount": 1, "default_best_before_days": -1,
}  # fmt: skip
TABELLEN = {
    "products": [
        {**PRODUKT, "id": 1, "name": "Milch", "default_best_before_days": 10},
        {**PRODUKT, "id": 2, "name": "Brot"},
        {**PRODUKT, "id": 3, "name": "Alt", "active": 0},
    ],
    "stock": [
        {"product_id": 1, "amount": 1, "best_before_date": "2026-01-05", "open": 1, "location_id": 2},
        {"product_id": 1, "amount": 2, "best_before_date": "2999-12-31", "open": 0, "location_id": 1},
    ],
    "locations": [{"id": 1, "name": "Keller"}, {"id": 2, "name": "Kühlschrank"}],
    "product_groups": [{"id": 1, "name": "Zutaten"}],
    "quantity_units": [{"id": 1, "name": "Packung", "name_plural": "Packungen"}, {"id": 2, "name": "Kiste", "name_plural": "Kisten"}],
    "shopping_lists": [{"id": 1, "name": "Zettel"}, {"id": 2, "name": "Baumarkt"}],
    "shopping_locations": [{"id": 4, "name": "Markt"}],
    "product_barcodes": [{"id": 1, "product_id": 1, "barcode": "4001234567890", "amount": 2, "qu_id": 2}],
    "quantity_unit_conversions_resolved": [{"product_id": 1, "from_qu_id": a, "to_qu_id": c, "factor": f} for a, c, f in ((2, 1, 12), (1, 2, 1 / 12))],
    "quantity_unit_conversions": [],
    "recipes": [
        {"id": 5, "name": "Milchreis", "type": "normal", "base_servings": 2, "desired_servings": 4, "description": "<p>Kochen &amp; rühren</p>"},
        {"id": -1, "name": "2026-52", "type": "mealplan-week"},
    ],
    "recipes_pos": [{"id": 9, "recipe_id": 5, "product_id": 1, "amount": 24, "qu_id": 2}],
    "recipes_pos_resolved": [{"recipe_id": 5, "recipe_pos_id": 9, "missing_amount": 12}],
    "recipes_nestings": [],
    "meal_plan": [{"id": 3, "day": "2026-12-30", "type": "recipe", "recipe_id": 5, "recipe_servings": 2},
                  {"id": 4, "day": "2027-01-04", "type": "note", "note": "x"}],
    "meal_plan_sections": [],
    "stock_log": [
        {"id": 2, "product_id": 1, "transaction_type": "consume", "amount": -1, "row_created_timestamp": "2026-12-26 20:00:00", "spoiled": 1, "undone": 0},
    ],
    "shopping_list": [
        {"id": 7, "product_id": 2, "note": None, "amount": 1, "done": 0},
        {"id": 8, "product_id": None, "note": "Kerzen", "amount": 1, "done": 1},
    ],
}


@pytest.fixture
def daten(portal, grocy):
    """Grocy mit echten Antworten statt einer HTML-Seite."""
    gesendet = []

    async def json(seite, user, weg, daten=None, art=""):
        weg, _, _frage = weg.partition("?")
        if daten is not None or art == "DELETE":
            gesendet.append((art or "POST", weg, daten))
            if weg.startswith("api/objects/") and not art:
                return 200, {"created_object_id": "77"}
            return 200, [{"transaction_id": "abc123"}] if weg.startswith("api/stock/products") else None
        if weg.startswith("api/stock/volatile"):
            return 200, {
                "due_products": [],
                "overdue_products": [],
                "expired_products": [{"product_id": 1}],
                "missing_products": [{"id": 2, "amount_missing": 1}],
            }
        if weg == "api/recipes/fulfillment":
            return 200, [{"recipe_id": 5, "need_fulfilled": 0, "missing_products_count": 1, "costs": 2.5}]
        if weg == "api/stock/products/1/entries":
            return 200, [{"id": 11, "stock_id": "x1", "amount": 1, "best_before_date": "2999-12-31", "open": 1, "location_id": 2}]
        if weg == "api/stock/entry/11":
            return 200, {"price": 1.5, "location_id": 2, "purchased_date": "2026-12-01", "amount": 1}
        if weg.startswith("api/stock/barcodes/external-lookup/"):
            return 400, {"error_message": "nicht gefunden"}
        tabelle, _, i = weg.removeprefix("api/objects/").partition("/")
        return 200, next(p for p in TABELLEN[tabelle] if p["id"] == int(i)) if i else TABELLEN[tabelle]

    with patch.object(portal.ha_apps, "json", json):
        yield gesendet


async def test_bestand_lesen(daten, web) -> None:
    await web.rein()
    status, d = await web.ruf("grocy")
    assert (status, d["pfad"]) == (200, PFAD)
    brot, milch = d["produkte"]
    assert (milch["menge"], milch["offen"], milch["bis"], milch["orte"], milch["einheit"]) == (3, 1, "2026-01-05", [2, 1], ["Packung", "Packungen"])
    assert (brot["menge"], brot["knapp"], brot["liste"], brot["bis"]) == (0, 1, True, None)
    assert [(e["name"], e["fertig"]) for e in d["einkauf"]] == [("Brot", False), ("Kerzen", True)]
    assert (await web.ruf("start"))[1]["kurz"]["grocy"] == {"einkauf": 1, "bald": 1}


async def test_bestand_buchen(daten, web) -> None:
    await web.rein()
    assert (await web.ruf("grocy", {"aktion": "nehmen", "id": 1, "menge": 1}))[1]["buchung"] == "abc123"
    assert daten.pop() == ("POST", "api/stock/products/1/consume", {"amount": 1, "transaction_type": "consume", "spoiled": False})
    await web.ruf("grocy", {"aktion": "dazu", "id": 2, "menge": 2})
    assert daten.pop()[2]["best_before_date"] == "2999-12-31"  # sonst liefe es für Grocy heute ab
    await web.ruf("grocy", {"aktion": "dazu", "id": 1, "menge": 2})
    assert "2999" not in daten.pop()[2]["best_before_date"]
    await web.ruf("grocy", {"aktion": "dazu", "id": 1, "menge": 2, "bis": "2027-02-01"})
    assert daten.pop()[2]["best_before_date"] == "2027-02-01"
    await web.ruf("grocy", {"aktion": "zurueck", "buchung": "abc123"})
    assert daten.pop()[1] == "api/stock/transactions/abc123/undo"
    await web.ruf("grocy", {"aktion": "abhaken", "id": 7, "fertig": True})
    assert daten.pop() == ("PUT", "api/objects/shopping_list/7", {"done": 1})
    for falsch in (
        {"aktion": "nehmen", "id": 1, "menge": 0}, {"aktion": "nehmen", "id": "1/../2", "menge": 1}, {"aktion": "nehmen", "id": True, "menge": 1},
        {"aktion": "zurueck", "buchung": "../../users/1"}, {"aktion": "dazu", "id": 1, "menge": 1, "bis": "morgen"}, {"aktion": "notiz", "text": " "},
        {"aktion": "users"}, [1],
    ):  # fmt: skip
        assert (await web.ruf("grocy", falsch))[0] == 400, falsch
    assert not daten


async def test_bestand_scannen_und_buchen(daten, web) -> None:
    """Alles, was die Seite fürs Scannen, Zählen und Umlagern braucht."""
    await web.rein()
    d = (await web.ruf("grocy"))[1]
    milch = d["produkte"][1]
    assert milch["codes"] == [["4001234567890", 24]]  # zwei Kisten zu zwölf Packungen
    assert (milch["kaufeh"], {e["id"]: e["faktor"] for e in milch["einheiten"]}) == (2, {1: 1, 2: 12})
    assert (d["produkte"][0]["kaufeh"], d["darf"], [z["name"] for z in d["zettel"]]) == (1, False, ["Zettel", "Baumarkt"])
    for befehl, erwartet in (
        ({"aktion": "umlagern", "id": 1, "menge": 1, "von": 2, "nach": 1},
         ("POST", "api/stock/products/1/transfer", {"amount": 1, "location_id_from": 2, "location_id_to": 1})),
        ({"aktion": "inventur", "id": 2, "menge": 0, "ort": 1},
         ("POST", "api/stock/products/2/inventory", {"new_amount": 0, "best_before_date": "2999-12-31", "location_id": 1})),
        ({"aktion": "stornieren", "id": 2}, ("POST", "api/stock/bookings/2/undo", {})),
        ({"aktion": "punkt", "id": 7, "menge": 3, "text": "Bio"}, ("PUT", "api/objects/shopping_list/7", {"amount": 3, "note": "Bio"})),
        ({"aktion": "streichen", "id": 8}, ("DELETE", "api/objects/shopping_list/8", None)),
        ({"aktion": "aufraeumen", "zettel": 2}, ("POST", "api/stock/shoppinglist/clear", {"done_only": True, "list_id": 2})),
    ):  # fmt: skip
        assert (await web.ruf("grocy", befehl))[0] == 200, befehl
        assert daten.pop() == erwartet
    await web.ruf("grocy", {"aktion": "dazu", "id": 1, "menge": 24, "preis": 0.99, "laden": 4, "ort": 2})
    assert {k: daten[-1][2][k] for k in ("price", "shopping_location_id", "location_id")} == {"price": 0.99, "shopping_location_id": 4, "location_id": 2}
    await web.ruf("grocy", {"aktion": "teil", "id": 11, "menge": 0.5, "ort": 1, "offen": False})
    art, weg, neu = daten.pop()
    assert (art, weg, neu["price"], neu["amount"], neu["location_id"], neu["open"]) == ("PUT", "api/stock/entry/11", 1.5, 0.5, 1, False)
    daten.clear()
    TABELLEN["shopping_list"][0]["done"] = 1
    try:
        assert (await web.ruf("grocy", {"aktion": "einraeumen"}))[1]["eingeraeumt"] == 1
    finally:
        TABELLEN["shopping_list"][0]["done"] = 0
    assert [(a, w) for a, w, _ in daten] == [("POST", "api/stock/products/2/add"), ("DELETE", "api/objects/shopping_list/7")]
    d = (await web.ruf("grocy", {"aktion": "details", "id": 1}))[1]
    assert (d["teile"][0]["bis"], d["teile"][0]["offen"], d["verlauf"][0]["schlecht"]) == (None, True, True)
    daten.clear()
    for falsch in (
        {"aktion": "umlagern", "id": 1, "menge": 1, "von": 1, "nach": 1}, {"aktion": "inventur", "id": 1, "menge": -1},
        {"aktion": "dazu", "id": 1, "menge": 1, "preis": -1},
        {"aktion": "details", "id": "1/../2"}, {"aktion": "woche", "tag": "x"},
        # Nur für Verwalter
        {"aktion": "stamm"}, {"aktion": "nachsehen", "code": "123"}, {"aktion": "stamm_speichern", "tabelle": "locations", "werte": {"name": "x"}},
        {"aktion": "stamm_loeschen", "tabelle": "products", "id": 1}, {"aktion": "rezept_loeschen", "id": 5},
        {"aktion": "produkt_zusammen", "bleibt": 1, "weg": 2},
    ):  # fmt: skip
        assert (await web.ruf("grocy", falsch))[0] == 400, falsch
    assert not daten


async def test_inventur_uebernehmen(daten, web) -> None:
    """Eine Ablehnung hält die anderen Mengen nicht auf."""
    await web.rein()
    posten = [{"id": 1, "menge": 5}, {"id": 2, "menge": -1}, {"id": 2, "menge": 0}]
    status, d = await web.ruf("grocy", {"aktion": "inventur_viele", "posten": posten})
    assert (status, d["inventur"]) == (200, {"gebucht": 2, "fehler": [{"id": 2, "grund": "Diese Menge geht nicht."}]})
    assert [(w, x["new_amount"]) for _, w, x in daten] == [("api/stock/products/1/inventory", 5), ("api/stock/products/2/inventory", 0)]
    assert len(d["produkte"]) == 2  # der neue Stand kommt gleich mit
    daten.clear()
    for falsch in (None, [], [1], posten * 20):
        assert (await web.ruf("grocy", {"aktion": "inventur_viele", "posten": falsch}))[0] == 400
    assert not daten


async def test_rezepte_und_speiseplan(daten, web) -> None:
    await web.rein()
    (r,) = (await web.ruf("grocy", {"aktion": "rezepte"}))[1]["rezepte"]
    assert (r["text"], r["portionen"], r["basis"], r["geht"], r["fehlen"]) == ("Kochen & rühren", 4, 2, False, 1)
    assert (r["zutaten"][0]["menge"], r["zutaten"][0]["einheit"][1], r["zutaten"][0]["fehlt"]) == (2, "Kisten", 1)
    w = (await web.ruf("grocy", {"aktion": "woche", "tag": "2027-01-01"}))[1]
    assert (w["tage"][0], w["tage"][-1], [e["id"] for e in w["plan"]]) == ("2026-12-28", "2027-01-03", [3])
    for befehl, erwartet in (
        ({"aktion": "rezept_kochen", "id": 5}, ("POST", "api/recipes/5/consume", {})),
        ({"aktion": "rezept_portionen", "id": 5, "menge": 3}, ("PUT", "api/objects/recipes/5", {"desired_servings": 3})),
        ({"aktion": "rezept_planen", "tag": "2027-01-01", "rezept": 5, "portionen": 2},
         ("POST", "api/objects/meal_plan", {"day": "2027-01-01", "type": "recipe", "recipe_id": 5, "recipe_servings": 2})),
        ({"aktion": "rezept_ausplanen", "id": 3}, ("DELETE", "api/objects/meal_plan/3", None)),
    ):  # fmt: skip
        assert (await web.ruf("grocy", befehl))[0] == 200, befehl
        assert daten.pop() == erwartet


async def test_stammdaten_als_verwalter(hass, portal, daten, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)

    async def ruf(**anfrage):
        await ws.send_json_auto_id({"type": "kiraportal/bestand", "anfrage": anfrage})
        return await ws.receive_json()

    r = (await ruf(aktion="stamm"))["result"]["tabellen"]
    assert [t["id"] for t in r][:2] == ["products", "product_barcodes"]
    r = await ruf(aktion="stamm_speichern", tabelle="products", werte={"name": "Reis", "location_id": 1, "qu_id_stock": 1, "active": True})
    assert (r["result"]["neu"], r["result"]["darf"]) == (77, True)
    neu = daten.pop()[2]
    assert (neu["qu_id_purchase"], neu["quick_consume_amount"], neu["active"]) == (1, 1, 1)
    assert "ausfüllen" in (await ruf(aktion="stamm_speichern", tabelle="products", werte={"name": "Reis"}))["error"]["message"]
    assert "noch benutzt" in (await ruf(aktion="stamm_loeschen", tabelle="locations", id=1))["error"]["message"]
    assert not (await ruf(aktion="stamm_speichern", tabelle="users", werte={"name": "x"}))["success"]
    assert not (await ruf(aktion="stamm_speichern", tabelle="locations", werte={"name": "x", "id": 3}))["success"]
    assert not daten
    assert (await ruf(aktion="stamm_loeschen", tabelle="shopping_locations", id=4))["success"]
    assert daten.pop()[:2] == ("DELETE", "api/objects/shopping_locations/4")
    assert (await ruf(aktion="nachsehen", code="4001234567890"))["result"]["name"] == ""
    # Mengen im Rezept rechnet der Server in die Lagereinheit um
    assert (await ruf(aktion="rezept_zutat", rezept=5, werte={"product_id": 1, "amount": 2, "qu_id": 2}))["success"]
    assert daten.pop()[2]["amount"] == 24
    assert "Umrechnung" in (await ruf(aktion="rezept_zutat", rezept=5, werte={"product_id": 2, "amount": 2, "qu_id": 2}))["error"]["message"]
    r = await ruf(aktion="rezept_speichern", werte={"name": "Tee", "base_servings": 1, "description": "Wasser\n<b>heiß</b>"})
    assert daten.pop()[2]["description"] == "<p>Wasser</p><p>&lt;b&gt;heiß&lt;/b&gt;</p>"


async def test_bestand_ohne_grocy_benutzer(portal, grocy, web) -> None:
    """Verlangt Grocy eine eigene Anmeldung, steht der Grund auf der Seite, und das volle Grocy bleibt erreichbar."""
    await web.rein()
    with patch.object(portal.ha_apps, "json", AsyncMock(return_value=(401, None))):
        status, d = await web.ruf("grocy")
        assert status == 200
        assert "grocy_ingress_user" in d["fehler"]
        assert d["pfad"] == PFAD
        assert (await web.ruf("grocy", {"aktion": "aufraeumen"}))[0] == 502
        assert (await web.ruf("start"))[1]["kurz"]["grocy"] == {}


async def test_bestand_in_home_assistant(hass, portal, daten, mama, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "kiraportal/bestand", "anfrage": {"aktion": "lesen"}})
    assert len((await ws.receive_json())["result"]["produkte"]) == 2
    await ws.send_json_auto_id({"type": "kiraportal/bestand", "anfrage": {"aktion": "nehmen", "id": 1, "menge": 1}})
    assert (await ws.receive_json())["result"]["buchung"] == "abc123"
    await ws.send_json_auto_id({"type": "kiraportal/bestand", "anfrage": {"aktion": "users"}})
    assert not (await ws.receive_json())["success"]
    # Ohne Administratorrechte zählt die Freigabe im Portal
    token = hass.auth.async_create_access_token(await hass.auth.async_create_refresh_token(mama, "http://test"))
    ws = await hass_ws_client(hass, token)
    await ws.send_json_auto_id({"type": "kiraportal/bestand", "anfrage": {"aktion": "lesen"}})
    assert (await ws.receive_json())["success"]
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    daten.clear()
    await ws.send_json_auto_id({"type": "kiraportal/bestand", "anfrage": {"aktion": "nehmen", "id": 1, "menge": 1}})
    assert (await ws.receive_json())["error"]["code"] == "unauthorized"
    assert not daten


async def test_konto_ohne_benutzer_in_home_assistant(hass, portal, grocy) -> None:
    """Der Supervisor lehnt eine Anmeldung ohne Benutzer ab."""
    apps, konto = portal.ha_apps, Konto("pk-1", "Oma", "")
    assert await apps.json("grocy", konto, "api/system/info") == (502, None)
    chef = await hass.auth.async_create_system_user("Supervisor")
    await apps.json("grocy", konto, "api/system/info")
    assert grocy.gesehen[-1].kekse == {"ingress_session": "sitzung-" + chef.id}
