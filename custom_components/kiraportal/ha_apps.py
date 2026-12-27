"""Öffnet ausgewählte Apps aus Home Assistant (früher Add-ons) im Portal, zurzeit Grocy.

Der Weg ist derselbe wie in Home Assistant: über den Supervisor und mit dessen eigener Anmeldung je Benutzer. Es geht nur
zu den Apps in APPS. Terminal, Datei-Editor und Ähnliches dürfen nie ins Internet.
"""

from __future__ import annotations

import json
import logging
import os
import time
from typing import Any
from urllib.parse import quote

import aiohttp
from aiohttp import hdrs, web
from aiohttp.helpers import must_be_empty_body
from homeassistant.auth.models import User
from homeassistant.const import HASSIO_USER_NAME
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.hassio import is_hassio
from multidict import CIMultiDict
from yarl import URL

from .konten import Konto

_LOGGER = logging.getLogger(__name__)
# Seite im Portal -> Kurzname der App. Davor steht in Home Assistant noch die Quelle, etwa „a0d7b954_grocy“
APPS = {"grocy": "grocy"}
PRODUKTE = "produktdatenbank"  # Datenbank in der App MariaDB
PFAD = "/api/hassio_ingress/"  # Die App baut diesen Pfad fest in ihre Links ein
_FRISCH = 60
_SITZUNG = 10 * 60  # Der Supervisor vergisst eine Anmeldung nach 15 Minuten ohne Aufruf

_WEG_HIN = {
    "accept-encoding", "authorization", "connection", "content-encoding", "content-length", "cookie", "forwarded", "host", "keep-alive",
    "te", "trailer", "transfer-encoding", "upgrade", "x-hass-source", "x-ingress-path",
}  # fmt: skip
_WEG_ZURUECK = {
    "connection", "content-encoding", "content-length", "content-security-policy", "keep-alive", "strict-transport-security",
    "transfer-encoding", "x-frame-options",
}  # fmt: skip


def _supervisor(hass: HomeAssistant) -> Any:
    from homeassistant.components.hassio import get_supervisor_client  # noqa: PLC0415 - gibt es nicht in jeder Installation

    return get_supervisor_client(hass)


def _leitung(hass: HomeAssistant) -> tuple[aiohttp.ClientSession, URL]:
    """Verbindung und Adresse des Supervisors. Seit Home Assistant 2026.12 kann das auch ein Unix-Socket sein."""
    try:
        from homeassistant.components.hassio.handler import get_supervisor_connection  # noqa: PLC0415
    except ImportError:
        return async_get_clientsession(hass), URL(f"http://{os.environ['SUPERVISOR']}")
    v = get_supervisor_connection(hass)
    return v.session, v.base_url


class HaApps:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._stand: dict[str, tuple[float, dict[str, str]]] = {}
        self._sitzungen: dict[str, tuple[float, str]] = {}

    async def stand(self, seite: str) -> dict[str, str]:
        """„pfad“, wenn sich die App öffnen lässt, sonst „fehler“ mit dem Grund."""
        t, alt = self._stand.get(seite, (0.0, {}))
        if alt and time.monotonic() - t < _FRISCH:
            return alt
        neu = await self._nachsehen(APPS[seite])
        self._stand[seite] = (time.monotonic(), neu)
        return neu

    async def _nachsehen(self, name: str) -> dict[str, str]:
        titel = name.title()
        if not is_hassio(self.hass):
            return {"fehler": "Diese Installation von Home Assistant hat keine Apps."}
        from aiohasupervisor import SupervisorError  # noqa: PLC0415

        try:
            client = _supervisor(self.hass)
            slug = next((a.slug for a in await client.addons.list() if a.slug == name or a.slug.endswith("_" + name)), None)
            if not slug:
                return {"fehler": f"Die App {titel} ist in Home Assistant nicht installiert."}
            info = await client.addons.addon_info(slug)
        except (SupervisorError, TimeoutError) as err:
            _LOGGER.debug("App %s: %s", name, err)
            return {"fehler": "Home Assistant gibt gerade keine Auskunft über seine Apps."}
        if info.state != "started":
            return {"fehler": f"Die App {titel} läuft gerade nicht."}
        if not (info.ingress_entry or "").startswith(PFAD):
            return {"fehler": f"Die App {titel} lässt sich so nicht öffnen."}
        return {"pfad": info.ingress_entry.rstrip("/") + "/"}

    async def mariadb(self) -> dict[str, Any] | None:
        """Zugang zur App MariaDB, so wie er dort in der Konfiguration steht. Ohne laufende App gibt es keinen."""
        if not is_hassio(self.hass):
            return None
        from aiohasupervisor import SupervisorError  # noqa: PLC0415

        try:
            client = _supervisor(self.hass)
            slug = next((a.slug for a in await client.addons.list() if a.slug == "core_mariadb"), None)
            info = await client.addons.addon_info(slug) if slug else None
        except (SupervisorError, TimeoutError) as err:
            _LOGGER.debug("MariaDB: %s", err)
            return None
        if not info or info.state != "started":
            return None
        kennwort = {x.get("username"): x.get("password") for x in info.options.get("logins") or []}
        rechte = [(r.get("database"), r.get("username")) for r in info.options.get("rights") or [] if kennwort.get(r.get("username"))]
        if not rechte:
            return None
        # Am liebsten die eigene Datenbank. Gibt es sie nicht, die übliche aus der Vorgabe der App
        datenbank, name = next((r for wunsch in (PRODUKTE, "homeassistant") for r in rechte if r[0] == wunsch), rechte[0])
        return {"host": info.hostname, "user": name, "password": kennwort[name], "database": datenbank}

    async def _helfer(self) -> str:
        """Ein Benutzer für alle, die Home Assistant nicht kennt.

        Der Supervisor verlangt immer einen. Wir nehmen seinen eigenen, bei dem die App keinen Benutzernamen erfährt.
        """
        for u in await self.hass.auth.async_get_users():
            if u.system_generated and u.is_active and u.name == HASSIO_USER_NAME:
                return u.id
        raise ValueError("Home Assistant hat keinen Benutzer für seine Apps.")

    async def _sitzung(self, user: User | Konto) -> str:
        t, sitzung = self._sitzungen.get(user.id, (0.0, ""))
        if not sitzung or time.monotonic() - t > _SITZUNG:
            from aiohasupervisor.models import CreateSessionOptions  # noqa: PLC0415

            nummer = await self._helfer() if isinstance(user, Konto) else user.id
            sitzung = await _supervisor(self.hass).ingress.create_session(CreateSessionOptions(user_id=nummer))
        self._sitzungen[user.id] = (time.monotonic(), sitzung)
        return sitzung

    async def json(self, seite: str, user: User | Konto, weg: str, daten: dict[str, Any] | None = None, art: str = "") -> tuple[int, Any]:
        """Eine Anfrage an die Schnittstelle der App. „weg“ baut nur unser eigener Code. 502 heißt: gerade nicht erreichbar."""
        from aiohasupervisor import SupervisorError  # noqa: PLC0415

        pfad = (await self.stand(seite)).get("pfad")
        if not pfad:
            return 502, None
        leitung, supervisor = _leitung(self.hass)
        try:
            for versuch in range(2):
                kopf = {hdrs.COOKIE: f"ingress_session={await self._sitzung(user)}", "X-Hass-Source": "core.ingress", "X-Ingress-Path": pfad.rstrip("/")}
                async with leitung.request(
                    art or ("GET" if daten is None else "POST"),
                    supervisor.join(URL("/ingress/" + pfad.removeprefix(PFAD) + weg)),
                    headers=kopf,
                    json=daten,
                    allow_redirects=False,
                    timeout=aiohttp.ClientTimeout(total=20, sock_connect=5),
                ) as a:
                    if a.status == 401 and not versuch:  # vielleicht kennt der Supervisor die Anmeldung nicht mehr
                        self._sitzungen.pop(user.id, None)
                        continue
                    text = await a.text()
                    return a.status, json.loads(text) if text and (a.status < 300 or a.content_type == "application/json") else None
        except (SupervisorError, aiohttp.ClientError, TimeoutError, ValueError) as err:
            _LOGGER.debug("App %s, %s: %s", seite, weg, err)
        return 502, None

    async def durchreichen(self, r: web.Request, pfad: str, user: User | Konto, sicher: bool) -> web.StreamResponse:
        """Eine Anfrage an die App geben. „pfad“ kommt aus stand(), nicht vom Besucher."""
        from aiohasupervisor import SupervisorError  # noqa: PLC0415

        basis = "/ingress/" + pfad.removeprefix(PFAD)
        leitung, supervisor = _leitung(self.hass)
        ziel = supervisor.join(URL(basis + quote(r.match_info["rest"])))
        if not ziel.path.startswith(basis):  # „..“ führt sonst zu einer anderen App
            raise web.HTTPNotFound
        try:
            sitzung = await self._sitzung(user)
        except (SupervisorError, TimeoutError, ValueError) as err:
            _LOGGER.warning("Home Assistant öffnet die App nicht: %s", err)
            raise web.HTTPBadGateway from None

        kopf = CIMultiDict((k, v) for k, v in r.headers.items() if k.lower() not in _WEG_HIN and not k.lower().startswith(("x-forwarded-", "x-remote-")))
        # Die Anmeldung am Portal geht die App nichts an
        kekse = [f"{k}={v}" for k, v in r.cookies.items() if "kiraportal" not in k and k != "ingress_session"]
        kopf[hdrs.COOKIE] = "; ".join([*kekse, f"ingress_session={sitzung}"])
        kopf["X-Hass-Source"] = "core.ingress"
        kopf["X-Ingress-Path"] = kopf["X-Forwarded-Prefix"] = pfad.rstrip("/")
        kopf[hdrs.X_FORWARDED_FOR] = str(r["ip"])
        kopf[hdrs.X_FORWARDED_HOST] = r.host
        kopf[hdrs.X_FORWARDED_PROTO] = "https" if sicher else "http"
        try:
            async with leitung.request(
                r.method,
                ziel.with_query(r.query),
                headers=kopf,
                data=r.content if r.body_exists else None,
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=300, sock_connect=10),
            ) as a:
                if a.status == 401:  # vielleicht kennt der Supervisor die Anmeldung nicht mehr
                    self._sitzungen.pop(user.id, None)
                zurueck = CIMultiDict((k, v) for k, v in a.headers.items() if k.lower() not in _WEG_ZURUECK)
                zurueck["Content-Security-Policy"] = "frame-ancestors 'self'"
                zurueck["X-Frame-Options"] = "SAMEORIGIN"
                zurueck["X-Robots-Tag"] = "noindex, nofollow"
                if sicher:
                    zurueck["Strict-Transport-Security"] = "max-age=31536000"
                if must_be_empty_body(r.method, a.status):
                    return web.Response(status=a.status, headers=zurueck)
                antwort = web.StreamResponse(status=a.status, headers=zurueck)
                if a.content_type.startswith("text/") or a.content_type in ("application/json", "application/javascript", "image/svg+xml"):
                    antwort.enable_compression()
                await antwort.prepare(r)
                async for stueck in a.content.iter_any():
                    await antwort.write(stueck)
                await antwort.write_eof()
                return antwort
        except (aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.debug("App unter %s: %s", ziel.path, err)
            raise web.HTTPBadGateway from None
