"""Hauptdomain zum Portal: Die FRITZ!Box meldet über KiraPortal bei Strato.

Die FRITZ!Box kennt bei DynDNS nur ihre eigene IPv6-Adresse und das Präfix im Heimnetz. Sie ruft deshalb diese Adresse auf,
KiraPortal hängt an das Präfix die feste Endung von Home Assistant und gibt die Meldung an Strato weiter. Name und Passwort
bleiben in der FRITZ!Box, hier wird nichts davon gespeichert.
"""

from __future__ import annotations

from base64 import b64encode
import ipaddress
import logging
import re
import socket
import time
from typing import Any

import aiohttp
from aiohttp import web
from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

_LOGGER = logging.getLogger(__name__)
PFAD = "/api/kiraportal/dyndns"
URL = "https://dyndns.strato.com/nic/update"
_CGNAT = ipaddress.ip_network("100.64.0.0/10")


def eigene_ipv6() -> str:
    """IPv6-Adresse dieses Geräts oder leer. Es wird nichts gesendet."""
    try:
        with socket.socket(socket.AF_INET6, socket.SOCK_DGRAM) as s:
            s.connect(("2001:4860:4860::8888", 53))
            return str(ipaddress.ip_address(s.getsockname()[0].split("%")[0]))
    except OSError:
        return ""


def adresse(praefix: str, eigene: str) -> str:
    """Präfix der FRITZ!Box plus Endung von Home Assistant."""
    netz = ipaddress.IPv6Network(praefix if "/" in praefix else praefix + "/64", strict=False)
    if netz.prefixlen > 64 or not netz.network_address.is_global:
        raise ValueError("kein öffentliches Präfix")
    return str(ipaddress.IPv6Address(int(netz.network_address) | int(ipaddress.IPv6Address(eigene)) & (2**64 - 1)))


class DynDnsView(HomeAssistantView):
    url = PFAD
    name = "api:kiraportal:dyndns"
    requires_auth = False  # die FRITZ!Box kann sich nicht anmelden, dafür geht es nur aus dem Heimnetz

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.stand: dict[str, Any] = {}  # letzte Meldung für die Übersicht

    async def get(self, r: web.Request) -> web.Response:
        try:
            ip = ipaddress.ip_address((r.remote or "").split("%")[0])
        except ValueError:
            return web.Response(status=403)
        ip = getattr(ip, "ipv4_mapped", None) or ip
        # Über Home Assistant Cloud kommt eine Anfrage vom eigenen Rechner, deshalb zählt der nicht als Heimnetz
        if ip.is_loopback or not ip.is_private or "X-Forwarded-For" in r.headers:
            return web.Response(status=403)
        q = r.query
        domain, name, passwort = q.get("domain", ""), q.get("user", ""), q.get("pass", "")
        if not re.fullmatch(r"(?=.{4,200}\Z)[a-z0-9-]+(\.[a-z0-9-]+)+", domain) or not name or not passwort:
            return web.Response(text="notfqdn")
        try:
            v6 = adresse(q.get("prefix", ""), await self.hass.async_add_executor_job(eigene_ipv6))
        except ValueError:
            return self._ende(domain, "", "Die FRITZ!Box hat kein öffentliches IPv6-Präfix geschickt.", "911")
        ips = [v6]
        try:
            v4 = ipaddress.IPv4Address(q.get("ip", ""))
            if v4.is_global and v4 not in _CGNAT:  # hinter CGNAT führt die IPv4 nirgendwohin
                ips.insert(0, str(v4))
        except ValueError:
            pass
        try:
            async with async_get_clientsession(self.hass).get(
                URL,
                params={"hostname": domain, "myip": ",".join(ips)},
                headers={"Authorization": "Basic " + b64encode(f"{name}:{passwort}".encode()).decode()},
                timeout=aiohttp.ClientTimeout(total=20),
                allow_redirects=False,
            ) as a:
                antwort = "badauth" if a.status == 401 else (await a.text()).strip()[:100] or str(a.status)
        except (TimeoutError, aiohttp.ClientError):
            antwort = "911"
        ok = antwort.split()[0] in ("good", "nochg")
        text = "" if ok else "Strato lehnt die Anmeldung ab." if antwort == "badauth" else f"Strato antwortet: {antwort}"
        return self._ende(domain, v6, text, antwort)

    def _ende(self, domain: str, v6: str, fehler: str, antwort: str) -> web.Response:
        self.stand = {"domain": domain, "adresse": v6, "fehler": fehler, "zeit": int(time.time())}
        if fehler:
            _LOGGER.warning("DynDNS für %s: %s", domain, fehler)
        return web.Response(text=antwort)
