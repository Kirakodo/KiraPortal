"""Eine neue Version übernehmen, ohne Home Assistant neu zu starten."""

from __future__ import annotations

import sys
from unittest.mock import patch

from homeassistant.config_entries import ConfigEntryState
from homeassistant.helpers import issue_registry as ir
from homeassistant.loader import async_get_integration
import pytest

import custom_components.kiraportal as huelle
from custom_components.kiraportal.const import DOMAIN

ECHT = huelle._manifest


@pytest.fixture
def neu(portal):
    """Auf der Platte liegt Version 99. Danach gelten wieder die Module, die die anderen Tests eingebunden haben."""
    alt = huelle._innen()
    with patch.object(huelle, "_manifest", lambda: ECHT() | {"version": "99.0.0"}):
        yield
    huelle._einsetzen(alt)


async def zweimal(hass) -> dict:
    for _ in range(2):
        await hass.data[DOMAIN]["wechsel"].pruefen()
    await hass.async_block_till_done()
    return hass.data[DOMAIN]


async def test_uebernehmen(hass, portal, web, ruf, neu) -> None:
    await web.rein()
    e = hass.config_entries.async_entries(DOMAIN)[0]
    ir.async_create_issue(hass, "hacs", "restart_required_1_v99", is_fixable=False, issue_domain=DOMAIN, severity=ir.IssueSeverity.WARNING, translation_key="x")
    ir.async_create_issue(hass, "hacs", "restart_required_2_v1", is_fixable=False, issue_domain="x", severity=ir.IssueSeverity.WARNING, translation_key="x")
    def hinweis(nr="99.0.0"):
        ir.async_create_issue(hass, "marketplace", f"restart_required_3_tags/v{nr}", is_fixable=False, issue_domain=DOMAIN,
                              severity=ir.IssueSeverity.WARNING, translation_key="x")  # fmt: skip

    hinweis()
    await hass.async_block_till_done()
    assert len(ir.async_get(hass).issues) == 3  # noch läuft die alte Version
    wechsel = hass.data[DOMAIN]["wechsel"]
    await wechsel.pruefen()
    assert e.runtime_data is portal  # vielleicht schreibt HACS noch
    with patch.object(portal.ablaeufe, "laeuft", return_value={"id": "x"}):
        await wechsel.pruefen()
    assert e.runtime_data is portal and "sobald der Ablauf" in hass.data[DOMAIN]["wartet"]
    await wechsel.pruefen()
    await hass.async_block_till_done()
    p = e.runtime_data
    assert p is not portal and type(p) is not type(portal)
    assert type(p) is sys.modules["custom_components.kiraportal.server"].Portal is huelle.server.Portal
    assert (hass.data[DOMAIN]["version"], hass.data[DOMAIN]["wartet"], p.version, p.laeuft, portal.laeuft) == ("99.0.0", "", "99.0.0", True, False)
    assert (await web.ruf("ich"))[0] == 200  # die Anmeldung bleibt
    async with web.s.get("/api/start") as r:
        assert r.headers["X-Kira-Version"] == "99.0.0"
    assert (await ruf("lesen"))["result"]["version"] == "99.0.0"
    assert (await async_get_integration(hass, DOMAIN)).manifest["version"] == "99.0.0"
    assert [i for _, i in ir.async_get(hass).issues] == ["restart_required_2_v1"]
    hinweis()  # kommt manchmal erst danach
    hinweis("98.10.0")
    await hass.async_block_till_done()
    assert [i for _, i in ir.async_get(hass).issues] == ["restart_required_2_v1"]
    await zweimal(hass)
    assert e.runtime_data is p
    await p.stoppen()


async def test_huelle_neu(hass, portal, neu) -> None:
    with patch.object(huelle, "_kennung", return_value="anders"):
        d = await zweimal(hass)
    assert "Neustart" in d["wartet"]
    assert hass.config_entries.async_entries(DOMAIN)[0].runtime_data is portal


async def test_kaputt(hass, portal, web, neu) -> None:
    """Startet die neue Version nicht, läuft die alte weiter."""
    e = hass.config_entries.async_entries(DOMAIN)[0]
    with patch.object(huelle, "_laden", side_effect=SyntaxError("kaputt")):
        d = await zweimal(hass)
    assert e.runtime_data is portal and portal.laeuft and "kaputt" in d["wartet"]

    d["wechsel"]._erledigt = ""
    server = type(portal)
    tauschen = huelle._tauschen

    def halb():
        code, alt = tauschen()
        code.Portal = None
        return code, alt

    with patch.object(huelle, "_tauschen", halb):
        d = await zweimal(hass)
    assert e.state is ConfigEntryState.LOADED
    assert type(e.runtime_data) is server and e.runtime_data.laeuft
    assert d["version"] == ECHT()["version"] and "läuft weiter" in d["wartet"]
    await e.runtime_data.stoppen()
