"""KiraPortal: eigene Webseite mit Home-Assistant-Anmeldung, die nur freigegebene Seiten zeigt.

Diese Datei ist nur die Hülle. Sie bleibt bis zum nächsten Neustart von Home Assistant im Speicher, deshalb steht hier so wenig wie
möglich. Alles andere hängt an einbau.py: Liegt eine neue Version auf der Platte, tauscht wechsel() es im laufenden Betrieb aus.
Ein Neustart ist nur nötig, wenn sich die Hülle selbst ändert (HUELLE) oder im Manifest mehr als die Versionsnummer.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import datetime, timedelta
import hashlib
import importlib
import json
import logging
from pathlib import Path
import sys
from types import ModuleType
from typing import Any

from aiohttp import web
from homeassistant.components import persistent_notification
from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.loader import async_get_integration

DOMAIN = "kiraportal"
HUELLE = ("__init__.py", "config_flow.py", "todo.py")
_ORDNER = Path(__file__).parent
_PLATTFORMEN = (Platform.TODO,)
_TAKT = timedelta(seconds=15)
_LOGGER = logging.getLogger(__name__)


def _manifest() -> dict[str, Any]:
    return json.loads((_ORDNER / "manifest.json").read_text("utf-8"))


def _kennung() -> str:
    """Alles, was nur ein Neustart von Home Assistant übernimmt."""
    m = {k: v for k, v in _manifest().items() if k != "version"}
    return hashlib.sha256(b"".join((_ORDNER / d).read_bytes() for d in HUELLE) + json.dumps(m, sort_keys=True).encode()).hexdigest()


def _platte(laeuft: str) -> tuple[str, str]:
    """Version auf der Platte und, wenn sie neu ist, der Zustand aller Dateien. Während HACS schreibt, ändert er sich noch."""
    try:
        version = str(_manifest()["version"])
        if version == laeuft:
            return version, ""
        dateien = [(str(p), s.st_size, s.st_mtime_ns) for p in sorted(_ORDNER.rglob("*")) if p.is_file() and p.suffix != ".pyc" for s in (p.stat(),)]
    except (OSError, ValueError, KeyError):
        return "", ""
    return version, hashlib.sha256(repr(dateien).encode()).hexdigest()


def _laden() -> ModuleType:
    return importlib.import_module(".einbau", __package__)


def _innen() -> dict[str, ModuleType]:
    fest = {__name__ + "." + Path(d).stem for d in HUELLE}
    return {n: m for n, m in sys.modules.items() if n.startswith(__name__ + ".") and n not in fest}


def _einsetzen(module: dict[str, ModuleType]) -> None:
    """Genau diese Module gelten lassen. „from . import x“ sieht zuerst am Paket nach, deshalb auch dort."""
    for n in _innen():
        del sys.modules[n]
        vars(sys.modules[__name__]).pop(n.rpartition(".")[2], None)
    for n, m in module.items():
        sys.modules[n] = m
        setattr(sys.modules[__name__], n.rpartition(".")[2], m)


def _tauschen() -> tuple[ModuleType, dict[str, ModuleType]]:
    """Den Code neu von der Platte laden. Klappt das nicht, bleibt alles beim Alten. Liefert auch die alten Module."""
    alt = _innen()
    _einsetzen({})
    importlib.invalidate_caches()
    try:
        return _laden(), alt
    except BaseException:
        _einsetzen(alt)
        raise


# Adressen lassen sich nicht wieder abmelden. Die beiden hier reichen deshalb an den gerade geladenen Code weiter
class _Dateien(HomeAssistantView):
    """Oberfläche für Home Assistant: panel.js und die Karten. Welche Dateien es gibt, sagt einbau.py."""

    url = "/kiraportal_app/{datei}"
    name = "kiraportal:dateien"
    requires_auth = False  # Skripte lädt der Browser ohne Anmeldung

    def __init__(self, daten: dict[str, Any]) -> None:
        self._daten = daten

    async def get(self, _r: web.Request, datei: str) -> web.StreamResponse:
        if not (pfad := self._daten["einbau"].DATEIEN.get(datei)):
            return web.Response(status=404)
        return web.FileResponse(_ORDNER / pfad, headers={"Cache-Control": "no-cache"})


class _DynDns(HomeAssistantView):

    url = "/api/kiraportal/dyndns"
    name = "api:kiraportal:dyndns"
    requires_auth = False  # geprüft wird in dyndns.py

    def __init__(self, daten: dict[str, Any]) -> None:
        self._daten = daten

    async def get(self, r: web.Request) -> web.Response:
        return await self._daten["dyndns"].get(r)


class Wechsel:
    """Sieht nach, ob eine neue Version auf der Platte liegt, und übernimmt sie ohne Neustart von Home Assistant."""

    def __init__(self, hass: HomeAssistant, daten: dict[str, Any], kennung: str) -> None:
        self.hass, self.daten, self._kennung = hass, daten, kennung
        self._gesehen = self._erledigt = ""
        self._arbeitet = False
        self._hinweise = 0
        self.stopp: Callable[[], None] = async_track_time_interval(hass, self.pruefen, _TAKT, name="KiraPortal Update", cancel_on_shutdown=True)

    async def pruefen(self, _jetzt: datetime | None = None) -> None:
        if self._arbeitet:
            return
        self._arbeitet = True
        try:
            await self._pruefen()
        finally:
            self._arbeitet = False

    async def _pruefen(self) -> None:
        if self._hinweise:
            self._hinweise -= 1
            self._hinweis_weg()
        version, stand = await self.hass.async_add_executor_job(_platte, self.daten["version"])
        if not stand:
            self._gesehen = self.daten["wartet"] = ""
            return
        if stand == self._erledigt:
            return
        if stand != self._gesehen:  # erst wenn sich zwischen zwei Blicken nichts mehr ändert, ist alles geschrieben
            self._gesehen = stand
            return
        if await self.hass.async_add_executor_job(_kennung) != self._kennung:
            self._erledigt = stand
            self.daten["wartet"] = f"Version {version} braucht einmal einen Neustart von Home Assistant."
            _LOGGER.info(self.daten["wartet"])
            return
        eintraege = self.hass.config_entries.async_entries(DOMAIN)
        if any(e.state is ConfigEntryState.LOADED and (grund := self.daten["einbau"].beschaeftigt(e)) for e in eintraege):
            self.daten["wartet"] = f"Version {version} wird übernommen, sobald {grund}."
            return
        self._erledigt = stand
        await self._wechseln(version, [e for e in eintraege if e.state in (ConfigEntryState.LOADED, ConfigEntryState.SETUP_ERROR)])

    async def _wechseln(self, version: str, eintraege: list[ConfigEntry]) -> None:
        vorher, fehler = self.daten["version"], ""
        try:
            _, alt = await self.hass.async_add_import_executor_job(_tauschen)
        except Exception as err:  # noqa: BLE001 - was auch immer am neuen Code nicht stimmt: der alte läuft weiter
            fehler = f"{type(err).__name__}: {err}"
        else:
            self.daten["version"] = version
            if not await self._neu_laden(eintraege):
                fehler = "Der Start ist gescheitert, siehe Protokoll."
                self.daten["version"] = vorher
                await self.hass.async_add_import_executor_job(_einsetzen, alt)
                await self._neu_laden(eintraege)
        if fehler:
            self.daten["wartet"] = f"Version {version} ließ sich nicht übernehmen, {vorher} läuft weiter. {fehler}"
            _LOGGER.error(self.daten["wartet"])
            persistent_notification.async_create(self.hass, self.daten["wartet"], "KiraPortal", "kiraportal_wechsel")
            return
        self.daten["wartet"] = ""
        persistent_notification.async_dismiss(self.hass, "kiraportal_wechsel")
        # Home Assistant merkt sich das Manifest vom Start, sonst stünde bei der Integration weiter die alte Nummer
        integration = await async_get_integration(self.hass, DOMAIN)
        integration.manifest["version"] = version
        vars(integration).pop("manifest_json_fragment", None)
        self._hinweise = 20  # HACS meldet manchmal erst etwas später
        self._hinweis_weg()
        _LOGGER.info("KiraPortal %s ist ohne Neustart übernommen", version)

    async def _neu_laden(self, eintraege: list[ConfigEntry]) -> bool:
        try:
            for e in eintraege:
                await self.hass.config_entries.async_reload(e.entry_id)
        except Exception:
            _LOGGER.exception("KiraPortal lässt sich nicht neu laden")
            return False
        return all(e.state is ConfigEntryState.LOADED for e in eintraege)

    def _hinweis_weg(self) -> None:
        """HACS bittet nach jedem Update um einen Neustart. Für KiraPortal stimmt das hier nicht mehr."""
        for (gebiet, i), h in list(ir.async_get(self.hass).issues.items()):
            if gebiet == "hacs" and h.issue_domain == DOMAIN and i.startswith("restart_required"):
                ir.async_delete_issue(self.hass, gebiet, i)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    daten = hass.data.setdefault(DOMAIN, {})
    if "wechsel" not in daten:
        daten |= {"version": str((await async_get_integration(hass, DOMAIN)).version), "wartet": ""}
        daten["wechsel"] = Wechsel(hass, daten, await hass.async_add_executor_job(_kennung))
        hass.http.register_view(_DynDns(daten))
        hass.http.register_view(_Dateien(daten))
    daten["einbau"] = einbau = await hass.async_add_import_executor_job(_laden)
    await einbau.einrichten(hass, entry, daten)
    await hass.config_entries.async_forward_entry_setups(entry, _PLATTFORMEN)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, _PLATTFORMEN):
        return False
    await hass.data[DOMAIN]["einbau"].abbauen(hass, entry)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await (await hass.async_add_import_executor_job(_laden)).entfernen(hass)
