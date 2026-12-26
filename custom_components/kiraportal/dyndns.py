"""Meldet die IPv6-Adresse von Home Assistant bei Strato, damit die Domain trotz wechselnder Adresse stimmt.

Der Router kann das nicht übernehmen: Er meldet seine eigene IPv6-Adresse, nicht die von Home Assistant.
"""

from __future__ import annotations

import asyncio
from base64 import b64encode
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta
import ipaddress
import logging
import socket
import time
from typing import Any

import aiohttp
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_track_time_interval

_LOGGER = logging.getLogger(__name__)
URL = "https://dyndns.strato.com/nic/update"
_TAKT = timedelta(minutes=5)
_PAUSE = 30 * 60  # nach einem Fehler nicht sofort wieder fragen, sonst sperrt der Anbieter
_IPV6_ADDR_PREFERENCES, _PREFER_SRC_PUBLIC = 72, 2  # Linux, fehlt im Modul socket


def eigene_ipv6() -> str:
    """Feste öffentliche IPv6-Adresse dieses Geräts oder leer. Es wird nichts gesendet."""
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as s:
            try:
                # Keine Wegwerf-Adresse nehmen: Die Freigabe im Router gilt nur für die feste
                s.setsockopt(socket.IPPROTO_IPV6, _IPV6_ADDR_PREFERENCES, _PREFER_SRC_PUBLIC)
            except OSError:
                pass
            s.connect(("2001:4860:4860::8888", 53))
            ip = ipaddress.ip_address(s.getsockname()[0].split("%")[0])
    except OSError:
        return ""
    return str(ip) if ip.is_global else ""


class DynDns:
    def __init__(self, hass: HomeAssistant, einst: Callable[[], dict[str, Any]], sichern: Callable[[], Awaitable[None]]) -> None:
        self.hass = hass
        self.gemeldet: dict[str, Any] = {}  # domain, adresse, zeit
        self.adresse = ""
        self.fehler = ""
        self._einst = einst
        self._sichern = sichern
        self._uhr: Callable[[], None] | None = None
        self._gesperrt_bis = 0.0
        self._lauf = asyncio.Lock()

    def stand(self) -> dict[str, Any]:
        e = self._einst()
        gilt = bool(self.adresse) and self.gemeldet.get("domain") == e["domain"] and self.gemeldet.get("adresse") == self.adresse
        return {"adresse": self.adresse, "gemeldet": gilt, "fehler": self.fehler}

    async def starten(self) -> None:
        """Neue Einstellungen gelten sofort, auch nach einem falschen Passwort."""
        self.stoppen()
        self._gesperrt_bis = 0.0
        self.fehler = ""
        self._uhr = async_track_time_interval(self.hass, self.pruefen, _TAKT)
        await self.pruefen()

    def stoppen(self) -> None:
        if self._uhr:
            self._uhr()
            self._uhr = None

    async def pruefen(self, _jetzt: datetime | None = None) -> None:
        async with self._lauf:
            self.adresse = await self.hass.async_add_executor_job(eigene_ipv6)
            e = self._einst()
            domain, passwort = e["domain"], e["dyndns_passwort"]
            if not domain or not passwort or not self.adresse or time.monotonic() < self._gesperrt_bis or self.stand()["gemeldet"]:
                return
            adresse = self.adresse
            try:
                async with async_get_clientsession(self.hass).get(
                    URL,
                    params={"hostname": domain, "myip": adresse},
                    headers={"Authorization": "Basic " + b64encode(f"{domain}:{passwort}".encode()).decode()},
                    timeout=aiohttp.ClientTimeout(total=20),
                    allow_redirects=False,
                ) as r:
                    antwort = "badauth" if r.status == 401 else ((await r.text()).split() or [str(r.status)])[0][:40]
            except (TimeoutError, aiohttp.ClientError):
                antwort = "keine Verbindung"
            if antwort in ("good", "nochg"):
                self.fehler = ""
                self.gemeldet = {"domain": domain, "adresse": adresse, "zeit": int(time.time())}
                await self._sichern()
                return
            if antwort == "badauth":
                self.fehler = "Strato lehnt die Anmeldung ab. Bitte Domain und DynDNS-Passwort prüfen."
                self._gesperrt_bis = float("inf")  # erst mit neuen Einstellungen wieder versuchen
            else:
                self.fehler = f"Die Adresse ließ sich bei Strato nicht melden ({antwort}). Nächster Versuch in 30 Minuten."
                self._gesperrt_bis = time.monotonic() + _PAUSE
            _LOGGER.warning(self.fehler)
