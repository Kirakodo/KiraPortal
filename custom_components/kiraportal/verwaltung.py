"""Befehle für den Menüpunkt „KiraPortal“ in Home Assistant. Nur für Administratoren."""

from __future__ import annotations

import base64
import ipaddress
import re
import secrets
import time
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback
import voluptuous as vol

from .const import DOMAIN, SEITEN, GrocyFehler
from .ha_apps import APPS
from .konten import neue_id, passwort_fehler, trennen, verschluesseln, zusammen
from .live_seiten import neuer_schluessel
from .server import Portal
from .unterseiten import SYMBOLE, baustein, neue_id as neue_unterseite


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
_EIGENE_ID = vol.Match(r"^(app|lp|us)-[a-z0-9]{1,20}\Z")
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
    vol.Optional("ausgeblendet"): vol.All([vol.All(str, vol.Length(max=64))], vol.Length(max=200)),
    vol.Optional("quellen"): {vol.In(SEITEN): vol.All([vol.All(str, vol.Length(max=255))], vol.Length(max=500))},
    vol.Optional("apps"): vol.All([_APP], vol.Length(max=30), _einmalig),
})


@callback
def anmelden(hass: HomeAssistant) -> None:
    for befehl in (lesen, setzen, benutzer, abmelden, konto, zusammenfassen, live_seite, unterseite, bild, bild_lesen,
                   ablaeufe, arbeitszeit, bestand, designer, designs, events):
        websocket_api.async_register_command(hass, befehl)


def _portal(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> Portal | None:
    if eintraege := hass.config_entries.async_loaded_entries(DOMAIN):
        return eintraege[0].runtime_data
    verbindung.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "KiraPortal ist nicht geladen")
    return None


def _freigaben(p: Portal, i: str) -> dict[str, Any]:
    b = p.einst["benutzer"].get(i) or {}
    return {
        "an": bool(b.get("an")),
        **{k: b.get(k, []) for k in ("seiten", "geraete", "alias")},
        "zu": b.get("zu", ""),  # gehört zum Login dieses Benutzers
        "angemeldet": sum(s["user"] == i for s in p.sitzungen.values()),
    }


async def _stand(hass: HomeAssistant, p: Portal) -> dict[str, Any]:
    geraete = await p.daten.alle(p.einst["live"])
    leute, mit_login = [], set()
    for u in await hass.auth.async_get_users():
        if u.system_generated:
            continue
        mit_login.add(u.id)
        if not u.is_active:
            hinweis = "In Home Assistant abgeschaltet."
        elif u.local_only:
            hinweis = "Darf sich in Home Assistant nur im Heimnetz anmelden."
        elif not any(c.auth_provider_type == "homeassistant" for c in u.credentials):
            hinweis = "Hat in Home Assistant keinen Namen mit Passwort. Beides braucht er für das Portal."
        else:
            hinweis = ""
        leute.append({
            "id": u.id,
            "name": u.name or "?",
            "login": next((c.data["username"] for c in u.credentials if c.auth_provider_type == "homeassistant"), ""),
            "eigen": False,
            "hinweis": hinweis,
            **_freigaben(p, u.id),
        })
    leute += [{"id": i, "name": k["name"], "login": k["name"], "eigen": True, "hinweis": "", **_freigaben(p, i)} for i, k in p.einst["konten"].items()]
    # Personen ohne eigenen Benutzer: Sie stehen in Home Assistant unter „Personen“, können sich aber nirgends anmelden
    for z in hass.states.async_all("person"):
        if z.attributes.get("user_id") not in mit_login:
            leute.append({
                "id": "",
                "name": z.name,
                "login": "",
                "eigen": False,
                "hinweis": "Nur eine Person, noch kein Benutzer. Unter Einstellungen → Personen „Anmeldung erlauben“ einschalten.",
                **_freigaben(p, ""),
            })
    return {
        "einst": {k: v for k, v in p.einst.items() if k not in ("benutzer", "konten", "live_seiten", "unterseiten", "ansichten")},
        "live_seiten": [
            {k: s[k] for k in ("id", "titel", "an")}
            | {"adressen": p.live_seiten.adressen(s["key"], p.einst["adresse"]), "geraete": p.live_seiten.stand(s["id"])}
            | {"links": [{"id": x["id"], "name": x["name"], "adressen": p.live_seiten.adressen(x["key"], p.einst["adresse"])} for x in s.get("links", [])]}
            for s in p.einst["live_seiten"]
        ],
        "unterseiten": p.einst["unterseiten"],
        "ordnung": [{"id": s, "titel": x["titel"]} for s, x in p.offen().items()],
        "protokoll": p.protokoll,
        "zertifikat": p.zertifikat if p.https else {},
        "ziel": await p.ziel(),
        "dyndns": hass.data[DOMAIN]["dyndns"].stand,
        "version": hass.data[DOMAIN]["version"],
        "wartet": hass.data[DOMAIN]["wartet"],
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
    if not await p.benutzer(msg["user"]):
        verbindung.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Benutzer unbekannt")
        return
    alle, neu = p.einst["benutzer"], msg["neu"]
    if "alias" in neu:
        neu["alias"] = list({a.casefold(): a for a in neu["alias"]}.values())
        vergeben = p.namen(msg["user"]) | {k["name"].casefold() for i, k in p.einst["konten"].items() if i == msg["user"]}
        if doppelt := [a for a in neu["alias"] if a.casefold() in vergeben]:
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, f"„{doppelt[0]}“ ist schon vergeben")
            return
    await p.aendern({"benutzer": {**alle, msg["user"]: {"alias": [], **alle.get(msg["user"], {}), **neu}}})
    verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/abmelden", vol.Required("user"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def abmelden(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    if p := _portal(hass, verbindung, msg):
        p.abmelden(msg["user"])
        verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({
    vol.Required("type"): "kiraportal/konto",
    vol.Required("aktion"): vol.In(("neu", "aendern", "loeschen")),
    vol.Optional("user"): str,
    vol.Optional("name"): _TITEL,
    vol.Optional("passwort"): vol.All(str, vol.Length(max=256)),
})
@websocket_api.require_admin
@websocket_api.async_response
async def konto(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Benutzer nur für das Portal anlegen, ändern und löschen. Das Passwort wird nur verschlüsselt gespeichert."""
    if not (p := _portal(hass, verbindung, msg)):
        return

    def nein(text: str) -> None:
        verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, text)

    aktion, i, name, passwort = msg["aktion"], msg.get("user", ""), msg.get("name"), msg.get("passwort")
    if aktion == "neu":
        if not name or passwort is None:
            return nein("Name oder Passwort fehlt")
        if len(p.einst["konten"]) >= 50:
            return nein("Es gibt schon 50 eigene Benutzer")
        i = neue_id()
    elif i not in p.einst["konten"]:
        return nein("Benutzer unbekannt")
    if aktion != "loeschen":
        if name and name.casefold() in p.namen(i) | {a.casefold() for a in p.einst["benutzer"].get(i, {}).get("alias", [])}:
            return nein(f"„{name}“ ist schon vergeben")
        if passwort is not None and (fehler := passwort_fehler(passwort)):
            return nein(fehler)
        neu = {"name": name} if name else {}
        if passwort is not None:
            neu["pw"] = await hass.async_add_executor_job(verschluesseln, passwort)
    # Erst jetzt lesen: Während des Verschlüsselns kann sich etwas geändert haben
    konten, leute = dict(p.einst["konten"]), dict(p.einst["benutzer"])
    if aktion == "loeschen":
        for x in [i, *(x for x, b in leute.items() if b.get("zu") == i)]:
            leute = trennen(leute, x)
        konten.pop(i, None)
        leute.pop(i, None)
        p.abmelden(i)
        await p.arbeitszeit.vergessen(i)
    elif aktion == "neu" and name.casefold() in p.namen():
        return nein(f"„{name}“ ist schon vergeben")
    elif aktion == "aendern" and i not in konten:
        return nein("Benutzer unbekannt")
    else:
        konten[i] = {**konten.get(i, {}), **neu}
        if aktion == "neu":
            leute[i] = {"an": True, "seiten": [], "geraete": [], "alias": []}
        elif "pw" in neu:
            p.abmelden(i)
    ansichten = {u: a for u, a in p.einst["ansichten"].items() if aktion != "loeschen" or u != i}
    await p.aendern({"konten": konten, "benutzer": leute, "ansichten": ansichten})
    verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({
    vol.Required("type"): "kiraportal/zusammenfassen",
    vol.Required("user"): str,  # wird Teil des anderen Logins
    vol.Required("zu"): str,  # leer: wieder trennen
})
@websocket_api.require_admin
@websocket_api.async_response
async def zusammenfassen(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Zwei Benutzer, ein Login: Der eine Name wird zum Alias des anderen, die Freigaben gelten zusammen."""
    if not (p := _portal(hass, verbindung, msg)):
        return
    user, zu = msg["user"], msg["zu"]
    if zu and not (await p.benutzer(user) and await p.benutzer(zu)):
        verbindung.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Benutzer unbekannt")
        return
    leute = p.einst["benutzer"]
    try:
        leute = zusammen(leute, zu, user) if zu else trennen(leute, user)
    except ValueError as err:
        verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
        return
    p.abmelden(user)
    await p.aendern({"benutzer": leute})
    verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({
    vol.Required("type"): "kiraportal/live_seite",
    vol.Required("aktion"): vol.In(("neu", "aendern", "schluessel", "leeren", "loeschen", "link_neu", "link_loeschen")),
    vol.Optional("seite"): vol.All(str, _EIGENE_ID),
    vol.Optional("titel"): _TITEL,
    vol.Optional("an"): bool,
    vol.Optional("link"): str,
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
        elif aktion == "link_neu":
            if "titel" not in msg or len(s.get("links", [])) >= 20:
                verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, "Name fehlt oder schon 20 weitere Links")
                return
            s["links"] = [*s.get("links", []), {"id": secrets.token_hex(4), "name": msg["titel"], "key": neuer_schluessel()}]
        elif aktion == "link_loeschen":
            s["links"] = [x for x in s.get("links", []) if x["id"] != msg.get("link")]
        else:
            seiten.remove(s)
    await p.aendern({"live_seiten": seiten})
    verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({
    vol.Required("type"): "kiraportal/unterseite",
    vol.Required("aktion"): vol.In(("speichern", "schalten", "loeschen")),
    vol.Optional("seite"): vol.All(str, vol.Match(r"^us-[a-z0-9]{1,20}\Z")),
    vol.Optional("titel"): _TITEL,
    vol.Optional("bild"): vol.In(SYMBOLE),
    vol.Optional("bausteine"): vol.All([baustein], vol.Length(max=50)),
    vol.Optional("an"): bool,
})
@websocket_api.require_admin
@websocket_api.async_response
async def unterseite(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Eigene Unterseiten anlegen, ändern, schalten und löschen."""
    if not (p := _portal(hass, verbindung, msg)):
        return
    seiten = [dict(s) for s in p.einst["unterseiten"]]
    s = next((s for s in seiten if s["id"] == msg.get("seite")), None)
    if s is None and (msg["aktion"] != "speichern" or "seite" in msg):
        verbindung.send_error(msg["id"], websocket_api.ERR_NOT_FOUND, "Unterseite unbekannt")
        return
    if msg["aktion"] == "speichern":
        if not {"titel", "bild", "bausteine"} <= msg.keys() or (s is None and len(seiten) >= 50):
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, "Name fehlt oder schon 50 Unterseiten")
            return
        if s is None:
            s = {"id": neue_unterseite(), "an": True}
            seiten.append(s)
        s |= {k: msg[k] for k in ("titel", "bild", "bausteine")}
    elif msg["aktion"] == "schalten":
        s["an"] = msg.get("an", False)
    else:
        seiten.remove(s)
    await p.aendern({"unterseiten": seiten})
    await p.unterseiten.aufraeumen(seiten)
    verbindung.send_result(msg["id"], await _stand(hass, p))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/bild", vol.Required("daten"): vol.All(str, vol.Length(max=3_500_000))})
@websocket_api.require_admin
@websocket_api.async_response
async def bild(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Ein Bild für eine Unterseite ablegen."""
    if p := _portal(hass, verbindung, msg):
        try:
            verbindung.send_result(msg["id"], {"bild": await p.unterseiten.bild_speichern(msg["daten"])})
        except ValueError as err:
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/bild_lesen", vol.Required("bild"): str})
@websocket_api.require_admin
@websocket_api.async_response
async def bild_lesen(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Ein abgelegtes Bild für die Vorschau in der Verwaltung."""
    if p := _portal(hass, verbindung, msg):
        roh = await p.unterseiten.bild_lesen(msg["bild"])
        verbindung.send_result(msg["id"], {"daten": base64.b64encode(roh).decode() if roh else ""})


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/bestand", vol.Required("anfrage"): dict})
@websocket_api.async_response
async def bestand(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Die Bestandsliste im Dashboard. Nur für Administratoren und wer sie auch im Portal sehen darf."""
    if p := _portal(hass, verbindung, msg):
        user = verbindung.user
        b = p.einst["benutzer"].get(user.id) or {}
        b = p.einst["benutzer"].get(b.get("zu")) or b
        if not user.is_admin and not (b.get("an") and "grocy" in b.get("seiten", [])):
            verbindung.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, "Die Bestandsliste ist für dich nicht freigegeben.")
            return
        app = await p.ha_apps.stand("grocy")
        try:
            verbindung.send_result(msg["id"], app if "fehler" in app else app | await p.bestand.antwort(msg["anfrage"], user))
        except GrocyFehler as err:
            verbindung.send_error(msg["id"], websocket_api.ERR_HOME_ASSISTANT_ERROR, str(err))
        except ValueError as err:
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/arbeitszeit", vol.Required("anfrage"): dict})
@websocket_api.async_response
async def arbeitszeit(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Die eigene Arbeitszeit im Dashboard. Jeder sieht nur seine Zeiten, auch Administratoren."""
    if p := _portal(hass, verbindung, msg):
        if not p.darf(verbindung.user, "arbeitszeit"):
            verbindung.send_error(msg["id"], websocket_api.ERR_UNAUTHORIZED, "Die Arbeitszeit ist für dich nicht freigegeben.")
            return
        ids, anfrage = p.meine_ids(verbindung.user), msg["anfrage"]
        try:
            verbindung.send_result(msg["id"], await p.arbeitszeit.stand(ids) if anfrage.get("aktion") == "lesen" else await p.arbeitszeit.befehl(anfrage, ids))
        except ValueError as err:
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/designer", vol.Required("anfrage"): dict})
@websocket_api.async_response
async def designer(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Der Designer im Dashboard. Er steht jedem in Home Assistant offen, ändern darf jeder nur seine eigenen Bilder."""
    if p := _portal(hass, verbindung, msg):
        user = verbindung.user
        try:
            verbindung.send_result(msg["id"], await p.entwuerfe.befehl(msg["anfrage"], user.id, user.name or "", user.is_admin))
        except ValueError as err:
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/ablaeufe", vol.Required("anfrage"): dict})
@websocket_api.async_response
async def ablaeufe(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Die Abläufe im Dashboard. Starten darf jeder, ändern jeder nur seine eigenen."""
    if p := _portal(hass, verbindung, msg):
        user = verbindung.user
        try:
            verbindung.send_result(msg["id"], await p.ablaeufe.befehl(msg["anfrage"], user.id, user.name or "", user.is_admin))
        except ValueError as err:
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/designs", vol.Required("anfrage"): dict})
@websocket_api.async_response
async def designs(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Die Fan-Designs im Dashboard."""
    if p := _portal(hass, verbindung, msg):
        try:
            verbindung.send_result(msg["id"], await p.designs.befehl(msg["anfrage"]))
        except ValueError as err:
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))


@websocket_api.websocket_command({vol.Required("type"): "kiraportal/events", vol.Required("anfrage"): dict})
@websocket_api.async_response
async def events(hass: HomeAssistant, verbindung: websocket_api.ActiveConnection, msg: dict[str, Any]) -> None:
    """Die Events am Lichtvorhang im Dashboard. Ihre Helfer stehen in Home Assistant ohnehin jedem offen."""
    if p := _portal(hass, verbindung, msg):
        try:
            verbindung.send_result(msg["id"], await p.festtage.befehl(msg["anfrage"]))
        except ValueError as err:
            verbindung.send_error(msg["id"], websocket_api.ERR_INVALID_FORMAT, str(err))
