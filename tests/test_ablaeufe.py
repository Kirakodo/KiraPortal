"""Abläufe für den Lichtvorhang: zerlegen, planen, abspielen."""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime, timedelta
import json
from pathlib import Path
from unittest.mock import patch

from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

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


async def test_countdown_endet_auf_die_sekunde(portal, offen) -> None:
    """Die Bilder jedes Stücks reichen genau bis zum nächsten, und auf die 1 folgt die neue Jahreszahl."""
    a = _ablauf(TEXT, ZAEHLEN, {**TEXT, "text": "{jahr}"}, AUS)
    s = list(portal.ablaeufe.stuecke(a, _um(2026, 12, 31, 23, 30)))
    for x, y in zip(s, s[1:], strict=False):
        assert x.bis == y.ab
    zaehlen = [x for x in s if x.schritt == 1]
    for x in zaehlen[:-1]:
        film = x.machen()
        assert len(film) <= BILDER
        assert abs(sum(ms for ms, _ in film) / 1000 - (x.bis - x.ab).total_seconds()) <= 2.5
    schluss = zaehlen[-1]
    film = schluss.machen()
    n = (schluss.bis - schluss.ab).total_seconds()
    assert schluss.bis == _um(2027, 1, 1)
    assert len(film) == BILDER
    assert [ms for ms, _ in film[: int(n)]] == [1000] * int(n)
    assert film[int(n) - 1][1] == pixel.rest(1, (255, 170, 0), True)
    assert sum(ms for ms, _ in film[int(n) :]) >= 15000
    assert all(len(px) == 3120 for _, px in film)
    assert (s[-2].bis, s[-1].schritt) == (_um(2027, 1, 1, 0, 1), 3)


async def test_countdown_mit_wenigen_bildern(portal, offen) -> None:
    """Verträgt der Vorhang nur kurze Animationen, steht je Minute ein Bild, und die letzten Sekunden zählen trotzdem."""
    portal.ablaeufe._bilder = 4
    s = list(portal.ablaeufe.stuecke(_ablauf(ZAEHLEN, AUS), _um(2026, 12, 31, 23, 57, 30)))
    assert [f"{x.ab:%H:%M:%S}" for x in s] == ["23:57:30", "23:58:00", "23:59:00", "23:59:58", "00:00:00"]
    assert [len(x.machen()) for x in s[:-1]] == [1, 1, 1, 4]
    assert s[-2].machen()[1][1] == pixel.rest(1, (255, 170, 0), True)
    uhr = list(portal.ablaeufe.stuecke(_ablauf({"typ": "uhr", "farbe": "#ffffff", "hinter": "", "sek": 120}, AUS), _um(2026, 12, 31, 12, 0, 40)))
    assert [f"{x.ab:%H:%M:%S}" for x in uhr] == ["12:00:40", "12:01:00", "12:02:00", "12:02:40"]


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
    assert len(an) == 2  # das nachgebaute Licht bleibt aus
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


async def test_nach_neustart_zaehlt_der_countdown_richtig(hass, portal, offen) -> None:
    gesehen = []

    async def zeigen(a, x) -> None:
        gesehen.append((x, x.machen()))
        raise asyncio.CancelledError

    p = portal.ablaeufe
    ziel = (dt_util.now() + timedelta(minutes=4)).replace(second=0, microsecond=0)
    a = {**_ablauf({**ZAEHLEN, "ziel": f"{ziel:%H:%M}"}, AUS), "id": "0" * 12}
    p._alle["0" * 12] = a
    p._lauf = {"id": "0" * 12, "start": ""}
    with patch.object(p, "_zeigen", zeigen), pytest.raises(asyncio.CancelledError):
        await p._spielen(a, ziel - timedelta(minutes=10))
    _, film = gesehen[0]
    rest = (ziel - dt_util.now()).total_seconds() - p._vorlauf
    assert any(film[0][1] == pixel.rest(round(rest) + n, (255, 170, 0), False) for n in (-1, 0, 1))
