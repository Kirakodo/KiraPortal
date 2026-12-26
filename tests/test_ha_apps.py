"""Grocy im Portal öffnen."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import web as aio
import pytest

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


PRODUKT = {"active": 1, "product_group_id": 1, "location_id": 1, "qu_id_stock": 1, "quick_consume_amount": 1, "default_best_before_days": -1}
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
    "quantity_units": [{"id": 1, "name": "Packung", "name_plural": "Packungen"}],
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
        if daten is not None:
            gesendet.append((art or "POST", weg, daten))
            return 200, [{"transaction_id": "abc123"}] if weg.startswith("api/stock/products") else None
        if weg.startswith("api/stock/volatile"):
            return 200, {
                "due_products": [],
                "overdue_products": [],
                "expired_products": [{"product_id": 1}],
                "missing_products": [{"id": 2, "amount_missing": 1}],
            }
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
