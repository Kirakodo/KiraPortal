"""Was das Portal zeigen kann: die ThinkKira-Geräte aus Home Assistant, unterwegs ergänzt um die Live-Seite."""

from __future__ import annotations

import logging
import math
import re
import time
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)
_FRISCH = 15  # Sekunden, so lange gilt eine Antwort der Live-Seite


def _ort(lat: Any, lon: Any) -> tuple[float, float] | None:
    try:
        lat, lon = float(lat), float(lon)
    except (TypeError, ValueError):
        return None
    if not (math.isfinite(lat) and math.isfinite(lon)) or abs(lat) > 90 or abs(lon) > 180 or not (lat or lon):
        return None
    return lat, lon


def _ganz(w: Any) -> int | None:
    try:
        return int(float(w))
    except (TypeError, ValueError, OverflowError):
        return None


class Daten:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._live: dict[str, dict[str, Any]] = {}
        self._live_url = ""
        self._live_t = 0.0
        self.live_fehler = ""

    def _aus_ha(self) -> list[dict[str, Any]]:
        out = []
        entitaeten = er.async_get(self.hass)
        register = dr.async_get(self.hass)
        paare = [(e, g) for e in self.hass.config_entries.async_entries("thinkkira") for g in dr.async_entries_for_config_entry(register, e.entry_id)]
        for eintrag, g in paare:
            chip = next((i[1] for i in g.identifiers if i[0] == "thinkkira"), None)
            if not chip or g.disabled:
                continue
            werte = {}
            for e in er.async_entries_for_device(entitaeten, g.id):
                z = self.hass.states.get(e.entity_id)
                if e.platform == "thinkkira" and z and z.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                    werte[e.unique_id.removeprefix(chip + "_")] = z
            d: dict[str, Any] = {
                "id": chip,
                "name": g.name_by_user or g.name or chip,
                "modell": g.model or "",
                "knoten": self._knoten(eintrag),
                "online": "verbunden" in werte and werte["verbunden"].state == "on",
                "akku": _ganz(werte["akku"].state) if "akku" in werte else None,
                "laedt": "laedt" in werte and werte["laedt"].state == "on",
                "ort": None,
            }
            if (s := werte.get("standort")) and (o := _ort(s.attributes.get("latitude"), s.attributes.get("longitude"))):
                d["ort"], d["ort_zeit"] = o, s.last_reported.timestamp()
            out.append(d)
        return out

    def _knoten(self, eintrag: ConfigEntry) -> str:
        """Kennung im Mesh („!1a2b3c4d“). Damit meldet sich ein Gerät auch bei der Live-Seite."""
        nr = getattr(getattr(getattr(eintrag, "runtime_data", None), "geraet", None), "nummer", None)
        return f"!{nr:08x}" if isinstance(nr, int) and nr else ""

    async def _von_live(self, url: str) -> dict[str, dict[str, Any]]:
        if not url:
            self.live_fehler = ""
            return {}
        if url == self._live_url and time.monotonic() - self._live_t < _FRISCH:
            return self._live
        if url != self._live_url:
            self._live = {}
        self._live_url, self._live_t = url, time.monotonic()  # auch nach einem Fehler erst später neu fragen
        u = urlsplit(url)
        q = {**dict(parse_qsl(u.query)), "data": "1", "lite": "1"}
        try:
            async with async_get_clientsession(self.hass).get(
                urlunsplit((u.scheme, u.netloc, u.path, urlencode(q), "")), timeout=aiohttp.ClientTimeout(total=10)
            ) as r:
                r.raise_for_status()
                geraete = (await r.json(content_type=None))["devices"]
            self._live = {k: v for k, v in geraete.items() if re.fullmatch(r"![0-9a-f]{8}", k) and isinstance(v, dict)} if geraete else {}
            self.live_fehler = ""
        except aiohttp.ClientResponseError as err:
            self.live_fehler = f"Die Live-Seite antwortet mit Fehler {err.status}."
        except (aiohttp.ClientError, TimeoutError):
            self.live_fehler = "Die Live-Seite ist nicht erreichbar."
        except (ValueError, KeyError, TypeError, AttributeError):
            self.live_fehler = "Die Live-Seite liefert keine Gerätedaten."
        if self.live_fehler:
            _LOGGER.debug(self.live_fehler)
        return self._live

    async def alle(self, live_url: str) -> list[dict[str, Any]]:
        """Alle Geräte. Position und Akku kommen von dort, wo sie neuer sind."""
        out = self._aus_ha()
        for kn, v in (await self._von_live(live_url)).items():
            name = str(v.get("name") or kn)[:40]
            passend = [g for g in out if g["knoten"] == kn]
            if len(passend) > 1:  # dieselbe Kennung zweimal kommt bei echten Geräten vor
                passend = [g for g in passend if g["name"] == name]
            if len(passend) == 1:
                g = passend[0]
            else:
                g = {"id": kn, "name": name, "modell": "", "knoten": kn, "online": None, "akku": None, "laedt": False, "ort": None}
                out.append(g)
            zeit, ort = _ganz(v.get("recv")) or 0, _ort(v.get("lat"), v.get("lon"))
            if ort and zeit > g.get("ort_zeit", 0):
                g["ort"], g["ort_zeit"] = ort, zeit
            akku = _ganz(v.get("bat"))
            if not g["online"] and akku is not None and 0 <= akku <= 100:
                g["akku"] = akku
            if v.get("sos") is True:
                g["sos"] = str(v.get("sostext") or "")[:160]
        return sorted(out, key=lambda g: g["name"].lower())
