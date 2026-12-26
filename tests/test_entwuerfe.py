"""Eigene Bilder für den Lichtvorhang."""

from __future__ import annotations

import base64
import json
from pathlib import Path

from homeassistant.exceptions import HomeAssistantError
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.kiraportal.entwuerfe import BILDER, ORDNER, Entwuerfe

RGB = base64.b64encode(bytes(range(240)) * 13).decode()


def _entwurf(**mehr):
    return {"name": " Test ", "bilder": [{"ms": 250, "rgb": RGB}], **mehr}


@pytest.fixture
async def offen(hass, portal, mama, tmp_path, web):
    portal.entwuerfe._ordner = tmp_path / ORDNER
    await portal.aendern({"aktiv": ["geraete", "vorhang"], "benutzer": {mama.id: {"an": True, "seiten": ["vorhang"], "geraete": []}}})
    await web.rein()
    return tmp_path / ORDNER


async def _tun(web, aktion, **mehr):
    return await web.ruf("designer", {"aktion": aktion, **mehr})


async def test_speichern_lesen_loeschen(hass, portal, offen: Path, web, mama) -> None:
    assert (await web.ruf("designer"))[1]["entwuerfe"] == []
    status, d = await _tun(web, "speichern", entwurf=_entwurf(bilder=[{"ms": 250, "rgb": RGB}] * BILDER))
    assert status == 200
    i = d["id"]
    datei = json.loads((offen / f"{i}.json").read_text("utf-8"))
    assert (datei["name"], len(datei["bilder"]), datei["von"]) == ("Test", BILDER, mama.id)
    assert len(base64.b64decode(datei["bilder"][0]["rgb"])) == 40 * 26 * 3
    e = d["entwuerfe"][0]
    assert (e["anzahl"], e["mein"], e["vorschau"]) == (BILDER, True, RGB)
    assert (await _tun(web, "lesen", id=i))[1]["entwurf"]["name"] == "Test"
    # Überschreiben statt neu, auch nach einem Neustart
    portal.entwuerfe._liste = None
    d = (await _tun(web, "speichern", entwurf=_entwurf(id=i, name="Neu")))[1]
    assert [x["name"] for x in d["entwuerfe"]] == ["Neu"]
    assert (await _tun(web, "loeschen", id=i))[1]["entwuerfe"] == []
    assert not (offen / f"{i}.json").exists()
    assert (await _tun(web, "lesen", id=i))[0] == 400


async def test_fremde_bilder(portal, offen, web) -> None:
    fremd = (await portal.entwuerfe.befehl({"aktion": "speichern", "entwurf": _entwurf()}, "anderer", "Papa", False))["id"]
    d = (await web.ruf("designer"))[1]
    assert (d["entwuerfe"][0]["mein"], d["entwuerfe"][0]["von"]) == (False, "Papa")
    assert (await _tun(web, "loeschen", id=fremd))[0] == 400
    d = (await _tun(web, "speichern", entwurf=_entwurf(id=fremd, name="Kopie")))[1]
    assert d["id"] != fremd
    assert {x["name"] for x in d["entwuerfe"]} == {"Test", "Kopie"}
    assert (await portal.entwuerfe.befehl({"aktion": "loeschen", "id": d["id"]}, "admin", "Sven", True))["entwuerfe"][0]["name"] == "Test"


async def test_ungueltiges(offen, web) -> None:
    b = {"ms": 250, "rgb": RGB}
    falsch = [None, _entwurf(name=" "), _entwurf(bilder=[]), _entwurf(bilder=[b] * (BILDER + 1)), _entwurf(id="../../x"), _entwurf(extra=1)]
    falsch += [_entwurf(bilder=[x]) for x in ({**b, "ms": 5}, {**b, "ms": "250"}, {**b, "rgb": RGB[:-4]}, {**b, "rgb": "!" * len(RGB)}, {**b, "rgb": 5})]
    for x in falsch:
        assert (await _tun(web, "speichern", entwurf=x))[0] == 400
    for i in ("../secrets", None, ["x"], "0" * 12):
        assert (await _tun(web, "lesen", id=i))[0] == 400
        assert (await _tun(web, "zeigen", id=i))[0] == 400
    assert (await web.ruf("designer", {"aktion": "x"}))[0] == 400
    assert (await web.ruf("designer", ["x"]))[0] == 400
    assert (await _tun(web, "speichern", entwurf=_entwurf(name="x" * 300_000)))[0] == 413
    assert not offen.exists()


async def test_zeigen(hass, offen, web) -> None:
    d = (await _tun(web, "speichern", entwurf=_entwurf()))[1]
    assert d["senden"] is False
    assert (await _tun(web, "zeigen", id=d["id"]))[0] == 400
    rufe = async_mock_service(hass, "script", "lichtvorhang_entwurf")
    assert (await _tun(web, "zeigen", id=d["id"]))[1]["senden"] is True
    assert rufe[0].data == {"entwurf": d["id"]}
    async_mock_service(hass, "script", "lichtvorhang_entwurf", raise_exception=HomeAssistantError("weg"))
    assert (await _tun(web, "zeigen", id=d["id"]))[1]["fehler"] == "Der Lichtvorhang hat nicht reagiert."


async def test_nur_mit_freigabe(portal, offen, web, mama) -> None:
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    assert (await web.ruf("designer"))[0] == 403
    assert (await _tun(web, "speichern", entwurf=_entwurf()))[0] == 403


async def test_im_dashboard(hass, offen, ruf) -> None:
    d = await ruf("designer", anfrage={"aktion": "speichern", "entwurf": _entwurf()})
    assert d["result"]["entwuerfe"][0]["mein"] is True
    assert not (await ruf("designer", anfrage={"aktion": "x"}))["success"]


def test_kaputte_datei(hass, tmp_path) -> None:
    e = Entwuerfe(hass)
    e._ordner = tmp_path
    (tmp_path / "0123456789ab.json").write_text("{kaputt")
    (tmp_path / "fremd.json").write_text("[]")
    assert e._einlesen() == {}
