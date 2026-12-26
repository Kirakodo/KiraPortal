"""Startseite, Seiten aus Home Assistant und eigene Apps."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.core import SupportsResponse
from homeassistant.helpers import area_registry as ar, entity_registry as er
from homeassistant.util import dt as dt_util
import pytest

from custom_components.kiraportal.const import VORGABE
from custom_components.kiraportal.server import Portal

ALLE = ["live", "geraete", "wetter", "familie", "raeume", "kalender", "listen"]
APP = {"id": "app-x1", "titel": "Auto", "url": "https://auto.example/", "an": True}


@pytest.fixture
async def haus(hass, portal, mama):
    hass.states.async_set("weather.zuhause", "rainy", {"friendly_name": "Zuhause", "temperature": 7.46, "wind_speed": 12, "wind_speed_unit": "km/h"})
    hass.states.async_set("person.mama", "home", {"friendly_name": "Mama"})
    hass.states.async_set("person.sven", "Arbeit", {"friendly_name": "Sven"})
    hass.states.async_set("person.geheim", "home", {"friendly_name": "Geheim"})
    hass.states.async_set("calendar.familie", "off", {"friendly_name": "Familie"})
    hass.states.async_set("todo.einkauf", "2", {"friendly_name": "Einkauf"})
    raum = ar.async_get(hass).async_create("Küche")
    ar.async_get(hass).async_create("Leer")
    for n, art, wert in (("t1", "temperature", "20"), ("t2", "temperature", "21"), ("t3", "temperature", "-18"), ("f", "humidity", "unknown")):
        e = er.async_get(hass).async_get_or_create("sensor", "test", n)
        er.async_get(hass).async_update_entity(e.entity_id, area_id=raum.id)
        hass.states.async_set(e.entity_id, wert, {"device_class": art})
    heute = dt_util.start_of_local_day()
    antworten = {
        ("weather", "get_forecasts"): (
            "weather.zuhause",
            {"forecast": [{"datetime": heute.isoformat(), "condition": "sunny", "temperature": 9, "templow": 1}]},
        ),
        ("calendar", "get_events"): (
            "calendar.familie",
            {
                "events": [
                    {"start": (heute + timedelta(days=1, hours=9)).isoformat(), "end": "", "summary": "Arzt"},
                    {"start": (heute + timedelta(days=1)).date().isoformat(), "end": "", "summary": "Geburtstag"},
                ]
            },
        ),
        ("todo", "get_items"): ("todo.einkauf", {"items": [{"summary": "Milch"}, {"summary": "Brot"}]}),
    }
    aufrufe = []
    for (domain, dienst), (eid, daten) in antworten.items():

        async def antwort(call, eid=eid, daten=daten):
            aufrufe.append(call.service)
            return {eid: daten}

        hass.services.async_register(domain, dienst, antwort, supports_response=SupportsResponse.ONLY)
    await portal.aendern({
        "aktiv": ALLE,
        "apps": [APP],
        "quellen": {
            "wetter": ["weather.zuhause"],
            "familie": ["person.mama", "person.sven", "sensor.fremd"],
            "raeume": [raum.id],
            "kalender": ["calendar.familie"],
            "listen": ["todo.einkauf"],
        },
        "benutzer": {mama.id: {"an": True, "seiten": [*ALLE, "app-x1"], "geraete": ["aaa"]}},
    })
    return aufrufe


async def test_startseite(haus, web) -> None:
    await web.rein()
    st, d = await web.ruf("start")
    assert st == 200
    assert d["seiten"][-1] == {"id": "app-x1", "titel": "Auto", "url": "https://auto.example/"}
    k = d["kurz"]
    assert k["live"] == {"alle": 1, "zahl": 1, "sos": []}
    assert k["wetter"] == {"lage": "rainy", "grad": 7.5}
    assert k["familie"] == {"da": 1, "alle": 2}
    assert k["raeume"]["grad"] == 20
    assert k["kalender"]["termin"]["titel"] == "Geburtstag"
    assert k["listen"] == {"offen": 2}
    await web.ruf("start")
    assert sorted(haus) == ["get_events", "get_forecasts", "get_items"]  # nicht bei jedem Aufruf neu fragen


async def test_seiten_zeigen_nur_ausgewaehltes(haus, web) -> None:
    await web.rein()
    assert [p["name"] for p in (await web.ruf("familie"))[1]["leute"]] == ["Mama", "Sven"]
    assert (await web.ruf("familie"))[1]["leute"][1]["ort"] == "Arbeit"
    assert (await web.ruf("raeume"))[1]["raeume"] == [{"name": "Küche", "grad": 20, "feuchte": None}]
    assert (await web.ruf("wetter"))[1]["orte"][0]["tage"][0]["max"] == 9
    assert [t["titel"] for t in (await web.ruf("kalender"))[1]["termine"]] == ["Geburtstag", "Arzt"]
    assert (await web.ruf("listen"))[1]["listen"] == [{"name": "Einkauf", "punkte": ["Milch", "Brot"]}]


async def test_abgeschaltet_sieht_niemand(portal, haus, web, mama) -> None:
    for s in ("start", *ALLE):
        assert (await web.ruf(s))[0] == 401
    await web.rein()
    await portal.aendern({"aktiv": ["wetter"], "apps": [{**APP, "an": False}]})
    assert [s["id"] for s in (await web.ruf("start"))[1]["seiten"]] == ["wetter"]
    assert (await web.ruf("kalender"))[0] == 403
    assert (await web.ruf("wetter"))[0] == 200
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["listen"], "geraete": []}}})
    assert (await web.ruf("wetter"))[0] == 401  # ohne eine offene Seite kein Zugang


async def test_dienst_kaputt(hass, portal, haus, web) -> None:
    async def kaputt(call):
        raise ValueError

    await web.rein()
    for d, s in (("weather", "get_forecasts"), ("calendar", "get_events"), ("todo", "get_items")):
        hass.services.async_remove(d, s)
    st, d = await web.ruf("start")
    assert st == 200
    assert d["kurz"]["kalender"] == {"leer": True}
    assert (await web.ruf("wetter"))[1]["orte"][0]["tage"] == []


async def test_verwaltung_seiten_und_apps(hass, portal, haus, hass_ws_client) -> None:
    ws = await hass_ws_client(hass)

    async def setzen(**neu):
        await ws.send_json_auto_id({"type": "kiraportal/setzen", "neu": neu})
        return await ws.receive_json()

    d = (await setzen(aktiv=["wetter"]))["result"]
    assert [s["id"] for s in d["seiten"] if s["an"]] == ["wetter"]
    assert [q["name"] for q in d["quellen"]["raeume"]] == ["Küche"]
    assert len(d["quellen"]["familie"]) == 3
    assert (await setzen(apps=[APP, {**APP, "id": "app-x2"}]))["success"]
    for falsch in ({**APP, "url": "javascript:alert(1)"}, {**APP, "titel": " "}, {**APP, "id": "live"}, {**APP, "url": "auto.example"}):
        assert not (await setzen(apps=[falsch]))["success"], falsch
    assert not (await setzen(apps=[APP, APP]))["success"]
    assert not (await setzen(aktiv=["admin"]))["success"]


async def test_altes_passwort_verschwindet(hass, portal) -> None:
    await portal._store.async_save({"einst": {**portal.einst, "dyndns_passwort": "geheim", "domain": "x.example"}, "sitzungen": {}, "dyndns": {}})
    p = Portal(hass)
    await p.laden()
    assert p.einst.keys() == VORGABE.keys()
    assert "geheim" not in str(await p._store.async_load())


async def test_entfernte_seite_verschwindet(hass, portal, mama) -> None:
    e = {"aktiv": ["live", "auto"], "reihenfolge": ["auto", "us-1", "live"], "quellen": {"auto": ["device_tracker.x"], "wetter": ["weather.x"]}}
    b = {mama.id: {"an": True, "seiten": ["auto", "lp-1", "live"], "geraete": ["bbb"], "alias": ["Mutti"]}}
    await portal._store.async_save({"einst": {**portal.einst, **e, "benutzer": b}, "sitzungen": {}})
    p = Portal(hass)
    await p.laden()
    assert (p.einst["aktiv"], p.einst["reihenfolge"], p.einst["quellen"]) == (["live"], ["us-1", "live"], {"wetter": ["weather.x"]})
    assert p.einst["benutzer"][mama.id] == {"an": True, "seiten": ["lp-1", "live"], "geraete": ["bbb"], "alias": ["Mutti"]}
    assert "auto" not in str((await p._store.async_load())["einst"])
