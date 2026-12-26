"""Befehle für den Menüpunkt „KiraPortal“ in Home Assistant. Nur für Administratoren."""

from __future__ import annotations

import ipaddress
import re
import secrets
import time
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
import voluptuous as vol

from .const import DOMAIN, SEITEN
from .ha_apps import APPS
from .live_seiten import neuer_schluessel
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


def _url(s: str) -> str:
    # Nur Webadressen: „javascript:“ und Ähnliches liefe sonst im Portal der anderen
    if not re.fullmatch(r"https?://[^\s/]+(/\S*)?", s.strip()):
        raise vol.Invalid("Adresse mit https:// nötig")
    return s.strip()


def _einmalig(apps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if len({a["id"] for a in apps}) != len(apps):
        raise vol.Invalid("App doppelt")
    return apps


def _adresse(s: str) -> str:
    s = re.sub(r"^https?://|/.*$", "", s.strip().lower())
    if s and not re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", s):
        raise vol.Invalid("Nur der Name, zum Beispiel portal.example.de")
    return s


_APP_ID = vol.Match(r"^app-[a-z0-9]{1,20}\Z")
_EIGENE_ID = vol.Match(r"^(app|lp)-[a-z0-9]{1,20}\Z")
_SEITE = vol.Any(vol.In(SEITEN), vol.All(str, _EIGENE_ID))
_TITEL = vol.All(str, vol.Strip, vol.Length(min=1, max=40))
_APP = vol.Schema({
    vol.Required("id"): vol.All(str, _APP_ID),
    vol.Required("titel"): _TITEL,
    vol.Required("url"): vol.All(str, vol.Length(max=500), _url),
    vol.Required("an"): bool,
})


_BENUTZER = vol.Schema({
    vol.Required("an"): bool,
    vol.Required("seiten"): [_SEITE],
    vol.Required("geraete"): [vol.All(str, vol.Length(max=64))],
    vol.Optional("alias"): vol.All([_TITEL], vol.Length(max=10)),
})
_AENDERUNG = vol.Schema({
    vol.Optional("an"): bool,
    vol.Optional("port"): vol.All(int, vol.Range(min=1, max=65535)),
    vol.Optional("zertifikat"): vol.All(str, vol.Length(max=300)),
    vol.Optional("schluessel"): vol.All(str, vol.Length(max=300)),
    vol.Optional("proxy"): vol.All(str, _proxy),
    vol.Optional("live"): vol.All(str, vol.Length(max=300), _live),
    vol.Optional("adresse"): vol.All(str, vol.Length(max=200), _adresse),
    vol.Optional("nachricht"): vol.All(str, vol.Strip, vol.Length(max=300)),
    vol.Optional("reihenfolge"): vol.All([_SEITE], vol.Length(max=100)),
    vol.Optional("aktiv"): [vol.In(SEITEN)],
    vol.Optional("quellen"): {vol.In(SEITEN): vol.All([vol.All(str, vol.Length(max=255))], vol.Length(max=500))},
    vol.Optional("apps"): vol.All([_APP], vol.Length(max=30), _einmalig),
})


@callback
def anmelden(hass: HomeAssistant) -> None:
    for befehl in (lesen, setzen, benutzer, abmelden, live_seite):
        websocket_api.async_register_command(hass, befehl)


def _portal(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> Portal | None:
    if eintraege := hass.config_entries.async_loaded_entries(DOMAIN):
        return eintraege[0].runtime_data
    verbindung.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "KiraPortal ist nicht geladen")
    return None


async def _stand(hass: HomeAssistant, p: Portal) -> dict[str, Any]:
    geraete = await p.daten.alle(p.einst["live"])
    leute, mit_login = [], set()
    for u in await hass.auth.async_get_users():
        if u.system_generated:
            continue
        mit_login.add(u.id)
        b = p.einst["benutzer"].get(u.id) or {}
        if not u.is_active:
            hinweis = "In Home Assistant abgeschaltet."
        elif not any(c.auth_provider_type == "homeassistant" for c in u.credentials):
            hinweis = "Hat in Home Assistant keinen Namen mit Passwort. Beides braucht er für das Portal."
        else:
            hinweis = ""
        leute.append({
            "id": u.id,
            "name": u.name or "?",
            "hinweis": hinweis,
            "an": bool(b.get("an")),
            "seiten": b.get("seiten", []),
            "geraete": b.get("geraete", []),
            "alias": b.get("alias", []),
            "angemeldet": sum(s["user"] == u.id for s in p.sitzungen.values()),
        })
    # Personen ohne eigenen Benutzer: Sie stehen in Home Assistant unter „Personen“, können sich aber nirgends anmelden
    for z in hass.states.async_all("person"):
        if z.attributes.get("user_id") not in mit_login:
            leute.append({
                "id": "",
                "name": z.name,
                "hinweis": "Nur eine Person, noch kein Benutzer. Unter Einstellungen → Personen „Anmeldung erlauben“ einschalten.",
                "an": False,
                "seiten": [],
                "geraete": [],
                "alias": [],
                "angemeldet": 0,
            })
    return {
        "einst": {k: v for k, v in p.einst.items() if k not in ("benutzer", "live_seiten")},
        "live_seiten": [
            {k: s[k] for k in ("id", "titel", "an")}
            | {"adressen": p.live_seiten.adressen(s["key"], p.einst["adresse"]), "geraete": p.live_seiten.stand(s["id"])}
            for s in p.einst["live_seiten"]
        ],
        "ordnung": [{"id": s, "titel": x["titel"]} for s, x in p.offen().items()],
        "protokoll": p.protokoll,
        "zertifikat": p.zertifikat if p.https else {},
        "ziel": await p.ziel(),
        "dyndns": hass.data[DOMAIN]["dyndns"].stand,
        "jetzt": int(time.time()),
        "quellen": p.haus.quellen(),
        "app_fehler": {s: (await p.ha_apps.stand(s)).get("fehler", "") for s in APPS if s in p.einst["aktiv"]},
        "laeuft": p.laeuft,
        "https": p.https,
        "fehler": p.fehler,
        "live_fehler": p.daten.live_fehler,
        "seiten": [{"id": k, "titel": v, "an": k in p.einst["aktiv"]} for k, v in SEITEN.items()],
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
    alle, neu = p.einst["benutzer"], msg["neu"]
    if "alias" in neu:
        neu["alias"] = list({a.casefold(): a for a in neu["alias"]}.values())
        vergeben = p.ha_namen() | {a.casefold() for i, b in alle.items() if i != msg["user"] for a in b.get("alias", [])}
        if doppelt := [a for a in neu["alias"] if a.casefold() in vergeben]:
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, f"„{doppelt[0]}“ ist schon vergeben")
            return
    await p.aendern({"benutzer": {**alle, msg["user"]: {"alias": alle.get(msg["user"], {}).get("alias", []), **neu}}})
    verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/abmelden", vol.Required("user"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def abmelden(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if p := _portal(hass, verbindung, msg):
        p.abmelden(msg["user"])
        verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({
    vol.Required("type"): "kiraportal/live_seite",
    vol.Required("aktion"): vol.In(("neu", "aendern", "schluessel", "leeren", "loeschen")),
    vol.Optional("seite"): vol.All(str, _EIGENE_ID),
    vol.Optional("titel"): _TITEL,
    vol.Optional("an"): bool,
})
@websocket_api.require_admin
@websocket_api.async_response
async def live_seite(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Eigene Live-Seiten anlegen, ändern und löschen. Den geheimen Schlüssel vergibt immer der Server."""
    if not (p := _portal(hass, verbindung, msg)):
        return
    seiten, aktion = [dict(s) for s in p.einst["live_seiten"]], msg["aktion"]
    if aktion == "neu":
        if "titel" not in msg or len(seiten) >= 20:
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, "Name fehlt oder schon 20 Live-Seiten")
            return
        seiten.append({"id": "lp-" + secrets.token_hex(4), "titel": msg["titel"], "an": True, "key": neuer_schluessel()})
    else:
        s = next((s for s in seiten if s["id"] == msg.get("seite")), None)
        if s is None:
            verbindung.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Live-Seite unbekannt")
            return
        if aktion == "aendern":
            s |= {k: msg[k] for k in ("titel", "an") if k in msg}
        elif aktion == "schluessel":
            s["key"] = neuer_schluessel()
        elif aktion == "leeren":
            p.live_seiten.leeren(s["id"])
        else:
            seiten.remove(s)
    await p.aendern({"live_seiten": seiten})
    verbindung.send_result(msg["id"], await _stand(hass, p))
