"""Den Lichtvorhang im Portal bedienen."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import AsyncMock

from homeassistant.components.lovelace.const import LOVELACE_DATA, ConfigNotFound
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

LICHT = "light.lichtvorhang"


def _knopf(name, dienst, daten=None, ziel=None):
    return {"type": "button", "name": name, "tap_action": {"action": "perform-action", "perform_action": dienst, "data": daten, "target": {"entity_id": ziel}}}


@pytest.fixture
async def vorhang(hass, portal, mama):
    teil = {"brightness": 128, "rgb_color": [1, 2, 3]}
    hass.states.async_set(LICHT, "on", {**teil, "entity_id": ["light.l", "light.r"]})
    hass.states.async_set("light.l", "on", {**teil, "effect": "Santa Claus"})
    hass.states.async_set("light.r", "on", {**teil, "effect": "Fireplace"})
    karten = [
        {"type": "heading", "heading": "Weihnachten"},
        _knopf("Weihnachtsmann", "script.lichtvorhang_szene", {"effect": "Santa Claus"}),
        _knopf("Fireplace", "script.lichtvorhang_szene", {"effect": "Fireplace"}),
        _knopf("Beide", "script.lichtvorhang_paar", {"links": "Santa Claus", "rechts": "Fireplace"}),
        _knopf("Rot", "light.turn_on", {"rgb_color": [255, 0, 0]}, LICHT),
        # Das alles darf das Portal nicht anbieten
        _knopf("Tür", "lock.unlock", {"code": "1"}, "lock.haustuer"),
        _knopf("Küche", "light.turn_on", {"rgb_color": [255, 0, 0]}, "light.kueche"),
        _knopf("Beides", "light.turn_on", {"rgb_color": [255, 0, 0]}, [LICHT, "light.kueche"]),
        _knopf("Mehr", "script.lichtvorhang_szene", {"effect": "X", "entity_id": "light.kueche"}),
        _knopf("Fremd", "script.lichtvorhang_loeschen", {"effect": "X"}),
        _knopf("An", "light.turn_on", None, LICHT),
        {"type": "button", "tap_action": {"action": "more-info"}},
        {"type": "tile"},
    ]
    brett = SimpleNamespace(async_load=AsyncMock(return_value={"views": [{"sections": [{"cards": karten}]}, {}]}))
    hass.data[LOVELACE_DATA] = SimpleNamespace(dashboards={"licht-vorhang": brett})
    await portal.aendern({"aktiv": ["geraete", "vorhang"], "benutzer": {mama.id: {"an": True, "seiten": ["vorhang"], "geraete": []}}})
    return brett


async def test_zeigen(vorhang, web) -> None:
    await web.rein()
    d = (await web.ruf("vorhang"))[1]
    assert (d["da"], d["an"], d["hell"]) == (True, True, 50)
    assert [t["name"] for t in d["teile"]] == ["Weihnachtsmann", "Kaminfeuer"]
    assert [g["titel"] for g in d["gruppen"]] == ["Weihnachten"]
    assert [k["name"] for k in d["gruppen"][0]["knoepfe"]] == ["Weihnachtsmann", "Kaminfeuer", "Beide", "Rot"]
    assert (await web.ruf("start"))[1]["kurz"]["vorhang"] == {"da": True, "an": True, "szene": "Weihnachtsmann & Kaminfeuer"}


async def test_schalten(hass, vorhang, web) -> None:
    an, aus = async_mock_service(hass, "light", "turn_on"), async_mock_service(hass, "light", "turn_off")
    paar = async_mock_service(hass, "script", "lichtvorhang_paar")
    await web.rein()
    k = {x["name"]: x["id"] for x in (await web.ruf("vorhang"))[1]["gruppen"][0]["knoepfe"]}
    for befehl in ({"an": False}, {"hell": 30}, {"knopf": k["Beide"]}, {"knopf": k["Rot"]}):
        assert (await web.ruf("vorhang", befehl))[0] == 200
    assert aus[0].data == {"entity_id": LICHT}
    assert an[0].data == {"entity_id": LICHT, "brightness_pct": 30}
    assert paar[0].data == {"links": "Santa Claus", "rechts": "Fireplace"}
    assert an[1].data == {"entity_id": LICHT, "rgb_color": [255, 0, 0]}
    farbe = async_mock_service(hass, "script", "lichtvorhang_farbe")
    await web.ruf("vorhang", {"knopf": k["Rot"]})
    assert farbe[0].data == {"rgb_color": [255, 0, 0]}
    falsch = [{}, [], {"an": 1}, {"hell": 0}, {"hell": True}, {"hell": 101}, {"knopf": "x"}, {"knopf": None}]
    for schlecht in (*falsch, {"dienst": "lock.unlock"}, {"an": True, "hell": 5}):
        assert (await web.ruf("vorhang", schlecht))[0] == 400
    assert len(an) == 2


async def test_nur_mit_freigabe(hass, portal, vorhang, web, mama) -> None:
    an = async_mock_service(hass, "light", "turn_on")
    assert (await web.ruf("vorhang", {"an": True}))[0] == 401
    await web.rein()
    assert (await web.ruf("vorhang", {"an": True}, X_Portal="0"))[0] >= 400
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    assert (await web.ruf("vorhang"))[0] == 403
    assert (await web.ruf("vorhang", {"an": True}))[0] == 403
    assert not an


async def test_ohne_dashboard_und_offline(hass, vorhang, web) -> None:
    async_mock_service(hass, "light", "turn_on", raise_exception=HomeAssistantError("weg"))
    await web.rein()
    assert (await web.ruf("vorhang", {"an": True}))[0] == 502
    vorhang.async_load.side_effect = ConfigNotFound
    hass.states.async_set(LICHT, "unavailable")
    d = (await web.ruf("vorhang"))[1]
    assert (d["da"], d["gruppen"], d["hell"]) == (False, [], None)
    hass.states.async_remove(LICHT)
    del hass.data[LOVELACE_DATA]
    assert (await web.ruf("vorhang"))[1]["da"] is False


async def test_grosse_szenen(hass, vorhang, web) -> None:
    muster = {"e": "🎄", "a": "#0b3d1e", "b": "#7a1020"}
    a, b = {**muster, "k": "00", "id": "Christmas", "name": "Weihnachten"}, {**muster, "k": "0l", "id": "Milky\u00a0Way", "name": "Milchstraße"}
    schlecht = [{**a, "k": "0"}, {**a, "a": "red;x"}, {**a, "id": 5}, "x"]
    karte = {"type": "custom:lichtvorhang-szenen-card", "szenen": [a, b, *schlecht]}
    vorhang.async_load.return_value = {
        "views": [{"sections": [{"cards": [{"type": "heading", "heading": t}, {**karte, "nur_lieblinge": t == "Lieblinge"}]} for t in ("Lieblinge", "Alle")]}]
    }
    gross, text = async_mock_service(hass, "script", "lichtvorhang_gross"), async_mock_service(hass, "input_text", "set_value")
    await web.rein()
    d = (await web.ruf("vorhang"))[1]
    assert d["gross"] is None
    assert [[k["name"] for k in g["knoepfe"]] for g in d["gruppen"]] == [[], ["Weihnachten", "Milchstraße"]]
    assert d["gruppen"][1]["knoepfe"][0]["herz"] is None
    assert (await web.ruf("vorhang", {"herz": {"k": "00", "an": True}}))[0] == 400  # ohne Helfer kein Herz

    hass.states.async_set("input_text.lichtvorhang_lieblinge", "0l")
    hass.states.async_set("input_text.lichtvorhang_grosse_szene", "Milky\u00a0Way")
    jetzt = dt_util.utcnow()
    hass.states.async_set("script.lichtvorhang_gross", "off", {"last_triggered": jetzt})
    hass.states.async_set("script.lichtvorhang_farbe", "off", {"last_triggered": jetzt - timedelta(minutes=1)})
    d = (await web.ruf("vorhang"))[1]
    assert d["gross"]["name"] == "Milchstraße"
    assert [k["name"] for k in d["gruppen"][0]["knoepfe"]] == ["Milchstraße"]
    assert (await web.ruf("start"))[1]["kurz"]["vorhang"]["szene"] == "Milchstraße"
    await web.ruf("vorhang", {"knopf": d["gruppen"][0]["knoepfe"][0]["id"]})
    assert gross[0].data == {"szene": "Milky\u00a0Way"}
    for befehl, wert in (({"k": "00", "an": True}, "0l00"), ({"k": "0l", "an": False}, "")):
        assert (await web.ruf("vorhang", {"herz": befehl}))[0] == 200
        assert text.pop().data["value"] == wert
    for falsch in ({"k": "zz", "an": True}, {"k": ["00"], "an": True}, {"k": "00"}, "00"):
        assert (await web.ruf("vorhang", {"herz": falsch}))[0] == 400

    hass.states.async_set("script.lichtvorhang_farbe", "off", {"last_triggered": jetzt + timedelta(minutes=1)})
    assert (await web.ruf("vorhang"))[1]["gross"] is None
