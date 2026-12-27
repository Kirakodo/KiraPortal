"""Neue, umbenannte und gelöschte Listen aus Google Tasks von selbst übernehmen.

Home Assistant fragt nur beim Laden der Integration, welche Listen es gibt. Hier wird regelmäßig nachgesehen und die
Integration neu geladen, wenn sich daran etwas geändert hat. Einträge gelöschter Listen bleiben sonst für immer stehen.
Außerdem schreibt Home Assistant alles nach dem ersten Buchstaben klein. Hier bekommen die Listen den Namen wie in Google.
In Google selbst ändert sich dadurch nichts.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval

from .const import DOMAIN, KiraPortalEntry

_LOGGER = logging.getLogger(__name__)
_TAKT = timedelta(minutes=2)


class GoogleListen:
    def __init__(self, hass: HomeAssistant, tor: asyncio.Lock) -> None:
        self._hass = hass
        self._tor = tor  # während des Neuladens darf der Abgleich nichts schreiben, es ginge verloren
        self._gemeldet = False
        self._arbeitet = False

    def starten(self, entry: KiraPortalEntry) -> None:
        entry.async_on_unload(async_track_time_interval(self._hass, self.pruefen, _TAKT, cancel_on_shutdown=True))

    async def pruefen(self, _jetzt: datetime | None = None) -> None:
        if self._arbeitet:
            return
        self._arbeitet = True
        try:
            for konto in self._hass.config_entries.async_loaded_entries("google_tasks"):
                await self._konto(konto)
            self._gemeldet = False
        except Exception as err:  # noqa: BLE001 - fremde Integration: ohne Netz oder nach einem Umbau dort eben ohne diese Hilfe
            if not self._gemeldet:
                _LOGGER.warning("Google Tasks: Die Übersicht der Listen ließ sich nicht holen. %s", err)
            self._gemeldet = True
        finally:
            self._arbeitet = False

    async def _konto(self, konto: ConfigEntry) -> None:
        if not (bekannt := {k.task_list_id: k.task_list_title for k in konto.runtime_data}):
            return
        async with asyncio.timeout(30):
            listen = {e["id"]: e["title"] for e in await konto.runtime_data[0].api.list_task_lists()}
        if not listen:  # eine Liste hat jedes Konto. Leer heißt also Störung
            return
        if listen != bekannt:
            _LOGGER.info("Google Tasks: Listen haben sich geändert, die Integration wird neu geladen")
            async with self._tor:
                await self._hass.config_entries.async_reload(konto.entry_id)
        if konto.state is not ConfigEntryState.LOADED:
            return
        gibt_es = {k.task_list_id: k.task_list_title for k in konto.runtime_data} | listen
        namen = {f"{konto.entry_id}-{i}": " ".join(titel.split()) for i, titel in gibt_es.items()}
        register = er.async_get(self._hass)
        for e in er.async_entries_for_config_entry(register, konto.entry_id):
            if e.domain != "todo":
                continue
            if e.unique_id not in namen:
                _LOGGER.info("Google Tasks: %s gibt es in Google nicht mehr und wird entfernt", e.entity_id)
                register.async_remove(e.entity_id)
                continue
            name, unser = namen[e.unique_id], e.options.get(DOMAIN, {}).get("titel")
            if name and name != (e.name or e.original_name) and e.name in (None, unser):  # einen selbst vergebenen Namen lassen
                register.async_update_entity(e.entity_id, name=name)
                register.async_update_entity_options(e.entity_id, DOMAIN, {"titel": name})
