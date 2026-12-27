"""Produktdatenbank: Strichcodes prüfen, Liste einspielen, beim Scannen eintragen."""

from __future__ import annotations

import gzip
import hashlib
import json as js
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest

from custom_components.kiraportal import produktdaten as pd
from custom_components.kiraportal.warenkunde import anzeigename, ean, einordnen, produkt

from .test_ha_apps import TABELLEN, daten, grocy  # noqa: F401 - Vorbereitungen von dort

COLA = {
    "ean": "5449000000996", "name": "Cola", "marke": "Coca-Cola", "menge": "330 ml", "gruppe": "Getränke",
    "kategorien": "Getränke, Limonaden", "lagerung": "", "herkunft": "Open Food Facts",
}  # fmt: skip
PIZZA = COLA | {"ean": "4001724819608", "name": "Pizza Salami", "marke": "Muster", "menge": "", "gruppe": "Zutaten", "lagerung": "tiefgekühlt"}


def test_strichcode() -> None:
    assert ean("5449000000996") == ean("05449000000996") == "5449000000996"
    assert ean("036000291452") == "0036000291452"  # UPC aus den USA
    assert ean("40056531") == "40056531"
    for falsch in ("5449000000997", "2001234000004", "123", "", "abc", "00000000", "x" * 13, "٤٠٠٥٦٥٣١"):
        assert ean(falsch) == "", falsch


def test_einordnen() -> None:
    for tags, erwartet in (
        ("en:beverages,en:carbonated-drinks,en:sodas,en:colas", ("Getränke", "")),
        ("en:frozen-foods,en:meals,en:pizzas-pies-and-quiches,en:pizzas", ("Fertig Gerichte", "tiefgekühlt")),
        ("en:snacks,en:salty-snacks,en:crisps", ("Snacks", "")),
        ("en:dairies,en:fermented-foods,en:cheeses", ("Milchprodukte & Eier", "gekühlt")),
        ("en:condiments,en:spices", ("Gewürze", "")),
        ("", ("", "")),
    ):
        assert einordnen(tags) == erwartet, tags
    pflanzen = "en:plant-based-foods-and-beverages,en:plant-based-foods,en:cereals-and-potatoes,"
    assert einordnen(pflanzen + "en:cereals-and-their-products,en:flours") == ("Zutaten", "")
    assert einordnen(pflanzen + "en:breads")[0] == "Brot & Backwaren"
    assert einordnen("en:dairies,en:desserts,en:dairy-desserts,en:fermented-dairy-desserts,en:yogurts") == ("Milchprodukte & Eier", "gekühlt")


def test_einordnen_nach_namen() -> None:
    for name, erwartet in (
        ("Rhabarberschorle", "Getränke"), ("Cremiger Joghurt", "Milchprodukte & Eier"), ("Holunderblütenessig", "Zutaten"), ("Basmatireis", "Zutaten"),
        ("Kalamon Oliven in Wasser & Meersalz", "Gemüse"), ("Schweinefilet", "Fleisch & Wurst"), ("Apfelsaft", "Getränke"), ("Apfel Saft", "Getränke"),
        ("Eistee Zitrone", "Getränke"), ("Kamillentee", "Kaffee & Tee"), ("Purple Passion", ""), ("Duschbad Honig", "Körperpflege"), ("Hot Dog", ""),
    ):  # fmt: skip
        assert einordnen("", name)[0] == erwartet, name
    assert einordnen("", "Fettarme H-Milch")[1] == ""


def test_produkt() -> None:
    p = produkt({"code": "5449000000996", "name": " Cola\t&quot;Zero&quot; ", "marke": "Coca-Cola,TCCC", "kategorien": "de:Getränke,en:sodas"}, "Test")
    assert (p["name"], p["marke"], p["kategorien"], anzeigename(p)) == ('Cola "Zero"', "Coca-Cola", "Getränke, sodas", 'Coca-Cola Cola "Zero"')
    assert anzeigename(COLA | {"name": "Coca-Cola Zero"}) == "Coca-Cola Zero"
    assert produkt({"code": "5449000000996", "name": ""}, "Test") is None


@pytest.fixture
def scannen(hass, portal, daten, hass_ws_client):  # noqa: F811
    async def los(gefunden, code):
        ws = await hass_ws_client(hass)
        with patch.object(portal.produktdaten, "suchen", AsyncMock(return_value=gefunden)):
            await ws.send_json_auto_id({"type": "kiraportal/bestand", "anfrage": {"aktion": "scan_anlegen", "code": code}})
            r = await ws.receive_json()
        assert r["success"], r
        return r["result"]["angelegt"]

    return los


async def test_scan_legt_an(scannen, daten) -> None:  # noqa: F811
    assert await scannen(COLA, COLA["ean"]) == {"id": 77, "name": "Coca-Cola Cola", "neu": True}
    gruppe, neu, code = daten
    assert gruppe[1:] == ("api/objects/product_groups", {"name": "Getränke"})
    assert {k: neu[2][k] for k in ("name", "product_group_id", "location_id", "qu_id_stock", "default_best_before_days")} == {
        "name": "Coca-Cola Cola", "product_group_id": 77, "location_id": 1, "qu_id_stock": 1, "default_best_before_days": -1,
    }  # fmt: skip
    assert code[1:] == ("api/objects/product_barcodes", {"barcode": COLA["ean"], "product_id": 77, "amount": 1, "qu_id": 1, "note": "330 ml"})
    daten.clear()
    await scannen(PIZZA | {"lagerung": "gekühlt"}, PIZZA["ean"])  # Gruppe gibt es schon, kommt in den Kühlschrank
    assert [(w, x.get("location_id"), x.get("product_group_id")) for _, w, x in daten] == [
        ("api/objects/products", 2, 1), ("api/objects/product_barcodes", None, None),
    ]  # fmt: skip


async def test_scan_ohne_doppelte(scannen, daten) -> None:  # noqa: F811
    assert await scannen(None, COLA["ean"]) is None
    assert await scannen(COLA, "4001234567890") == {"id": 1, "name": "Milch", "neu": False}
    assert not daten
    milch = COLA | {"name": "Milch", "marke": "", "menge": ""}
    assert await scannen(milch, COLA["ean"]) == {"id": 1, "name": "Milch", "neu": False}  # nur der Strichcode kommt dazu
    assert [d[1] for d in daten] == ["api/objects/product_barcodes"]
    assert (await scannen(milch | {"menge": "1 l"}, COLA["ean"]))["name"] == "Milch, 1 l"
    assert (await scannen(milch | {"name": "Alt"}, COLA["ean"]))["name"] == f"Alt ({COLA['ean']})"  # „Alt“ ist abgeschaltet


async def test_scan_nur_verwalter(daten, web) -> None:  # noqa: F811
    await web.rein()
    assert (await web.ruf("grocy", {"aktion": "scan_anlegen", "code": COLA["ean"]}))[0] == 400
    assert not daten


async def test_zugang(portal, grocy) -> None:  # noqa: F811
    assert await portal.ha_apps.mariadb() is None  # nicht installiert
    grocy.client.addons.list.return_value.append(SimpleNamespace(slug="core_mariadb"))
    grocy.client.addons.addon_info.return_value = SimpleNamespace(
        state="started",
        hostname="core-mariadb",
        options={
            "logins": [{"username": "a", "password": "x"}, {"username": "ha", "password": "geheim"}],
            "rights": [{"database": "andere", "username": "a"}, {"database": "homeassistant", "username": "ha"}],
        },
    )
    assert await portal.ha_apps.mariadb() == {"host": "core-mariadb", "user": "ha", "password": "geheim", "database": "homeassistant"}
    grocy.client.addons.addon_info.return_value.options["rights"].append({"database": "produktdatenbank", "username": "a"})
    assert await portal.ha_apps.mariadb() == {"host": "core-mariadb", "user": "a", "password": "x", "database": "produktdatenbank"}


async def test_liste_laden(hass, portal, aioclient_mock) -> None:
    zeilen = ["\t".join(p.values()) for p in (COLA, PIZZA)] + ["kaputt", "123\t" + "\t" * 6]
    paket = gzip.compress(("\n".join(zeilen) + "\n").encode())
    stand = {"stand": "2026-12-27", "anzahl": 2, "sha256": hashlib.sha256(paket).hexdigest()}
    aioclient_mock.get(pd.LISTE + "produkte.json", text=js.dumps(stand))
    aioclient_mock.get(pd.LISTE + "produkte.tsv.gz", content=paket)
    p = portal.produktdaten
    gespeichert = []
    with (
        patch.object(portal.ha_apps, "mariadb", AsyncMock(return_value={"host": "x"})),
        patch.object(p, "_kennung", return_value=""),
        patch.object(p, "_einspielen", side_effect=lambda z, d, k: gespeichert.append((list(pd._stapel(d)), k)) or 2),
    ):
        assert await p.aktualisieren()
        ((stapel,), kennung) = gespeichert[0]
        assert [(z[0], z[-1]) for z in stapel] == [(COLA["ean"], "liste"), (PIZZA["ean"], "liste")]
        with patch.object(p, "_kennung", return_value=kennung):
            assert not await p.aktualisieren()  # schon da
        aioclient_mock.clear_requests()
        aioclient_mock.get(pd.LISTE + "produkte.json", text=js.dumps(stand | {"sha256": "falsch"}))
        aioclient_mock.get(pd.LISTE + "produkte.tsv.gz", content=paket)
        assert not await p.aktualisieren()
    assert len(gespeichert) == 1


async def test_nachschlagen(hass, portal, aioclient_mock) -> None:
    p = portal.produktdaten
    aioclient_mock.get(
        pd.NETZ + COLA["ean"],
        json={"product": {"product_name": "Shampoo", "brands": "Muster", "quantity": "250 ml", "categories_tags": ["en:x"], "product_type": "beauty"}},
    )
    zugang = AsyncMock(return_value={"host": "x"})
    with patch.object(portal.ha_apps, "mariadb", zugang), patch.object(p, "_lesen", return_value=COLA) as lesen, patch.object(p, "_merken") as merken:
        assert await p.suchen("0" + COLA["ean"]) == COLA
        assert not aioclient_mock.call_count
        lesen.return_value = None
        neu = await p.suchen(COLA["ean"])
        assert (neu["name"], neu["gruppe"], neu["herkunft"]) == ("Shampoo", "Körperpflege", "Open Beauty Facts")
        assert merken.call_args.args[1] == neu
        lesen.side_effect = OSError("weg")  # ohne Datenbank geht es über das Internet
        assert await p.suchen(COLA["ean"]) == neu
        assert await p.suchen("123") is None


async def test_buch_nachschlagen(hass, portal, aioclient_mock) -> None:
    nummer = "9783161484100"
    aioclient_mock.get(pd.BUECHER, json={f"ISBN:{nummer}": {"title": "Pizza und Brot", "authors": [{"name": "A. Muster"}]}})
    with patch.object(portal.ha_apps, "mariadb", AsyncMock(return_value=None)):
        p = await portal.produktdaten.suchen(nummer)
        assert (p["name"], p["marke"], p["gruppe"], p["lagerung"], p["herkunft"]) == ("Pizza und Brot", "A. Muster", "Bücher", "", "Open Library")
        aioclient_mock.clear_requests()
        aioclient_mock.get(pd.BUECHER, json={})
        assert await portal.produktdaten.suchen(nummer) is None
