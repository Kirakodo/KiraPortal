"""Der Webserver des Portals. Er läuft auf einem eigenen Port, damit Home Assistant selbst nicht ins Internet muss.

Angemeldet wird mit den Benutzern von Home Assistant. Wer nichts freigegeben bekommen hat, kommt nicht hinein.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from copy import deepcopy
from datetime import datetime, timedelta
import hashlib
import ipaddress
import logging
from pathlib import Path
import secrets
import ssl
import time
from typing import Any

from aiohttp import web
from homeassistant.auth.models import User
from homeassistant.auth.providers.homeassistant import InvalidAuth
from homeassistant.core import HomeAssistant
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store

from .const import DOMAIN, SEITEN, VORGABE
from .daten import Daten
from .ha_apps import APPS, PFAD, HaApps
from .haus import Haus

_LOGGER = logging.getLogger(__name__)
_WEB = Path(__file__).parent / "web"
_DATEIEN = {
    "/": ("index.html", "text/html"),
    "/portal.js": ("portal.js", "text/javascript"),
    "/portal.css": ("portal.css", "text/css"),
    "/logo.svg": ("logo.svg", "image/svg+xml"),
    "/leaflet/leaflet.js": ("leaflet/leaflet.js", "text/javascript"),
    "/leaflet/leaflet.css": ("leaflet/leaflet.css", "text/css"),
}
_DAUER = 30 * 86400  # so lange bleibt man angemeldet
_JE_BENUTZER = 10  # gleichzeitige Anmeldungen
_FENSTER = 15 * 60
_VERSUCHE_IP, _VERSUCHE_NAME = 5, 20  # Fehlversuche je Fenster

_KOPF = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; "
    "img-src 'self' data: https://tile.openstreetmap.org; frame-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
    "Permissions-Policy": "geolocation=(), camera=(self), microphone=()",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "X-Robots-Tag": "noindex, nofollow",
}


def _hash(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def _netze(s: str) -> list[ipaddress.IPv4Network | ipaddress.IPv6Network]:
    return [ipaddress.ip_network(t.strip(), strict=False) for t in s.split(",") if t.strip()]


def _ip(s: str | None) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    ip = ipaddress.ip_address((s or "0.0.0.0").split("%")[0])
    return getattr(ip, "ipv4_mapped", None) or ip


class Portal:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.daten = Daten(hass)
        self.haus = Haus(hass)
        self.ha_apps = HaApps(hass)
        self.einst: dict[str, Any] = deepcopy(VORGABE)
        self.sitzungen: dict[str, dict[str, Any]] = {}
        self.fehler = ""
        self.https = False
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN, private=True, atomic_writes=True)
        self._runner: web.AppRunner | None = None
        self._tls: ssl.SSLContext | None = None
        self._uhr: Callable[[], None] | None = None
        self._versuche: dict[str, list[float]] = {}
        self._pruefen = asyncio.Semaphore(2)  # Kennwörter prüfen kostet Rechenzeit
        self._umbau = asyncio.Lock()
        self._dateien: dict[str, tuple[bytes, str, str]] = {}

    # ----- Einstellungen
    async def laden(self) -> None:
        d = await self._store.async_load() or {}
        alt = d.get("einst", {})
        self.einst |= {k: v for k, v in alt.items() if k in VORGABE}
        self.sitzungen = d.get("sitzungen", {})
        if alt.keys() - VORGABE.keys():  # Reste früherer Fassungen, zum Beispiel ein Passwort, nicht liegen lassen
            await self._store.async_save(self._inhalt())

    def _inhalt(self) -> dict[str, Any]:
        return {"einst": self.einst, "sitzungen": self.sitzungen}

    async def aendern(self, neu: dict[str, Any]) -> None:
        """Geprüfte Einstellungen übernehmen. Der Server startet nur neu, wenn sich an ihm etwas ändert."""
        alt = {k: self.einst[k] for k in ("an", "port", "zertifikat", "schluessel")}
        self.einst |= neu
        await self._store.async_save(self._inhalt())
        if alt != {k: self.einst[k] for k in alt}:
            await self.stoppen()
            await self.starten()

    # ----- Ein und aus
    @property
    def laeuft(self) -> bool:
        return self._runner is not None

    def _tls_laden(self) -> ssl.SSLContext | None:
        z, s = self.einst["zertifikat"], self.einst["schluessel"]
        if not z or not s or not Path(z).is_file() or not Path(s).is_file():
            return None
        ctx = self._tls or ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        ctx.load_cert_chain(z, s)
        return ctx

    def _dateien_laden(self) -> dict[str, tuple[bytes, str, str]]:
        out = {}
        for pfad, (datei, art) in _DATEIEN.items():
            roh = (_WEB / datei).read_bytes()
            out[pfad] = (roh, art, '"' + hashlib.sha256(roh).hexdigest()[:20] + '"')
        return out

    async def starten(self) -> None:
        async with self._umbau:
            self.fehler = ""
            if not self.einst["an"] or self._runner:
                return
            try:
                self._dateien = await self.hass.async_add_executor_job(self._dateien_laden)
                self._tls = await self.hass.async_add_executor_job(self._tls_laden)
            except (OSError, ssl.SSLError) as err:
                self.fehler = f"Das Zertifikat lässt sich nicht laden: {err}"
                _LOGGER.error(self.fehler)
                return
            self.https = self._tls is not None
            app = web.Application(client_max_size=8192, middlewares=[self._huelle])
            for pfad in _DATEIEN:
                app.router.add_get(pfad, self._datei)
            app.router.add_post("/api/anmelden", self._anmelden)
            app.router.add_post("/api/abmelden", self._abmelden)
            app.router.add_get("/api/ich", self._ich)
            app.router.add_get("/api/start", self._start)
            app.router.add_get("/api/live", self._live)
            app.router.add_get("/api/geraete", self._geraete)
            for seite in self.haus.seiten:
                app.router.add_get("/api/" + seite, self._haus)
            for seite in APPS:
                app.router.add_get("/api/" + seite, self._ha_app)
            app.router.add_route("*", PFAD + "{marke}/{rest:.*}", self._ha_app_inhalt)
            runner = web.AppRunner(app, access_log=None, handle_signals=False)
            await runner.setup()
            try:
                await web.TCPSite(runner, None, self.einst["port"], ssl_context=self._tls).start()
            except OSError as err:
                await runner.cleanup()
                self.fehler = f"Port {self.einst['port']} ist nicht frei: {err.strerror or err}"
                _LOGGER.error(self.fehler)
                return
            self._runner = runner
            self._uhr = async_track_time_interval(self.hass, self._erneuern, timedelta(hours=12))

    async def stoppen(self) -> None:
        async with self._umbau:
            if self._uhr:
                self._uhr()
                self._uhr = None
            if self._runner:
                await self._runner.cleanup()
                self._runner = None
            self._tls = None
            self.https = False

    async def _erneuern(self, _jetzt: datetime) -> None:
        """Ein erneuertes Zertifikat übernehmen und Abgelaufenes wegräumen."""
        if self._tls:
            try:
                await self.hass.async_add_executor_job(self._tls_laden)
            except (OSError, ssl.SSLError) as err:
                _LOGGER.warning("Zertifikat nicht erneuert: %s", err)
        jetzt = time.time()
        self.sitzungen = {k: s for k, s in self.sitzungen.items() if s["bis"] > jetzt}
        self._store.async_delay_save(self._inhalt, 5)

    # ----- Jede Anfrage
    def _woher(self, r: web.Request) -> tuple[ipaddress.IPv4Address | ipaddress.IPv6Address, bool]:
        """Adresse des Besuchers und ob er über HTTPS kommt. Angaben eines Proxys zählen nur vom eingetragenen Proxy."""
        ip, sicher = _ip(r.remote), r.secure
        netze = _netze(self.einst["proxy"])
        if not any(ip in n for n in netze):
            return ip, sicher
        for t in reversed(",".join(r.headers.getall("X-Forwarded-For", [])).split(",")):
            try:
                ip = _ip(t.strip()) if t.strip() else ip
            except ValueError:
                break
            if not any(ip in n for n in netze):
                break
        return ip, sicher or r.headers.get("X-Forwarded-Proto", "").split(",")[-1].strip() == "https"

    @web.middleware
    async def _huelle(self, r: web.Request, handler: Callable[[web.Request], Awaitable[web.StreamResponse]]) -> web.StreamResponse:
        ip, sicher = self._woher(r)
        r["ip"], r["sicher"] = ip, sicher
        try:
            if not sicher and not (ip.is_private or ip.is_loopback):
                # Ohne HTTPS könnte unterwegs jeder das Passwort mitlesen
                antwort: web.StreamResponse = web.Response(status=403, text="Das Portal ist von außen nur über https erreichbar.")
            elif r.path.startswith(PFAD):
                # Die App hat eigene Formulare. Fremde Seiten dürfen sie trotzdem nicht abschicken.
                herkunft = r.headers.get("Origin")
                if herkunft and herkunft.partition("://")[2] != r.host:
                    antwort = web.Response(status=403, text="Anfrage abgelehnt")
                else:
                    antwort = await handler(r)
                if antwort.prepared:
                    return antwort
                if antwort.headers.get("X-Frame-Options") == "SAMEORIGIN":
                    return antwort
            elif r.method == "POST" and (r.content_type != "application/json" or r.headers.get("X-Portal") != "1"):
                antwort = web.json_response({"fehler": "Anfrage abgelehnt"}, status=400)
            else:
                antwort = await handler(r)
        except web.HTTPException as err:
            antwort = web.Response(status=err.status, text=err.reason)
        except Exception:
            _LOGGER.exception("Fehler im Portal bei %s", r.path)
            antwort = web.Response(status=500, text="Das hat nicht geklappt.")
        antwort.headers.update(_KOPF)
        antwort.headers.setdefault("Cache-Control", "no-store")
        if sicher:
            antwort.headers["Strict-Transport-Security"] = "max-age=31536000"
        return antwort

    async def _datei(self, r: web.Request) -> web.Response:
        roh, art, marke = self._dateien[r.path]
        kopf = {"ETag": marke, "Cache-Control": "no-cache"}
        if r.headers.get("If-None-Match") == marke:
            return web.Response(status=304, headers=kopf)
        antwort = web.Response(body=roh, content_type=art, charset="utf-8", headers=kopf)
        antwort.enable_compression()
        return antwort

    # ----- Anmelden mit Home Assistant
    def _pw_marke(self, user: User) -> str:
        """Ändert sich mit dem Passwort. So endet eine Anmeldung, sobald es in Home Assistant geändert wird."""
        p = self.hass.auth.get_auth_provider("homeassistant", None)
        daten = getattr(p, "data", None)
        if daten is None:
            return ""
        namen = {daten.normalize_username(c.data["username"]) for c in user.credentials if c.auth_provider_type == "homeassistant"}
        return _hash("|".join(sorted(u["password"] for u in daten.users if daten.normalize_username(u["username"]) in namen)))

    def offen(self) -> dict[str, dict[str, str]]:
        """Alle eingeschalteten Seiten und Apps. Was hier fehlt, sieht niemand."""
        seiten = {s: {"titel": t} for s, t in SEITEN.items() if s in self.einst["aktiv"]}
        return seiten | {a["id"]: {"titel": a["titel"], "url": a["url"]} for a in self.einst["apps"] if a["an"]}

    def rechte(self, user: User | None) -> dict[str, Any] | None:
        if not user or not user.is_active or user.system_generated:
            return None
        b = self.einst["benutzer"].get(user.id) or {}
        seiten = [s for s in self.offen() if s in b.get("seiten", [])]
        return {"seiten": seiten, "geraete": set(b.get("geraete", []))} if b.get("an") and seiten else None

    def _gesperrt(self, schluessel: str, grenze: int) -> bool:
        ab = time.monotonic() - _FENSTER
        v = [t for t in self._versuche.get(schluessel, []) if t > ab]
        if v:
            self._versuche[schluessel] = v
        else:
            self._versuche.pop(schluessel, None)
        return len(v) >= grenze

    async def _pruefe_login(self, name: str, passwort: str) -> User | None:
        p = self.hass.auth.get_auth_provider("homeassistant", None)
        if p is None:
            return None
        async with self._pruefen:
            try:
                await p.async_validate_login(name, passwort)
            except InvalidAuth:
                return None
        gesucht = p.data.normalize_username(name)
        for u in await self.hass.auth.async_get_users():
            for c in u.credentials:
                if c.auth_provider_type == "homeassistant" and p.data.normalize_username(c.data["username"]) == gesucht:
                    return u if u.is_active and not u.system_generated else None
        return None

    async def _zweiter_schritt(self, user: User, code: str) -> bool | None:
        """Zwei-Faktor-Anmeldung aus Home Assistant. None: Der Code fehlt noch."""
        module = await self.hass.auth.async_get_enabled_mfa(user)
        if not module:
            return True
        m = self.hass.auth.get_auth_mfa_module(next(iter(module)))
        if m is None:
            return False
        if not code:
            if hasattr(m, "async_initialize_login_mfa_step"):
                await m.async_initialize_login_mfa_step(user.id)
            return None
        return await m.async_validate(user.id, {"code": code})

    async def _anmelden(self, r: web.Request) -> web.Response:
        try:
            d = await r.json()
            name, passwort, code = d["name"], d["passwort"], d.get("code") or ""
        except (ValueError, KeyError, TypeError, AttributeError):
            return web.json_response({"fehler": "Anfrage abgelehnt"}, status=400)
        if not all(isinstance(x, str) and len(x) <= 256 for x in (name, passwort, code)):
            return web.json_response({"fehler": "Anfrage abgelehnt"}, status=400)
        ip = r["ip"]
        netz = ip if ip.version == 4 else ipaddress.ip_network(f"{ip}/64", strict=False)
        k_ip, k_name = f"ip {netz}", "name " + _hash(name.strip().casefold())
        if len(self._versuche) > 5000:
            for k in list(self._versuche):
                self._gesperrt(k, 1)
        if self._gesperrt(k_ip, _VERSUCHE_IP) or self._gesperrt(k_name, _VERSUCHE_NAME):
            return web.json_response({"fehler": "Zu viele Versuche. Bitte in 15 Minuten nochmal."}, status=429)
        # Schon vor der Prüfung zählen, sonst rutschen viele gleichzeitige Versuche durch
        t = time.monotonic()
        for k in (k_ip, k_name):
            self._versuche.setdefault(k, []).append(t)

        user = await self._pruefe_login(name, passwort)
        zwei = await self._zweiter_schritt(user, code.strip()) if user else False
        if not user or zwei is False:
            _LOGGER.warning("Falsche Anmeldung am Portal von %s", ip)
            text = "Der Code stimmt nicht." if user else "Name oder Passwort stimmt nicht."
            return web.json_response({"fehler": text}, status=401)
        for k in (k_ip, k_name):
            if t in self._versuche.get(k, []):
                self._versuche[k].remove(t)
        if zwei is None:
            return web.json_response({"code": True})
        if not self.rechte(user):
            return web.json_response({"fehler": "Für dich ist noch nichts freigegeben."}, status=403)

        eigene = sorted((k for k, s in self.sitzungen.items() if s["user"] == user.id), key=lambda k: self.sitzungen[k]["bis"])
        for k in eigene[: max(0, len(eigene) - _JE_BENUTZER + 1)]:
            del self.sitzungen[k]
        token = secrets.token_urlsafe(32)
        self.sitzungen[_hash(token)] = {"user": user.id, "bis": time.time() + _DAUER, "pw": self._pw_marke(user)}
        self._store.async_delay_save(self._inhalt, 1)
        antwort = web.json_response(self._profil(user))
        antwort.set_cookie(self._keks(r), token, max_age=_DAUER, path="/", httponly=True, secure=r["sicher"], samesite="Strict")
        return antwort

    def _keks(self, r: web.Request) -> str:
        return "__Host-kiraportal" if r["sicher"] else "kiraportal"

    async def _wer(self, r: web.Request, seite: str | None = None) -> User:
        k = _hash(r.cookies.get(self._keks(r), ""))
        s = self.sitzungen.get(k)
        user = await self.hass.auth.async_get_user(s["user"]) if s and s["bis"] > time.time() else None
        rechte = self.rechte(user)
        if not s or not user or not rechte or not secrets.compare_digest(s["pw"], self._pw_marke(user)):
            if self.sitzungen.pop(k, None):
                self._store.async_delay_save(self._inhalt, 5)
            raise web.HTTPUnauthorized
        if seite and seite not in rechte["seiten"]:
            raise web.HTTPForbidden
        return user

    def abmelden(self, user_id: str) -> None:
        self.sitzungen = {k: s for k, s in self.sitzungen.items() if s["user"] != user_id}
        self._store.async_delay_save(self._inhalt, 1)

    async def _abmelden(self, r: web.Request) -> web.Response:
        if self.sitzungen.pop(_hash(r.cookies.get(self._keks(r), "")), None):
            self._store.async_delay_save(self._inhalt, 1)
        antwort = web.json_response({"ok": True})
        antwort.del_cookie(self._keks(r), path="/", secure=r["sicher"], httponly=True, samesite="Strict")
        return antwort

    # ----- Seiten
    def _profil(self, user: User) -> dict[str, Any]:
        rechte, offen = self.rechte(user) or {"seiten": []}, self.offen()
        return {"name": user.name or "", "seiten": [{"id": s, **offen[s]} for s in rechte["seiten"]]}

    async def _ich(self, r: web.Request) -> web.Response:
        return web.json_response(self._profil(await self._wer(r)))

    async def _erlaubt(self, user: User) -> list[dict[str, Any]]:
        rechte = self.rechte(user) or {"geraete": set()}
        return [g for g in await self.daten.alle(self.einst["live"]) if g["id"] in rechte["geraete"]]

    async def _haus(self, r: web.Request) -> web.Response:
        seite = r.path.rsplit("/", 1)[-1]
        await self._wer(r, seite)
        return web.json_response(await self.haus.seiten[seite](self.einst["quellen"].get(seite, [])))

    async def _ha_app(self, r: web.Request) -> web.Response:
        seite = r.path.rsplit("/", 1)[-1]
        await self._wer(r, seite)
        return web.json_response(await self.ha_apps.stand(seite))

    async def _ha_app_inhalt(self, r: web.Request) -> web.StreamResponse:
        user = await self._wer(r)
        rechte = self.rechte(user) or {"seiten": []}
        for seite in APPS:
            pfad = (await self.ha_apps.stand(seite)).get("pfad") if seite in rechte["seiten"] else None
            if pfad == f"{PFAD}{r.match_info['marke']}/":
                return await self.ha_apps.durchreichen(r, pfad, user, r["sicher"])
        raise web.HTTPNotFound

    async def _start(self, r: web.Request) -> web.Response:
        """Je freigegebener Seite eine Zeile. Auch die Seitenliste, damit neue Freigaben gleich erscheinen."""
        user = await self._wer(r)
        profil = self._profil(user)
        kurz: dict[str, Any] = {}
        for s in (x["id"] for x in profil["seiten"]):
            if s in self.haus.seiten:
                kurz[s] = await self.haus.kurz(s, self.einst["quellen"].get(s, []))
            elif s in APPS:
                kurz[s] = {}
            elif s in SEITEN:
                g = await self._erlaubt(user)
                sos = [x["name"] for x in g if isinstance(x.get("sos"), str)] if s == "live" else []
                kurz[s] = {"alle": len(g), "zahl": sum(bool(x["ort"] if s == "live" else x["online"]) for x in g), "sos": sos}
        return web.json_response({**profil, "kurz": kurz})

    async def _live(self, r: web.Request) -> web.Response:
        geraete = [
            {
                "name": g["name"],
                "ort": g["ort"],
                "zeit": int(g["ort_zeit"]) if g["ort"] else None,
                "akku": g["akku"],
                "sos": g.get("sos"),
            }
            for g in await self._erlaubt(await self._wer(r, "live"))
        ]
        return web.json_response({"jetzt": int(time.time()), "geraete": geraete})

    async def _geraete(self, r: web.Request) -> web.Response:
        felder = ("name", "modell", "online", "akku", "laedt")
        return web.json_response({"geraete": [{k: g[k] for k in felder} for g in await self._erlaubt(await self._wer(r, "geraete"))]})
