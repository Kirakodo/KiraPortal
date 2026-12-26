"""Befehle für den Menüpunkt „KiraPortal“ in Home Assistant. Nur für Administratoren."""

from __future__ import annotations

import ipaddress
import re
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
import voluptuous as vol

from .const import DOMAIN, SEITEN
from .server import Portal


def _proxy(s: str) -> str:
    for t in s.split(","):
        if t.strip():
            netz = ipaddress.ip_network(t.strip(), strict=False)
            if netz.prefixlen < (8 if netz.version == 4 else 32):
                raise vol.Invalid("Netz zu groß")
    return s.strip()


def _live(s: str) -> str:
    if s.strip() and not re.fullmatch(r"https://[^\s/]+/\S*", s.strip()):
        raise vol.Invalid("Adresse mit https:// nötig")
    return s.strip()


_BENUTZER = vol.Schema({
    vol.Required("an"): bool,
    vol.Required("seiten"): [vol.In(SEITEN)],
    vol.Required("geraete"): [vol.All(str, vol.Length(max=64))],
})
_AENDERUNG = vol.Schema({
    vol.Optional("an"): bool,
    vol.Optional("port"): vol.All(int, vol.Range(min=1, max=65535)),
    vol.Optional("zertifikat"): vol.All(str, vol.Length(max=300)),
    vol.Optional("schluessel"): vol.All(str, vol.Length(max=300)),
    vol.Optional("proxy"): vol.All(str, _proxy),
    vol.Optional("live"): vol.All(str, vol.Length(max=300), _live),
})


@callback
def anmelden(hass: HomeAssistant) -> None:
    for befehl in (lesen, setzen, benutzer, abmelden):
        websocket_api.async_register_command(hass, befehl)


def _portal(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> Portal | None:
    if eintraege := hass.config_entries.async_loaded_entries(DOMAIN):
        return eintraege[0].runtime_data
    verbindung.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "KiraPortal ist nicht geladen")
    return None


async def _stand(hass: HomeAssistant, p: Portal) -> dict[str, Any]:
    geraete = await p.daten.alle(p.einst["live"])
    leute = []
    for u in await hass.auth.async_get_users():
        if u.system_generated or not u.is_active or not any(c.auth_provider_type == "homeassistant" for c in u.credentials):
            continue
        b = p.einst["benutzer"].get(u.id) or {}
        leute.append({
            "id": u.id,
            "name": u.name or "?",
            "an": bool(b.get("an")),
            "seiten": b.get("seiten", []),
            "geraete": b.get("geraete", []),
            "angemeldet": sum(s["user"] == u.id for s in p.sitzungen.values()),
        })
    return {
        "einst": {k: v for k, v in p.einst.items() if k != "benutzer"},
        "laeuft": p.laeuft,
        "https": p.https,
        "fehler": p.fehler,
        "live_fehler": p.daten.live_fehler,
        "seiten": [{"id": k, "titel": v} for k, v in SEITEN.items()],
        "geraete": [{"id": g["id"], "name": g["name"], "modell": g["modell"]} for g in geraete],
        "benutzer": sorted(leute, key=lambda x: x["name"].lower()),
    }


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/lesen"})
@websocket_api.require_admin
@websocket_api.async_response
async def lesen(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if p := _portal(hass, verbindung, msg):
        verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/setzen", vol.Required("neu"): _AENDERUNG})
@websocket_api.require_admin
@websocket_api.async_response
async def setzen(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if p := _portal(hass, verbindung, msg):
        await p.aendern(msg["neu"])
        verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({
    vol.Required("type"): "kiraportal/benutzer",
    vol.Required("user"): str,
    vol.Required("neu"): _BENUTZER,
})
@websocket_api.require_admin
@websocket_api.async_response
async def benutzer(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if not (p := _portal(hass, verbindung, msg)):
        return
    if not await hass.auth.async_get_user(msg["user"]):
        verbindung.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Benutzer unbekannt")
        return
    await p.aendern({"benutzer": {**p.einst["benutzer"], msg["user"]: msg["neu"]}})
    verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/abmelden", vol.Required("user"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def abmelden(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if p := _portal(hass, verbindung, msg):
        p.abmelden(msg["user"])
        verbindung.send_result(msg["id"], await _stand(hass, p))
