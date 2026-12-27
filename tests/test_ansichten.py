"""Eigene Anordnung der Seiten: je Benutzer, nur für freigegebene Seiten."""

from __future__ import annotations

import pytest

ANSICHT = {"reiter": [{"id": "heute", "titel": " Mein Tag ", "bereiche": ["dosen", "m-weight"]}], "weg": ["m-weight"], "breite": {"dosen": "ganz"}}


async def test_ansicht(hass, portal, mama, web) -> None:
    await portal.aendern({"aktiv": ["geraete", "live"], "benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    assert (await web.ruf("ansicht", {"seite": "start", "ansicht": None}))[0] == 401
    await web.ruf("anmelden", {"name": "mama", "passwort": "geheim-mama"})
    assert (await web.ruf("ich"))[1]["ansichten"] == {}

    status, d = await web.ruf("ansicht", {"seite": "geraete", "ansicht": ANSICHT})
    soll = {**ANSICHT, "reiter": [{**ANSICHT["reiter"][0], "titel": "Mein Tag"}]}
    assert (status, d) == (200, {"ansichten": {"geraete": soll}})
    await web.ruf("ansicht", {"seite": "start", "ansicht": ANSICHT})
    assert set((await web.ruf("start"))[1]["ansichten"]) == {"geraete", "start"}
    assert set(portal.einst["ansichten"]) == {mama.id}

    # Nicht freigegebene und unbekannte Seiten
    for seite in ("live", "gibtsnicht"):
        assert (await web.ruf("ansicht", {"seite": seite, "ansicht": ANSICHT}))[0] == 403

    # Zurücksetzen räumt auch den leeren Eintrag weg
    await web.ruf("ansicht", {"seite": "start", "ansicht": None})
    assert (await web.ruf("ansicht", {"seite": "geraete", "ansicht": None}))[1] == {"ansichten": {}}
    assert portal.einst["ansichten"] == {}


@pytest.mark.parametrize("falsch", [
    {}, [], "x", {**ANSICHT, "mehr": 1}, {**ANSICHT, "weg": [1]}, {**ANSICHT, "breite": {"dosen": "riesig"}},
    {**ANSICHT, "reiter": [{"id": "A b", "titel": "x", "bereiche": []}]}, {**ANSICHT, "reiter": [{"id": "a", "titel": "x" * 31, "bereiche": []}]},
    {**ANSICHT, "reiter": ANSICHT["reiter"] * 13},
])  # fmt: skip
async def test_falsche_ansicht(portal, mama, web, falsch) -> None:
    await web.ruf("anmelden", {"name": "mama", "passwort": "geheim-mama"})
    assert (await web.ruf("ansicht", {"seite": "start", "ansicht": falsch}))[0] == 400
    assert (await web.ruf("ansicht", falsch))[0] == 400
    assert portal.einst["ansichten"] == {}
