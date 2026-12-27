"""Der Dienst, der ein Bild per Bluetooth an den Lichtvorhang sendet. Vorhang und Funk sind nachgebaut."""

from __future__ import annotations

import base64
from datetime import timedelta
import json
from pathlib import Path
import random
import time
from types import SimpleNamespace

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed
import voluptuous as vol

from custom_components.kiraportal import govee_ble, senden as mod
from custom_components.kiraportal.const import DOMAIN


class Vorhang:
    def __init__(self) -> None:
        self.is_connected, self.getrennt = True, 0

    async def disconnect(self) -> None:
        self.is_connected, self.getrennt = False, self.getrennt + 1


@pytest.fixture
async def funk(hass, portal, tmp_path, monkeypatch):
    """Lokale Dateien, ein Vorhang, der alles mitschreibt, und kein Mindestabstand."""
    (tmp_path / "govee" / "designs").mkdir(parents=True)
    (tmp_path / "govee" / "bluetooth.json").write_text(json.dumps({"links": "aa:bb:cc:dd:ee:ff"}))
    (tmp_path / "govee" / "designs" / "0001.json").write_text(json.dumps({"bilder": [{"png": "a"}]}))
    f = SimpleNamespace(verbunden=[], gesendet=[], fehler=[], ordner=tmp_path, vorhang=None)

    async def verbinden(adresse, _versuche=3):
        f.verbunden.append(adresse)
        f.vorhang = Vorhang()
        return f.vorhang

    async def sende(_client, pakete, start):
        if f.fehler:
            raise f.fehler.pop(0)
        f.gesendet.append((pakete, start))

    monkeypatch.setattr(
        portal.sender,
        "hass",
        SimpleNamespace(
            config=SimpleNamespace(path=lambda *a: str(tmp_path.joinpath(*a)), components=set()),
            async_add_executor_job=hass.async_add_executor_job,
            loop=hass.loop,
            services=hass.services,
        ),
    )
    monkeypatch.setattr(mod, "async_call_later", lambda _h, sek, tun, _echt=mod.async_call_later: _echt(hass, sek, tun))
    monkeypatch.setattr(mod, "_ABSTAND", 0)
    monkeypatch.setattr(mod.govee_ble, "pakete", lambda d, _zeit=None: [b"%d" % len(d["bilder"])])
    monkeypatch.setattr(mod.govee_ble, "sende", sende)
    f.echt = portal.sender._verbinden
    monkeypatch.setattr(portal.sender, "_verbinden", verbinden)
    return f


async def _ruf(hass, **daten):
    await hass.services.async_call(DOMAIN, mod.DIENST, daten, blocking=True)


async def test_sendet_und_trennt_nach_kurzer_zeit(hass, funk) -> None:
    await _ruf(hass, design="0001")
    await _ruf(hass, design="0001", start=time.time() + 5)
    assert funk.verbunden == ["AA:BB:CC:DD:EE:FF"]
    assert [p for p, _ in funk.gesendet] == [[b"1"], [b"1"]]
    assert not funk.vorhang.getrennt
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=mod._HALTEN + 1))
    await hass.async_block_till_done()
    assert funk.vorhang.getrennt == 1


async def test_wiederholt_einmal_und_meldet_dann_den_fehler(hass, funk) -> None:
    funk.fehler = [OSError("weg")]
    await _ruf(hass, design="0001")
    assert len(funk.verbunden) == 2 and len(funk.gesendet) == 1
    funk.fehler = [OSError("weg"), TimeoutError()]
    with pytest.raises(HomeAssistantError, match="nicht bestätigt"):
        await _ruf(hass, design="0001")
    assert not funk.vorhang.is_connected


async def test_mindestabstand(hass, funk, monkeypatch) -> None:
    monkeypatch.setattr(mod, "_ABSTAND", 0.3)
    await _ruf(hass, design="0001")
    t0 = time.monotonic()
    await _ruf(hass, design="0001")
    assert time.monotonic() - t0 >= 0.29


async def test_ungueltiges_wird_abgelehnt(hass, funk, portal, monkeypatch) -> None:
    for daten in ({}, {"design": "../x"}, {"entwurf": "0"}, {"design": "0001", "entwurf": "0123456789ab"}):
        with pytest.raises(vol.Invalid):
            await _ruf(hass, **daten)
    with pytest.raises(HomeAssistantError, match="nicht mehr"):
        await _ruf(hass, design="0002")
    with pytest.raises(HomeAssistantError, match="höchstens"):
        await _ruf(hass, design="0001", start=time.time() + 100)
    monkeypatch.setattr(portal.sender, "_verbinden", funk.echt)
    with pytest.raises(HomeAssistantError, match="Bluetooth nicht eingerichtet"):
        await _ruf(hass, design="0001")
    (funk.ordner / "govee" / "bluetooth.json").unlink()
    with pytest.raises(HomeAssistantError, match="Adresse"):
        await _ruf(hass, design="0001")
    assert not funk.gesendet


@pytest.mark.parametrize("fall", json.loads((Path(__file__).parent / "daten" / "govee_ble.json").read_text()), ids=lambda f: f["name"])
def test_pakete_wie_erwartet(fall) -> None:
    assert [[p.hex() for p in teil] for teil in govee_ble.pakete(fall["eingabe"], fall["zeit_ms"])] == fall["pakete"]


async def test_animation_nach_animation_beginnt_mit_standbild(hass, funk) -> None:
    def ablegen(nr, *bilder):
        (funk.ordner / "govee" / "designs" / f"{nr}.json").write_text(json.dumps({"bilder": bilder}))

    ablegen("0002", {"png": "a"}, {"png": "b"})
    ablegen("0003", *({"rgb": str(i), "ms": 100} for i in range(20)))
    for nr in ("0001", "0002", "0003", "0001", "0002"):
        await _ruf(hass, design=nr)
    # 0001 ist ein Bild. Nur zwischen den beiden Animationen steht ein zusätzliches, und von 20 Bildern bleiben 5
    assert [p for p, _ in funk.gesendet] == [[b"1"], [b"2"], [b"1"], [b"5"], [b"1"], [b"2"]]


async def test_reihe_geht_nach_der_uhr(hass, funk, portal, monkeypatch) -> None:
    """Nach einem Abriss wird neu verbunden, verpasste Bilder entfallen."""
    monkeypatch.setattr(mod, "_FRISCH", 0)

    async def melden(*_a) -> None:
        return

    monkeypatch.setattr(Vorhang, "start_notify", melden, raising=False)
    monkeypatch.setattr(Vorhang, "stop_notify", melden, raising=False)
    gezeigt = []

    async def sende(_client, pakete, soll):
        await mod.asyncio.sleep(max(0, soll - time.time()))
        if len(gezeigt) == 2 and not funk.vorhang.getrennt and len(funk.verbunden) == 1:
            raise OSError("weg")
        gezeigt.append(round((soll - t0) * 5))
        assert time.time() - soll < 0.2

    monkeypatch.setattr(mod.govee_ble, "sende", sende)
    t0 = time.time() + 0.3
    await portal.sender.reihe([(t0 + i / 5, t0 + i / 5 + 0.1, {"bilder": [i]}) for i in range(6)] + [(t0 + 1.2, t0 + 9, {"bilder": [1, 2]})])
    assert gezeigt == [0, 1, 4, 5, 6]
    assert len(funk.verbunden) == 2
    assert portal.sender._film is True

    funk.verbunden.clear()
    monkeypatch.setattr(portal.sender, "_verbinden", funk.echt)
    with pytest.raises(HomeAssistantError):
        await portal.sender.reihe([(time.time(), time.time() + 0.2, {"bilder": [1]})])


class Funk:
    """Quittiert jeden vollständigen Teil und den Start, die ersten Male auf Wunsch nicht."""

    def __init__(self, taub: int = 0) -> None:
        self.taub, self.teile, self.gestartet, self.melden = taub, 0, 0, None

    async def start_notify(self, _uuid, melden) -> None:
        self.melden = melden

    async def stop_notify(self, _uuid) -> None:
        self.melden = None

    async def write_gatt_char(self, _uuid, p, response) -> None:
        if p[:2] == b"\xa3\xff" or p[:2] == b"\x33\x05":
            if self.taub:
                self.taub -= 1
                return
            self.teile += p[0] == 0xA3
            self.gestartet += p[0] == 0x33
            self.melden(None, bytearray((b"\xa3\x5b" if p[0] == 0xA3 else b"\x33\x05") + bytes(18)))


async def test_uebertragung_wartet_auf_jede_quittung(monkeypatch) -> None:
    monkeypatch.setattr(govee_ble, "QUITTUNG", 0.05)
    monkeypatch.setattr(govee_ble, "NACHZUEGLER", 0)
    bilder = [{"ms": 500, "rgb": base64.b64encode(random.Random(i).randbytes(40 * 26 * 3)).decode()} for i in range(3)]
    teile = govee_ble.pakete({"bilder": bilder})
    assert len(teile) > 2
    f = Funk(taub=2)
    start = time.time() + 1.5
    await govee_ble.sende(f, teile, start)
    assert (f.teile, f.gestartet, f.melden) == (len(teile), 1, None)
    assert time.time() >= start
    with pytest.raises(govee_ble.GoveeFehler):
        await govee_ble.sende(Funk(taub=99), teile)
