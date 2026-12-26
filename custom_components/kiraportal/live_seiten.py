"""Eigene Live-Seiten: ThinkKira-Geräte melden ihre Position an eine geheime Webhook-Adresse.

Format wie bei der Live-Seite auf devsven.de (ThinkKiraM5, web/live/live.php). Am Gerät ändert sich nur die Adresse.
Die Adresse gibt es doppelt: über das Portal (nur IPv6, wenn der Anschluss keine IPv4 hat) und als Webhook von Home Assistant,
der über Home Assistant Cloud auch aus Netzen ohne IPv6 erreichbar ist.
"""

from __future__ import annotations

from collections.abc import Callable
import json
import re
import secrets
import time
from typing import Any

from aiohttp import web
from homeassistant.components import webhook
from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .daten import _ganz, _ort

_ROUTE_S = 86400  # Weg der letzten 24 Stunden
_PUNKTE = 2000
_VERGESSEN_S = 7 * 86400
_ABSTAND_S = 5
_GERAETE = 50  # je Seite
_LAENGE = 4096
_FELD = re.compile(r"[a-z][a-z0-9_]{0,23}")
_EIGENE = {"id", "route", "recv", "posrecv", "ohneort", "lat", "lon"}


def neuer_schluessel() -> str:
    return secrets.token_hex(16)  # kurz genug für das Adressfeld der Geräte (159 Zeichen)


def _schluessel(s: dict[str, Any]) -> list[str]:
    """Alle geheimen Schlüssel einer Seite: der erste und die weiteren Links."""
    return [s["key"], *(x["key"] for x in s.get("links", []))]


class LiveSeiten:
    def __init__(self, hass: HomeAssistant, seiten: Callable[[], list[dict[str, Any]]]) -> None:
        self.hass = hass
        self._seiten = seiten
        self._d: dict[str, dict[str, dict[str, Any]]] = {}  # Seite -> Kennung -> Gerät
        self._store: Store[dict[str, Any]] = Store(hass, 1, DOMAIN + "_live", private=True, atomic_writes=True)
        self._haken: set[str] = set()

    async def laden(self) -> None:
        self._d = await self._store.async_load() or {}
        self.abgleichen()

    def abgleichen(self) -> None:
        """Webhooks und Daten passend zu den angelegten Seiten."""
        soll = {k for s in self._seiten() if s["an"] for k in _schluessel(s)}
        for k in self._haken - soll:
            webhook.async_unregister(self.hass, k)
        for k in soll - self._haken:
            webhook.async_register(self.hass, DOMAIN, "KiraPortal Live-Seite", k, self._webhook, allowed_methods=("POST", "GET"))
        self._haken = soll
        weg = self._d.keys() - {s["id"] for s in self._seiten()}
        for i in weg:
            del self._d[i]
        if weg:
            self._sichern(1)

    async def stoppen(self) -> None:
        for k in self._haken:
            webhook.async_unregister(self.hass, k)
        self._haken = set()
        await self._store.async_save(self._d)

    def leeren(self, seite: str) -> None:
        if self._d.pop(seite, None):
            self._sichern(1)

    def _sichern(self, sekunden: float) -> None:
        self._store.async_delay_save(lambda: self._d, sekunden)

    def _aufraeumen(self, seite: str) -> dict[str, dict[str, Any]]:
        jetzt = time.time()
        d = {i: g for i, g in self._d.get(seite, {}).items() if jetzt - g["recv"] < _VERGESSEN_S}
        for g in d.values():
            g["route"] = [p for p in g["route"] if jetzt - p[2] <= _ROUTE_S][-_PUNKTE:]
        self._d[seite] = d
        return d

    # ----- Vom Gerät
    async def _webhook(self, _hass: HomeAssistant, schluessel: str, r: web.Request) -> web.Response:
        return await self.anfrage(schluessel, r)

    async def anfrage(self, schluessel: str, r: web.Request) -> web.Response:
        gesucht = schluessel.encode()
        seite = next((s["id"] for s in self._seiten() if s["an"] for k in _schluessel(s) if secrets.compare_digest(k.encode(), gesucht)), None)
        if seite is None:
            return web.json_response({"ok": False}, status=404)
        if r.method != "POST":  # Geräte lesen die Positionen der anderen („Hinnavigieren“)
            if "data" not in r.query:
                return web.Response(text="Diese Adresse gehört in das ThinkKira-Gerät. Die Karte steht im Portal.")
            felder = {i: {k: v for k, v in g.items() if k != "route"} | {"recv": g["posrecv"]} for i, g in self._aufraeumen(seite).items() if "lat" in g}
            return web.json_response({"now": int(time.time()), "devices": felder})
        roh = await r.content.read(_LAENGE + 1)
        while len(roh) <= _LAENGE and (mehr := await r.content.read(_LAENGE + 1 - len(roh))):
            roh += mehr
        try:
            ok = len(roh) <= _LAENGE and self.melden(seite, json.loads(roh))
        except (ValueError, RecursionError):
            ok = False
        return web.json_response({"ok": ok}, status=200 if ok else 400)

    def melden(self, seite: str, e: Any) -> bool:
        """Eine Meldung übernehmen. Ohne lat/lon heißt sie: eingeschaltet, aber noch keine Position."""
        if not isinstance(e, dict) or not re.fullmatch(r"![0-9a-f]{8}", str(e.get("id"))):
            return False
        ort = _ort(e.get("lat"), e.get("lon"))
        if not ort and ("lat" in e or "lon" in e):
            return False
        d, kn, jetzt = self._aufraeumen(seite), e["id"], int(time.time())
        alt = d.get(kn)
        if alt is None and len(d) >= _GERAETE:
            return False
        alt = alt or {"route": []}
        neu: dict[str, Any] = {}
        for k, v in list(e.items())[:60]:
            if k in _EIGENE or not _FELD.fullmatch(k):
                continue
            if isinstance(v, str):
                neu[k] = re.sub(r"[\x00-\x1f]", "", v)[:160]
            elif isinstance(v, (bool, int, float)) and abs(v) < 1e15:  # auch NaN fällt hier heraus
                neu[k] = v
        neu["name"] = str(neu.get("name") or "").strip()[:40] or kn
        neu |= {"recv": jetzt, "route": alt["route"]}
        if ort:
            neu |= {"lat": round(ort[0], 7), "lon": round(ort[1], 7), "posrecv": jetzt}
            if not neu["route"] or jetzt - neu["route"][-1][2] >= _ABSTAND_S:
                neu["route"] = [*neu["route"], [neu["lat"], neu["lon"], jetzt]][-_PUNKTE:]
        else:
            neu |= {k: alt[k] for k in ("lat", "lon", "posrecv") if k in alt}
        d[kn] = neu
        self._sichern(60)
        return True

    # ----- Für Portal und Verwaltung
    def karte(self, seite: str) -> list[dict[str, Any]]:
        out = []
        for g in self._aufraeumen(seite).values():
            akku = _ganz(g.get("bat"))
            out.append({
                "name": g["name"],
                "ort": [g["lat"], g["lon"]] if "lat" in g else None,
                "zeit": g.get("posrecv"),
                "akku": akku if akku is not None and 0 <= akku <= 100 else None,
                "sos": str(g.get("sostext") or "")[:160] if g.get("sos") is True else None,
                "weg": [p[:2] for p in g["route"]],
            })
        return sorted(out, key=lambda g: g["name"].lower())

    def stand(self, seite: str) -> list[dict[str, Any]]:
        return [{"id": i, "name": g["name"], "zeit": g["recv"], "ort": "lat" in g} for i, g in self._aufraeumen(seite).items()]

    def adressen(self, schluessel: str, portal: str) -> dict[str, str]:
        pfad = webhook.async_generate_path(schluessel)
        cloud = ""
        try:
            from homeassistant.components import cloud as c  # noqa: PLC0415

            cloud = c.async_remote_ui_url(self.hass) + pfad
        except Exception:  # noqa: BLE001 – ohne Cloud oder ohne Fernzugriff gibt es diese Adresse nicht
            pass
        return {"cloud": cloud, "portal": f"https://{portal}/hook/{schluessel}" if portal else ""}
