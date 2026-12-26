"""Fernbedienungen für die Fernseher in Home Assistant (Samsung und LG).

Bedienen lässt sich nur, was hier steht: feste Tasten, Quellen und Apps, die der Fernseher selbst meldet, und an/aus.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from homeassistant.components.media_player import MediaPlayerEntityFeature
from homeassistant.core import HomeAssistant, State
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import area_registry as ar, device_registry as dr, entity_registry as er
import voluptuous as vol

_LOGGER = logging.getLogger(__name__)
_MARKEN = {"samsungtv": "Samsung", "webostv": "LG"}
_AUS = {"off", "standby", "unavailable", "unknown"}
# Taste -> Name bei Samsung und bei LG. Ohne LG-Taste gibt es einen Dienst von media_player
_TASTEN: dict[str, tuple[str, str]] = {
    "hoch": ("KEY_UP", "UP"),
    "runter": ("KEY_DOWN", "DOWN"),
    "links": ("KEY_LEFT", "LEFT"),
    "rechts": ("KEY_RIGHT", "RIGHT"),
    "ok": ("KEY_ENTER", "ENTER"),
    "zurueck": ("KEY_RETURN", "BACK"),
    "home": ("KEY_HOME", "HOME"),
    "menue": ("KEY_MENU", "MENU"),
    "beenden": ("KEY_EXIT", "EXIT"),
    "info": ("KEY_INFO", "INFO"),
    "guide": ("KEY_GUIDE", "GUIDE"),
    "lauter": ("KEY_VOLUP", "VOLUMEUP"),
    "leiser": ("KEY_VOLDOWN", "VOLUMEDOWN"),
    "stumm": ("KEY_MUTE", "MUTE"),
    "sender_vor": ("KEY_CHUP", "CHANNELUP"),
    "sender_zurueck": ("KEY_CHDOWN", "CHANNELDOWN"),
    "abspielen": ("KEY_PLAY", "PLAY"),
    "pause": ("KEY_PAUSE", "PAUSE"),
    "spulen_zurueck": ("KEY_REWIND", ""),
    "spulen_vor": ("KEY_FF", ""),
    "rot": ("KEY_RED", "RED"),
    "gruen": ("KEY_GREEN", "GREEN"),
    "gelb": ("KEY_YELLOW", "YELLOW"),
    "blau": ("KEY_BLUE", "BLUE"),
    **{str(n): (f"KEY_{n}", str(n)) for n in range(10)},
}
_SPULEN = {"spulen_zurueck": "media_previous_track", "spulen_vor": "media_next_track"}
# Samsung meldet seine Apps nicht, diese Nummern sind bei allen neueren Geräten gleich
_APPS = {"Netflix": "3201907018807", "YouTube": "111299001912", "Prime Video": "3201910019365", "Disney+": "3201901017640"}


class Fernbedienung:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    def _fernseher(self) -> dict[str, dict[str, Any]]:
        """Entität -> Marke, Name und bei Samsung die Entität für die Tasten."""
        reg, geraete, bereiche = er.async_get(self.hass), dr.async_get(self.hass), ar.async_get(self.hass)
        eintraege = [e for e in reg.entities.values() if e.platform in _MARKEN and not e.disabled_by and not e.hidden_by]
        tasten = {e.device_id: e.entity_id for e in eintraege if e.domain == "remote"}
        out = {}
        for e in eintraege:
            if e.domain != "media_player":
                continue
            geraet = geraete.async_get(e.device_id) if e.device_id else None
            bereich = bereiche.async_get_area(e.area_id or (geraet.area_id if geraet else None) or "")
            z = self.hass.states.get(e.entity_id)
            out[e.entity_id] = {
                "marke": _MARKEN[e.platform],
                "name": bereich.name if bereich else z.name if z else _MARKEN[e.platform],
                "tasten": tasten.get(e.device_id),
            }
        return dict(sorted(out.items(), key=lambda x: x[1]["name"].casefold(), reverse=True))

    @staticmethod
    def _an(z: State | None) -> bool:
        return z is not None and z.state not in _AUS

    def stand(self) -> dict[str, Any]:
        out = []
        for i, f in self._fernseher().items():
            z = self.hass.states.get(i)
            a = z.attributes if z else {}
            out.append({
                "id": i,
                "name": f["name"],
                "marke": f["marke"],
                "an": self._an(z),
                "einschalten": bool(z and z.state in ("off", "standby") and int(a.get("supported_features") or 0) & MediaPlayerEntityFeature.TURN_ON),
                "stumm": a.get("is_volume_muted") is True,
                "titel": str(a.get("media_title") or a.get("source") or ""),
                "quelle": a.get("source"),
                "quellen": [str(q) for q in a.get("source_list") or []],
                "apps": list(_APPS) if f["marke"] == "Samsung" else [],
            })
        return {"fernseher": out}

    def kurz(self) -> dict[str, Any]:
        return {"an": [f["name"] for f in self.stand()["fernseher"] if f["an"]]}

    def _dienst(self, d: Any) -> tuple[str, dict[str, Any]] | None:
        if not isinstance(d, dict) or len(d) != 2 or not isinstance(i := d.get("tv"), str) or (f := self._fernseher().get(i)) is None:
            return None
        art, wert = next((k, w) for k, w in d.items() if k != "tv")
        z = self.hass.states.get(i)
        if art == "an" and isinstance(wert, bool):
            return "media_player.turn_on" if wert else "media_player.turn_off", {"entity_id": i}
        if not isinstance(wert, str) or not self._an(z):
            return None
        if art == "taste" and wert in _TASTEN:
            samsung, lg = _TASTEN[wert]
            if f["marke"] == "Samsung":
                return ("remote.send_command", {"entity_id": f["tasten"], "command": [samsung]}) if f["tasten"] else None
            return ("webostv.button", {"entity_id": i, "button": lg}) if lg else (f"media_player.{_SPULEN[wert]}", {"entity_id": i})
        if art == "quelle" and z and wert in (z.attributes.get("source_list") or []):
            return "media_player.select_source", {"entity_id": i, "source": wert}
        if art == "app" and f["marke"] == "Samsung" and wert in _APPS:
            return "media_player.play_media", {"entity_id": i, "media_content_type": "app", "media_content_id": _APPS[wert]}
        return None

    async def bedienen(self, d: Any) -> bool | None:
        """None heißt: so einen Befehl gibt es nicht, oder der Fernseher ist aus. False: er hat nicht reagiert."""
        if (b := self._dienst(d)) is None:
            return None
        try:
            async with asyncio.timeout(15):
                await self.hass.services.async_call(*b[0].split(".", 1), b[1], blocking=True)
        except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
            _LOGGER.warning("Der Fernseher hat %s nicht ausgeführt: %s", b[0], err)
            return False
        return True
