"""Der Webserver des Portals. Er läuft auf einem eigenen Port, damit Home Assistant selbst nicht ins Internet muss.

Angemeldet wird mit den Benutzern von Home Assistant oder mit eigenen nur für das Portal. Wer nichts freigegeben bekommen hat, kommt nicht hinein.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from copy import deepcopy
from datetime import datetime, timedelta
import hashlib
import ipaddress
import json
import logging
from pathlib import Path
import secrets
import ssl
import time
from typing import Any

import aiohttp
from aiohttp import web
from cryptography import x509
from homeassistant.auth.models import User
from homeassistant.auth.providers.homeassistant import InvalidAuth
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.helpers.storage import Store

from .ablaeufe import Ablaeufe
from .ansichten import setzen
from .arbeitszeit import Arbeitszeit
from .bestand import Bestand
from .const import DOMAIN, SEITEN, VORGABE, GrocyFehler
from .daten import Daten
from .designs import Designs
from .dyndns import eigene_ipv6
from .entwuerfe import Entwuerfe
from .fernbedienung import Fernbedienung
from .festtage import Festtage
from .gesundheit import Gesundheit, GesundheitFehler
from .ha_apps import APPS, PFAD, HaApps
from .haus import Haus
from .konten import Konto, aus, stimmt
from .live_seiten import LiveSeiten
from .produktdaten import Produktdaten
from .unterseiten import Unterseiten
from .vorhang import Vorhang

_LOGGER = logging.getLogger(__name__)
_WEB = Path(__file__).parent / "web"
_DNS = "https://dns.google/resolve"  # sieht, was auch Besucher von außen sehen
_ZIEL_TAKT = timedelta(minutes=5)
_DATEIEN = {
    "/": ("index.html", "text/html"),
    "/sw.js": ("sw.js", "text/javascript"),
    "/portal.js": ("portal.js", "text/javascript"),
    "/fernbedienung.js": ("fernbedienung.js", "text/javascript"),
    "/bestand.js": ("bestand.js", "text/javascript"),
    "/bestand-mehr.js": ("bestand-mehr.js", "text/javascript"),
    "/zxing.js": ("zxing.js", "text/javascript"),
    "/ablaeufe.js": ("ablaeufe.js", "text/javascript"),
    "/designer.js": ("designer.js", "text/javascript"),
    "/gesundheit.js": ("gesundheit.js", "text/javascript"),
    "/medikamente.js": ("medikamente.js", "text/javascript"),
    "/arbeitszeit.js": ("arbeitszeit.js", "text/javascript"),
    "/anordnung.js": ("anordnung.js", "text/javascript"),
    "/events.js": ("events.js", "text/javascript"),
    "/designs.js": ("designs.js", "text/javascript"),
    "/portal.css": ("portal.css", "text/css"),
    "/logo.svg": ("logo.svg", "image/svg+xml"),
    "/app.webmanifest": ("app.webmanifest", "application/manifest+json"),
    "/app-192.png": ("app-192.png", "image/png"),
    "/app-512.png": ("app-512.png", "image/png"),
    "/app-maske.png": ("app-maske.png", "image/png"),
    "/leaflet/leaflet.js": ("leaflet/leaflet.js", "text/javascript"),
    "/leaflet/leaflet.css": ("leaflet/leaflet.css", "text/css"),
}
_DAUER = 30 * 86400  # so lange bleibt man angemeldet
_JE_BENUTZER = 10  # gleichzeitige Anmeldungen
_FENSTER = 15 * 60
_VERSUCHE_IP, _VERSUCHE_NAME = 5, 20  # Fehlversuche je Fenster
_PROTOKOLL = 50  # letzte Anmeldungen
_HOOK = "/hook/"
_ENTWURF_MAX = 200_000  # Bytes, ein Entwurf mit allen Bildern

_KOPF = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; manifest-src 'self'; "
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


def _womit(agent: str) -> str:
    """Grob, mit welchem Gerät jemand kommt."""
    for wort, name in (("iPhone", "iPhone"), ("iPad", "iPad"), ("Android", "Android"), ("Windows", "Windows"), ("Mac OS", "Mac"), ("Linux", "Linux")):
        if wort in agent:
            return name
    return ""


def _logins(user: User) -> list[str]:
    """Womit sich ein Benutzer von Home Assistant anmeldet, in Kleinbuchstaben."""
    return [c.data["username"].strip().casefold() for c in user.credentials if c.auth_provider_type == "homeassistant"]


class Portal:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.version = ""
        self.daten = Daten(hass)
        self.haus = Haus(hass)
        self.entwuerfe = Entwuerfe(hass)
        self.designs = Designs(hass)
        self.fernbedienung = Fernbedienung(hass)
        self.gesundheit = Gesundheit(hass)
        self.arbeitszeit = Arbeitszeit(hass, self._meine_kalender)
        self.vorhang = Vorhang(hass, self.designs, self.entwuerfe)
        self.designs.dazu(self.vorhang, self.entwuerfe)
        self.ablaeufe = Ablaeufe(hass, self.designs, self.entwuerfe)
        self.festtage = Festtage(hass, self.designs, self.entwuerfe, self.ablaeufe)
        self.ha_apps = HaApps(hass)
        self.produktdaten = Produktdaten(hass, self.ha_apps)
        self.bestand = Bestand(self.ha_apps, self.produktdaten)
        self.live_seiten = LiveSeiten(hass, lambda: self.einst["live_seiten"])
        self.unterseiten = Unterseiten(hass)
        self.protokoll: list[dict[str, Any]] = []
        self.zertifikat: dict[str, Any] = {}
        self.einst: dict[str, Any] = deepcopy(VORGABE)
        self.sitzungen: dict[str, dict[str, Any]] = {}
        self.fehler = ""
        self.https = False
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN, private=True, atomic_writes=True)
        self._runner: web.AppRunner | None = None
        self._tls: ssl.SSLContext | None = None
        self._uhr: Callable[[], None] | None = None
        self._ziel_uhren: list[Callable[[], None]] = []
        self._ziel = ""
        self._gewarnt: tuple[dict[str, list[str]], str] = ({}, "")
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
        self.protokoll = d.get("protokoll", [])
        await self.live_seiten.laden()
        await self.arbeitszeit.laden()
        if self._ohne_alte_seiten() or alt.keys() - VORGABE.keys():  # Reste früherer Fassungen, zum Beispiel ein Passwort, nicht liegen lassen
            await self._store.async_save(self._inhalt())

    def _ohne_alte_seiten(self) -> bool:
        """Eingebaute Seiten, die es nicht mehr gibt, aus den Einstellungen nehmen. Eigene haben immer einen Bindestrich."""
        e, vorher = self.einst, deepcopy(self.einst)

        def gibt_es(s: str) -> bool:
            return s in SEITEN or "-" in s

        e["aktiv"] = [s for s in e["aktiv"] if gibt_es(s)]
        e["reihenfolge"] = [s for s in e["reihenfolge"] if gibt_es(s)]
        e["quellen"] = {s: x for s, x in e["quellen"].items() if gibt_es(s)}
        e["benutzer"] = {i: {**b, "seiten": [s for s in b.get("seiten", []) if gibt_es(s)]} for i, b in e["benutzer"].items()}
        return e != vorher

    def _inhalt(self) -> dict[str, Any]:
        return {"einst": self.einst, "sitzungen": self.sitzungen, "protokoll": self.protokoll}

    async def aendern(self, neu: dict[str, Any]) -> None:
        """Geprüfte Einstellungen übernehmen. Der Server startet nur neu, wenn sich an ihm etwas ändert."""
        alt = {k: self.einst[k] for k in ("an", "port", "zertifikat", "schluessel")}
        self.einst |= neu
        self.live_seiten.abgleichen()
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
            self.zertifikat = {}
            return None
        ctx = self._tls or ssl.create_default_context(ssl.Purpose.CLIENT_AUTH)
        ctx.load_cert_chain(z, s)
        c = x509.load_pem_x509_certificate(Path(z).read_bytes())
        try:
            namen = c.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)
        except x509.ExtensionNotFound:
            namen = []
        self.zertifikat = {"bis": int(c.not_valid_after_utc.timestamp()), "namen": namen}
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
            except (OSError, ValueError) as err:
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
            app.router.add_post("/api/ansicht", self._ansicht)
            app.router.add_get("/api/live", self._live)
            app.router.add_get("/api/geraete", self._geraete)
            for seite in self.haus.seiten:
                app.router.add_get("/api/" + seite, self._haus)
            app.router.add_get("/api/fernbedienung", self._fernbedienung)
            app.router.add_post("/api/fernbedienung", self._fernbedienung)
            app.router.add_get("/api/gesundheit", self._gesundheit)
            app.router.add_post("/api/gesundheit", self._gesundheit)
            app.router.add_get("/api/gesundheit/medikationsplan", self._frueherer_plan)
            app.router.add_get("/api/gesundheit/medikationsplan.pdf", self._medikationsplan)
            app.router.add_get("/api/arbeitszeit", self._arbeitszeit)
            app.router.add_post("/api/arbeitszeit", self._arbeitszeit)
            app.router.add_get("/api/arbeitszeit/zeiten.{art:pdf|csv}", self._stundenzettel)
            app.router.add_get("/api/vorhang", self._vorhang)
            app.router.add_post("/api/vorhang", self._vorhang)
            app.router.add_get("/api/designer", self._designer)
            app.router.add_post("/api/designer", self._designer)
            app.router.add_get("/api/ablaeufe", self._ablaeufe)
            app.router.add_post("/api/ablaeufe", self._ablaeufe)
            app.router.add_get("/api/events", self._events)
            app.router.add_post("/api/events", self._events)
            app.router.add_post("/api/designs", self._designs)
            app.router.add_get("/api/designs", self._designs)
            for seite in APPS:
                app.router.add_get("/api/" + seite, self._bestand)
                app.router.add_post("/api/" + seite, self._bestand)
            app.router.add_get("/api/{seite:lp-[a-z0-9]+}", self._live_seite)
            app.router.add_get("/api/{seite:us-[a-z0-9]+}", self._unterseite)
            app.router.add_get("/api/{seite:us-[a-z0-9]+}/{nr:[0-9]{1,3}}", self._unterseite)
            app.router.add_route("GET", _HOOK + "{key}", self._hook)
            app.router.add_route("POST", _HOOK + "{key}", self._hook)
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
            self._ziel_uhren = [async_call_later(self.hass, 5, self._ziel_pruefen), async_track_time_interval(self.hass, self._ziel_pruefen, _ZIEL_TAKT)]

    async def sichern(self) -> None:
        """Sofort speichern. Sonst schriebe der alte Stand nach einem Wechsel der Version über den neuen."""
        await self._store.async_save(self._inhalt())

    async def stoppen(self) -> None:
        async with self._umbau:
            if self._uhr:
                self._uhr()
                self._uhr = None
            while self._ziel_uhren:
                self._ziel_uhren.pop()()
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
            except (OSError, ValueError) as err:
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
            elif r.path.startswith(_HOOK):  # Geräte schicken keine Kopfzeilen des Portals, dafür gilt der geheime Schlüssel
                antwort = await handler(r)
            elif r.method == "POST" and (r.content_type != "application/json" or r.headers.get("X-Portal") != "1"):
                antwort = web.json_response({"fehler": "Anfrage abgelehnt"}, status=400)
            else:
                antwort = await handler(r)
                if r.path.startswith("/api/") and antwort.status == 200:
                    antwort.headers["X-Kira-Version"] = self.version  # damit offene Seiten eine neue Version bemerken
        except web.HTTPException as err:
            antwort = web.Response(status=err.status, text=err.reason)
        except Exception:
            _LOGGER.exception("Fehler im Portal bei %s", r.path)
            antwort = web.Response(status=500, text="Das hat nicht geklappt.")
        antwort.headers.update(_KOPF)
        if antwort.content_type == "application/pdf":  # sonst bleibt die PDF-Ansicht des Browsers leer
            antwort.headers["Content-Security-Policy"] = "frame-ancestors 'none'"
        antwort.headers.setdefault("Cache-Control", "no-store")
        if sicher:
            antwort.headers["Strict-Transport-Security"] = "max-age=31536000"
        return antwort

    async def _im_netz(self, name: str) -> list[str]:
        """IPv6-Adressen eines Namens, wie sie im Internet stehen. Der Router zu Hause kennt oft schon neuere."""
        try:
            async with async_get_clientsession(self.hass).get(_DNS, params={"name": name, "type": "AAAA"}, timeout=aiohttp.ClientTimeout(total=5)) as a:
                antwort = await a.json(content_type=None)
            return [str(ipaddress.IPv6Address(x["data"])) for x in antwort.get("Answer", []) if x["type"] == 28]
        except (TimeoutError, aiohttp.ClientError, ValueError, KeyError, TypeError, AttributeError):
            return []

    async def ziel(self) -> str:
        """Ob die eingetragene Adresse im Internet auf dieses Gerät zeigt: ja, nein oder leer für unbekannt."""
        adresse = self.einst["adresse"]
        eigene = await self.hass.async_add_executor_job(eigene_ipv6) if adresse else ""
        if not eigene or not ipaddress.ip_address(eigene).is_global:
            return ""
        haupt, falsch = adresse.partition(".")[2], {}
        for name in (adresse, haupt) if "." in haupt else (adresse,):
            if (ips := await self._im_netz(name)) and eigene not in ips:
                falsch[name] = ips
            elif name == adresse:
                self._ziel = "ja" if ips else ""
        if adresse in falsch:
            self._ziel = "nein"
        if falsch and (falsch, eigene) != self._gewarnt:
            for name, ips in falsch.items():
                _LOGGER.warning("%s zeigt im Internet auf %s, dieses Gerät hat aber %s", name, ", ".join(ips), eigene)
        self._gewarnt = (falsch, eigene)
        return self._ziel

    async def _ziel_pruefen(self, _jetzt: datetime) -> None:
        await self.ziel()

    async def _datei(self, r: web.Request) -> web.Response:
        roh, art, marke = self._dateien[r.path]
        kopf = {"ETag": marke, "Cache-Control": "no-cache"}
        if r.headers.get("If-None-Match") == marke:
            return web.Response(status=304, headers=kopf)
        antwort = web.Response(body=roh, content_type=art, charset="utf-8", headers=kopf)
        antwort.enable_compression()
        return antwort

    # ----- Anmelden
    async def benutzer(self, i: str) -> User | Konto | None:
        return aus(self.einst["konten"], i) or await self.hass.auth.async_get_user(i)

    def _pw_marke(self, user: User | Konto) -> str:
        """Ändert sich mit dem Passwort. So endet eine Anmeldung, sobald es geändert wird."""
        if isinstance(user, Konto):
            return _hash(user.pw)
        p = self.hass.auth.get_auth_provider("homeassistant", None)
        daten = getattr(p, "data", None)
        if daten is None:
            return ""
        namen = {daten.normalize_username(c.data["username"]) for c in user.credentials if c.auth_provider_type == "homeassistant"}
        return _hash("|".join(sorted(u["password"] for u in daten.users if daten.normalize_username(u["username"]) in namen)))

    def offen(self) -> dict[str, dict[str, str]]:
        """Alle eingeschalteten Seiten und Apps. Was hier fehlt, sieht niemand."""
        seiten = {s: {"titel": t} for s, t in SEITEN.items() if s in self.einst["aktiv"]}
        seiten |= {s["id"]: {"titel": s["titel"]} for s in self.einst["live_seiten"] if s["an"]}
        seiten |= {s["id"]: {"titel": s["titel"], "bild": s["bild"]} for s in self.einst["unterseiten"] if s["an"]}
        seiten |= {a["id"]: {"titel": a["titel"], "url": a["url"]} for a in self.einst["apps"] if a["an"]}
        platz = {s: i for i, s in enumerate(self.einst["reihenfolge"])}
        return dict(sorted(seiten.items(), key=lambda x: platz.get(x[0], len(platz))))

    def rechte(self, user: User | Konto | None) -> dict[str, Any] | None:
        # „Nur lokaler Zugriff“ gilt auch hier: Das Portal ist aus dem Internet erreichbar
        if not user or not user.is_active or user.system_generated or user.local_only:
            return None
        b = self.einst["benutzer"].get(user.id) or {}
        if b.get("zu"):  # zusammengefasst: Es gibt nur noch den Login des anderen
            return None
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

    def ha_namen(self) -> set[str]:
        """Alle Anmeldenamen aus Home Assistant."""
        p = self.hass.auth.get_auth_provider("homeassistant", None)
        return {p.data.normalize_username(u["username"]) for u in p.data.users} if p else set()

    def namen(self, ohne: str = "") -> set[str]:
        """Alles, womit man sich anmelden kann, in Kleinbuchstaben. Ein Benutzer lässt sich dabei auslassen."""
        eigene = {k["name"].casefold() for i, k in self.einst["konten"].items() if i != ohne}
        return self.ha_namen() | eigene | {a.casefold() for i, b in self.einst["benutzer"].items() if i != ohne for a in b.get("alias", [])}

    def _konto(self, name: str) -> Konto | None:
        """Eigener Benutzer mit diesem Namen. Benutzer von Home Assistant gehen vor."""
        klein = name.strip().casefold()
        if klein in self.ha_namen():
            return None
        return next((aus(self.einst["konten"], i) for i, k in self.einst["konten"].items() if k["name"].casefold() == klein), None)

    async def _echter_name(self, name: str) -> str:
        """Mit welchem Namen das Passwort geprüft wird: Aliasnamen und zusammengefasste Benutzer führen zum Login, der für sie gilt.

        Echte Namen gehen vor Aliasnamen.
        """
        klein, leute, echt = name.strip().casefold(), self.einst["benutzer"], True
        if klein in self.ha_namen():
            i = next((u.id for u in await self.hass.auth.async_get_users() if klein in _logins(u)), "")
        elif konto := self._konto(name):
            i = konto.id
        else:
            echt, i = False, next((i for i, b in leute.items() if klein in (a.casefold() for a in b.get("alias", []))), "")
        haupt = leute.get(i, {}).get("zu")
        if not i or (echt and not haupt) or not (user := await self.benutzer(haupt or i)):
            return name
        return user.name if isinstance(user, Konto) else next(iter(_logins(user)), name)

    async def _pruefe_login(self, name: str, passwort: str) -> User | Konto | None:
        if konto := self._konto(name):
            async with self._pruefen:
                return konto if await self.hass.async_add_executor_job(stimmt, passwort, konto.pw) else None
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

    async def _zweiter_schritt(self, user: User | Konto, code: str) -> bool | None:
        """Zwei-Faktor-Anmeldung aus Home Assistant. None: Der Code fehlt noch."""
        if isinstance(user, Konto):
            return True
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
        name = await self._echter_name(name)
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
            await self._notieren(r, user, name, "Code falsch" if user else "Name oder Passwort falsch")
            text = "Der Code stimmt nicht." if user else "Name oder Passwort stimmt nicht."
            return web.json_response({"fehler": text}, status=401)
        for k in (k_ip, k_name):
            if t in self._versuche.get(k, []):
                self._versuche[k].remove(t)
        if zwei is None:
            return web.json_response({"code": True})
        if not self.rechte(user):
            await self._notieren(r, user, name, "Nichts freigegeben")
            return web.json_response({"fehler": "Für dich ist noch nichts freigegeben."}, status=403)

        eigene = sorted((k for k, s in self.sitzungen.items() if s["user"] == user.id), key=lambda k: self.sitzungen[k]["bis"])
        for k in eigene[: max(0, len(eigene) - _JE_BENUTZER + 1)]:
            del self.sitzungen[k]
        token = secrets.token_urlsafe(32)
        self.sitzungen[_hash(token)] = {"user": user.id, "bis": time.time() + _DAUER, "pw": self._pw_marke(user)}
        await self._notieren(r, user, name, "")
        antwort = web.json_response(self._profil(user))
        antwort.set_cookie(self._keks(r), token, max_age=_DAUER, path="/", httponly=True, secure=r["sicher"], samesite="Strict")
        return antwort

    async def _notieren(self, r: web.Request, user: User | Konto | None, name: str, fehler: str) -> None:
        """Letzte Anmeldungen für die Verwaltung. Unbekannte Namen nicht aufheben: Oft tippt dort jemand sein Passwort."""
        if not user:
            wer = name.strip() if name.strip().casefold() in self.namen() else "Unbekannter Name"
        else:
            wer = user.name or "?"
        eintrag = {"zeit": int(time.time()), "name": wer, "ip": str(r["ip"]), "womit": _womit(r.headers.get("User-Agent", "")), "fehler": fehler}
        self.protokoll = [eintrag, *self.protokoll][:_PROTOKOLL]
        self._store.async_delay_save(self._inhalt, 1)

    def _keks(self, r: web.Request) -> str:
        return "__Host-kiraportal" if r["sicher"] else "kiraportal"

    async def _wer(self, r: web.Request, seite: str | None = None) -> User | Konto:
        k = _hash(r.cookies.get(self._keks(r), ""))
        s = self.sitzungen.get(k)
        user = await self.benutzer(s["user"]) if s and s["bis"] > time.time() else None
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
    def _profil(self, user: User | Konto) -> dict[str, Any]:
        rechte, offen = self.rechte(user) or {"seiten": []}, self.offen()
        return {"name": user.name or "", "nachricht": self.einst["nachricht"], "seiten": [{"id": s, **offen[s]} for s in rechte["seiten"]],
                "ansichten": self.einst["ansichten"].get(user.id, {})}  # fmt: skip

    async def _ansicht(self, r: web.Request) -> web.Response:
        """Jeder richtet sich seine Seiten selbst ein, nur für sich."""
        user = await self._wer(r)
        try:
            d = await r.json()
            if not isinstance(d, dict) or not isinstance(d.get("seite"), str) or "ansicht" not in d:
                raise ValueError("Anfrage abgelehnt")
            if d["seite"] != "start":
                await self._wer(r, d["seite"])
            alle = setzen(self.einst["ansichten"], user.id, d["seite"], d["ansicht"])
        except ValueError as err:
            return web.json_response({"fehler": "Anfrage abgelehnt" if isinstance(err, json.JSONDecodeError) else str(err)}, status=400)
        await self.aendern({"ansichten": alle})
        return web.json_response({"ansichten": alle.get(user.id, {})})

    async def _ich(self, r: web.Request) -> web.Response:
        return web.json_response(self._profil(await self._wer(r)))

    async def _erlaubt(self, user: User | Konto) -> list[dict[str, Any]]:
        rechte = self.rechte(user) or {"geraete": set()}
        return [g for g in await self.daten.alle(self.einst["live"]) if g["id"] in rechte["geraete"]]

    async def _haus(self, r: web.Request) -> web.Response:
        seite = r.path.rsplit("/", 1)[-1]
        await self._wer(r, seite)
        return web.json_response(await self.haus.seiten[seite](self.einst["quellen"].get(seite, [])))

    async def _fernbedienung(self, r: web.Request) -> web.Response:
        await self._wer(r, "fernbedienung")
        if r.method == "GET":
            return web.json_response(self.fernbedienung.stand())
        try:
            d = await r.json()
            ok = await self.fernbedienung.bedienen(d)
        except ValueError:
            d, ok = None, None
        if not ok:
            text = "Das geht gerade nicht." if ok is None else "Der Fernseher hat nicht reagiert."
            return web.json_response({"fehler": text}, status=400 if ok is None else 502)
        return web.json_response({} if "taste" in d else self.fernbedienung.stand())

    def _ids(self, user: User | Konto) -> set[str]:
        """Der Benutzer und alle, die mit ihm zusammengefasst sind."""
        return {user.id, *(i for i, b in self.einst["benutzer"].items() if b.get("zu") == user.id)}

    async def _gesundheit(self, r: web.Request) -> web.Response:
        ids = self._ids(await self._wer(r, "gesundheit"))
        try:
            return web.json_response(await self.gesundheit.befehl(await r.json(), ids) if r.method == "POST" else await self.gesundheit.stand(ids))
        except GesundheitFehler as err:
            return web.json_response({"fehler": str(err)}, status=502 if r.method == "POST" else 200)
        except ValueError as err:
            return web.json_response({"fehler": "Anfrage abgelehnt" if isinstance(err, json.JSONDecodeError) else str(err)}, status=400)

    async def _frueherer_plan(self, r: web.Request) -> web.Response:
        ids = self._ids(await self._wer(r, "gesundheit"))
        try:
            plan = await self.gesundheit.frueherer_plan(ids, r.query.get("stand", ""))
        except GesundheitFehler as err:
            return web.json_response({"fehler": str(err)}, status=502)
        except ValueError as err:
            return web.json_response({"fehler": str(err)}, status=400)
        if plan is None:
            raise web.HTTPNotFound
        return web.json_response(plan)

    async def _medikationsplan(self, r: web.Request) -> web.Response:
        ids = self._ids(await self._wer(r, "gesundheit"))
        try:
            pdf = await self.gesundheit.pdf(ids, r.query.get("stand"))
        except (GesundheitFehler, ValueError):
            pdf = None
        if pdf is None:
            raise web.HTTPNotFound
        art = "attachment" if "laden" in r.query else "inline"
        return web.Response(body=pdf[0], content_type="application/pdf", headers={"Content-Disposition": f'{art}; filename="{pdf[1]}"'})

    def _meine(self, user: User | Konto) -> list[str]:
        """Wie _ids, der eigene Login zuerst."""
        return [user.id, *sorted(self._ids(user) - {user.id})]

    def meine_ids(self, user: User) -> list[str]:
        """Für die Karten in Home Assistant: dieselben Logins wie im Portal, der bleibende zuerst."""
        b = self.einst["benutzer"]
        haupt = zu if (zu := (b.get(user.id) or {}).get("zu")) in b else user.id
        return [haupt, *sorted({user.id, *(i for i, x in b.items() if x.get("zu") == haupt)} - {haupt})]

    def darf(self, user: User, seite: str) -> bool:
        """Ob jemand eine Seite auch in Home Assistant sehen darf: Administratoren immer, sonst wie im Portal."""
        b = self.einst["benutzer"].get(self.meine_ids(user)[0]) or {}
        return user.is_admin or bool(b.get("an") and seite in b.get("seiten", []))

    async def _meine_kalender(self, ids: list[str]) -> list[dict[str, Any]]:
        """Die Kalender, die jemand für die Arbeitszeit wählen darf: Administratoren alle, sonst die freigegebenen und nur zum Lesen."""
        alle = self.arbeitszeit.termine.liste()
        for i in ids:
            if (u := await self.hass.auth.async_get_user(i)) and u.is_active and u.is_admin:
                return alle
        b, e = self.einst["benutzer"], self.einst
        darf = "kalender" in e["aktiv"] and any("kalender" in (b.get(i) or {}).get("seiten", []) for i in ids)
        return [{**k, "schreiben": False} for k in alle if darf and k["id"] in e["quellen"].get("kalender", [])]

    async def _arbeitszeit(self, r: web.Request) -> web.Response:
        ids = self._meine(await self._wer(r, "arbeitszeit"))
        try:
            return web.json_response(await self.arbeitszeit.befehl(await r.json(), ids) if r.method == "POST" else await self.arbeitszeit.stand(ids))
        except ValueError as err:
            return web.json_response({"fehler": "Anfrage abgelehnt" if isinstance(err, json.JSONDecodeError) else str(err)}, status=400)

    async def _stundenzettel(self, r: web.Request) -> web.Response:
        """Die eigenen Zeiten eines Zeitraums als PDF oder für Excel."""
        user = await self._wer(r, "arbeitszeit")
        return self.stundenzettel(r, self._meine(user), user.name or "")

    def stundenzettel(self, r: web.Request, ids: list[str], wer: str) -> web.Response:
        art = r.match_info["art"]
        try:
            roh, name = self.arbeitszeit.datei(ids, r.query.get("von"), r.query.get("bis"), art, wer)
        except ValueError as err:
            return web.Response(status=400, text=str(err))
        weg = "attachment" if "laden" in r.query or art == "csv" else "inline"
        typ = "application/pdf" if art == "pdf" else "text/csv"
        return web.Response(body=roh, content_type=typ, headers={"Content-Disposition": f'{weg}; filename="{name}"'})

    async def _vorhang(self, r: web.Request) -> web.Response:
        await self._wer(r, "vorhang")
        if r.method == "POST":
            try:
                ok = await self.vorhang.schalten(await r.json())
            except ValueError:
                ok = None
            if not ok:
                return web.json_response({"fehler": "Der Lichtvorhang hat nicht reagiert."}, status=400 if ok is None else 502)
        return web.json_response(await self.vorhang.stand())

    async def _designer(self, r: web.Request) -> web.Response:
        """Eigene Bilder für den Lichtvorhang. Die Anfrage darf größer sein als sonst im Portal."""
        user = await self._wer(r, "vorhang")
        try:
            roh = b""
            if r.method == "POST":
                async for teil in r.content.iter_chunked(65536):
                    roh += teil
                    if len(roh) > _ENTWURF_MAX:
                        raise web.HTTPRequestEntityTooLarge(_ENTWURF_MAX, len(roh))
            befehl = json.loads(roh) if roh else {"aktion": "liste"}
            return web.json_response(await self.entwuerfe.befehl(befehl, user.id, user.name or "", False))
        except (json.JSONDecodeError, UnicodeDecodeError):
            return web.json_response({"fehler": "Anfrage abgelehnt"}, status=400)
        except ValueError as err:
            return web.json_response({"fehler": str(err)}, status=400)

    async def _ablaeufe(self, r: web.Request) -> web.Response:
        user = await self._wer(r, "vorhang")
        try:
            befehl = await r.json() if r.method == "POST" else {"aktion": "liste"}
            return web.json_response(await self.ablaeufe.befehl(befehl, user.id, user.name or "", False))
        except ValueError as err:
            return web.json_response({"fehler": "Anfrage abgelehnt" if isinstance(err, json.JSONDecodeError) else str(err)}, status=400)

    async def _events(self, r: web.Request) -> web.Response:
        """Events an Festtagen und der Zeitplan des Lichtvorhangs."""
        await self._wer(r, "vorhang")
        try:
            return web.json_response(await self.festtage.befehl(await r.json() if r.method == "POST" else {"aktion": "liste"}))
        except ValueError as err:
            return web.json_response({"fehler": "Anfrage abgelehnt" if isinstance(err, json.JSONDecodeError) else str(err)}, status=400)

    async def _designs(self, r: web.Request) -> web.Response:
        await self._wer(r, "vorhang")
        try:
            return web.json_response(await self.designs.befehl(await r.json() if r.method == "POST" else {"aktion": "liste"}))
        except ValueError as err:
            return web.json_response({"fehler": "Anfrage abgelehnt" if isinstance(err, json.JSONDecodeError) else str(err)}, status=400)

    async def _bestand(self, r: web.Request) -> web.Response:
        """Vorräte und Einkaufsliste. „pfad“ öffnet das vollständige Grocy."""
        user = await self._wer(r, "grocy")
        app = await self.ha_apps.stand("grocy")
        if "fehler" in app:
            return web.json_response(app)
        try:
            return web.json_response(app | await self.bestand.antwort(await r.json() if r.method == "POST" else {"aktion": "lesen"}, user))
        except GrocyFehler as err:
            return web.json_response({**app, "fehler": str(err)}, status=502 if r.method == "POST" else 200)
        except ValueError as err:
            return web.json_response({"fehler": "Anfrage abgelehnt" if isinstance(err, json.JSONDecodeError) else str(err)}, status=400)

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
            elif s == "fernbedienung":
                kurz[s] = self.fernbedienung.kurz()
            elif s == "gesundheit":
                kurz[s] = await self.gesundheit.kurz(self._ids(user))
            elif s == "arbeitszeit":
                kurz[s] = self.arbeitszeit.kurz(self._meine(user))
            elif s == "vorhang":
                kurz[s] = await self.vorhang.kurz()
            elif s.startswith("lp-"):
                g = self.live_seiten.karte(s)
                kurz[s] = {"alle": len(g), "zahl": sum(bool(x["ort"]) for x in g), "sos": [x["name"] for x in g if x["sos"] is not None]}
            elif s in APPS:
                kurz[s] = await self.bestand.kurz(user)
            elif s in SEITEN:
                g = await self._erlaubt(user)
                sos = [x["name"] for x in g if isinstance(x.get("sos"), str)] if s == "live" else []
                kurz[s] = {"alle": len(g), "zahl": sum(bool(x["ort"] if s == "live" else x["online"]) for x in g), "sos": sos}
        return web.json_response({**profil, "kurz": kurz})

    async def _live_seite(self, r: web.Request) -> web.Response:
        seite = r.match_info["seite"]
        await self._wer(r, seite)
        geraete = self.live_seiten.karte(seite)
        return web.json_response({"jetzt": int(time.time()), "fehler": "" if geraete else "Noch hat sich kein Gerät gemeldet.", "geraete": geraete})

    async def _unterseite(self, r: web.Request) -> web.Response:
        i, nr = r.match_info["seite"], r.match_info.get("nr")
        await self._wer(r, i)
        seite = next((s for s in self.einst["unterseiten"] if s["id"] == i), None)
        if seite is None:
            raise web.HTTPNotFound
        return web.json_response(self.unterseiten.inhalt(seite)) if nr is None else await self.unterseiten.datei(seite, int(nr))

    async def _hook(self, r: web.Request) -> web.Response:
        return await self.live_seiten.anfrage(r.match_info["key"], r)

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
