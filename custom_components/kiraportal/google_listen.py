"""Neue, umbenannte und gelöschte Listen aus Google Tasks von selbst übernehmen.

Home Assistant fragt nur beim Laden der Integration, welche Listen es gibt. Hier wird regelmäßig nachgesehen und die
Integration neu geladen, wenn sich daran etwas geändert hat. Einträge gelöschter Listen bleiben sonst für immer stehen.
Außerdem schreibt Home Assistant alles nach dem ersten Buchstaben klein. Hier bekommen die Listen den Namen wie in Google.
In Google selbst ändert sich dadurch nichts.

Auch neue Einträge holt Home Assistant nur alle 30 Minuten. Google meldet Änderungen nicht, also wird oft gefragt, aber
sparsam: Eine einzige kleine Abfrage nennt zu jeder Liste, wann sie zuletzt geändert wurde. Nur solche Listen werden gelesen.
Das sind am Tag rund 17.000 Abfragen plus 720 je Liste. Google erlaubt 50.000.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import datetime, timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.util import dt as dt_util

from .const import DOMAIN, KiraPortalEntry

if TYPE_CHECKING:
    from .abgleich import Abgleich

_LOGGER = logging.getLogger(__name__)
_TAKT = timedelta(seconds=5)
_ALLES = timedelta(minutes=2)  # so oft jede Liste auch ohne gemeldete Änderung
_PAUSE = timedelta(seconds=55)  # nach einem Fehler
_jetzt = dt_util.utcnow
_ADRESSE = "https://tasks.googleapis.com/tasks/v1/users/@me/lists"


async def _uebersicht(hass: HomeAssistant, api: Any) -> list[dict[str, Any]]:
    """Wie list_task_lists() der Integration, aber ohne jedes Mal deren schwere Google-Bibliothek neu aufzubauen."""
    kopf = {"Authorization": f"Bearer {await api.async_get_access_token()}"}
    async with async_get_clientsession(hass).get(_ADRESSE, headers=kopf) as antwort:
        antwort.raise_for_status()
        return (await antwort.json()).get("items", [])


class GoogleListen:
    def __init__(self, hass: HomeAssistant, abgleich: Abgleich) -> None:
        self._hass = hass
        self._abgleich = abgleich
        self._gemeldet = False
        self._arbeitet = False
        self._pause: datetime | None = None
        self._alles: datetime | None = None
        self._stand: dict[str, str] = {}  # Liste: wann in Google zuletzt geändert
        self._geladen: tuple[dict[str, str], datetime] | None = None
        self._hoert: dict[Any, Callable[[], None]] = {}

    def starten(self, entry: KiraPortalEntry) -> None:
        entry.async_on_unload(async_track_time_interval(self._hass, self.pruefen, _TAKT, cancel_on_shutdown=True))
        entry.async_on_unload(lambda: self._hoeren([]))

    def _hoeren(self, koordinatoren: list[Any]) -> None:
        """Dem Einkaufszettel zuhören. Nach jedem Neuladen der Integration ist es ein anderer Koordinator."""
        zettel = [k for k in koordinatoren if self._abgleich.ist_zettel(k.task_list_title)]
        for k in [k for k in self._hoert if k not in zettel]:
            self._hoert.pop(k)()
        for k in zettel:
            if k not in self._hoert:
                self._hoert[k] = k.async_add_listener(self._abgleich.google_neu)

    async def pruefen(self, _: datetime | None = None) -> None:
        jetzt = _jetzt()
        if self._arbeitet or (self._pause and jetzt < self._pause):
            return
        self._arbeitet = True
        try:
            konten = self._hass.config_entries.async_loaded_entries("google_tasks")
            alles = self._alles is None or jetzt >= self._alles
            for konto in konten:
                await self._konto(konto, jetzt, alles)
            if alles:
                self._alles = jetzt + _ALLES
            self._hoeren([k for konto in konten if konto.state is ConfigEntryState.LOADED for k in konto.runtime_data])
            self._gemeldet, self._pause = False, None
        except Exception as err:  # noqa: BLE001 - fremde Integration: ohne Netz oder nach einem Umbau dort eben ohne diese Hilfe
            if not self._gemeldet:
                _LOGGER.warning("Google Tasks: Die Übersicht der Listen ließ sich nicht holen. %s", err or type(err).__name__)
            self._gemeldet, self._pause = True, jetzt + _PAUSE
        finally:
            self._arbeitet = False
        await self._abgleich.nachholen()

    async def _konto(self, konto: ConfigEntry, jetzt: datetime, alles: bool) -> None:
        if not (bekannt := {k.task_list_id: k.task_list_title for k in konto.runtime_data}):
            return
        async with asyncio.timeout(30):
            roh = await _uebersicht(self._hass, konto.runtime_data[0].api)
        listen = {e["id"]: e["title"] for e in roh}
        if not listen:  # eine Liste hat jedes Konto. Leer heißt also Störung
            return
        neu_laden = listen != bekannt
        if neu_laden and self._geladen and self._geladen[0] == listen and jetzt < self._geladen[1]:
            neu_laden = False  # hat eben schon nichts geholfen, nicht alle paar Sekunden neu laden
        stand = {e["id"]: e.get("updated") or "" for e in roh}
        if neu_laden:
            _LOGGER.info("Google Tasks: Listen haben sich geändert, die Integration wird neu geladen")
            self._geladen = listen, jetzt + _ALLES
            async with self._abgleich.tor:  # der Abgleich darf jetzt nichts schreiben, es ginge verloren
                await self._hass.config_entries.async_reload(konto.entry_id)
        else:
            lesen = [
                k
                for k in konto.runtime_data
                if alles
                or stand.get(k.task_list_id) != self._stand.get(k.task_list_id)
                or (self._abgleich.nachsehen and self._abgleich.ist_zettel(k.task_list_title))
            ]
            if lesen:
                async with self._abgleich.tor:
                    await asyncio.gather(*(k.async_refresh() for k in lesen))
            for k in lesen:
                if not k.last_update_success:
                    stand.pop(k.task_list_id, None)  # gleich noch einmal versuchen
        self._stand = {i: s for i, s in self._stand.items() if i not in listen} | stand
        if not (neu_laden or alles):
            return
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
