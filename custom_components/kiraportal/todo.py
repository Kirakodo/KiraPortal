"""Hülle für die Einkaufsliste. Home Assistant behält diese Datei bis zum Neustart, der Inhalt steht deshalb in einkaufsliste.py."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    await hass.data["kiraportal"]["einbau"].einkaufsliste.einrichten(hass, entry, async_add_entities)
