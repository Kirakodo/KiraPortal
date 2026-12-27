"""Neue und gelöschte Listen aus Google Tasks kommen von selbst in Home Assistant an."""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_fire_time_changed

from custom_components.kiraportal.google_listen import _ADRESSE, _uebersicht

from .test_abgleich import warten
from .test_einkaufsliste import grocy  # noqa: F401


class Koordinator(SimpleNamespace):
    __hash__ = object.__hash__
    __eq__ = object.__eq__


async def sekunden(hass, n: int) -> None:
    hass.zeit += timedelta(seconds=n)
    async_fire_time_changed(hass, hass.zeit)
    await hass.async_block_till_done(wait_background_tasks=True)


@pytest.fixture
async def tasks(hass, grocy):  # noqa: F811
    """Google Tasks ohne Google: „google“ sind die Listen dort."""
    konto = MockConfigEntry(domain="google_tasks", state=ConfigEntryState.LOADED)
    konto.add_to_hass(hass)
    register = er.async_get(hass)
    t = SimpleNamespace(google={"a": "Meine Aufgaben", "b": "Einkaufszettel"}, geladen=0, gelesen=[], stand={}, hoert=[], klappt=True, fehler=None, konto=konto)

    async def uebersicht(_hass, _api):
        if t.fehler:
            raise t.fehler
        return [{"id": i, "title": n, "updated": t.stand.get(i, "")} for i, n in t.google.items()]

    def koordinator(i, n):
        async def auffrischen():
            t.gelesen.append(i)
            for h in t.hoert:
                h()

        def zuhoeren(h):
            assert n == "Einkaufszettel"
            t.hoert.append(h)
            return lambda: t.hoert.remove(h)

        return Koordinator(task_list_id=i, task_list_title=n, async_refresh=auffrischen, async_add_listener=zuhoeren, last_update_success=True, api=None)

    def laden():
        konto.runtime_data = [koordinator(i, n) for i, n in t.google.items()]
        for i, n in t.google.items():
            register.async_get_or_create(
                "todo", "google_tasks", f"{konto.entry_id}-{i}", config_entry=konto, original_name=n.capitalize(), suggested_object_id=n
            )

    async def neu_laden(_self, entry_id):
        assert entry_id == konto.entry_id
        t.geladen += 1
        if t.klappt:
            laden()
        else:
            konto.mock_state(hass, ConfigEntryState.SETUP_RETRY)
        return t.klappt

    t.da = lambda: sorted(e.name or e.original_name for e in er.async_entries_for_config_entry(register, konto.entry_id))
    laden()
    with (
        patch("homeassistant.config_entries.ConfigEntries.async_reload", neu_laden),
        patch("custom_components.kiraportal.google_listen._uebersicht", uebersicht),
        patch("custom_components.kiraportal.google_listen._jetzt", lambda: hass.zeit),
    ):
        yield t
    konto.mock_state(hass, ConfigEntryState.NOT_LOADED)  # sonst will Home Assistant beim Beenden das echte Google Tasks entladen


async def test_neu_umbenannt_geloescht(hass, tasks) -> None:
    await warten(hass, 5)
    assert tasks.geladen == 0
    tasks.google = {"a": "Aufgaben", "b": "Einkaufszettel", "c": "Lernen"}
    await warten(hass, 4)
    assert tasks.geladen == 1
    assert "Lernen" in tasks.da()
    del tasks.google["a"]
    await warten(hass, 4)
    assert tasks.geladen == 2
    assert tasks.da() == ["Einkaufszettel", "Lernen"]


async def test_stoerung_loescht_nichts(hass, tasks) -> None:
    for fehler in (TimeoutError(), AttributeError("umgebaut")):
        tasks.fehler = fehler
        await warten(hass, 4)
    tasks.fehler = None
    vorher, tasks.google = tasks.google, {}
    await warten(hass, 4)
    assert (tasks.geladen, tasks.da()) == (0, ["Einkaufszettel", "Meine aufgaben"])
    # Neuladen klappt nicht: nichts entfernen
    tasks.google, tasks.klappt = {"b": vorher["b"]}, False
    await warten(hass, 4)
    assert (tasks.geladen, tasks.da()) == (1, ["Einkaufszettel", "Meine aufgaben"])


async def test_alte_reste(hass, tasks) -> None:
    """Listen, die schon vor dieser Version gelöscht wurden."""
    er.async_get(hass).async_get_or_create("todo", "google_tasks", f"{tasks.konto.entry_id}-x", config_entry=tasks.konto, original_name="Alt")
    er.async_get(hass).async_get_or_create("todo", "google_tasks", "anderes-konto", original_name="Fremd")
    await warten(hass, 3)
    assert tasks.geladen == 0
    assert tasks.da() == ["Einkaufszettel", "Meine Aufgaben"]
    assert er.async_get(hass).async_get_entity_id("todo", "google_tasks", "anderes-konto")


async def test_namen_wie_in_google(hass, tasks) -> None:
    register = er.async_get(hass)
    tasks.google["c"] = "Basteln/Programmieren/Software"
    await warten(hass, 4)
    assert tasks.da() == ["Basteln/Programmieren/Software", "Einkaufszettel", "Meine Aufgaben"]
    # in Google umbenannt
    tasks.google["c"] = "Basteln und Löten"
    await warten(hass, 4)
    assert tasks.da() == ["Basteln und Löten", "Einkaufszettel", "Meine Aufgaben"]
    # selbst vergebener Name bleibt
    i = register.async_get_entity_id("todo", "google_tasks", f"{tasks.konto.entry_id}-c")
    register.async_update_entity(i, name="Werkstatt")
    tasks.google["c"] = "Basteln"
    await warten(hass, 4)
    assert "Werkstatt" in tasks.da()


async def test_nur_geaenderte_listen_lesen(hass, tasks) -> None:
    await warten(hass)
    assert sorted(tasks.gelesen) == ["a", "b"]
    tasks.gelesen.clear()
    for _ in range(5):
        await sekunden(hass, 6)
    assert tasks.gelesen == []
    tasks.stand["a"] = "neu"
    await sekunden(hass, 6)
    await sekunden(hass, 6)
    assert tasks.gelesen == ["a"]
    await warten(hass, 2)
    assert sorted(tasks.gelesen) == ["a", "a", "b"]  # ab und zu alles, falls Google eine Änderung nicht meldet


async def test_neuladen_ohne_erfolg_nicht_dauernd(hass, tasks) -> None:
    await warten(hass)
    tasks.google["c"] = "Neu"
    with patch("homeassistant.config_entries.ConfigEntries.async_reload", return_value=True) as laden:
        for _ in range(5):
            await sekunden(hass, 6)
    assert laden.call_count == 1


async def test_uebersicht(hass, aioclient_mock) -> None:
    aioclient_mock.get(_ADRESSE, json={"items": [{"id": "a", "title": "A"}]})

    async def token():
        return "geheim"

    assert await _uebersicht(hass, SimpleNamespace(async_get_access_token=token)) == [{"id": "a", "title": "A"}]
    assert aioclient_mock.mock_calls[0][3] == {"Authorization": "Bearer geheim"}
