"""Fan-Designs für den Lichtvorhang."""

from __future__ import annotations

import base64
import json

from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_mock_service

PNG = b"\x89PNG-bild"


@pytest.fixture
async def designs(hass, portal, mama, tmp_path, web):
    (tmp_path / "geheim.png").write_bytes(PNG)
    ordner = tmp_path / "designs"
    ordner.mkdir()
    portal.designs._ordner = ordner
    liste = [
        {"nr": "0001", "name": "Grinch", "titel": "The Grinch", "anzahl_bilder": 5, "modus": 0, "bytes": 4200, "kategorie": "weihnachten"},
        {"nr": "0002", "titel": "Fish", "kategorie": "neu"},
        *({"nr": x, "name": "Böse"} for x in ("../geheim", "1", 5, None)),
        "kaputt",
    ]
    (ordner / "index.json").write_text(json.dumps(liste), "utf-8")
    (ordner / "0001.png").write_bytes(PNG)
    (ordner / "0002.png").write_bytes(b"<svg>")
    await portal.aendern({"aktiv": ["geraete", "vorhang"], "benutzer": {mama.id: {"an": True, "seiten": ["vorhang"], "geraete": []}}})
    await web.rein()
    return ordner


async def test_liste_und_bilder(designs, web) -> None:
    d = (await web.ruf("designs"))[1]
    assert [(x["nr"], x["name"], x["art"], x["anzahl"]) for x in d["designs"]] == [("0001", "Grinch", "weihnachten", 5), ("0002", "Fish", "sonstiges", 1)]
    assert [a["id"] for a in d["arten"]] == ["weihnachten", "sonstiges"]
    assert d["senden"] is False
    b = (await web.ruf("designs", {"aktion": "bilder", "nrn": ["0001", "0002", "../geheim"]}))[1]
    assert b == {"bilder": {"0001": base64.b64encode(PNG).decode()}}
    # Halb geschrieben: der letzte Stand bleibt. Gelöscht: leer
    (designs / "index.json").write_text("[{", "utf-8")
    assert len((await web.ruf("designs"))[1]["designs"]) == 2
    (designs / "index.json").unlink()
    assert (await web.ruf("designs"))[1]["designs"] == []


async def test_weitere_gruppen(designs, web) -> None:
    arten = designs / "arten.json"
    arten.write_text(json.dumps({"neu": " Ganz neu ", "herz": "x", "Böse/": "x", "leer": "", "zahl": 5}), "utf-8")
    d = (await web.ruf("designs"))[1]
    assert d["arten"] == [{"id": "weihnachten", "titel": "Weihnachten"}, {"id": "neu", "titel": "Ganz neu"}]
    assert d["designs"][1]["art"] == "neu"
    arten.write_text("{", "utf-8")  # halb geschrieben: der letzte Stand bleibt
    assert (await web.ruf("designs"))[1]["designs"][1]["art"] == "neu"
    arten.unlink()
    assert (await web.ruf("designs"))[1]["designs"][1]["art"] == "sonstiges"


async def test_herz(portal, designs, web, ruf) -> None:
    for nr in ("0002", "0001", "0002"):
        assert (await web.ruf("designs", {"aktion": "herz", "nr": nr, "an": True}))[0] == 200
    await web.ruf("designs", {"aktion": "herz", "nr": "0001", "an": False})
    portal.designs._lieb = None  # neu geladen
    d = (await ruf("designs", anfrage={"aktion": "liste"}))["result"]
    assert [x["herz"] for x in d["designs"]] == [False, True]


async def test_starten(hass, designs, web) -> None:
    start = {"aktion": "starten", "nr": "0001"}
    assert (await web.ruf("designs", start))[0] == 400
    rufe = async_mock_service(hass, "script", "lichtvorhang_design")
    assert (await web.ruf("designs", start))[0] == 200
    assert rufe[0].data == {"nr": "0001"}
    async_mock_service(hass, "script", "lichtvorhang_design", raise_exception=HomeAssistantError("weg"))
    assert (await web.ruf("designs", start))[1]["fehler"] == "Der Lichtvorhang hat nicht reagiert."


async def test_ungueltiges(portal, designs, web, mama) -> None:
    falsch = [[], {}, {"aktion": "x"}, {"aktion": "starten", "nr": "../geheim"}, {"aktion": "starten", "nr": ["0001"]}, {"aktion": "herz", "nr": "0001"}]
    falsch += [{"aktion": "bilder", "nrn": x} for x in (None, "0001", [1], ["0001"] * 61)]
    for x in falsch:
        assert (await web.ruf("designs", x))[0] == 400
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    assert (await web.ruf("designs"))[0] == 403


async def test_vorschau_zeigt_was_laeuft(hass, portal, designs, web, tmp_path) -> None:
    portal.entwuerfe._ordner = tmp_path / "entwuerfe"
    rgb = base64.b64encode(bytes(3120)).decode()
    i = (await web.ruf("designer", {"aktion": "speichern", "entwurf": {"name": "Meins", "bilder": [{"ms": 250, "rgb": rgb}]}}))[1]["id"]
    hass.states.async_set("script.lichtvorhang_design", "off", {"last_triggered": dt_util.utcnow()})
    for wert, soll in (
        ("design:0001", {"design": "0001", "name": "Grinch"}),
        (f"entwurf:{i}", {"entwurf": i, "name": "Meins"}),
        ("design:9999", None),
        ("entwurf:x", None),
        ("unbekannt", None),
    ):
        hass.states.async_set("input_text.lichtvorhang_grosse_szene", wert)
        d = (await web.ruf("vorhang"))[1]
        assert d["gross"] == soll
    assert d["designs"] == 2


async def test_suche_kennt_szenen_und_entwuerfe(hass, portal, designs, web, tmp_path, monkeypatch) -> None:
    portal.entwuerfe._ordner = tmp_path / "entwuerfe"
    rgb = base64.b64encode(bytes(3120)).decode()
    i = (await web.ruf("designer", {"aktion": "speichern", "entwurf": {"name": "Meins", "bilder": [{"ms": 250, "rgb": rgb}]}}))[1]["id"]
    szene = {"k": "01", "id": "Santa", "name": "Weihnachtsmann", "e": "🎅", "a": "#ff0000", "b": "#ffffff"}

    async def grosse():
        return [("Weihnachten", False, szene)]

    monkeypatch.setattr(portal.vorhang, "_grosse", grosse)
    d = (await web.ruf("designs"))[1]
    assert d["entwuerfe"] == [{"id": i, "name": "Meins"}]
    assert d["szenen"] == [{k: v for k, v in szene.items() if k != "k"}]
    assert (await web.ruf("designs", {"aktion": "bilder", "nrn": [], "entwuerfe": [i, "x"]}))[1] == {"bilder": {}, "entwuerfe": {i: rgb}}
    gross, entwurf = (async_mock_service(hass, "script", "lichtvorhang_" + x) for x in ("gross", "entwurf"))
    assert (await web.ruf("designs", {"aktion": "starten", "szene": "Santa"}))[0] == 200
    assert (await web.ruf("designs", {"aktion": "starten", "entwurf": i}))[0] == 200
    assert (gross[0].data, entwurf[0].data) == ({"szene": "Santa"}, {"entwurf": i})
    for falsch in ({"szene": "x"}, {"szene": ["Santa"]}, {"entwurf": "x"}, {"entwurf": None}):
        assert (await web.ruf("designs", {"aktion": "starten", **falsch}))[0] == 400
