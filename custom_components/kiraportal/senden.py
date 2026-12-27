"""Ein Bild oder eine Animation per Bluetooth an den Lichtvorhang senden. Der Dienst meldet erst Erfolg, wenn der Vorhang den Start quittiert hat."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
import json
import logging
from pathlib import Path
import re
import time
from typing import Any

from homeassistant.core import HomeAssistant, ServiceCall, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_call_later
import voluptuous as vol

from . import govee_ble
from .const import DOMAIN, VorhangFehler
from .designs import ORDNER as DESIGNS
from .entwuerfe import ORDNER as ENTWUERFE

_LOGGER = logging.getLogger(__name__)
DIENST = "vorhang_senden"
ADRESSE = ("govee", "bluetooth.json")  # {"links": "…"}: der linke Vorhang reicht das Bild an den rechten weiter
_HALTEN = 20  # Sekunden bis zum Trennen. Solange die Verbindung steht, kommt die Govee-App nicht heran
_ABSTAND = 3.0  # Sekunden zwischen zwei Sendungen, sonst quittiert der Vorhang und zeigt trotzdem nichts Neues
_VERBINDEN, _SENDEN = 20, 18  # höchstens so viele Sekunden
_FRISCH = 20  # Sekunden vor einer Reihe neu verbinden, denn alte Verbindungen reißen eher ab
_NEU, _BILD = 12, 2.5  # höchstens so viele Sekunden in einer Reihe: neu verbinden, ein Bild senden
_VORAUS = 45
_MAC = re.compile(r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}")

_FELDER = vol.All(
    vol.Schema({
        vol.Exclusive("design", "was"): vol.All(vol.Coerce(str), vol.Match(r"^[0-9]{4,6}\Z")),
        vol.Exclusive("entwurf", "was"): vol.All(str, vol.Match(r"^[0-9a-f]{12}\Z")),
        vol.Optional("start"): vol.All(vol.Coerce(float), vol.Range(min=0)),
    }),
    cv.has_at_least_one_key("design", "entwurf"),
)


class _Leitung:
    """Bestellt die Meldungen des Vorhangs nur einmal je Verbindung. Das spart bei jedem Bild einer Reihe Zeit."""

    def __init__(self, client: Any) -> None:
        self._client = client
        self._melden: Callable[[Any, Any], None] | None = None

    async def oeffnen(self) -> None:
        await self._client.start_notify(govee_ble.MELDUNGEN, lambda q, d: self._melden(q, d) if self._melden else None)

    async def schliessen(self) -> None:
        async with asyncio.timeout(3):
            await self._client.stop_notify(govee_ble.MELDUNGEN)

    async def start_notify(self, _uuid: str, melden: Callable[[Any, Any], None]) -> None:
        self._melden = melden

    async def stop_notify(self, _uuid: str) -> None:
        self._melden = None

    async def write_gatt_char(self, uuid: str, paket: bytes, response: bool) -> None:
        await self._client.write_gatt_char(uuid, paket, response=response)


class Sender:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._sperre = asyncio.Lock()
        self._client: Any = None
        self._trennen_ab: Callable[[], None] | None = None
        self._zuletzt = 0.0
        # Läuft auf dem Vorhang eine Animation von uns, begänne die nächste mittendrin. Nach einem Standbild fängt sie vorn an
        self._film = True

    @property
    def sendet(self) -> bool:
        return self._sperre.locked()

    def anmelden(self) -> None:
        self.hass.services.async_register(DOMAIN, DIENST, self._dienst, schema=_FELDER)

    async def stoppen(self) -> None:
        self.hass.services.async_remove(DOMAIN, DIENST)
        async with self._sperre:
            await self._trennen()

    async def _dienst(self, ruf: ServiceCall) -> None:
        start = ruf.data.get("start")
        if start is not None and start - time.time() > _VORAUS:
            raise VorhangFehler(f"Der Start darf höchstens {_VORAUS} Sekunden in der Zukunft liegen.")
        teile = (*DESIGNS, f"{ruf.data['design']}.json") if "design" in ruf.data else (ENTWUERFE, f"{ruf.data['entwurf']}.json")
        adresse, pakete, vorab = await self.hass.async_add_executor_job(self._vorbereiten, Path(self.hass.config.path(*teile)))
        async with self._sperre:
            self._halten(None)
            try:
                await self._senden(adresse, pakete, vorab, start)
            finally:
                self._zuletzt = time.monotonic()
                self._halten(_HALTEN)

    async def reihe(self, plan: list[tuple[float, float, dict[str, Any]]]) -> None:
        """Bilder über eine offene Verbindung zeigen, jedes zu seiner Unixzeit: (soll, spätestens, Bild).

        Es zählt immer die Uhr: Reißt die Verbindung ab, entfallen die Bilder, deren Zeit inzwischen vorbei ist.
        """
        jetzt = int(time.time() * 1000)
        adresse = await self.hass.async_add_executor_job(self._adresse)
        fertig = await self.hass.async_add_executor_job(
            lambda: [(soll, ende, len(d["bilder"]) > 1, govee_ble.pakete(d, jetzt + i)) for i, (soll, ende, d) in enumerate(plan)]
        )
        while (rest := fertig[0][0] - _FRISCH - time.time()) > 0:  # noqa: ASYNC110 - die Uhr kann gestellt werden
            await asyncio.sleep(min(rest, 5))
        async with self._sperre:
            await self._trennen()
            try:
                await self._reihe(adresse, fertig)
            except BaseException:  # auch beim Abbrechen: die Meldungen sind noch bestellt
                await self._trennen()
                raise
            finally:
                self._zuletzt = time.monotonic()
                self._halten(_HALTEN)

    async def _reihe(self, adresse: str, plan: list[tuple[float, float, bool, Any]]) -> None:
        leitung: _Leitung | None = None
        fehler: Exception | None = None
        gezeigt = 0
        for soll, ende, film, pakete in plan:
            while time.time() < ende:
                try:
                    if leitung is None or not self._client or not self._client.is_connected:
                        await self._trennen()
                        async with asyncio.timeout(_NEU):
                            self._client = await self._verbinden(adresse, 1)
                            leitung = _Leitung(self._client)
                            await leitung.oeffnen()
                    async with asyncio.timeout(max(0.0, soll - time.time()) + (_SENDEN if film else _BILD)):
                        await govee_ble.sende(leitung, pakete, soll)
                    self._film = film
                    gezeigt += 1
                    break
                except Exception as err:  # noqa: BLE001 - bleak meldet je nach Adapter Verschiedenes
                    _LOGGER.debug("Reihe unterbrochen: %r", err)
                    fehler, leitung = err, None
                    await self._trennen()
                    await asyncio.sleep(0.3)
        if leitung:  # die nächste Sendung bestellt die Meldungen selbst
            try:
                await leitung.schliessen()
            except Exception:  # noqa: BLE001
                await self._trennen()
        if gezeigt < len(plan):
            _LOGGER.warning("Der Vorhang hat %s von %s Bildern gezeigt, zuletzt: %r", gezeigt, len(plan), fehler)
        if not gezeigt:
            raise fehler if isinstance(fehler, VorhangFehler) else VorhangFehler("Der Vorhang hat den Countdown nicht bestätigt.")

    def _adresse(self) -> str:
        try:
            adresse = json.loads(Path(self.hass.config.path(*ADRESSE)).read_text("utf-8"))["links"].upper()
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as err:
            raise VorhangFehler("Die Bluetooth-Adresse des Vorhangs fehlt.") from err
        if not _MAC.fullmatch(adresse):
            raise VorhangFehler("Die Bluetooth-Adresse des Vorhangs ist ungültig.")
        return adresse

    def _vorbereiten(self, datei: Path) -> tuple[str, Any, Any]:
        """Adresse, Pakete und bei einer Animation die Pakete des Standbilds davor."""
        adresse = self._adresse()
        try:
            d = json.loads(datei.read_text("utf-8"))
            b, n = d["bilder"], govee_ble.MAX_BILDER
            if len(b) > n and all("rgb" in x for x in b):  # Entwurf von früher: gleichmäßig ausdünnen, sonst bliebe der Vorhang dunkel
                d["bilder"] = [{**b[i * len(b) // n], "ms": min(5000, sum(x["ms"] for x in b) // n)} for i in range(n)]
            film = len(b) > 1 or "roh" in b[0]
            return adresse, govee_ble.pakete(d), govee_ble.pakete(govee_ble.standbild(d)) if film else None
        except FileNotFoundError as err:
            raise VorhangFehler("Dieses Bild gibt es nicht mehr.") from err
        except (OSError, ValueError, KeyError, TypeError, IndexError) as err:
            raise VorhangFehler("Dieses Bild lässt sich nicht senden.") from err

    async def _abstand(self) -> None:
        if (rest := self._zuletzt + _ABSTAND - time.monotonic()) > 0:
            await asyncio.sleep(rest)

    async def _senden(self, adresse: str, pakete: Any, vorab: Any, start: float | None) -> None:
        await self._abstand()
        for versuch in (1, 2):
            if self._client is None or not self._client.is_connected:
                try:
                    async with asyncio.timeout(_VERBINDEN):
                        self._client = await self._verbinden(adresse)
                except VorhangFehler:
                    raise
                except Exception as err:  # bleak meldet je nach Adapter Verschiedenes
                    _LOGGER.warning("Keine Bluetooth-Verbindung zum Vorhang: %r", err)
                    raise VorhangFehler("Der Vorhang nimmt gerade keine Verbindung an. Falls die Govee-App offen ist, bitte schließen.") from err
            try:
                if vorab and self._film:
                    async with asyncio.timeout(_SENDEN):
                        await govee_ble.sende(self._client, vorab, None)
                    self._film, self._zuletzt = False, time.monotonic()
                    await self._abstand()
                warten = max(0.0, start - time.time()) if start is not None else 0.0
                async with asyncio.timeout(_SENDEN + warten):
                    await govee_ble.sende(self._client, pakete, start)
                self._film = bool(vorab)
                return
            except Exception as err:
                await self._trennen()
                if versuch == 2 or (start is not None and start < time.time()):
                    _LOGGER.warning("Der Vorhang hat das Bild nicht bestätigt: %r", err)
                    raise VorhangFehler("Der Vorhang hat das Bild nicht bestätigt.") from err
                _LOGGER.debug("Senden wird wiederholt: %r", err)

    async def _verbinden(self, adresse: str, versuche: int = 3) -> Any:
        """Erst hier laden: Ohne Bluetooth in Home Assistant fehlen die Pakete, das Portal läuft trotzdem."""
        if "bluetooth" not in self.hass.config.components:
            raise VorhangFehler("In Home Assistant ist Bluetooth nicht eingerichtet.")
        from bleak_retry_connector import BleakClientWithServiceCache, establish_connection  # noqa: PLC0415
        from homeassistant.components import bluetooth  # noqa: PLC0415

        if (geraet := bluetooth.async_ble_device_from_address(self.hass, adresse, connectable=True)) is None:
            # Ein verbundener Vorhang meldet sich nicht mehr, von außer Reichweite ist das nicht zu unterscheiden
            raise VorhangFehler("Der Vorhang ist per Bluetooth nicht zu finden. Falls die Govee-App offen ist, bitte schließen.")
        return await establish_connection(BleakClientWithServiceCache, geraet, "Lichtvorhang", max_attempts=versuche)

    @callback
    def _halten(self, sek: float | None) -> None:
        if self._trennen_ab:
            self._trennen_ab()
        self._trennen_ab = async_call_later(self.hass, sek, self._ablaufen) if sek and self._client else None

    async def _ablaufen(self, _jetzt: Any) -> None:
        self._trennen_ab = None
        if not self._sperre.locked():  # sonst wird gerade wieder gesendet
            async with self._sperre:
                await self._trennen()

    async def _trennen(self) -> None:
        self._halten(None)
        client, self._client = self._client, None
        if client:
            try:
                async with asyncio.timeout(5):
                    await client.disconnect()
            except Exception as err:
                _LOGGER.debug("Trennen: %r", err)
