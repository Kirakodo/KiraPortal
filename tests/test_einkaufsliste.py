"""Die Einkaufsliste aus Grocy als Aufgabenliste in Home Assistant."""

from __future__ import annotations

from unittest.mock import patch

from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.kiraportal.const import DOMAIN

LISTE = "todo.einkaufsliste"


@pytest.fixture
async def grocy(hass, hass_storage):
    """Ein kleines Grocy im Speicher. „aus“ heißt: nicht erreichbar."""
    g = {
        "aus": False, "zeit": 0, "gelesen": 0,
        "products": [{"id": 1, "name": "Milch", "qu_id_stock": 1, "active": 1}, {"id": 2, "name": "Brot", "qu_id_stock": 1, "active": 1}],
        "quantity_units": [{"id": 1, "name": "Packung", "name_plural": "Packungen"}],
        "shopping_list": [
            {"id": 7, "product_id": 2, "note": None, "amount": 2, "done": 0, "shopping_list_id": 1},
            {"id": 8, "product_id": None, "note": "Kerzen", "amount": 1, "done": 1, "shopping_list_id": 1},
            {"id": 9, "product_id": None, "note": "Vom anderen Zettel", "amount": 1, "done": 0, "shopping_list_id": 2},
        ],
    }  # fmt: skip

    async def json(_self, seite, user, weg, daten=None, art=""):
        if g["aus"]:
            return 502, None
        if weg == "api/system/db-changed-time":
            return 200, {"changed_time": g["zeit"]}
        tabelle, _, i = weg.removeprefix("api/objects/").partition("/")
        if daten is None and not art:
            g["gelesen"] += 1
            return 200, [dict(e) for e in g[tabelle]]
        g["zeit"] += 1
        if art == "DELETE":
            g[tabelle] = [e for e in g[tabelle] if e["id"] != int(i)]
        elif art == "PUT":
            next(e for e in g[tabelle] if e["id"] == int(i)).update(daten)
        else:
            g[tabelle].append({"id": 100 + g["zeit"], "product_id": None, "note": None, "done": 0, **daten})
        return 204, None

    hass_storage[DOMAIN] = {"version": 1, "data": {"einst": {"aktiv": ["grocy"]}}}
    with patch("custom_components.kiraportal.ha_apps.HaApps.json", json):
        e = MockConfigEntry(domain=DOMAIN)
        e.add_to_hass(hass)
        assert await hass.config_entries.async_setup(e.entry_id)
        await hass.async_block_till_done()
        g["entry"] = e
        yield g
        await hass.config_entries.async_unload(e.entry_id)


async def tun(hass, dienst: str, **daten) -> None:
    await hass.services.async_call("todo", dienst, {"entity_id": LISTE, **daten}, blocking=True)


async def lesen(hass) -> list[tuple[str, str]]:
    r = await hass.services.async_call("todo", "get_items", {"entity_id": LISTE}, blocking=True, return_response=True)
    return [(i["summary"], i["status"]) for i in r[LISTE]["items"]]


async def test_lesen(hass, grocy) -> None:
    assert hass.states.get(LISTE).state == "1"
    assert await lesen(hass) == [("Brot (2 Packungen)", "needs_action"), ("Kerzen", "completed")]


async def test_eintragen_ohne_doppelte(hass, grocy) -> None:
    await tun(hass, "add_item", item="  milch ")
    assert grocy["shopping_list"][-1] | {"id": 0} == {"id": 0, "product_id": 1, "note": None, "amount": 1, "done": 0, "shopping_list_id": 1}
    await tun(hass, "add_item", item="Milch")
    await tun(hass, "add_item", item="Brot")
    assert len(grocy["shopping_list"]) == 4
    assert grocy["shopping_list"][0]["amount"] == 2  # ohne Menge bleibt die alte
    await tun(hass, "add_item", item="3x Milch")
    assert grocy["shopping_list"][-1]["amount"] == 3
    await tun(hass, "add_item", item="kerzen")  # war abgehakt
    await tun(hass, "add_item", item="Birnen (2 Sorten)")
    assert await lesen(hass) == [
        ("Brot (2 Packungen)", "needs_action"), ("Kerzen", "needs_action"), ("Milch (3 Packungen)", "needs_action"), ("Birnen (2 Sorten)", "needs_action"),
    ]  # fmt: skip


async def test_abhaken_umbenennen_loeschen(hass, grocy) -> None:
    await tun(hass, "update_item", item="Brot (2 Packungen)", status="completed")
    assert (grocy["shopping_list"][0]["done"], grocy["shopping_list"][0]["amount"]) == (1, 2)
    await tun(hass, "update_item", item="Kerzen", rename="2 Milch")
    assert grocy["shopping_list"][1] == {"id": 8, "product_id": 1, "note": None, "amount": 2, "done": 1, "shopping_list_id": 1}
    await tun(hass, "update_item", item="Milch (2 Packungen)", rename="Streichhölzer", status="needs_action")
    assert await lesen(hass) == [("Brot (2 Packungen)", "completed"), ("Streichhölzer", "needs_action")]
    await tun(hass, "remove_item", item=["Streichhölzer"])
    assert [e["id"] for e in grocy["shopping_list"]] == [7, 9]
    with pytest.raises(ServiceValidationError):
        await tun(hass, "remove_item", item=["Streichhölzer"])


async def test_aenderung_in_grocy(hass, grocy) -> None:
    k = next(iter(hass.data["entity_components"]["todo"].entities)).coordinator
    vorher = grocy["gelesen"]
    await k.async_refresh()
    assert grocy["gelesen"] == vorher  # nichts geändert, also nichts geholt
    grocy["shopping_list"].append({"id": 10, "product_id": 1, "note": None, "amount": 1, "done": 0})
    grocy["zeit"] += 1
    await k.async_refresh()
    assert hass.states.get(LISTE).state == "2"


async def test_grocy_aus(hass, grocy) -> None:
    """Ist Grocy weg, geht ein Eintrag mit Meldung schief, statt still verloren zu gehen."""
    grocy["aus"] = True
    with pytest.raises(HomeAssistantError, match="nicht erreichbar"):
        await tun(hass, "add_item", item="Milch")
    assert hass.states.get(LISTE).state == "unavailable"
    grocy["aus"] = False
    assert await hass.config_entries.async_reload(grocy["entry"].entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(LISTE).state == "1"


async def test_ohne_seite_keine_liste(hass, portal) -> None:
    assert hass.states.get(LISTE) is None
