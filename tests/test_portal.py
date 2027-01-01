"""Anmelden, Freigaben und Schutz des Portals."""

from __future__ import annotations

from contextlib import suppress
import time
from unittest.mock import patch

from custom_components.kiraportal.const import DOMAIN
from custom_components.kiraportal.server import Portal

from .conftest import Besucher, benutzer


async def test_anmelden_und_sehen(portal, web) -> None:
    assert (await web.ruf("ich"))[0] == 401
    assert (await web.ruf("live"))[0] == 401
    st, d = await web.rein(" Mama ")
    assert (st, d["name"], [s["id"] for s in d["seiten"]]) == (200, "Mama", ["live", "geraete"])
    _st, d = await web.ruf("live")
    assert [(g["name"], g["ort"], g["akku"]) for g in d["geraete"]] == [("M5 Rucksack", [52.4, 13.1], 77)]  # SX ist nicht freigegeben
    _st, d = await web.ruf("geraete")
    assert d["geraete"] == [{"name": "M5 Rucksack", "modell": "ThinkKira", "online": True, "akku": 77, "laedt": False}]
    assert (await web.ruf("abmelden", {}))[0] == 200
    assert (await web.ruf("ich"))[0] == 401


async def test_nur_freigegebene_seiten(portal, web, mama) -> None:
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": ["aaa"]}}})
    await web.rein()
    assert (await web.ruf("live"))[0] == 403
    assert (await web.ruf("geraete"))[0] == 200
    await portal.aendern({"benutzer": {mama.id: {"an": False, "seiten": ["geraete"], "geraete": ["aaa"]}}})
    assert (await web.ruf("geraete"))[0] == 401
    assert (await web.rein())[0] == 403


async def test_ohne_freigabe(hass, portal, web, anmeldung) -> None:
    await benutzer(hass, anmeldung, "papa")
    st, d = await web.rein("papa", "geheim-papa")
    assert (st, "seiten" in d) == (403, False)


async def test_gleich_wie_home_assistant(hass, portal, web, mama, anmeldung) -> None:
    await web.rein()
    await anmeldung.async_change_password("mama", "neu")
    assert (await web.ruf("ich"))[0] == 401  # alte Anmeldung gilt nicht mehr
    assert (await web.rein())[0] == 401
    assert (await web.rein(passwort="neu"))[0] == 200
    await hass.auth.async_deactivate_user(mama)
    assert (await web.ruf("ich"))[0] == 401
    assert (await web.rein(passwort="neu"))[0] == 401


async def test_zweiter_faktor(hass, portal, web, mama) -> None:
    class Modul:
        async def async_validate(self, user_id, eingabe):
            return eingabe == {"code": "123456"}

    async def an(_user):
        return {"totp": "TOTP"}

    with patch.object(hass.auth, "async_get_enabled_mfa", an), patch.object(hass.auth, "get_auth_mfa_module", lambda _i: Modul()):
        assert await web.rein() == (200, {"code": True})
        assert (await web.ruf("ich"))[0] == 401
        assert (await web.rein(code="000000"))[0] == 401
        assert (await web.rein(code="123456"))[0] == 200


async def test_zu_viele_versuche(portal, web) -> None:
    for _ in range(5):
        assert (await web.rein(passwort="falsch"))[0] == 401
    assert (await web.rein())[0] == 429
    portal._versuche.clear()
    for _ in range(7):
        assert (await web.rein())[0] == 200  # richtige Anmeldungen zählen nicht


async def test_von_aussen_nur_https(portal, web) -> None:
    await portal.aendern({"proxy": "127.0.0.1"})
    draussen = {"X_Forwarded_For": "8.8.8.8"}
    assert (await web.ruf("ich", **draussen))[0] == 403
    assert (await web.ruf("ich", X_Forwarded_Proto="https", **draussen))[0] == 401
    st, _ = await web.ruf("anmelden", {"name": "mama", "passwort": "geheim-mama"}, X_Forwarded_Proto="https", **draussen)
    assert st == 200
    keks = next(iter(web.s.cookie_jar))
    assert keks.key == "__Host-kiraportal"
    assert keks["secure"] and keks["httponly"] and keks["samesite"] == "Strict"
    # Ohne eingetragenen Proxy zählen solche Angaben nicht: Der Besucher bleibt 127.0.0.1 ohne https
    await portal.aendern({"proxy": ""})
    assert (await web.ruf("ich", X_Forwarded_Proto="https", **draussen))[0] == 401


async def test_fremde_seite_kann_nichts_ausloesen(portal, web) -> None:
    async with web.s.post("/api/anmelden", data='{"name":"mama","passwort":"geheim-mama"}', headers={"Content-Type": "text/plain"}) as r:
        assert r.status == 400
    for falsch in ([], "x", {"name": 1, "passwort": 2}, {"name": "mama"}):
        assert (await web.ruf("anmelden", falsch))[0] == 400


async def test_dateien(portal, web) -> None:
    for pfad in (
        "/", "/app-maske.png", "/sw.js", "/portal.js", "/portal.css", "/logo.svg", "/app.webmanifest", "/app-192.png", "/app-512.png",
        "/anordnung.js", "/events.js", "/gesundheit.js", "/leaflet/leaflet.js",
    ):  # fmt: skip
        async with web.s.get(pfad) as r:
            assert r.status == 200
            assert "frame-ancestors 'none'" in r.headers["Content-Security-Policy"]
    for pfad in ("/../const.py", "/panel.js", "/api/", "/leaflet/", "/api/websocket", "/auth/token"):
        async with web.s.get(pfad) as r:
            assert r.status == 404


async def test_sitzung_bleibt_und_laeuft_ab(hass, portal, web) -> None:
    await web.rein()
    await portal._store.async_save(portal._inhalt())
    p2 = Portal(hass)
    await p2.laden()
    assert p2.sitzungen == portal.sitzungen
    assert all(len(k) == 64 for k in p2.sitzungen)  # nur der Fingerabdruck wird gespeichert
    for s in portal.sitzungen.values():
        s["bis"] = time.time() - 1
    assert (await web.ruf("ich"))[0] == 401


async def test_live_seite(hass, portal, web, mama, aioclient_mock) -> None:
    await portal.aendern({"live": "https://live.test/Live?k=abc", "benutzer": {mama.id: {"an": True, "seiten": ["live"], "geraete": ["aaa", "!0000abcd"]}}})
    jetzt = int(time.time())
    aioclient_mock.get("https://live.test/Live?k=abc&data=1&lite=1", json={"now": jetzt, "devices": {
        "!3989e81a": {"name": "M5", "lat": 53.5, "lon": 10, "recv": jetzt + 60, "bat": 40, "sos": True, "sostext": "Hilfe"},
        "!0000abcd": {"name": "GAT", "lat": 50, "lon": 8, "recv": jetzt - 600, "bat": 12},
        "!55667788": {"name": "SX", "lat": 1, "lon": 1, "recv": jetzt},
        "quatsch": 5,
    }})
    await web.rein()
    d = (await web.ruf("live"))[1]["geraete"]
    assert [(g["name"], g["ort"], g["akku"], g["sos"]) for g in d] == [("GAT", [50, 8], 12, None), ("M5 Rucksack", [53.5, 10], 77, "Hilfe")]
    assert aioclient_mock.call_count == 1
    portal.daten._live_t = 0
    aioclient_mock.clear_requests()
    aioclient_mock.get("https://live.test/Live?k=abc&data=1&lite=1", status=500)
    assert len((await web.ruf("live"))[1]["geraete"]) == 2  # letzter Stand bleibt
    assert "500" in portal.daten.live_fehler


async def test_verwaltung(hass, portal, mama, hass_ws_client, hass_read_only_access_token) -> None:
    ws = await hass_ws_client(hass)

    async def ruf(befehl, **d):
        await ws.send_json_auto_id({"type": "kiraportal/" + befehl, **d})
        return await ws.receive_json()

    d = (await ruf("lesen"))["result"]
    assert "Mama" in [b["name"] for b in d["benutzer"]]
    assert [g["name"] for g in d["geraete"]] == ["M5 Rucksack", "SX Dach"]
    d = (await ruf("benutzer", user=mama.id, neu={"an": True, "seiten": ["live"], "geraete": ["bbb"]}))["result"]
    assert next(b for b in d["benutzer"] if b["id"] == mama.id)["geraete"] == ["bbb"]
    assert not (await ruf("benutzer", user=mama.id, neu={"an": True, "seiten": ["admin"], "geraete": []}))["success"]
    for falsch in ({"port": 0}, {"proxy": "0.0.0.0/0"}, {"proxy": "x"}, {"live": "http://a.b/c"}, {"benutzer": {}}):
        assert not (await ruf("setzen", neu=falsch))["success"], falsch
    d = (await ruf("setzen", neu={"an": False}))["result"]
    assert not d["laeuft"] and not portal.laeuft
    fremd = await hass_ws_client(hass, hass_read_only_access_token)
    await fremd.send_json_auto_id({"type": "kiraportal/lesen"})
    assert (await fremd.receive_json())["error"]["code"] == "unauthorized"


async def test_alle_benutzer_und_personen(hass, portal, anmeldung, mama, hass_ws_client) -> None:
    papa = await benutzer(hass, anmeldung, "papa")
    await hass.auth.async_deactivate_user(papa)
    await hass.auth.async_create_system_user("Supervisor")
    hass.states.async_set("person.oma", "home", {"friendly_name": "Oma"})
    hass.states.async_set("person.mama", "home", {"friendly_name": "Mama", "user_id": mama.id})
    ws = await hass_ws_client(hass)
    await ws.send_json_auto_id({"type": "kiraportal/lesen"})
    b = [(x["name"], x["hinweis"].split(".")[0]) for x in (await ws.receive_json())["result"]["benutzer"]]
    assert ("Oma", "Nur eine Person, noch kein Benutzer") in b
    assert ("Papa", "In Home Assistant abgeschaltet") in b
    assert ("Besitzer", "Hat in Home Assistant keinen Namen mit Passwort") in b
    assert [h for n, h in b if n == "Mama"] == [""]
    assert "Supervisor" not in dict(b)


async def test_port_belegt_und_entladen(hass, portal) -> None:
    p2 = Portal(hass)
    await p2.aendern({"an": True, "port": portal.einst["port"], "zertifikat": ""})
    assert not p2.laeuft and "nicht frei" in p2.fehler
    e = hass.config_entries.async_entries(DOMAIN)[0]
    assert await hass.config_entries.async_unload(e.entry_id)
    assert not portal.laeuft
    b = Besucher(portal.einst["port"])
    ok = False
    with suppress(OSError):
        await b.ruf("ich")
        ok = True
    await b.s.close()
    assert not ok
    assert await hass.config_entries.async_setup(e.entry_id)
    await e.runtime_data.stoppen()


async def test_zertifikat(hass, portal, tmp_path) -> None:
    z, s = tmp_path / "z.pem", tmp_path / "s.pem"
    import subprocess  # noqa: PLC0415

    befehl = ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2", "-subj", "/CN=test", "-keyout", s, "-out", z]
    await hass.async_add_executor_job(lambda: subprocess.run(befehl, check=True, capture_output=True))
    await portal.aendern({"zertifikat": str(z), "schluessel": str(s)})
    assert portal.https and portal.laeuft, portal.fehler
    b = Besucher(portal.einst["port"])
    async with b.s.get(f"https://127.0.0.1:{portal.einst['port']}/api/ich", ssl=False) as r:
        assert r.status == 401
        assert "Strict-Transport-Security" in r.headers
    await b.s.close()
    s.write_text("kaputt")
    await portal.stoppen()
    await portal.starten()
    assert not portal.laeuft and "Zertifikat" in portal.fehler
