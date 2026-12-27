"""Events und Zeitplan des Lichtvorhangs im Portal."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.setup import async_setup_component
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.kiraportal import festtage as mod
from custom_components.kiraportal.festtage import abende, bloecke, gruss

ABLAUF, BILD = "0123456789ab", "ba9876543210"
EV = {
    "id": "ostern", "name": "Ostern", "icon": "mdi:egg", "art": "bilder", "eigen": False, "an": True, "immer": False, "von": "15:00", "bis": "23:00",
    "wechsel": 30, "bilder": ["0191", "0203"], "gruss": "FROHE OSTERN", "beginn": "2027-03-26", "ende": "2027-03-29", "tag": "2026-12-27", "jetzt": False,
}  # fmt: skip
SILVESTER = {**EV, "id": "silvester", "name": "Silvester", "art": "ablauf", "immer": True, "von": "23:00", "bis": "01:30", "gruss": "", "bilder": ["0270"]}
EIGEN = {**EV, "id": "eigen1", "name": "Eigenes Event 1", "eigen": True, "beginn": "", "ende": ""}


@pytest.fixture
async def seite(hass, portal, mama, web):
    await portal.aendern({"aktiv": ["geraete", "vorhang"], "benutzer": {mama.id: {"an": True, "seiten": ["vorhang"], "geraete": []}}})
    for e in (EV, SILVESTER, EIGEN):
        hass.states.async_set("input_boolean.lichtvorhang_ev_" + e["id"], "on")
        hass.states.async_set("input_text.lichtvorhang_ev_" + e["id"], "unknown")
    hass.states.async_set(mod.SENSOR, "bereit", {"liste": [EV, SILVESTER, EIGEN, {**EV, "id": "../x"}, {**EV, "id": "ohnehelfer"}, "quatsch"]})
    await web.rein()
    with patch.object(mod, "_GEDULD", 0):
        yield web


async def test_events(hass, portal, seite) -> None:
    portal.ablaeufe._alle[ABLAUF] = {"id": ABLAUF, "name": "Party"}
    portal.entwuerfe._liste = {BILD: {"id": BILD, "name": "Hase", "zeit": 1}}
    szenen = [{"id": "Nacht\xa0am See", "name": "Nacht"}, {"id": "A,B", "name": "Komma"}]
    portal.ablaeufe._szenen = AsyncMock(return_value=szenen)
    texte = async_mock_service(hass, "input_text", "set_value")
    aus = async_mock_service(hass, "input_boolean", "turn_off")
    d = (await seite.ruf("events"))[1]
    assert [e["id"] for e in d["events"]] == ["ostern", "silvester", "eigen1"]
    assert d["plan"] is None
    assert d["ablaeufe"] == [{"id": ABLAUF, "name": "Party"}]
    neu = {"aktion": "speichern", **EV}
    for befehl, soll in (
        ({**neu, "name": "Anders", "gruss": "schöne Eier!"}, "0|15:00|23:00|30|0191,0203|SCHOENE EIER||"),
        ({**neu, "immer": True, "von": "22:00", "bis": "04:00", "wechsel": 0, "bilder": ["0203"], "gruss": ""}, "1|22:00|04:00|0|0203|||"),
        ({**neu, "von": "", "bis": ""}, "0|15:00|23:00|30|0191,0203|FROHE OSTERN||"),
        ({**neu, "id": "silvester", "immer": False, "bilder": ["f00ff00", "0270"], "wechsel": 10, "von": "x", "gruss": "HI"},
         "0|23:00|01:30|10|f00ff00,0270|||"),
        ({**neu, "bilder": ["f0a1b2c", "a" + ABLAUF, "e" + BILD, "sNacht\xa0am See", "0203"]},
         f"0|15:00|23:00|30|f0a1b2c,a{ABLAUF},e{BILD},sNacht\xa0am See,0203|FROHE OSTERN||"),
        ({**neu, "id": "eigen1", "name": " Oma | Opa ", "gruss": "", "beginn": "2027-02-03", "ende": ""}, "0|15:00|23:00|30|0191,0203||02-03 02-03|Oma Opa"),
        ({**neu, "id": "eigen1", "name": "Urlaub", "gruss": "",
          "beginn": "2027-12-30", "ende": "2028-01-02"}, "0|15:00|23:00|30|0191,0203||12-30 01-02|Urlaub"),
    ):  # fmt: skip
        if "SCHOENE" in soll:  # sieben Buchstaben sind zu viel
            assert (await seite.ruf("events", befehl))[0] == 400
            continue
        texte.clear()
        assert (await seite.ruf("events", befehl))[0] == 200, befehl
        assert texte[0].data == {"entity_id": "input_text.lichtvorhang_ev_" + befehl["id"], "value": soll}
    texte.clear()
    for falsch in (
        {**neu, "id": "ohnehelfer"}, {**neu, "id": "../x"}, {**neu, "id": None}, {**neu, "immer": 1}, {**neu, "immer": True, "bis": "05:00", "von": "22:00"},
        {**neu, "immer": True, "von": ""}, {**neu, "wechsel": 7}, {**neu, "bilder": []}, {**neu, "bilder": ["9999"]}, {**neu, "bilder": ["fGG0000"]},
        {**neu, "bilder": ["a000000000000"]}, {**neu, "bilder": ["sA,B"]},
        {**neu, "id": "silvester", "bilder": ["a" + ABLAUF]}, {**neu, "id": "silvester", "bilder": []},  {**neu, "bilder": [["0191"]]},
        {**neu, "gruss": "A B C D E"}, {**neu, "id": "eigen1", "beginn": "2027-02-31"}, {"aktion": "schalten", "id": "ostern", "an": 1}, {"aktion": "x"}, [],
        {"aktion": "plan_schalten", "an": True}, {"aktion": "plan", "woche": [None] * 7},
    ):  # fmt: skip
        assert (await seite.ruf("events", falsch))[0] == 400, falsch
    assert not texte
    assert (await seite.ruf("events", {"aktion": "schalten", "id": "ostern", "an": False}))[0] == 200
    assert aus[0].data == {"entity_id": "input_boolean.lichtvorhang_ev_ostern"}


async def test_nur_mit_freigabe(portal, mama, seite) -> None:
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    assert (await seite.ruf("events"))[0] == 403
    assert (await seite.ruf("events", {"aktion": "schalten", "id": "ostern", "an": False}))[0] == 403


@pytest.mark.parametrize("expected_lingering_timers", [True])  # der Zeitplan von Home Assistant räumt seine Uhr nicht weg
async def test_zeitplan(hass, hass_storage, seite) -> None:
    hass_storage["schedule"] = {"version": 1, "minor_version": 1, "key": "schedule", "data": {"items": [
        {"id": "andere", "name": "Andere", **{t: [] for t in mod._TAGE}},
        {"id": "govee_vorhang_zeitplan", "name": "Govee Vorhang Zeitplan", "icon": "mdi:curtains", **{t: [] for t in mod._TAGE},
         "friday": [{"from": "15:30:00", "to": "24:00:00"}], "saturday": [{"from": "00:00:00", "to": "01:00:00"}, {"from": "16:00:00", "to": "23:00:00"}]},
    ]}}  # fmt: skip
    assert await async_setup_component(hass, "schedule", {})
    await hass.async_block_till_done()
    hass.states.async_set(mod.AUTOMATION, "on")
    plan = (await seite.ruf("events"))[1]["plan"]
    woche = [None] * 4 + [["15:30", "01:00"], ["16:00", "23:00"], None]
    assert plan["woche"] == woche
    assert plan["an"] is True
    assert plan["wechsel"]
    woche[6] = ["17:00", "00:30"]
    d = (await seite.ruf("events", {"aktion": "plan", "woche": woche}))
    assert d[0] == 200, d
    assert d[1]["plan"]["woche"] == woche
    speicher, x = mod.Festtage(hass, None, None, None)._sammlung()
    assert (x["name"], x["icon"]) == ("Govee Vorhang Zeitplan", "mdi:curtains")
    assert len(speicher.async_items()) == 2
    for falsch in (
        None, [None] * 6, [["25:00", "01:00"], *[None] * 6], [["15:00", "15:00"], *[None] * 6], [["23:00", "16:00"], ["15:00", "18:00"], *[None] * 5],
    ):  # fmt: skip
        assert (await seite.ruf("events", {"aktion": "plan", "woche": falsch}))[0] == 400, falsch
    aus = async_mock_service(hass, "automation", "turn_off")
    assert (await seite.ruf("events", {"aktion": "plan_schalten", "an": False}))[0] == 200
    assert aus[0].data == {"entity_id": mod.AUTOMATION}



def test_umrechnen() -> None:
    assert gruss("Frohes Fest 27!") == "FROHES FEST 27"
    woche = [["15:00", "00:00"], None, ["10:00", "12:00"], None, None, None, ["20:00", "02:00"]]
    assert [list(x) if x else None for x in abende(bloecke(woche))] == woche
    assert abende({"monday": [{"from": "08:00:00", "to": "09:00:00"}, {"from": "18:00:00", "to": "20:00:00"}]}) is None
    assert abende({"monday": [{"from": "00:00:00", "to": "24:00:00"}]}) is None


async def test_viele_inhalte(hass, seite) -> None:
    """Passt die Liste nicht in einen Text, geht sie in _2 bis _4 weiter. Der erste Text kommt zuletzt."""
    texte = async_mock_service(hass, "input_text", "set_value")
    farben = [f"f{i:06x}" for i in range(100)]
    neu = {"aktion": "speichern", **EIGEN, "name": "N" * 30, "gruss": "FROHES FEST", "beginn": "2027-02-03", "wechsel": 5}
    assert (await seite.ruf("events", {**neu, "bilder": farben[:21]}))[0] == 400
    for n in ("_2", "_3", "_4"):
        hass.states.async_set("input_text.lichtvorhang_ev_eigen1" + n, "")
    assert [e["grenze"] for e in (await seite.ruf("events"))[1]["events"]] == [20, 20, 100]
    assert (await seite.ruf("events", {**neu, "bilder": farben + ["fffffff"]}))[0] == 400
    assert (await seite.ruf("events", {**neu, "bilder": ["e" + BILD] * 2 + farben}))[0] == 400
    assert not texte
    assert (await seite.ruf("events", {**neu, "bilder": farben}))[0] == 200
    assert [t.data["entity_id"][-2:] for t in texte] == ["_4", "_3", "_2", "n1"]
    assert all(len(t.data["value"]) <= 255 for t in texte)
    anfang = texte[3].data["value"].split("|")
    assert anfang[3] == "5"
    assert anfang[5:] == ["FROHES FEST", "02-03 02-03", "N" * 30]
    assert ",".join(x for x in (anfang[4], *(t.data["value"] for t in texte[2::-1])) if x).split(",") == farben
    texte.clear()
    assert (await seite.ruf("events", {**neu, "bilder": ["f000000"]}))[0] == 200
    assert [t.data["value"] for t in texte[:3]] == ["", "", ""]
