"""Seiten aus Home Assistant: Wetter, Familie, Räume, Kalender und Listen. Nur lesen, und nur was freigegeben ist."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from datetime import timedelta
import logging
from statistics import median
import time
from typing import Any

from homeassistant.const import ATTR_DEVICE_CLASS, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util
import voluptuous as vol

_LOGGER = logging.getLogger(__name__)
_FRISCH = 60  # Sekunden, so lange gilt eine Antwort von Kalender, Liste oder Vorhersage
_TAGE = 14
_BEREICH = {"wetter": "weather", "familie": "person", "kalender": "calendar", "listen": "todo"}


def _zahl(w: Any) -> float | None:
    try:
        x = float(w)
    except (TypeError, ValueError):
        return None
    return round(x, 1) if abs(x) < 1e6 else None


class Haus:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._merk: dict[tuple[str, str], tuple[float, dict[str, Any]]] = {}
        self.seiten: dict[str, Callable[[list[str]], Awaitable[dict[str, Any]]]] = {
            "auto": self._auto,
            "wetter": self._wetter,
            "familie": self._familie,
            "raeume": self._raeume,
            "kalender": self._kalender,
            "listen": self._listen,
        }

    # ----- Auswahl für den Menüpunkt in Home Assistant
    def quellen(self) -> dict[str, list[dict[str, str]]]:
        out = {s: [{"id": z.entity_id, "name": z.name} for z in self.hass.states.async_all(b)] for s, b in _BEREICH.items()}
        out["auto"] = [{"id": e.entity_id, "name": z.name} for e in self._traccar() if (z := self.hass.states.get(e.entity_id))]
        out["raeume"] = [{"id": a.id, "name": a.name} for a in ar.async_get(self.hass).async_list_areas() if any(self._klima(a))]
        return {k: sorted(v, key=lambda x: x["name"].lower()) for k, v in out.items()}

    def _da(self, seite: str, ids: list[str]) -> list[State]:
        z = [self.hass.states.get(i) for i in ids if i.startswith(_BEREICH[seite] + ".")]
        return sorted((s for s in z if s), key=lambda s: s.name.lower())

    async def _dienst(self, domain: str, dienst: str, entity_id: str, **daten: Any) -> dict[str, Any]:
        k, jetzt = (dienst, entity_id), time.monotonic()
        if k in self._merk and jetzt - self._merk[k][0] < _FRISCH:
            return self._merk[k][1]
        try:
            r = await self.hass.services.async_call(domain, dienst, {"entity_id": entity_id, **daten}, blocking=True, return_response=True)
            d: dict[str, Any] = dict((r or {}).get(entity_id) or {})  # type: ignore[arg-type]
        except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
            _LOGGER.debug("%s.%s für %s: %s", domain, dienst, entity_id, err)
            d = {}
        self._merk[k] = (jetzt, d)
        return d

    # ----- Seiten
    def _traccar(self) -> list[er.RegistryEntry]:
        return [e for e in er.async_get(self.hass).entities.values() if e.platform == "traccar_server" and e.domain == "device_tracker"]

    async def _auto(self, ids: list[str]) -> dict[str, Any]:
        """Was Traccar an Home Assistant meldet. Tempo, Adresse und Akku gibt es nur, wenn diese Sensoren dort eingeschaltet sind."""
        register, out = er.async_get(self.hass), []
        for e in self._traccar():
            z = self.hass.states.get(e.entity_id)
            if e.entity_id not in ids or not z:
                continue
            mehr = {}
            for s in er.async_entries_for_device(register, e.device_id) if e.device_id else []:
                art = s.unique_id.removeprefix(f"{e.unique_id}_")
                w = self.hass.states.get(s.entity_id)
                if s.platform == "traccar_server" and w and w.state not in (STATE_UNAVAILABLE, STATE_UNKNOWN):
                    mehr[art] = w
            tempo, akku = mehr.get("position_speed"), mehr.get("position_attributes.batteryLevel")
            lat, lon = z.attributes.get("latitude"), z.attributes.get("longitude")
            out.append({
                "name": z.name,
                "ort": [lat, lon] if isinstance(lat, (int, float)) and isinstance(lon, (int, float)) and z.state != STATE_UNAVAILABLE else None,
                "zeit": int(z.last_updated.timestamp()),
                "akku": round(a) if akku and (a := _zahl(akku.state)) is not None else None,
                "sos": None,
                "tempo": f"{t:.0f} {tempo.attributes.get('unit_of_measurement') or ''}".strip() if tempo and (t := _zahl(tempo.state)) is not None else "",
                "adresse": mehr["position_address"].state if "position_address" in mehr else "",
            })
        fehler = "" if self._traccar() else "Traccar ist noch nicht mit Home Assistant verbunden."
        return {"jetzt": int(time.time()), "fehler": fehler, "geraete": sorted(out, key=lambda x: x["name"].lower())}

    async def _wetter(self, ids: list[str]) -> dict[str, Any]:
        orte = []
        for z in self._da("wetter", ids):
            d = await self._dienst("weather", "get_forecasts", z.entity_id, type="daily")
            orte.append({
                "name": z.name,
                "lage": z.state,
                "grad": _zahl(z.attributes.get("temperature")),
                "feuchte": _zahl(z.attributes.get("humidity")),
                "wind": _zahl(z.attributes.get("wind_speed")),
                "wind_einheit": z.attributes.get("wind_speed_unit") or "",
                "tage": [
                    {
                        "tag": str(t.get("datetime") or ""),
                        "lage": t.get("condition") or "",
                        "max": _zahl(t.get("temperature")),
                        "min": _zahl(t.get("templow")),
                        "regen": _zahl(t.get("precipitation_probability")),
                    }
                    for t in (d.get("forecast") or [])[:7]
                ],
            })
        return {"orte": orte}

    async def _familie(self, ids: list[str]) -> dict[str, Any]:
        namen = {"home": "Zu Hause", "not_home": "Unterwegs", STATE_UNKNOWN: "Unbekannt", STATE_UNAVAILABLE: "Unbekannt"}
        return {"leute": [{"name": z.name, "da": z.state == "home", "ort": namen.get(z.state, z.state)} for z in self._da("familie", ids)]}

    def _klima(self, a: ar.AreaEntry) -> tuple[float | None, float | None]:
        """Temperatur und Feuchte eines Bereichs: erst die in Home Assistant dafür eingetragenen Sensoren, sonst die Mitte aller."""
        register, geraete = er.async_get(self.hass), dr.async_get(self.hass)
        eintraege = {e.entity_id: e for e in er.async_entries_for_area(register, a.id)}
        for g in dr.async_entries_for_area(geraete, a.id):
            eintraege |= {e.entity_id: e for e in er.async_entries_for_device(register, g.id) if not e.area_id}
        out: list[float | None] = []
        for art, fest in (("temperature", a.temperature_entity_id), ("humidity", a.humidity_entity_id)):
            if fest and (z := self.hass.states.get(fest)) and (w := _zahl(z.state)) is not None:
                out.append(w)
                continue
            werte = []
            for i, e in eintraege.items():
                z = self.hass.states.get(i)
                if z and i.startswith("sensor.") and not e.entity_category and not e.hidden_by and z.attributes.get(ATTR_DEVICE_CLASS) == art:
                    werte.append(_zahl(z.state))
            echte = [w for w in werte if w is not None]
            out.append(round(median(echte), 1) if echte else None)
        return out[0], out[1]

    async def _raeume(self, ids: list[str]) -> dict[str, Any]:
        out = []
        for a in ar.async_get(self.hass).async_list_areas():
            if a.id in ids:
                grad, feuchte = self._klima(a)
                if grad is not None or feuchte is not None:
                    out.append({"name": a.name, "grad": grad, "feuchte": feuchte})
        return {"raeume": sorted(out, key=lambda r: r["name"].lower()), "einheit": self.hass.config.units.temperature_unit}

    async def _kalender(self, ids: list[str]) -> dict[str, Any]:
        start, termine = dt_util.start_of_local_day(), []
        for z in self._da("kalender", ids):
            d = await self._dienst(
                "calendar", "get_events", z.entity_id, start_date_time=start.isoformat(), end_date_time=(start + timedelta(days=_TAGE)).isoformat()
            )
            termine += [
                {"titel": str(t.get("summary") or "Termin"), "start": str(t["start"]), "ende": str(t.get("end") or ""), "kalender": z.name}
                for t in d.get("events") or []
                if t.get("start")
            ]

        def wann(t: dict[str, Any]) -> float:
            zeit = dt_util.parse_datetime(t["start"])
            tag = dt_util.parse_date(t["start"])
            if zeit is None or len(t["start"]) <= 10:
                return dt_util.start_of_local_day(tag).timestamp() if tag else 0
            return zeit.timestamp()

        return {"termine": sorted(termine, key=wann)[:100]}

    async def _listen(self, ids: list[str]) -> dict[str, Any]:
        out = []
        for z in self._da("listen", ids):
            d = await self._dienst("todo", "get_items", z.entity_id, status=["needs_action"])
            out.append({"name": z.name, "punkte": [str(p.get("summary") or "")[:200] for p in d.get("items") or []][:200]})
        return {"listen": out}

    # ----- Kurzfassung für die Startseite
    async def kurz(self, seite: str, ids: list[str]) -> dict[str, Any]:
        d = await self.seiten[seite](ids)
        if seite == "auto":
            return {"alle": len(d["geraete"]), "zahl": sum(bool(g["ort"]) for g in d["geraete"])}
        if seite == "wetter":
            return {k: d["orte"][0][k] for k in ("lage", "grad")} if d["orte"] else {}
        if seite == "familie":
            return {"da": sum(x["da"] for x in d["leute"]), "alle": len(d["leute"])}
        if seite == "raeume":
            grade = [r["grad"] for r in d["raeume"] if r["grad"] is not None]
            return {"grad": round(sum(grade) / len(grade), 1), "einheit": d["einheit"]} if grade else {}
        if seite == "kalender":
            return {"termin": d["termine"][0]} if d["termine"] else {"leer": True}
        return {"offen": sum(len(x["punkte"]) for x in d["listen"])}
