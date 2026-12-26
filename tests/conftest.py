"""Gemeinsames für die Tests: ein laufendes Portal, ein Benutzer „mama“, zwei nachgebaute ThinkKira-Geräte."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import patch

import aiohttp
from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.auth.providers.homeassistant import HassAuthProvider
from homeassistant.helpers import device_registry as dr, entity_registry as er
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry
import pytest_socket

from custom_components.kiraportal.const import DOMAIN


@pytest.fixture(autouse=True)
def eigene_integration(enable_custom_integrations):
    """Home Assistant lädt custom_components."""


@pytest.fixture(autouse=True)
def netz():
    pytest_socket.enable_socket()
    pytest_socket.socket_allow_hosts(["127.0.0.1"])


@pytest.fixture(autouse=True)
def ipv6():
    """Die Tests hängen nicht davon ab, ob der Rechner IPv6 hat."""
    with patch("custom_components.kiraportal.dyndns.eigene_ipv6", return_value="2a02:db9::5") as m:
        yield m


@pytest.fixture
async def anmeldung(local_auth) -> HassAuthProvider:
    return local_auth


async def benutzer(hass, p, name: str):
    await p.async_add_auth(name, "geheim-" + name)
    u = await hass.auth.async_create_user(name.title(), group_ids=[GROUP_ID_USER])
    await hass.auth.async_link_user(u, await p.async_get_or_create_credentials({"username": name}))
    return u


@pytest.fixture
async def mama(hass, anmeldung):
    await hass.auth.async_create_user("Besitzer")  # der erste Benutzer ist Besitzer und lässt sich nicht abschalten
    return await benutzer(hass, anmeldung, "mama")


@pytest.fixture
async def geraete(hass):
    for chip, name, nummer in (("aaa", "M5 Rucksack", 0x3989E81A), ("bbb", "SX Dach", 0x55667788)):
        e = MockConfigEntry(domain="thinkkira", unique_id=chip, title=name)
        e.add_to_hass(hass)
        e.runtime_data = SimpleNamespace(geraet=SimpleNamespace(nummer=nummer))
        g = dr.async_get(hass).async_get_or_create(config_entry_id=e.entry_id, identifiers={("thinkkira", chip)}, name=name, model="ThinkKira")
        for art, key, wert, attr in (
            ("binary_sensor", "verbunden", "on", {}),
            ("sensor", "akku", "77", {}),
            ("device_tracker", "standort", "not_home", {"latitude": 52.4, "longitude": 13.1}),
        ):
            x = er.async_get(hass).async_get_or_create(art, "thinkkira", f"{chip}_{key}", device_id=g.id, config_entry=e)
            hass.states.async_set(x.entity_id, wert, attr)


@pytest.fixture
async def portal(hass, mama, geraete, unused_tcp_port, hass_ws_client):
    e = MockConfigEntry(domain=DOMAIN)
    e.add_to_hass(hass)
    assert await hass.config_entries.async_setup(e.entry_id)
    p = e.runtime_data
    assert not p.laeuft  # frisch eingerichtet ist alles aus
    await p.aendern({
        "an": True,
        "port": unused_tcp_port,
        "zertifikat": "",
        "benutzer": {mama.id: {"an": True, "seiten": ["live", "geraete"], "geraete": ["aaa"]}},
    })
    assert p.laeuft, p.fehler
    yield p
    await p.stoppen()


class Besucher:
    def __init__(self, port: int) -> None:
        self.s = aiohttp.ClientSession(f"http://127.0.0.1:{port}", cookie_jar=aiohttp.CookieJar(unsafe=True))

    async def ruf(self, pfad: str, daten: dict | None = None, **kopf: str) -> tuple[int, dict]:
        kopf = {"X-Portal": "1"} | {k.replace("_", "-"): v for k, v in kopf.items()}
        async with self.s.request("GET" if daten is None else "POST", "/api/" + pfad, json=daten, headers=kopf) as r:
            return r.status, await r.json() if r.content_type == "application/json" else {"text": await r.text()}

    async def rein(self, name: str = "mama", passwort: str = "geheim-mama", **mehr: str) -> tuple[int, dict]:
        return await self.ruf("anmelden", {"name": name, "passwort": passwort, **mehr})


@pytest.fixture
async def web(portal):
    b = Besucher(portal.einst["port"])
    yield b
    await b.s.close()
