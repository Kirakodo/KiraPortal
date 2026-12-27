"""Einkaufszettel in Google Tasks und Einkaufsliste in Grocy bleiben gleich."""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import patch

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_component import DATA_INSTANCES
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry, MockEntityPlatform, async_fire_time_changed

from .test_einkaufsliste import grocy, lesen, tun  # noqa: F401

ZETTEL = "todo.einkaufszettel"
OFFEN, FERTIG = TodoItemStatus.NEEDS_ACTION, TodoItemStatus.COMPLETED


class Google(TodoListEntity):
    _attr_supported_features = TodoListEntityFeature.CREATE_TODO_ITEM | TodoListEntityFeature.UPDATE_TODO_ITEM | TodoListEntityFeature.DELETE_TODO_ITEM
    _attr_should_poll = False

    def __init__(self, name: str) -> None:
        self._attr_name = name
        self._attr_unique_id = name
        self.d: dict[str, TodoItem] = {}
        self.n = 0
        self.kaputt = self.verschluckt = False
        self.angelegt = 0

    @property
    def todo_items(self):
        return list(self.d.values())

    def neu(self, text, status=OFFEN) -> str:
        self.n += 1
        self.d[f"t{self.n}"] = TodoItem(uid=f"t{self.n}", summary=text, status=status)
        return f"t{self.n}"

    async def async_create_todo_item(self, item) -> None:
        if self.kaputt:
            raise HomeAssistantError("Google will nicht")
        self.angelegt += 1
        if not self.verschluckt:
            self.neu(item.summary)

    async def async_update_todo_item(self, item) -> None:
        self.d[item.uid] = item

    async def async_delete_todo_items(self, uids) -> None:
        for u in uids:
            del self.d[u]

    def stand(self) -> list[tuple[str, bool]]:
        return [(i.summary, i.status == FERTIG) for i in self.d.values()]


@pytest.fixture
async def google(hass, grocy):  # noqa: F811
    konto = MockConfigEntry(domain="google_tasks")
    konto.add_to_hass(hass)
    plattform = MockEntityPlatform(hass, domain="todo", platform_name="google_tasks")
    plattform.config_entry = konto
    zettel, andere = Google("Einkaufszettel"), Google("Meine aufgaben")
    andere.neu("Steuer")
    await plattform.async_add_entities([zettel, andere])
    hass.data[DATA_INSTANCES]["todo"]._entities.update({e.entity_id: e for e in (zettel, andere)})
    zettel.andere = andere
    yield zettel
    assert andere.stand() == [("Steuer", False)]


async def warten(hass, mal: int = 1) -> None:
    for _ in range(mal):
        hass.zeit = getattr(hass, "zeit", dt_util.utcnow()) + timedelta(seconds=61)
        async_fire_time_changed(hass, hass.zeit)
        await hass.async_block_till_done(wait_background_tasks=True)


async def test_erster_abgleich(hass, grocy, google) -> None:  # noqa: F811
    google.neu("brot")
    google.neu("2 Milch")
    google.neu("Milch")
    google.neu("Alt", FERTIG)
    await warten(hass)
    assert await lesen(hass) == [("Brot (2 Packungen)", "needs_action"), ("Kerzen", "completed"), ("Milch (2 Packungen)", "needs_action")]
    assert google.stand() == [("Brot (2 Packungen)", False), ("Milch (2 Packungen)", False), ("Alt", True)]
    vorher = grocy["zeit"]
    await warten(hass, 3)
    assert grocy["zeit"] == vorher
    assert google.angelegt == 0


async def test_aus_grocy(hass, grocy, google) -> None:  # noqa: F811
    await warten(hass)
    assert google.stand() == [("Brot (2 Packungen)", False)]
    await tun(hass, "add_item", item="Milch")
    await tun(hass, "update_item", item="Brot (2 Packungen)", status="completed")
    await hass.async_block_till_done(wait_background_tasks=True)
    await warten(hass)
    assert google.stand() == [("Brot (2 Packungen)", True), ("Milch", False)]
    await tun(hass, "update_item", item="Brot (2 Packungen)", rename="Brot", status="needs_action")
    await tun(hass, "remove_item", item="Milch")
    await warten(hass)
    assert google.stand() == [("Brot", False)]
    # abgehakt und eingeräumt
    await tun(hass, "update_item", item="Brot", status="completed")
    await warten(hass)
    await tun(hass, "remove_item", item="Brot")
    await warten(hass, 3)
    assert google.stand() == []


async def test_aus_google(hass, grocy, google) -> None:  # noqa: F811
    await warten(hass)
    google.neu("Birnen")
    await warten(hass)
    assert ("Birnen", "needs_action") in await lesen(hass)
    google.d["t2"] = TodoItem(uid="t2", summary="Äpfel", status=FERTIG)
    await warten(hass)
    assert ("Äpfel", "completed") in await lesen(hass)
    # Abgehaktes in Google löschen lässt Grocy in Ruhe, dort wird es noch eingeräumt
    del google.d["t2"]
    await warten(hass, 3)
    assert ("Äpfel", "completed") in await lesen(hass)
    # Offenes löschen gilt, aber erst beim zweiten Mal
    del google.d["t1"]
    await warten(hass)
    assert ("Brot (2 Packungen)", "needs_action") in await lesen(hass)
    await warten(hass)
    assert await lesen(hass) == [("Kerzen", "completed"), ("Äpfel", "completed")]
    assert google.stand() == []
    # Und noch einmal: der abgehakte Eintrag wird wieder offen
    google.neu("äpfel")
    await warten(hass)
    assert await lesen(hass) == [("Kerzen", "completed"), ("Äpfel", "needs_action")]
    assert google.stand() == [("Äpfel", False)]


async def test_beide_geaendert(hass, grocy, google) -> None:  # noqa: F811
    await warten(hass)
    grocy["shopping_list"][0]["amount"] = 3
    grocy["zeit"] += 1
    google.d["t1"] = TodoItem(uid="t1", summary="Toast", status=FERTIG)
    await warten(hass)
    assert google.stand() == [("Brot (3 Packungen)", True)]
    assert (await lesen(hass))[0] == ("Brot (3 Packungen)", "completed")
    # in Grocy weg, in Google zugleich wieder geöffnet: bleibt erhalten
    grocy["shopping_list"].pop(0)
    grocy["zeit"] += 1
    google.d["t1"] = TodoItem(uid="t1", summary="Brot (3 Packungen)", status=OFFEN)
    await warten(hass)
    assert ("Brot (3 Packungen)", "needs_action") in await lesen(hass)
    assert google.stand() == [("Brot (3 Packungen)", False)]


async def test_alles_weg_und_stoerungen(hass, grocy, google) -> None:  # noqa: F811
    await tun(hass, "add_item", item="Milch")
    await tun(hass, "add_item", item="Tee")
    await warten(hass)
    assert len(google.d) == 3
    google.d.clear()
    await warten(hass, 2)
    assert len([1 for _, s in await lesen(hass) if s == "needs_action"]) == 3
    assert sorted(google.stand()) == [("Brot (2 Packungen)", False), ("Milch", False), ("Tee", False)]
    # Google aus: nichts geht verloren
    d, google.d = google.d, {}
    google._attr_available = False
    google.async_write_ha_state()
    await warten(hass, 4)
    google.d = d
    google._attr_available = True
    google.async_write_ha_state()
    # Grocy aus: Google bleibt, wie es ist
    grocy["aus"] = True
    await warten(hass, 3)
    assert len(google.d) == 3
    grocy["aus"] = False
    await warten(hass, 2)
    assert len(google.d) == 3
    # Anlegen schlägt fehl oder taucht nicht auf: nicht jede Minute noch einer
    google.verschluckt = True
    vorher = google.angelegt
    await tun(hass, "add_item", item="Salz")
    await warten(hass, 4)
    assert google.angelegt == vorher + 1
    google.neu("Salz")  # taucht verspätet auf
    await warten(hass, 2)
    assert [t for t, _ in google.stand()].count("Salz") == 1
    assert [t for t, _ in await lesen(hass)].count("Salz") == 1


async def test_voll_und_neustart(hass, grocy, google) -> None:  # noqa: F811
    await warten(hass)
    del google.d["t1"]
    for i in range(100):
        google.neu(f"Alt {i}", FERTIG)
    await warten(hass, 3)
    assert ("Brot (2 Packungen)", "needs_action") in await lesen(hass)
    google.d.clear()
    google.neu("Brot (2 Packungen)")
    with patch("custom_components.kiraportal.abgleich.monotonic", return_value=0):
        assert await hass.config_entries.async_reload(grocy["entry"].entry_id)
        await hass.async_block_till_done()
        await warten(hass, 3)
    assert google.stand() == [("Brot (2 Packungen)", False)]
    assert ("Brot (2 Packungen)", "needs_action") in await lesen(hass)


async def test_aenderung_im_portal_kommt_sofort(hass, grocy, google) -> None:  # noqa: F811
    """Portal und Bestandsliste schreiben direkt in Grocy. Das wartet nicht auf die nächste Abfrage."""
    await warten(hass)
    bestand = grocy["entry"].runtime_data.bestand
    await bestand._ruf(None, "objects/shopping_list", {"product_id": 1, "amount": 1, "shopping_list_id": 1})
    await hass.async_block_till_done(wait_background_tasks=True)
    async_fire_time_changed(hass, hass.zeit + timedelta(seconds=2))
    await hass.async_block_till_done(wait_background_tasks=True)
    assert ("Milch", False) in google.stand()


async def test_loeschen_braucht_zwei_blicke_nach_google(hass, grocy, google) -> None:  # noqa: F811
    """Änderungen aus Grocy zählen nicht als zweiter Blick, dabei wird Google nicht neu gelesen."""
    await warten(hass)
    del google.d["t1"]
    await warten(hass)
    await tun(hass, "add_item", item="Milch")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert ("Brot (2 Packungen)", "needs_action") in await lesen(hass)
    await warten(hass)
    assert ("Brot (2 Packungen)", "needs_action") not in await lesen(hass)


async def test_in_google_geloescht_und_gleich_wieder_eingetragen(hass, grocy, google) -> None:  # noqa: F811
    await warten(hass)
    del google.d["t1"]
    google.neu("Brot")
    await warten(hass, 4)
    assert ("Brot (2 Packungen)", "needs_action") in await lesen(hass)
    assert google.stand() == [("Brot (2 Packungen)", False)]


async def test_in_grocy_geloeschtes_kommt_nicht_kurz_zurueck(hass, grocy, google) -> None:  # noqa: F811
    await warten(hass)
    await tun(hass, "add_item", item="Milch")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert ("Milch", False) in google.stand()
    alt = dict(google.d)
    await tun(hass, "remove_item", item="Milch")
    await hass.async_block_till_done(wait_background_tasks=True)
    assert google.stand() == [("Brot (2 Packungen)", False)]
    assert "Milch" not in [n for n, _ in await lesen(hass)]
    # Google liefert den gerade gelöschten Eintrag noch einmal mit
    google.d = alt
    await warten(hass)
    assert "Milch" not in [n for n, _ in await lesen(hass)]
