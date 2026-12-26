"""Fernseher im Portal bedienen."""

from __future__ import annotations

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

SAMSUNG, LG = "media_player.samsungtv_tv", "media_player.webostv_tv"


@pytest.fixture
async def fernseher(hass, portal, mama):
    for marke, bereich in (("samsungtv", "Wohnzimmer"), ("webostv", "Schlafzimmer"), ("cast", "Bad")):
        e = MockConfigEntry(domain=marke)
        e.add_to_hass(hass)
        g = dr.async_get(hass).async_get_or_create(config_entry_id=e.entry_id, identifiers={(marke, "x")})
        dr.async_get(hass).async_update_device(g.id, area_id=ar.async_get(hass).async_get_or_create(bereich).id)
        for art in ("media_player", "remote"):
            er.async_get(hass).async_get_or_create(art, marke, "tv", device_id=g.id, config_entry=e, suggested_object_id=marke + "_tv")
    hass.states.async_set(SAMSUNG, "on", {"source_list": ["TV", "HDMI"], "source": "TV", "supported_features": 128})
    hass.states.async_set(LG, "on", {})
    await portal.aendern({"aktiv": ["fernbedienung"], "benutzer": {mama.id: {"an": True, "seiten": ["fernbedienung"], "geraete": []}}})


async def test_zeigen(hass, fernseher, web) -> None:
    await web.rein()
    d = (await web.ruf("fernbedienung"))[1]["fernseher"]
    assert [(f["name"], f["marke"], f["an"]) for f in d] == [("Wohnzimmer", "Samsung", True), ("Schlafzimmer", "LG", True)]
    assert (d[0]["quellen"], len(d[0]["apps"]), d[1]["apps"]) == (["TV", "HDMI"], 4, [])
    hass.states.async_set(SAMSUNG, "off", {"supported_features": 128})
    hass.states.async_set(LG, "unavailable", {"supported_features": 128})
    d = (await web.ruf("fernbedienung"))[1]["fernseher"]
    assert [(f["an"], f["einschalten"]) for f in d] == [(False, True), (False, False)]
    assert (await web.ruf("start"))[1]["kurz"]["fernbedienung"] == {"an": []}


async def test_bedienen(hass, fernseher, web) -> None:
    await web.rein()
    rufe = {d: async_mock_service(hass, *d.split(".")) for d in (
        "remote.send_command", "webostv.button", "media_player.media_next_track", "media_player.select_source", "media_player.play_media",
        "media_player.turn_off",
    )}  # fmt: skip
    for befehl, dienst, daten in (
        ({"tv": SAMSUNG, "taste": "lauter"}, "remote.send_command", {"entity_id": "remote.samsungtv_tv", "command": ["KEY_VOLUP"]}),
        ({"tv": LG, "taste": "7"}, "webostv.button", {"entity_id": LG, "button": "7"}),
        ({"tv": LG, "taste": "spulen_vor"}, "media_player.media_next_track", {"entity_id": LG}),
        ({"tv": SAMSUNG, "quelle": "HDMI"}, "media_player.select_source", {"entity_id": SAMSUNG, "source": "HDMI"}),
        ({"tv": SAMSUNG, "app": "Netflix"}, "media_player.play_media",
         {"entity_id": SAMSUNG, "media_content_type": "app", "media_content_id": "3201907018807"}),
        ({"tv": SAMSUNG, "an": False}, "media_player.turn_off", {"entity_id": SAMSUNG}),
    ):
        assert (await web.ruf("fernbedienung", befehl))[0] == 200, befehl
        assert rufe[dienst].pop().data == daten
    for falsch in (
        {"tv": SAMSUNG}, {"tv": "media_player.cast_tv", "taste": "ok"}, {"tv": SAMSUNG, "taste": "KEY_POWER"}, {"tv": SAMSUNG, "quelle": "USB"},
        {"tv": LG, "app": "Netflix"},
        {"tv": SAMSUNG, "taste": "ok", "an": True}, {"tv": SAMSUNG, "an": 1}, {"tv": [1], "taste": "ok"}, [1], "x",
    ):  # fmt: skip
        assert (await web.ruf("fernbedienung", falsch))[0] == 400, falsch
    hass.states.async_set(LG, "off", {})
    assert (await web.ruf("fernbedienung", {"tv": LG, "taste": "ok"}))[0] == 400
    assert not any(rufe.values())


async def test_reagiert_nicht(hass, fernseher, web) -> None:
    async def kaputt(_):
        raise HomeAssistantError("weg")

    hass.services.async_register("remote", "send_command", kaputt)
    await web.rein()
    assert await web.ruf("fernbedienung", {"tv": SAMSUNG, "taste": "ok"}) == (502, {"fehler": "Der Fernseher hat nicht reagiert."})


async def test_nur_mit_freigabe(hass, portal, web) -> None:
    await web.rein()
    assert (await web.ruf("fernbedienung"))[0] == 403
    assert (await web.ruf("fernbedienung", {"tv": SAMSUNG, "taste": "ok"}))[0] == 403
