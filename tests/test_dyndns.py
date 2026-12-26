"""Die eigene IPv6-Adresse bei Strato melden."""

from __future__ import annotations

from custom_components.kiraportal.const import DOMAIN
from custom_components.kiraportal.dyndns import URL
from custom_components.kiraportal.server import Portal

NEU = {"domain": "portal.example", "dyndns_passwort": "geheim"}


async def test_melden_nur_bei_neuer_adresse(hass, portal, aioclient_mock, ipv6) -> None:
    aioclient_mock.get(URL, text="good 2a02:db9::5")
    await portal.dyndns.pruefen()
    assert aioclient_mock.call_count == 0  # ohne Domain wird nichts gemeldet
    await portal.aendern(NEU)
    assert dict(aioclient_mock.mock_calls[0][1].query) == {"hostname": "portal.example", "myip": "2a02:db9::5"}
    assert portal.dyndns.stand() == {"adresse": "2a02:db9::5", "gemeldet": True, "fehler": ""}
    await portal.dyndns.pruefen()
    p2 = Portal(hass)  # auch nach einem Neustart nicht doppelt melden
    await p2.laden()
    await p2.dyndns.pruefen()
    assert aioclient_mock.call_count == 1
    ipv6.return_value = "2a02:db9:1::5"
    await portal.dyndns.pruefen()
    assert aioclient_mock.call_count == 2
    ipv6.return_value = ""
    await portal.dyndns.pruefen()
    assert aioclient_mock.call_count == 2
    assert not portal.dyndns.stand()["gemeldet"]


async def test_fehler_ohne_dauerfeuer(portal, aioclient_mock) -> None:
    aioclient_mock.get(URL, text="badauth")
    await portal.aendern(NEU)
    assert "Passwort" in portal.dyndns.fehler
    await portal.dyndns.pruefen()
    assert aioclient_mock.call_count == 1
    aioclient_mock.clear_requests()
    aioclient_mock.get(URL, exc=TimeoutError())
    await portal.aendern({"dyndns_passwort": "neu"})
    await portal.dyndns.pruefen()
    assert aioclient_mock.call_count == 1
    assert "30 Minuten" in portal.dyndns.fehler


async def test_passwort_bleibt_geheim(hass, portal, hass_ws_client, aioclient_mock) -> None:
    aioclient_mock.get(URL, text="nochg")
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": f"{DOMAIN}/setzen", "neu": {**NEU, "domain": " https://Portal.Example/ "}})
    r = await ws.receive_json()
    assert r["result"]["einst"]["domain"] == "portal.example"
    assert r["result"]["dyndns"]["passwort"] is True
    assert "geheim" not in str(r)
    await ws.send_json_auto_id({"type": f"{DOMAIN}/setzen", "neu": {"domain": "kein name"}})
    assert not (await ws.receive_json())["success"]
