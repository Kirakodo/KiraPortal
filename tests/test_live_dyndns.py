"""Eigene Live-Seiten mit Webhook, DynDNS über die FRITZ!Box, Hauptdomain, Protokoll und Reihenfolge."""

from __future__ import annotations

import json
import time
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.kiraportal import dyndns
from custom_components.kiraportal.const import DOMAIN

from .conftest import benutzer

MELDUNG = {"id": "!1a2b3c4d", "name": "M5", "lat": 52.4, "lon": 13.1, "bat": 80, "every": 60, "fw": "1.0", "sos": False}


async def test_live_seite(hass, portal, web, mama, ruf, hass_client_no_auth) -> None:
    portal.ziel = AsyncMock(return_value="ja")  # in Tests gibt es kein DNS
    await ruf("setzen", neu={"adresse": "https://Portal.example.de/"})
    d = await ruf("live_seite", aktion="neu", titel="Wanderung")
    assert d["success"], d
    d = d["result"]
    seite = d["live_seiten"][0]
    hook = seite["adressen"]["portal"].removeprefix("https://portal.example.de")
    key = hook.rsplit("/", 1)[1]
    assert key not in json.dumps(d["einst"]) and len(key) == 32
    ha = await hass_client_no_auth()
    r = await ha.post(f"/api/webhook/{key}", json=MELDUNG)
    assert (r.status, await r.json()) == (200, {"ok": True})
    async with web.s.post(hook, json={**MELDUNG, "id": "!00000001", "name": "SX", "lat": 50, "sos": True, "sostext": "Hilfe"}) as r:
        assert r.status == 200
    async with web.s.post(hook, json={"id": "!1a2b3c4d", "name": "M5", "sos": False}) as r:  # ohne Position: alte bleibt
        assert r.status == 200
    for falsch in ({**MELDUNG, "id": "x"}, {**MELDUNG, "lat": 99}, {**MELDUNG, "lon": None}, [], {**MELDUNG, "name": "x" * 5000}):
        async with web.s.post(hook, json=falsch) as r:
            assert r.status == 400, falsch
    async with web.s.post("/hook/" + "0" * 32, json=MELDUNG) as r:
        assert r.status == 404
    async with web.s.get(hook + "?data=1&lite=1") as r:
        g = (await r.json())["devices"]
        assert g["!1a2b3c4d"]["lat"] == 52.4 and "route" not in g["!1a2b3c4d"]

    await web.rein()
    assert (await web.ruf(seite["id"]))[0] == 403  # erst nach der Freigabe
    await ruf("benutzer", user=mama.id, neu={"an": True, "seiten": [seite["id"]], "geraete": []})
    _st, d = await web.ruf(seite["id"])
    assert [(x["name"], x["ort"], x["akku"], x["sos"]) for x in d["geraete"]] == [("M5", [52.4, 13.1], None, None), ("SX", [50, 13.1], 80, "Hilfe")]
    assert key not in str(d)
    assert (await web.ruf("start"))[1]["kurz"][seite["id"]] == {"alle": 2, "zahl": 2, "sos": ["SX"]}

    # Weitere Links führen auf dieselbe Karte und lassen sich einzeln löschen
    x = (await ruf("live_seite", aktion="link_neu", seite=seite["id"], titel="GAT"))["result"]["live_seiten"][0]["links"][0]
    zweiter = x["adressen"]["portal"].removeprefix("https://portal.example.de")
    assert x["name"] == "GAT" and zweiter != hook
    async with web.s.post(zweiter, json={**MELDUNG, "id": "!00000002", "name": "GAT"}) as r:
        assert r.status == 200
    assert (await ha.post("/api/webhook/" + zweiter.rsplit("/", 1)[1], json={**MELDUNG, "id": "!00000002", "name": "GAT"})).status == 200
    assert "GAT" in [g["name"] for g in (await web.ruf(seite["id"]))[1]["geraete"]]
    assert (await ruf("live_seite", aktion="link_loeschen", seite=seite["id"], link=x["id"]))["result"]["live_seiten"][0]["links"] == []
    async with web.s.post(zweiter, json=MELDUNG) as r:
        assert r.status == 404
    async with web.s.post(hook, json=MELDUNG) as r:
        assert r.status == 200
    assert not (await ruf("live_seite", aktion="link_neu", seite=seite["id"]))["success"]

    await ruf("live_seite", aktion="schluessel", seite=seite["id"])
    assert (await ha.post(f"/api/webhook/{key}", json=MELDUNG)).status == 200  # Home Assistant verrät nicht, dass es den Webhook nicht gibt
    async with web.s.post(hook, json=MELDUNG) as r:
        assert r.status == 404
    d = (await ruf("live_seite", aktion="loeschen", seite=seite["id"]))["result"]
    assert d["live_seiten"] == [] and portal.live_seiten._d == {} and not portal.live_seiten._haken
    assert not (await ruf("live_seite", aktion="leeren", seite="lp-x"))["success"]


async def test_route_und_vergessen(portal) -> None:
    s = portal.live_seiten
    jetzt = time.time()
    with patch("custom_components.kiraportal.live_seiten.time.time") as t:
        for i in range(3):
            t.return_value = jetzt + i * 10
            assert s.melden("lp-a", {**MELDUNG, "lat": 52 + i})
        assert len(s.karte("lp-a")[0]["weg"]) == 3
        t.return_value = jetzt + 86415
        assert len(s.karte("lp-a")[0]["weg"]) == 1
        t.return_value = jetzt + 8 * 86400
        assert s.karte("lp-a") == []


async def test_hauptdomain(portal, web) -> None:
    await portal.aendern({"adresse": "portal.example.de"})
    for host, ziel in (("example.de", True), ("www.example.de", True), ("portal.example.de", False), ("boese.de", False), ("192.168.1.2", False)):
        async with web.s.get("/", headers={"Host": host}, allow_redirects=False) as r:
            assert r.headers.get("Location") == ("https://portal.example.de/" if ziel else None), host


async def test_hauptdomain_bei_alter_adresse(portal, web, aioclient_mock) -> None:
    """Zeigt die Adresse des Portals im Internet noch auf eine alte IPv6, öffnet es sich direkt auf der Hauptdomain."""
    await portal.aendern({"adresse": "portal.example.de"})
    neu, alt = "2a03:fc82:219:8900::1", "2a03:fc82:345:800::1"

    async def umleitung(portal_ip, erwartet):
        aioclient_mock.clear_requests()
        for name, ip in (("portal.example.de", portal_ip), ("example.de", neu)):
            antwort = {"Answer": [{"type": 5, "data": "x."}, {"type": 28, "data": ip}] if ip else []}
            aioclient_mock.get(f"https://dns.google/resolve?name={name}&type=AAAA", json=antwort)
        with patch("custom_components.kiraportal.server.eigene_ipv6", return_value=neu):
            assert await portal.ziel() == erwartet
        async with web.s.get("/", headers={"Host": "example.de"}, allow_redirects=False) as r:
            return r.status, r.headers.get("Location")

    assert await umleitung(neu, "ja") == (302, "https://portal.example.de/")
    assert await umleitung(alt, "nein") == (200, None)
    assert await umleitung("", "") == (302, "https://portal.example.de/")


async def test_dyndns(hass, portal, hass_client_no_auth, aioclient_mock) -> None:
    assert dyndns.adresse("2a03:fc82:23e:9500::/64", "fd2f::dea6:32ff:fe5a:4cf1") == "2a03:fc82:23e:9500:dea6:32ff:fe5a:4cf1"
    for falsch in ("fd00::/64", "", "2a03::/32x"):
        with pytest.raises(ValueError):
            dyndns.adresse(falsch, "::1")
    aioclient_mock.get(dyndns.URL, text="good 2a03::1")
    ha = await hass_client_no_auth()
    q = {"domain": "example.de", "user": "example.de", "ip": "100.115.1.1", "prefix": "2a03:fc82:23e:9500::/64", "pass": "ge&h+eim"}
    assert (await ha.get(dyndns.PFAD, params=q)).status == 403  # vom eigenen Rechner, so kommt auch die Cloud
    with patch.object(dyndns.web.Request, "remote", "192.168.178.1"), patch.object(dyndns, "eigene_ipv6", return_value="fd2f::dea6:32ff:fe5a:4cf1"):
        r = await ha.get(dyndns.PFAD, params=q)
        assert await r.text() == "good 2a03::1"
        _m, url, _d, kopf = aioclient_mock.mock_calls[0]
        assert url.query["myip"] == "2a03:fc82:23e:9500:dea6:32ff:fe5a:4cf1"  # CGNAT-IPv4 nicht melden
        assert kopf["Authorization"] == "Basic ZXhhbXBsZS5kZTpnZSZoK2VpbQ=="
        assert await (await ha.get(dyndns.PFAD, params={**q, "prefix": ""})).text() == "911"
    assert "ge&h" not in str(hass.data[DOMAIN]["dyndns"].stand)
    with patch.object(dyndns.web.Request, "remote", "8.8.8.8"):
        assert (await ha.get(dyndns.PFAD, params=q)).status == 403


async def test_protokoll_und_reihenfolge(portal, web, ruf) -> None:
    await web.rein(passwort="falsch")
    await web.rein("geheimes-passwort", "x")
    await ruf("setzen", neu={"reihenfolge": ["geraete", "live"], "nachricht": "Hallo ihr"})
    _st, d = await web.rein()
    assert [s["id"] for s in d["seiten"]] == ["geraete", "live"] and d["nachricht"] == "Hallo ihr"
    d = (await ruf("lesen"))["result"]
    assert [(p["name"], p["fehler"]) for p in d["protokoll"]] == [
        ("Mama", ""), ("Unbekannter Name", "Name oder Passwort falsch"), ("mama", "Name oder Passwort falsch")]
    assert [x["id"] for x in d["ordnung"]] == ["geraete", "live"]


async def test_alias(hass, portal, web, mama, anmeldung, ruf) -> None:
    papa = await benutzer(hass, anmeldung, "papa")
    neu = {"an": True, "seiten": ["live"], "geraete": []}
    d = (await ruf("benutzer", user=mama.id, neu={**neu, "alias": ["Mutti", " Oma ", "mutti"]}))["result"]
    assert next(b for b in d["benutzer"] if b["id"] == mama.id)["alias"] == ["mutti", "Oma"]
    assert next(b for b in d["benutzer"] if b["id"] == mama.id)["login"] == "mama"
    for name in ("MUTTI", " oma", "mama"):
        assert (await web.rein(name))[0] == 200, name
    assert (await web.rein("mutti", "geheim-papa"))[0] == 401
    for vergeben in ("Oma", "MAMA", "papa"):
        r = await ruf("benutzer", user=papa.id, neu={**neu, "alias": [vergeben]})
        assert not r["success"] and "vergeben" in r["error"]["message"]
    await ruf("benutzer", user=mama.id, neu=neu)  # ein anderer Schalter lässt die Aliasnamen stehen
    assert (await web.rein("oma"))[0] == 200
    await benutzer(hass, anmeldung, "oma")  # ein echter Benutzer mit dem Namen geht vor
    assert (await web.rein("oma"))[0] == 401
