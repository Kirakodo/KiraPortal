"""Abläufe für den Lichtvorhang: zerlegen, planen, abspielen."""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timedelta
import json
from pathlib import Path
import time
from unittest.mock import patch

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_capture_events, async_fire_time_changed, async_mock_service
import voluptuous as vol

from custom_components.kiraportal import ablaeufe as mod, pixel
from custom_components.kiraportal.ablaeufe import fuellen, termine
from custom_components.kiraportal.entwuerfe import BILDER, ORDNER

PLAN = {"an": False, "art": "einmal", "datum": "", "uhr": "23:30", "tage": []}
TEXT = {"typ": "text", "text": "Guten Rutsch", "farbe": "#ffaa00", "hinter": "sterne", "lauf": False, "sek": 60}
ZAEHLEN = {"typ": "countdown", "ziel": "00:00", "farbe": "#ffaa00", "danach": "{jahr}"}
AUS = {"typ": "aus"}


def _ablauf(*schritte, **mehr):
    return {"name": "Silvester", "wiederholen": False, "schritte": list(schritte), "plan": PLAN, **mehr}


@pytest.fixture
async def offen(hass, portal, mama, tmp_path, web):
    await hass.config.async_set_time_zone("Europe/Berlin")
    portal.entwuerfe._ordner = tmp_path / ORDNER
    await portal.aendern({"aktiv": ["geraete", "vorhang"], "benutzer": {mama.id: {"an": True, "seiten": ["vorhang"], "geraete": []}}})
    await web.rein()
    return tmp_path / ORDNER


def _um(*a) -> datetime:
    return datetime(*a, tzinfo=dt_util.get_default_time_zone())


async def test_countdown_wird_zerlegt(portal, offen) -> None:
    """Je Minute ein Standbild, die letzte Minute live, danach geht es lückenlos weiter."""
    a = _ablauf(TEXT, ZAEHLEN, {**TEXT, "text": "{jahr}"}, AUS)
    s = list(portal.ablaeufe.stuecke(a, _um(2026, 12, 31, 23, 55, 30)))
    for x, y in zip(s, s[1:], strict=False):
        assert x.bis == y.ab
    assert [(f"{x.ab:%H:%M:%S}", x.live) for x in s if x.schritt == 1] == [("23:56:30", False), ("23:57:00", False), ("23:58:00", False), ("23:59:00", True)]
    assert all(len(x.machen()) == 1 for x in s if x.schritt == 1 and not x.live)
    assert s[1].machen() == pixel.text("Noch 4 Min", (255, 170, 0), "", False, 1)
    assert all(len(x.machen()) <= BILDER for x in s if x.schritt in (0, 2))
    assert (s[-2].bis, s[-1].schritt) == (_um(2027, 1, 1, 0, 1), 3)
    uhr = list(portal.ablaeufe.stuecke(_ablauf({"typ": "uhr", "farbe": "#ffffff", "hinter": "", "sek": 120}, AUS), _um(2026, 12, 31, 12, 0, 40)))
    assert [f"{x.ab:%H:%M:%S}" for x in uhr] == ["12:00:40", "12:01:00", "12:02:00", "12:02:40"]


async def test_plan_der_letzten_minute(portal, offen) -> None:
    ziel = _um(2027, 1, 1)
    null = ziel.timestamp()
    plan = portal.ablaeufe._live(ZAEHLEN, _um(2026, 12, 31, 23, 59), ziel)
    assert [round(soll - null) for soll, _, _ in plan] == [*range(-60, 1), 4]
    assert [len(d["bilder"]) for _, _, d in plan] == [1] * 61 + [BILDER]
    assert base64.b64decode(plan[59][2]["bilder"][0]["rgb"]) == pixel.zahl(1, (255, 170, 0))
    assert base64.b64decode(plan[60][2]["bilder"][0]["rgb"]) == pixel.text("2027", (255, 255, 255), "", False, 1)[0][1]
    assert len(portal.ablaeufe._live({**ZAEHLEN, "danach": ""}, _um(2026, 12, 31, 23, 59, 50), ziel)) == 12


def test_langer_text_geht_nicht_verloren() -> None:
    assert len(pixel.text("Hallo Welt", (1, 2, 3), "", True, BILDER)) == 2
    lang = "eins zwei drei vier fünf sechs sieben acht neun zehn"
    teile = pixel._teilen(lang, BILDER)
    assert len(teile) <= BILDER
    assert " ".join(teile) == lang.upper()


async def test_termine_und_platzhalter() -> None:
    jetzt = _um(2026, 12, 26, 21, 0)
    assert termine({**PLAN, "datum": "2026-12-31"}, jetzt) == (None, _um(2026, 12, 31, 23, 30))
    assert termine({**PLAN, "art": "jaehrlich", "datum": "2020-12-31"}, jetzt) == (_um(2025, 12, 31, 23, 30), _um(2026, 12, 31, 23, 30))
    # Der 26.12.2026 ist ein Samstag
    assert termine({**PLAN, "art": "taeglich", "uhr": "20:00", "tage": [5]}, jetzt) == (_um(2026, 12, 26, 20, 0), _um(2027, 1, 2, 20, 0))
    assert termine({**PLAN, "art": "taeglich", "uhr": "20:00"}, jetzt)[1] == _um(2026, 12, 27, 20, 0)
    assert fuellen("{JAHR} {uhr} {datum} {x}", _um(2027, 1, 1, 0, 5)) == "2027 00:05 1.1. {x}"


async def test_speichern_vorschau_loeschen(hass, portal, offen, web) -> None:
    status, d = await web.ruf("ablaeufe", {"aktion": "speichern", "ablauf": _ablauf(TEXT, ZAEHLEN, AUS)})
    assert status == 200
    assert (d["ablaeufe"][0]["name"], d["ablaeufe"][0]["naechster"], d["ablaeufe"][0]["mein"]) == ("Silvester", None, True)
    vorschau = (await web.ruf("ablaeufe", {"aktion": "vorschau", "ablauf": _ablauf(TEXT, ZAEHLEN, {"typ": "wetter", "sek": 0}, AUS)}))[1]["schritte"]
    assert [bool(x) for x in vorschau] == [True, True, True, False]
    assert len(base64.b64decode(vorschau[0]["bilder"][0]["rgb"])) == 3120
    for falsch in (
        _ablauf(),
        _ablauf({"typ": "shell"}),
        _ablauf({**TEXT, "farbe": "rot"}),
        _ablauf({**TEXT, "sek": -1}),
        _ablauf({**ZAEHLEN, "ziel": "24:00"}),
        _ablauf(AUS, plan={**PLAN, "an": True}),
        _ablauf(AUS, plan={**PLAN, "an": True, "datum": "2020-01-01"}),
        _ablauf(AUS, plan={**PLAN, "datum": "2026-02-31"}),
    ):
        assert (await web.ruf("ablaeufe", {"aktion": "speichern", "ablauf": falsch}))[0] == 400, falsch
    assert (await web.ruf("ablaeufe", {"aktion": "starten", "id": d["id"]}))[0] == 400  # noch kein Skript zum Senden
    assert (await web.ruf("ablaeufe", {"aktion": "loeschen", "id": d["id"]}))[1]["ablaeufe"] == []


async def _bis(was, sek: float = 3) -> None:
    async with asyncio.timeout(sek):
        while not was():  # noqa: ASYNC110
            await asyncio.sleep(0.02)


async def test_abspielen(hass, portal, offen: Path, web) -> None:
    hass.states.async_set("light.lichtvorhang", "off")
    an, aus = async_mock_service(hass, "light", "turn_on"), async_mock_service(hass, "light", "turn_off")
    bilder, design = async_mock_service(hass, "script", "lichtvorhang_entwurf"), async_mock_service(hass, "script", "lichtvorhang_design")
    portal.ablaeufe._vorlauf = 0
    i = (await web.ruf("ablaeufe", {"aktion": "speichern", "ablauf": _ablauf({**TEXT, "sek": 3}, {"typ": "design", "nr": "0001", "sek": 3}, AUS)}))[1]["id"]
    with (
        patch.object(mod, "_sek_bis", lambda a, b: (b - a).total_seconds() * 1),
        patch.object(mod.asyncio, "sleep", lambda s, _s=asyncio.sleep: _s(min(s, 0.05))),
    ):
        d = (await web.ruf("ablaeufe", {"aktion": "starten", "id": i}))[1]
        assert d["laeuft"]["id"] == i
        await _bis(lambda: bilder)
        nr = bilder[0].data["entwurf"]
        assert json.loads((offen / f"{nr}.json").read_text("utf-8"))["zwischen"] is True
        assert (await web.ruf("designer"))[1]["entwuerfe"] == []  # taucht nicht bei den eigenen Bildern auf
        assert (await web.ruf("designer", {"aktion": "lesen", "id": nr}))[1]["entwurf"]["name"] == "Silvester"
        await _bis(lambda: aus, 12)
    assert len(an) == 3  # vor dem Start und je Schritt, das nachgebaute Licht bleibt aus
    assert design[0].data == {"nr": "0001"}
    await _bis(lambda: portal.ablaeufe.laeuft() is None)


async def test_bedienen_beendet_den_ablauf(hass, portal, offen, web) -> None:
    hass.states.async_set("light.lichtvorhang", "on")
    bilder = async_mock_service(hass, "script", "lichtvorhang_entwurf")
    portal.ablaeufe._vorlauf = 0
    i = (await web.ruf("ablaeufe", {"aktion": "speichern", "ablauf": _ablauf({**TEXT, "sek": 600}, AUS)}))[1]["id"]
    await web.ruf("ablaeufe", {"aktion": "starten", "id": i})
    await _bis(lambda: bilder)
    await _bis(lambda: not portal.ablaeufe._sendet)
    portal.ablaeufe._ruhe = 0
    hass.states.async_set("light.lichtvorhang", "off")
    await _bis(lambda: portal.ablaeufe.laeuft() is None)
    assert "anders benutzt" in (await web.ruf("ablaeufe"))[1]["meldung"]


async def test_zeitplan_startet_einmal_und_ueberlebt_neustart(hass, portal, offen, web) -> None:
    bilder = async_mock_service(hass, "script", "lichtvorhang_entwurf")
    p = portal.ablaeufe
    i = (await web.ruf("ablaeufe", {"aktion": "speichern", "ablauf": _ablauf({**TEXT, "sek": 3600}, AUS)}))[1]["id"]
    start = dt_util.now().replace(second=0, microsecond=0)
    p._alle[i]["plan"] = {**PLAN, "an": True, "datum": start.date().isoformat(), "uhr": f"{start:%H:%M}"}
    await p._ticken(start)
    assert p.laeuft() is None  # beim Speichern schon vorbei
    p._alle[i]["zuletzt"] -= 120
    await p._ticken(start)
    assert p.laeuft()["id"] == i
    assert not p._alle[i]["plan"]["an"]  # einmal heißt einmal
    await _bis(lambda: bilder)
    await p.stoppen()
    p._lauf, p._alle = None, {}
    bilder.clear()
    await p.starten(portal.vorhang.grosse_szenen)
    assert p.laeuft()["id"] == i
    await _bis(lambda: bilder)


async def test_countdown_laeuft_ueber_den_sender(hass, portal, offen, web) -> None:
    hass.states.async_set("light.lichtvorhang", "on")
    plaene, bilder = [], async_mock_service(hass, "script", "lichtvorhang_entwurf")

    async def reihe(plan) -> None:
        plaene.append(plan)

    p = portal.ablaeufe
    ziel = (dt_util.now() + timedelta(minutes=4)).replace(second=0, microsecond=0)
    a = {**_ablauf({**ZAEHLEN, "ziel": f"{ziel:%H:%M}"}, {**TEXT, "text": "{jahr}", "sek": 0}), "id": "0" * 12}
    p._alle["0" * 12], p._lauf = a, {"id": "0" * 12, "start": ""}
    warten = []

    async def nicht_warten(_bis, frueher) -> None:
        warten.append(frueher)

    with patch.object(p, "_warten", nicht_warten), patch.object(p.sender, "reihe", reihe):
        await p._spielen(a, ziel - timedelta(minutes=10))  # nach einem Neustart mittendrin
    assert len(plaene) == 1
    assert plaene[0][60][0] == ziel.timestamp()
    assert warten[-2:] == [mod._VORHER, -mod._NACHKLANG]
    assert 3 <= len(bilder) <= 5  # zwei bis vier Minuten einzeln, danach der Text
    assert p.laeuft() is None


def _pause(hass) -> list[str]:
    """Der Helfer, den die Automation des Zeitplans beachtet. Liefert, wie er geschaltet wurde."""
    hass.states.async_set(mod.PAUSE, "off")
    hass.states.async_set(mod.LAEUFT, "off")
    wege = []

    async def schalten(ruf) -> None:
        if ruf.data["entity_id"] == mod.PAUSE:
            wege.append(ruf.service[5:])
        hass.states.async_set(ruf.data["entity_id"], ruf.service[5:])

    for dienst in ("turn_on", "turn_off"):
        hass.services.async_register("input_boolean", dienst, schalten)
    return wege


async def _geplant(web, p, trotz: bool, *schritte) -> str:
    i = (await web.ruf("ablaeufe", {"aktion": "speichern", "ablauf": _ablauf(*(schritte or ({**TEXT, "sek": 3600}, AUS)))}))[1]["id"]
    jetzt = dt_util.now()
    p._alle[i]["plan"] = {**PLAN, "an": True, "datum": jetzt.date().isoformat(), "uhr": f"{jetzt:%H:%M}", "trotz": trotz}
    p._alle[i]["zuletzt"] -= 120
    await p._ticken(jetzt)
    return i


async def test_zeitplan_wird_beachtet(hass, portal, offen, web) -> None:
    hass.states.async_set("light.lichtvorhang", "on")
    bilder, wege, p = async_mock_service(hass, "script", "lichtvorhang_entwurf"), _pause(hass), portal.ablaeufe
    hass.states.async_set(mod.ZEITPLAN, "off")
    await _geplant(web, p, False)
    assert p.laeuft() is None
    assert "laut Zeitplan aus" in (await web.ruf("ablaeufe"))[1]["meldung"]
    # Der Zeitplan geht im selben Moment an, gesendet wird schon vorher
    jetzt = dt_util.now()
    hass.states.async_set(mod.ZEITPLAN, "off", {"next_event": jetzt + timedelta(seconds=10)})
    assert p._zeitplan_an(jetzt + timedelta(seconds=10))
    assert not p._zeitplan_an(jetzt)
    hass.states.async_set(mod.ZEITPLAN, "on", {"next_event": jetzt + timedelta(seconds=10)})
    assert not p._zeitplan_an(jetzt + timedelta(seconds=10))
    i = await _geplant(web, p, False)
    await _bis(lambda: bilder)
    hass.states.async_set(mod.ZEITPLAN, "off")
    await _bis(lambda: p.laeuft() is None)
    assert "Zeitplan" in p._meldung
    # Von Hand geht es immer
    await web.ruf("ablaeufe", {"aktion": "starten", "id": i})
    assert p.laeuft()["id"] == i
    await _bis(lambda: hass.states.is_state(mod.LAEUFT, "on"))
    await web.ruf("ablaeufe", {"aktion": "stoppen"})
    assert hass.states.is_state(mod.LAEUFT, "off")
    assert wege == []


async def test_zeitplan_wird_ignoriert(hass, portal, offen, web) -> None:
    hass.states.async_set("light.lichtvorhang", "on")
    bilder, wege, p = async_mock_service(hass, "script", "lichtvorhang_entwurf"), _pause(hass), portal.ablaeufe
    hass.states.async_set(mod.ZEITPLAN, "off")
    i = await _geplant(web, p, True)
    await _bis(lambda: bilder)
    assert wege == ["on"]
    hass.states.async_set(mod.ZEITPLAN, "on")
    hass.states.async_set(mod.ZEITPLAN, "off")
    await hass.async_block_till_done()
    assert p.laeuft()["id"] == i
    # Neustart mittendrin: Pause bleibt. Danach beendet: Pause weg
    await p.stoppen()
    p._lauf, p._alle = None, {}
    await p.starten(portal.vorhang.grosse_szenen)
    assert p.laeuft()["id"] == i
    await hass.async_block_till_done()
    assert wege == ["on"]
    await web.ruf("ablaeufe", {"aktion": "stoppen"})
    assert wege == ["on", "off"]
    # Übrig geblieben, aber nichts läuft: beim Start aufräumen
    hass.states.async_set(mod.PAUSE, "on")
    hass.states.async_set(mod.LAEUFT, "on")
    await p.stoppen()
    await p.starten(portal.vorhang.grosse_szenen)
    await _bis(lambda: wege == ["on", "off", "off"] and hass.states.is_state(mod.LAEUFT, "off"))
    # Ein anderer Ablauf ohne „ignorieren“ löst ab
    await web.ruf("ablaeufe", {"aktion": "starten", "id": i})
    await _bis(lambda: wege[-1] == "on")
    j = (await web.ruf("ablaeufe", {"aktion": "speichern", "ablauf": _ablauf({**TEXT, "sek": 3600})}))[1]["id"]
    await web.ruf("ablaeufe", {"aktion": "starten", "id": j})
    await _bis(lambda: wege[-1] == "off")
    assert p.laeuft()["id"] == j


async def test_letztes_bild_bleibt_trotz_zeitplan(hass, portal, offen, web) -> None:
    hass.states.async_set("light.lichtvorhang", "on")
    bilder, wege, p = async_mock_service(hass, "script", "lichtvorhang_entwurf"), _pause(hass), portal.ablaeufe
    hass.states.async_set(mod.ZEITPLAN, "on")
    with patch.object(mod.asyncio, "sleep", lambda s, _s=asyncio.sleep: _s(min(s, 0.01))):
        await _geplant(web, p, True, {**TEXT, "sek": 0})
        await _bis(lambda: bilder and not p._sendet)
        for zustand in ("on", "off"):
            hass.states.async_set(mod.ZEITPLAN, zustand)
            await asyncio.sleep(0.1)
            await asyncio.sleep(0.1)
            assert p.laeuft()
        hass.states.async_set(mod.ZEITPLAN, "on")
        await _bis(lambda: p.laeuft() is None)
    assert wege == ["on", "off"]


async def test_vorhang_muss_an_sein(hass, portal, offen, web) -> None:
    hass.states.async_set("light.lichtvorhang", "off")
    bilder, wege, p = async_mock_service(hass, "script", "lichtvorhang_entwurf"), _pause(hass), portal.ablaeufe
    klappt, rufe = False, []

    async def sicher_an(ruf) -> None:
        rufe.append(ruf)
        if klappt:
            hass.states.async_set("light.lichtvorhang", "on")

    hass.services.async_register("script", mod.SICHER, sicher_an)
    await _geplant(web, p, True)
    await _bis(lambda: p.laeuft() is None)
    assert "nicht angeht" in p._meldung
    await _bis(lambda: wege == ["on", "off"] and hass.states.is_state(mod.LAEUFT, "off"))
    assert not bilder
    klappt = True
    await _geplant(web, p, True)
    await _bis(lambda: bilder)
    assert len(rufe) == 2


async def test_dienste(hass, portal, offen, web) -> None:
    """Eigene Automationen starten Abläufe mit festem Ende. Das letzte Bild bleibt stehen, der Zeitplan spielt keine Rolle."""
    hass.states.async_set("light.lichtvorhang", "on")
    bilder, wege, p = async_mock_service(hass, "script", "lichtvorhang_entwurf"), _pause(hass), portal.ablaeufe
    aus = async_mock_service(hass, "light", "turn_off")
    ende = async_capture_events(hass, mod.BEENDET)
    hass.states.async_set(mod.ZEITPLAN, "on")
    p._vorlauf = 0
    ids = [
        (await web.ruf("ablaeufe", {"aktion": "speichern", "ablauf": _ablauf({**TEXT, "sek": 3600}, AUS, wiederholen=w)}))[1]["id"] for w in (True, False)
    ]
    i, j = ids

    async def starten(ablauf: str, **mehr) -> None:
        await hass.services.async_call("kiraportal", "ablauf_starten", {"ablauf": ablauf, **mehr}, blocking=True)

    def beendet() -> list:
        out = [(e.data["ablauf"], e.data["grund"]) for e in ende]
        ende.clear()
        return out

    for falsch in ({"ablauf": "0" * 12}, {"ablauf": i, "bis": 5}):
        with pytest.raises(HomeAssistantError):
            await starten(**falsch)
    with pytest.raises(vol.Invalid):
        await starten("../x")

    # Mit Ende: auch bei „Zeitplan ignorieren“ keine Pause, der Zeitplan beendet ihn nicht, ein Neustart auch nicht
    p._alle[i]["plan"] = {**PLAN, "trotz": True}
    bis = dt_util.utcnow().timestamp() + 600
    await starten(i, bis=bis)
    await _bis(lambda: bilder and not p._sendet)
    assert hass.states.is_state(mod.LAEUFT, "on")
    hass.states.async_set(mod.ZEITPLAN, "off")
    await hass.async_block_till_done()
    await p.stoppen()
    assert not hass.services.has_service("kiraportal", "ablauf_starten")
    p._lauf, p._alle = None, {}
    await p.starten(portal.vorhang.grosse_szenen)
    assert (p.laeuft()["id"], p._lauf["bis"]) == (i, bis)
    await starten(i, bis=bis)  # derselbe nochmal ist kein Ende
    assert beendet() == []
    async_fire_time_changed(hass, dt_util.utc_from_timestamp(bis + 1))
    await _bis(lambda: ende)
    assert beendet() == [(i, "fertig")]
    assert p.laeuft() is None and hass.states.is_state(mod.LAEUFT, "off")
    assert wege == [] and not aus

    # Während Home Assistant aus war, ist das Ende vorbeigegangen
    await starten(i, bis=bis)
    await p.stoppen()
    p._lauf["bis"] = 5
    await p._merken()
    p._lauf, p._alle = None, {}
    await p.starten(portal.vorhang.grosse_szenen)
    await _bis(lambda: ende)
    assert beendet() == [(i, "fertig")] and p.laeuft() is None

    # Kurz vor dem Ende kommt nichts Neues mehr
    bilder.clear()
    p._vorlauf = 30
    await starten(j, bis=dt_util.utcnow().timestamp() + 0.2)
    await _bis(lambda: ende)
    assert beendet() == [(j, "fertig")] and not bilder
    p._vorlauf = 0

    # Abgelöst, vom Dienst, von Hand und durch Bedienen beendet
    await starten(i)
    await web.ruf("ablaeufe", {"aktion": "starten", "id": j})
    assert beendet() == [(i, "fremd")]
    await hass.services.async_call("kiraportal", "ablauf_stoppen", blocking=True)
    await hass.async_block_till_done()
    assert beendet() == [(j, "fertig")]
    await starten(j)
    await web.ruf("ablaeufe", {"aktion": "stoppen"})
    await hass.async_block_till_done()
    assert beendet() == [(j, "fremd")]
    await starten(j)
    await _bis(lambda: hass.states.is_state(mod.LAEUFT, "on") and not p._sendet)
    p._ruhe, p._sendet = 0, False
    hass.states.async_set("light.lichtvorhang", "off")
    await _bis(lambda: ende)
    assert beendet() == [(j, "fremd")]
    with patch.object(p, "_sicher_an", side_effect=HomeAssistantError):
        await starten(j)
        await _bis(lambda: ende)
    assert beendet() == [(j, "fehler")]


async def test_schnell_neu_gestartet(hass, portal) -> None:
    """Wer stoppt und sofort neu startet, bricht das Schreiben ab. Das neue Bild darf dem alten nicht in die Quere kommen."""
    e, write_text = portal.ablaeufe.entwuerfe, Path.write_text

    def langsam(self, *args, **mehr):
        write_text(self, *args, **mehr)
        time.sleep(0.2)

    with patch.object(Path, "write_text", langsam):
        alt = asyncio.create_task(e.zwischen("Alt", []))
        await asyncio.sleep(0.05)
        alt.cancel()
        i = await e.zwischen("Neu", [])
        await hass.async_block_till_done()
    assert e._lesen(i)["name"] == "Neu"
