"""Grocy im Portal öffnen und Autos aus Traccar anzeigen."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aiohttp import web as aio
from homeassistant.components.hassio.const import DATA_HASSIO_HOST
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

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
    hass.data[DATA_HASSIO_HOST] = f"127.0.0.1:{server.port}"
    hass.config.components.add("hassio")
    info = SimpleNamespace(state="started", ingress_entry=PFAD.rstrip("/"))
    client = SimpleNamespace(
        addons=SimpleNamespace(
            list=AsyncMock(return_value=[SimpleNamespace(slug="core_ssh"), SimpleNamespace(slug="a0d7b954_grocy")]), addon_info=AsyncMock(return_value=info)
        ),
        ingress=SimpleNamespace(create_session=AsyncMock(side_effect=lambda o: "sitzung-" + o.user_id)),
    )
    with patch("custom_components.kiraportal.ha_apps._supervisor", return_value=client):
        await portal.aendern({"aktiv": ["geraete", "grocy"], "benutzer": {mama.id: {"an": True, "seiten": ["grocy"], "geraete": []}}})
        yield SimpleNamespace(gesehen=gesehen, client=client, info=info)


async def test_grocy_oeffnen(portal, grocy, web, mama) -> None:
    async with web.s.get(PFAD) as r:
        assert r.status == 401
    assert not grocy.gesehen
    await web.rein()
    assert (await web.ruf("grocy"))[1] == {"pfad": PFAD}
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


async def test_autos(hass, portal, web, mama) -> None:
    e = MockConfigEntry(domain="traccar_server")
    e.add_to_hass(hass)
    ids = []
    for nr, name in (("1", "Golf"), ("2", "Geheim")):
        g = dr.async_get(hass).async_get_or_create(config_entry_id=e.entry_id, identifiers={("traccar_server", nr)}, name=name)
        reg = er.async_get(hass)
        x = reg.async_get_or_create("device_tracker", "traccar_server", nr, device_id=g.id, config_entry=e)
        s = reg.async_get_or_create("sensor", "traccar_server", nr + "_position_speed", device_id=g.id, config_entry=e)
        hass.states.async_set(x.entity_id, "not_home", {"friendly_name": name, "latitude": 52.4, "longitude": 13.1})
        hass.states.async_set(s.entity_id, "48.2", {"unit_of_measurement": "km/h"})
        ids.append(x.entity_id)
    assert [q["name"] for q in portal.haus.quellen()["auto"]] == ["Geheim", "Golf"]
    await portal.aendern({"aktiv": ["auto"], "quellen": {"auto": ids[:1]}, "benutzer": {mama.id: {"an": True, "seiten": ["auto"], "geraete": []}}})
    await web.rein()
    d = (await web.ruf("auto"))[1]["geraete"]
    assert [(a["name"], a["ort"], a["tempo"], a["akku"]) for a in d] == [("Golf", [52.4, 13.1], "48 km/h", None)]
    assert (await web.ruf("start"))[1]["kurz"]["auto"] == {"alle": 1, "zahl": 1}
