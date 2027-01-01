"""Bilder für Silvester und die Vorschau der Events."""

from __future__ import annotations

import base64
from datetime import date
import json

import pytest

from custom_components.kiraportal import geburtstag, govee_ble, neujahr, silvester
from custom_components.kiraportal.entwuerfe import ORDNER

PNG = base64.b64encode(b"\x89PNG-bild").decode()


def test_bilder() -> None:
    assert [silvester.jahr(date(*t)) for t in ((2026, 12, 31), (2027, 1, 1), (2027, 12, 1))] == [2027, 2027, 2028]
    bilder = silvester.bilder(2027)
    assert len(bilder) == 13
    neue = neujahr.bilder(2027)
    neue |= geburtstag.bilder()
    assert len(neue) == 16 + 15 and not neue.keys() & bilder.keys()
    for name, film in [*bilder.values(), *neue.values()]:
        assert 0 < len(name) <= 40
        assert len({px for _, px in film}) > 1, name  # bewegt sich
        assert govee_ble.pakete({"bilder": silvester.als_bilder(film)}, 0)
    for teil in silvester.programm():
        n = teil["n"]
        assert silvester.vorschau(n, 2027) or n[1:] in bilder or n.isdigit()
    assert [x["ab"] for x in silvester.programm()[-9:]] == [f"0{m // 60}:{m % 60:02}" for m in range(5, 90, 10)]


async def test_mitliefern(portal, tmp_path) -> None:
    e = portal.entwuerfe
    e._ordner = tmp_path / ORDNER

    async def legen(jahr):
        await e.mitliefern(jahr, {i: (name, silvester.als_bilder(film)) for i, (name, film) in silvester.bilder(jahr).items()})
        return {x["id"]: x["name"] for x in await e.namen()}

    liste = await legen(2027)
    a, b, c = "51fe57e20011", "51fe57e20010", "51fe57e20001"
    assert liste[a] == "2027 mit Feuerwerk"
    bild = (await e.befehl({"aktion": "lesen", "id": b}, "", "", True))["entwurf"]["bilder"]
    await e.befehl({"aktion": "speichern", "entwurf": {"id": b, "name": "Meins", "bilder": bild}}, "ich", "Ich", True)
    await e.befehl({"aktion": "loeschen", "id": c}, "ich", "Ich", True)
    assert c not in await legen(2027)  # Gelöschtes bleibt in diesem Jahr weg
    liste = await legen(2028)
    assert (liste[a], liste[b], c in liste) == ("2028 mit Feuerwerk", "Meins", True)


async def test_mitliefern_neue(portal, tmp_path) -> None:
    """Kommen mitten im Jahr Bilder dazu, erscheinen nur sie. Gelöschtes kommt nicht zurück."""
    e = portal.entwuerfe
    e._ordner = tmp_path / ORDNER
    alt = {i: (name, silvester.als_bilder(film)) for i, (name, film) in silvester.bilder(2027).items()}
    neu = {i: (name, silvester.als_bilder(film)) for i, (name, film) in neujahr.bilder(2027).items()}
    await e.mitliefern(2027, alt)
    await e.befehl({"aktion": "loeschen", "id": "51fe57e20001"}, "ich", "Ich", True)
    (e._ordner / "silvester.txt").write_text("2027", "utf-8")  # so stand es bis 0.42.0 da
    await e.mitliefern(2027, alt | neu)
    assert {x["id"] for x in await e.namen()} == (alt | neu).keys() - {"51fe57e20001"}
    await e.befehl({"aktion": "loeschen", "id": "51fe57e20014"}, "ich", "Ich", True)
    await e.mitliefern(2027, alt | neu)
    assert {x["id"] for x in await e.namen()} == (alt | neu).keys() - {"51fe57e20001", "51fe57e20014"}


@pytest.fixture
async def seite(portal, mama, tmp_path, web):
    portal.designs._ordner = tmp_path / "designs"
    portal.designs._ordner.mkdir()
    portal.entwuerfe._ordner = tmp_path / ORDNER
    (tmp_path / "designs" / "index.json").write_text(json.dumps([{"nr": x} for x in ("0001", "0002", "0003")]), "utf-8")
    (tmp_path / "designs" / "0002.png").write_bytes(b"\x89PNG-bild")
    b = {"png": PNG, "param": "006401", "art": 0, "dauer": 65535}
    (tmp_path / "designs" / "0001.json").write_text(json.dumps({"modus": 1, "bilder": [b, {**b, "dauer": 300}]}), "utf-8")
    (tmp_path / "designs" / "0002.json").write_text(json.dumps({"modus": 0, "bilder": [b, {**b, "png": ""}]}), "utf-8")
    await portal.aendern({"aktiv": ["geraete", "vorhang"], "benutzer": {mama.id: {"an": True, "seiten": ["vorhang"], "geraete": []}}})
    await web.rein()
    return web


async def test_ansehen(portal, seite) -> None:
    async def film(n):
        return await seite.ruf("designs", {"aktion": "film", "n": n})

    assert await film("0001") == (200, {"bilder": [{"ms": 5000, "png": PNG}, {"ms": 300, "png": PNG}], "bewegt": False})
    assert await film("0002") == (200, {"bilder": [{"ms": 5000, "png": PNG}], "bewegt": True})
    assert await film("0003") == (200, {"bilder": [], "bewegt": False})
    await portal.entwuerfe.mitliefern(2027, {"51fe57e20001": ("Rutsch", silvester.als_bilder(silvester.bilder(2027)["51fe57e20001"][1]))})
    assert len((await film("e51fe57e20001"))[1]["bilder"]) == 5
    assert len((await film("psekunden"))[1]["bilder"]) == 15
    for falsch in ("0009", "e000000000000", "pquatsch", "../0001", None, ["0001"]):
        assert (await film(falsch))[0] == 400


async def test_programm(hass, portal) -> None:
    from custom_components.kiraportal import festtage  # noqa: PLC0415

    hass.states.async_set("input_boolean.lichtvorhang_ev_silvester", "on")
    hass.states.async_set("input_text.lichtvorhang_ev_silvester", "")
    hass.states.async_set(festtage.SENSOR, "bereit", {"liste": [{"id": "silvester", "art": "ablauf"}]})
    assert portal.festtage.stand()["events"][0]["programm"] == []
    hass.states.async_set(silvester.AUTOMATION, "on")
    assert portal.festtage.stand()["events"][0]["programm"][0]["ab"] == "23:50"
