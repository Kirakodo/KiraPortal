"""Benutzer nur für das Portal."""

from __future__ import annotations

import json

from .conftest import benutzer

FREI = {"an": True, "seiten": ["live"], "geraete": ["aaa"]}


async def _neu(ruf, name="Oma", passwort="apfel-kuchen", **mehr):
    r = await ruf("konto", aktion="neu", name=name, passwort=passwort, **mehr)
    assert r["success"], r
    return next(b for b in r["result"]["benutzer"] if b["name"] == name)


async def test_ablauf(hass, portal, web, ruf) -> None:
    oma = await _neu(ruf)
    assert oma["eigen"] and oma["an"] and oma["seiten"] == []
    assert (await web.rein("oma", "apfel-kuchen"))[0] == 403  # noch keine Seite
    d = (await ruf("benutzer", user=oma["id"], neu={**FREI, "alias": ["Omi"]}))["result"]
    for name in ("oma", " OMA ", "omi"):
        st, d = await web.rein(name, "apfel-kuchen")
        assert st == 200 and d["name"] == "Oma" and [s["id"] for s in d["seiten"]] == ["live"], name
    assert [g["name"] for g in (await web.ruf("live"))[1]["geraete"]] == ["M5 Rucksack"]
    assert (await web.ruf("geraete"))[0] == 403
    assert "Oma" not in {u.name for u in await hass.auth.async_get_users()}

    # Sperren und wieder öffnen
    await ruf("benutzer", user=oma["id"], neu={**FREI, "an": False})
    assert (await web.ruf("ich"))[0] == 401
    assert (await web.rein("oma", "apfel-kuchen"))[0] == 403
    await ruf("benutzer", user=oma["id"], neu=FREI)
    assert (await web.rein("oma", "apfel-kuchen"))[0] == 200

    # Umbenennen lässt angemeldet, ein neues Passwort meldet ab
    assert (await ruf("konto", aktion="aendern", user=oma["id"], name="Oma Erna"))["success"]
    assert (await web.ruf("ich"))[1]["name"] == "Oma Erna"
    assert (await ruf("konto", aktion="aendern", user=oma["id"], passwort="birnen-kuchen"))["success"]
    assert (await web.ruf("ich"))[0] == 401
    assert (await web.rein("oma erna", "apfel-kuchen"))[0] == 401
    assert (await web.rein("oma erna", "birnen-kuchen"))[0] == 200

    d = (await ruf("konto", aktion="loeschen", user=oma["id"]))["result"]
    assert not any(b["eigen"] for b in d["benutzer"]) and oma["id"] not in portal.einst["benutzer"]
    assert (await web.ruf("ich"))[0] == 401
    assert (await web.rein("oma erna", "birnen-kuchen"))[0] == 401


async def test_passwort_bleibt_geheim(portal, ruf) -> None:
    oma = await _neu(ruf)
    pw = portal.einst["konten"][oma["id"]]["pw"]
    assert pw.startswith("$2b$") and "apfel" not in json.dumps(portal._inhalt())
    text = json.dumps((await ruf("lesen"))["result"])
    assert pw not in text and "konten" not in text


async def test_namen_und_grenzen(hass, portal, web, ruf, anmeldung) -> None:
    oma = await _neu(ruf)
    await ruf("benutzer", user=oma["id"], neu={**FREI, "alias": ["Omi"]})
    for name in ("mama", "OMA", "omi"):
        r = await ruf("konto", aktion="neu", name=name, passwort="apfel-kuchen")
        assert not r["success"] and "vergeben" in r["error"]["message"], name
    for passwort in ("kurz", "ä" * 37):
        assert not (await ruf("konto", aktion="neu", name="Opa", passwort=passwort))["success"]
    assert not (await ruf("konto", aktion="neu", name="Opa"))["success"]
    assert not (await ruf("konto", aktion="aendern", user="pk-weg", name="Opa"))["success"]
    assert not (await ruf("benutzer", user=oma["id"], neu={**FREI, "alias": ["oma"]}))["success"]
    assert (await web.rein("oma", "ä" * 100))[0] == 401
    # Bekommt Home Assistant später denselben Namen, gilt dort der Benutzer von Home Assistant
    await benutzer(hass, anmeldung, "oma")
    assert (await web.rein("oma", "apfel-kuchen"))[0] == 401


async def test_zu_viele_versuche(portal, web, ruf) -> None:
    oma = await _neu(ruf)
    await ruf("benutzer", user=oma["id"], neu=FREI)
    for _ in range(5):
        assert (await web.rein("oma", "falsch-falsch"))[0] == 401
    assert (await web.rein("oma", "apfel-kuchen"))[0] == 429
    assert portal.protokoll[0]["name"] == "oma"


async def test_nur_lokal(hass, portal, web, mama, ruf) -> None:
    await ruf("benutzer", user=mama.id, neu=FREI)
    assert (await web.rein())[0] == 200
    await hass.auth.async_update_user(mama, local_only=True)
    assert (await web.ruf("start"))[0] == 401
    d = (await ruf("lesen"))["result"]
    assert "nur im Heimnetz" in next(b for b in d["benutzer"] if b["id"] == mama.id)["hinweis"]
    d = (await ruf("setzen", neu={"ausgeblendet": [mama.id]}))["result"]
    assert d["einst"]["ausgeblendet"] == [mama.id]
