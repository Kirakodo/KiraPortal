"""Eigene Unterseiten aus Bausteinen: Text, Bild, Link, Werte, Karte und Kamera. Nur zum Ansehen, geschaltet wird hier nichts."""

from __future__ import annotations

import asyncio
import base64
import binascii
import logging
from pathlib import Path
import re
import secrets
import shutil
import time
from typing import Any
from urllib.parse import urlsplit

from aiohttp import web
from homeassistant.const import ATTR_LATITUDE, ATTR_LONGITUDE, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.translation import async_translate_state
import voluptuous as vol

_LOGGER = logging.getLogger(__name__)
ORDNER = "kiraportal_bilder"
# Zeichen der Seite. Die Linien dazu stehen in web/portal.js
SYMBOLE = (
    "info", "notiz", "start", "live", "foto", "kamera", "herz", "stern", "auto", "wetter", "familie", "raeume", "kalender", "listen", "grocy", "app",
)
_BILD = re.compile(r"[0-9a-f]{32}")
_BILD_MAX = 2_500_000  # Bytes. Die Verwaltung verkleinert Bilder vorher
_ENTWURF_S = 86400  # so lange bleibt ein Bild liegen, das noch auf keiner Seite steht
_KAMERA_S = 5
_KAMERA_ARTEN = ("image/jpeg", "image/png", "image/webp", "image/gif")


def _ziel(s: str) -> str:
    """Webseite, Telefonnummer oder E-Mail-Adresse."""
    s = s.strip()
    if re.fullmatch(r"tel:\+?[0-9 /()-]{3,30}", s) or re.fullmatch(r"mailto:[^\s?&<>\"]+@[^\s?&<>\"]+", s):
        return s
    t = urlsplit(s)
    if t.scheme != "https" or not t.hostname or t.username is not None:
        raise vol.Invalid("Adresse mit https:// nötig")
    return s


def _entitaeten(muster: str, hoechstens: int) -> vol.All:
    return vol.All([vol.All(str, vol.Length(max=255), vol.Match(rf"^{muster}\.[a-z0-9_]+\Z"))], vol.Length(min=1, max=hoechstens))


_KOPF = {vol.Optional("titel", default=""): vol.All(str, vol.Strip, vol.Length(max=80))}
_ARTEN = {
    "text": {vol.Required("text"): vol.All(str, vol.Strip, vol.Length(min=1, max=5000))},
    "bild": {vol.Required("bild"): vol.All(str, vol.Match(r"^[0-9a-f]{32}\Z"))},
    "link": {vol.Required("url"): vol.All(str, vol.Length(max=500), _ziel)},
    "werte": {vol.Required("werte"): _entitaeten("[a-z0-9_]+", 50)},
    "karte": {vol.Required("orte"): _entitaeten("(person|device_tracker|zone)", 50)},
    "kamera": {vol.Required("kamera"): vol.All(str, vol.Length(max=255), vol.Match(r"^camera\.[a-z0-9_]+\Z"))},
}
_SCHEMA = {a: vol.Schema({vol.Required("art"): a, **_KOPF, **felder}) for a, felder in _ARTEN.items()}


def baustein(b: Any) -> dict[str, Any]:
    if not isinstance(b, dict) or not isinstance(b.get("art"), str) or b["art"] not in _SCHEMA:
        raise vol.Invalid("Baustein unbekannt")
    return _SCHEMA[b["art"]](b)


def neue_id() -> str:
    return "us-" + secrets.token_hex(4)


class Unterseiten:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._ordner = Path(hass.config.path(ORDNER))
        self._kamera: dict[str, tuple[float, bytes, str]] = {}
        self._sperre: dict[str, asyncio.Lock] = {}

    # ----- Bilder
    async def bild_speichern(self, daten: str) -> str:
        """Ein JPEG aus der Verwaltung ablegen. Es liegt nur im eigenen Ordner und ist nur über eine freigegebene Seite zu sehen."""
        try:
            roh = base64.b64decode(daten, validate=True)
        except binascii.Error as err:
            raise ValueError("Das Bild ist beschädigt.") from err
        if not roh.startswith(b"\xff\xd8\xff") or len(roh) > _BILD_MAX:
            raise ValueError("Das Bild ist kein JPEG oder zu groß.")
        i = secrets.token_hex(16)

        def ablegen() -> None:
            self._ordner.mkdir(exist_ok=True)
            (self._ordner / f"{i}.jpg").write_bytes(roh)

        await self.hass.async_add_executor_job(ablegen)
        return i

    async def bild_lesen(self, i: str) -> bytes | None:
        def lesen() -> bytes | None:
            datei = self._ordner / f"{i}.jpg"
            return datei.read_bytes() if datei.is_file() else None

        return await self.hass.async_add_executor_job(lesen) if _BILD.fullmatch(i) else None

    async def aufraeumen(self, seiten: list[dict[str, Any]]) -> None:
        """Eigene Bilder löschen, die auf keiner Seite mehr stehen."""
        da = {b["bild"] for s in seiten for b in s["bausteine"] if b["art"] == "bild"}

        def weg() -> None:
            if not self._ordner.is_dir():
                return
            for datei in self._ordner.glob("*.jpg"):
                if _BILD.fullmatch(datei.stem) and datei.stem not in da and time.time() - datei.stat().st_mtime > _ENTWURF_S:
                    datei.unlink(missing_ok=True)

        await self.hass.async_add_executor_job(weg)

    def alles_loeschen(self) -> None:
        shutil.rmtree(self._ordner, ignore_errors=True)

    # ----- Für das Portal
    def _wert(self, z: State) -> dict[str, Any]:
        out = {"name": z.name, "wert": z.state, "einheit": z.attributes.get("unit_of_measurement") or "", "art": ""}
        if z.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return out | {"wert": "Keine Daten", "einheit": ""}
        art = z.attributes.get("device_class")
        try:
            float(z.state)
        except ValueError:
            pass
        else:
            return out | {"art": "zahl"}
        if art == "timestamp":
            return out | {"art": "zeit"}
        e = er.async_get(self.hass).async_get(z.entity_id)
        out["wert"] = async_translate_state(self.hass, z.state, z.domain, e.platform if e else None, e.translation_key if e else None, art)[:255]
        return out

    def inhalt(self, seite: dict[str, Any]) -> dict[str, Any]:
        out = []
        for nr, b in enumerate(seite["bausteine"]):
            x = {"art": b["art"], "titel": b["titel"], "nr": nr}
            if b["art"] == "werte":
                x["werte"] = [self._wert(z) for i in b["werte"] if (z := self.hass.states.get(i))]
            elif b["art"] == "karte":
                orte = []
                for z in (self.hass.states.get(i) for i in b["orte"]):
                    lat, lon = (z.attributes.get(ATTR_LATITUDE), z.attributes.get(ATTR_LONGITUDE)) if z else (None, None)
                    if z and isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                        orte.append({"name": z.name, "ort": [lat, lon]})
                x["orte"] = orte
            elif b["art"] != "kamera":
                x |= {k: b[k] for k in ("text", "url", "bild") if k in b}
            out.append(x)
        return {"bausteine": out}

    async def datei(self, seite: dict[str, Any], nr: int) -> web.Response:
        """Bild oder Kamerabild eines Bausteins. Andere Bilder und Kameras gibt es hierüber nicht."""
        b = seite["bausteine"][nr] if nr < len(seite["bausteine"]) else {"art": ""}
        if b["art"] == "bild" and (roh := await self.bild_lesen(b["bild"])):
            return web.Response(body=roh, content_type="image/jpeg", headers={"Cache-Control": "private, max-age=86400"})
        if b["art"] == "kamera" and (bild := await self._kamerabild(b["kamera"])):
            return web.Response(body=bild[0], content_type=bild[1])
        raise web.HTTPNotFound

    async def _kamerabild(self, i: str) -> tuple[bytes, str] | None:
        # Mehrere Zuschauer teilen sich ein Bild, damit die Kamera nicht überlastet wird
        async with self._sperre.setdefault(i, asyncio.Lock()):
            alt = self._kamera.get(i)
            if alt and time.monotonic() - alt[0] < _KAMERA_S:
                return alt[1], alt[2]
            from homeassistant.components.camera import async_get_image  # noqa: PLC0415

            try:
                b = await async_get_image(self.hass, i, timeout=10)
            except (HomeAssistantError, TimeoutError) as err:
                _LOGGER.debug("Kein Bild von %s: %s", i, err)
                return None
            if b.content_type not in _KAMERA_ARTEN:
                return None
            self._kamera[i] = (time.monotonic(), b.content, b.content_type)
            return b.content, b.content_type
