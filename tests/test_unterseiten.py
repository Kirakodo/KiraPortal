"""Eigene Unterseiten aus Bausteinen."""

from __future__ import annotations

import base64
import os
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from homeassistant.exceptions import HomeAssistantError
import pytest

JPEG = b"\xff\xd8\xff" + b"x" * 50


@pytest.fixture(autouse=True)
def ordner(hass, tmp_path):
    with patch.object(hass.config, "config_dir", str(tmp_path)):
        yield tmp_path / "kiraportal_bilder"


async def test_seite(hass, ordner, portal, web, mama, ruf) -> None:
    hass.states.async_set("sensor.t", "21.5", {"friendly_name": "Bad", "unit_of_measurement": "°C", "geheim": "x"})
    hass.states.async_set("binary_sensor.weg", "unavailable", {"friendly_name": "Tür"})
    hass.states.async_set("person.oma", "home", {"friendly_name": "Oma", "latitude": 52.1, "longitude": 13.2})
    hass.states.async_set("person.opa", "home", {"friendly_name": "Opa"})
    bild = (await ruf("bild", daten=base64.b64encode(JPEG).decode()))["result"]["bild"]
    bausteine = [
        {"art": "text", "titel": "Hallo", "text": "Zeile 1\nZeile 2"},
        {"art": "bild", "titel": "", "bild": bild},
        {"art": "link", "titel": "Anrufen", "url": "tel:+49 30 123"},
        {"art": "werte", "werte": ["sensor.t", "binary_sensor.weg", "sensor.fehlt"]},
        {"art": "karte", "orte": ["person.oma", "person.opa"]},
        {"art": "kamera", "kamera": "camera.tor"},
    ]
    r = await ruf("unterseite", aktion="speichern", titel="Notfall", bild="herz", bausteine=bausteine)
    assert r["success"], r
    i = r["result"]["unterseiten"][0]["id"]
    await web.rein()
    assert (await web.ruf(i))[0] == 403  # noch nicht freigegeben
    assert (await web.ruf(i + "/1"))[0] == 403
    await ruf("benutzer", user=mama.id, neu={"an": True, "seiten": [i], "geraete": []})
    assert (await web.ruf("ich"))[1]["seiten"] == [{"id": i, "titel": "Notfall", "bild": "herz"}]
    assert (await web.ruf("start"))[0] == 200
    b = (await web.ruf(i))[1]["bausteine"]
    assert b[0]["text"] == "Zeile 1\nZeile 2" and b[2]["url"] == "tel:+49 30 123"
    assert [(w["name"], w["wert"], w["einheit"], w["art"]) for w in b[3]["werte"]] == [("Bad", "21.5", "°C", "zahl"), ("Tür", "Keine Daten", "", "")]
    assert b[4]["orte"] == [{"name": "Oma", "ort": [52.1, 13.2]}]
    assert "camera.tor" not in str(b) and "geheim" not in str(b)

    async with web.s.get(f"/api/{i}/1") as a:
        assert a.status == 200 and a.content_type == "image/jpeg" and await a.read() == JPEG
        assert a.headers["X-Content-Type-Options"] == "nosniff"
    foto = AsyncMock(return_value=SimpleNamespace(content=b"bild", content_type="image/jpeg"))
    # Die echte Kamera-Integration braucht Pakete, die in Tests fehlen
    with patch.dict("sys.modules", {"homeassistant.components.camera": SimpleNamespace(async_get_image=foto)}):
        for _ in range(2):
            async with web.s.get(f"/api/{i}/5") as a:
                assert await a.read() == b"bild"
        assert foto.await_count == 1 and foto.await_args.args[1] == "camera.tor"
    portal.unterseiten._kamera.clear()
    foto = AsyncMock(side_effect=HomeAssistantError)
    with patch.dict("sys.modules", {"homeassistant.components.camera": SimpleNamespace(async_get_image=foto)}):
        assert (await web.ruf(i + "/5"))[0] == 404
    for nr in (0, 3, 99):
        assert (await web.ruf(f"{i}/{nr}"))[0] == 404

    await ruf("unterseite", aktion="schalten", seite=i, an=False)
    assert (await web.ruf(i))[0] == 401  # damit ist nichts mehr freigegeben
    datei = ordner / f"{bild}.jpg"
    os.utime(datei, (time.time() - 90000,) * 2)
    await ruf("unterseite", aktion="speichern", seite=i, titel="Notfall 2", bild="info", bausteine=bausteine)
    assert datei.is_file() and not portal.einst["unterseiten"][0]["an"]
    d = (await ruf("unterseite", aktion="loeschen", seite=i))["result"]
    assert d["unterseiten"] == [] and not datei.exists()


async def test_nur_gueltiges(ordner, portal, ruf) -> None:
    for falsch in (
        {"art": "text", "text": " "}, {"art": "html", "text": "x"}, {"art": "text", "text": "x", "mehr": 1}, {"art": []}, "x",
        {"art": "link", "url": "javascript:alert(1)"}, {"art": "link", "url": "http://a.de"}, {"art": "link", "url": "https://a@b.de"},
        {"art": "bild", "bild": "../" + "a" * 29}, {"art": "karte", "orte": ["sensor.t"]}, {"art": "kamera", "kamera": "sensor.t"},
        {"art": "werte", "werte": []},
    ):
        assert not (await ruf("unterseite", aktion="speichern", titel="X", bild="info", bausteine=[falsch]))["success"], falsch
    assert not (await ruf("unterseite", aktion="speichern", titel="X", bild="gibtsnicht", bausteine=[]))["success"]
    assert not (await ruf("unterseite", aktion="speichern", titel="X"))["success"]
    assert not (await ruf("unterseite", aktion="loeschen", seite="us-weg"))["success"]
    for daten in ("%%%", base64.b64encode(b"<svg>").decode()):
        assert not (await ruf("bild", daten=daten))["success"]
    assert not os.path.exists(ordner)  # noqa: ASYNC240
    assert (await ruf("bild_lesen", bild="../../etc/passwd"))["result"]["daten"] == ""
