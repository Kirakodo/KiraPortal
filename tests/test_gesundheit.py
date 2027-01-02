"""Gesundheit+ im Portal: jeder nur die eigene Person."""

from __future__ import annotations

from datetime import timedelta
from types import MappingProxyType

from homeassistant.config_entries import ConfigEntryState, ConfigSubentry, ConfigSubentryData
from homeassistant.core import SupportsResponse
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

PLUS = "gesundheit_plus"


def med(i, **m):
    return {"id": i, "name": i.title(), "dosierung": "1 Stück", "zeiten": ["12:00"], "wochentage": list(range(7)), "frueher": 60, "verpasst_nach": 120,
            "aktiv": True, "status": f"sensor.{i}_status", "verpasst": []} | m  # fmt: skip


@pytest.fixture
async def plus(hass, portal, mama, freezer):
    freezer.move_to(dt_util.start_of_local_day() + timedelta(hours=11, minutes=30))
    rufe: list[tuple[str, dict, str | None]] = []
    leute = []
    for i, user in (("fremd", "jemand"), ("mama", mama.id)):
        e = MockConfigEntry(domain=PLUS, entry_id="e-" + i, data={"user_id": user}, state=ConfigEntryState.LOADED, subentries_data=[
            ConfigSubentryData(data=MappingProxyType({"metric": k}), subentry_id=f"{i}-{k}", subentry_type="measurement", title=k, unique_id=None)
            for k in ("weight", "blood_pressure")
        ])  # fmt: skip
        e.add_to_hass(hass)
        leute.append(e)
    e = leute[1]
    reg = er.async_get(hass)
    for sub, felder in (("weight", ("weight",)), ("blood_pressure", ("systolic", "diastolic"))):
        for f in felder:
            x = reg.async_get_or_create("number", PLUS, f"{e.entry_id}_{f}_input", config_entry=e, config_subentry_id="mama-" + sub)
            hass.states.async_set(x.entity_id, "1", {"min": 20, "max": 400, "step": 1, "unit_of_measurement": "kg"})
    reg.async_get_or_create("sensor", PLUS, "bed_intakes_today", config_entry=e, suggested_object_id="bed")
    heute = dt_util.start_of_local_day()
    doses = [("alt", heute - timedelta(days=1), "taken"), ("frueh", heute + timedelta(hours=8), "missed"), ("jetzt", heute + timedelta(hours=11), "due")]
    messwert = {"key": "weight", "name": "Gewicht", "erfassen": True}
    bedarf = {"id": "bed", "name": "Bedarf", "dosierung": "", "max_tage": 10, "max_tag": 2, "tage_monat": 3, "monat": 4, "letzte": None}
    stoff = {"zusatz": "Teststoff · Testmarke", "wirkstoff": "Teststoff", "handelsname": "Testmarke"}
    person = {
        "medikamente": [med("alt", aktiv=False), med("frueh", zeiten=["08:00"]), med("jetzt", zeiten=["11:00"], **stoff),
                        med("bald"), med("abend", zeiten=["20:00"])],  # fmt: skip
        "bedarf": [bedarf],
        "messwerte": [messwert, {**messwert, "key": "blood_pressure", "name": "Blutdruck"}, {**messwert, "key": "waist", "erfassen": False}],
    }
    antworten = {
        "einstellungen": {"personen": [{"id": x.entry_id, **person} for x in leute]},
        "get_history": {"people": [{"doses": [
            {"medication_id": i, "medication_name": i, "scheduled": dt_util.as_utc(t).isoformat(), "status": s, "resolved_at": None} for i, t, s in doses
        ]}]},
        "get_intakes": {"people": [{"intakes": [{"id": "i1", "medication_id": "bed", "taken_at": heute.isoformat()}]}]},
        "get_measurements": {"people": [{"measurements": [{"metric": "weight", "value": 80.04, "measured_at": heute.isoformat(), "context": "fasting"}]}]},
        "schmerz_eintraege": {"eintraege": [], "heute": "x"},
    }  # fmt: skip

    async def dienst(call):
        rufe.append((call.service, dict(call.data), call.context.user_id))
        if call.data.get("metric") == "blood_pressure":
            raise ServiceValidationError(translation_domain=PLUS, translation_key="systolic_not_above_diastolic")
        return antworten.get(call.service)

    for name in antworten:
        hass.services.async_register(PLUS, name, dienst, supports_response=SupportsResponse.ONLY)
    for name in ("mark_taken", "snooze", "skip", "log_intake", "delete_intake", "add_measurement", "delete_measurement", "schmerz_eintragen"):
        hass.services.async_register(PLUS, name, dienst, supports_response=SupportsResponse.OPTIONAL)
    await portal.aendern({"aktiv": ["gesundheit", "geraete"], "benutzer": {mama.id: {"an": True, "seiten": ["gesundheit"], "geraete": []}}})
    yield rufe


async def test_zeigen(hass, portal, plus, web, mama) -> None:
    await web.rein()
    st, d = await web.ruf("gesundheit")
    assert st == 200, d
    assert [(x["name"], x["status"]) for x in d["dosen"]] == [("Frueh", "missed"), ("Jetzt", "due"), ("Bald", "bereit"), ("Abend", "spaeter")]
    assert [(t["genommen"], t["verpasst"]) for t in d["tage"][-2:]] == [(1, 0), (0, 1)]
    assert (d["bedarf"][0]["heute"][0]["id"], [m["key"] for m in d["messwerte"]]) == ("i1", ["weight", "blood_pressure"])
    assert d["messwerte"][0]["felder"][0]["werte"][0][1:] == [80.04, "fasting"]
    assert [f["key"] for f in d["messwerte"][1]["felder"]] == ["systolic", "diastolic"]
    assert {(r[1].get("config_entry_id") or r[1].get("person"), r[2]) for r in plus if r[0] != "einstellungen"} == {("e-mama", mama.id)}
    assert (await web.ruf("start"))[1]["kurz"]["gesundheit"] == {"offen": 1, "spaeter": 2, "alle": 4}


async def test_eintragen(hass, plus, web) -> None:
    await web.rein()
    ids = {x["name"]: x["id"] for x in (await web.ruf("gesundheit"))[1]["dosen"]}
    heute = dt_util.now().date().isoformat()

    async def ruf(**befehl):
        plus.clear()
        st, d = await web.ruf("gesundheit", befehl)
        return st, d.get("fehler"), [(n, w) for n, w, _ in plus if n not in ("einstellungen", "schmerz_eintraege") and not n.startswith("get_")]

    st, _, r = await ruf(aktion="genommen", dosen=[ids["Jetzt"], ids["Bald"], ids["Frueh"]])
    assert (st, [(n, w["entity_id"], "taken_at" in w) for n, w in r]) == (200, [
        ("mark_taken", "sensor.jetzt_status", True), ("mark_taken", "sensor.bald_status", True), ("mark_taken", "sensor.frueh_status", False)])  # fmt: skip
    assert (await ruf(aktion="spaeter", dosen=[ids["Jetzt"]]))[2] == [("snooze", {"entity_id": "sensor.jetzt_status"})]
    assert (await ruf(aktion="auslassen", dosen=[ids["Bald"]]))[2] == [("skip", {"entity_id": "sensor.bald_status"})]
    assert (await ruf(aktion="bedarf", id="bed"))[2] == [("log_intake", {"entity_id": "sensor.bed"})]
    assert (await ruf(aktion="bedarf_weg", id="bed", einnahme="i1"))[2] == [("delete_intake", {"entity_id": "sensor.bed", "intake_id": "i1"})]
    assert (await ruf(aktion="messen", key="weight", werte={"weight": 81.5}))[2] == [
        ("add_measurement", {"config_entry_id": "e-mama", "metric": "weight", "value": 81.5})]  # fmt: skip
    assert (await ruf(aktion="messung_weg", key="weight"))[2] == [("delete_measurement", {"config_entry_id": "e-mama", "metric": "weight"})]
    assert (await ruf(aktion="schmerz", werte={"knie-r": 4}, notiz="x", datum=heute))[2] == [
        ("schmerz_eintragen", {"person": "e-mama", "werte": {"knie-r": 4}, "notiz": "x", "datum": heute})]  # fmt: skip
    st, text, _ = await ruf(aktion="messen", key="blood_pressure", werte={"systolic": 80, "diastolic": 120})
    assert (st, text) == (502, "Der obere Wert muss höher sein als der untere.")
    for falsch in (
        {"aktion": "genommen", "dosen": [ids["Abend"]]}, {"aktion": "genommen", "dosen": ["x@y"]}, {"aktion": "genommen", "dosen": []}, {"aktion": "genommen"},
                {"aktion": "auslassen", "dosen": [ids["Jetzt"], ids["Bald"]]}, {"aktion": "spaeter", "dosen": [ids["Bald"]]},
        {"aktion": "auslassen", "dosen": [ids["Frueh"]]},
        {"aktion": "bedarf", "id": "fremd"}, {"aktion": "bedarf_weg", "id": "bed"}, {"aktion": "bedarf_weg", "id": "bed", "einnahme": 1},
        {"aktion": "messen", "key": "waist", "werte": {"waist": 90}}, {"aktion": "messen", "key": "weight", "werte": {"pulse": 3}},
        {"aktion": "messen", "key": "weight", "werte": {"weight": "nan"}}, {"aktion": "messen", "key": "weight", "werte": {"weight": True}},
        {"aktion": "messen", "key": []},
        {"aktion": "schmerz", "werte": {"../x": 1}, "datum": heute}, {"aktion": "schmerz", "werte": {"kopf": 11}, "datum": heute},
        {"aktion": "schmerz", "werte": {}, "datum": "2020-01-01"}, {"aktion": "schmerz", "werte": {}}, {"aktion": "weg"}, {},
    ):  # fmt: skip
        st, _, r = await ruf(**falsch)
        assert (st, r) == (400, []), falsch


async def test_nur_die_eigene(hass, portal, plus, web, mama) -> None:
    await web.rein()
    e = hass.config_entries.async_get_entry("e-mama")
    hass.config_entries.async_update_entry(e, data={"user_id": "papa"})
    plus.clear()
    assert "keine Person" in (await web.ruf("gesundheit"))[1]["fehler"]
    assert (await web.ruf("gesundheit", {"aktion": "bedarf", "id": "bed"}))[0] == 502
    assert (await web.ruf("start"))[1]["kurz"]["gesundheit"] == {}
    assert plus == []
    # Papa ist mit Mama zusammengefasst: dann gehört seine Person dazu
    await portal.aendern({"benutzer": {**portal.einst["benutzer"], "papa": {"zu": mama.id}}})
    assert (await web.ruf("gesundheit"))[1]["dosen"]
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    assert (await web.ruf("gesundheit"))[0] == 403
    assert (await web.ruf("gesundheit", {"aktion": "bedarf", "id": "bed"}))[0] == 403


@pytest.mark.parametrize("einheit", ["mg/dL", "mmol/L"])
async def test_blutwerte(hass, portal, plus, web, mama, einheit) -> None:
    """Blutmessgerät: nur die eigenen Messungen, löschen und auslesen, auf Wunsch in mmol/L."""
    e = hass.config_entries.async_get_entry("e-mama")
    reg = er.async_get(hass)
    daten = MappingProxyType({"metric": "blood_glucose"})
    teil = ConfigSubentry(data=daten, subentry_id="mama-zucker", subentry_type="measurement", title="x", unique_id=None)
    hass.config_entries.async_add_subentry(e, teil)
    x = reg.async_get_or_create("number", PLUS, "e-mama_blood_glucose_input", config_entry=e, config_subentry_id="mama-zucker")
    hass.states.async_set(x.entity_id, "1", {"min": 10, "max": 600, "step": 1, "unit_of_measurement": "mg/dL"})
    x = reg.async_get_or_create("sensor", PLUS, "e-mama_blood_glucose_last", config_entry=e)
    hass.states.async_set(x.entity_id, "6", {"unit_of_measurement": einheit})
    for i in ("fremd", "mama"):
        g = MockConfigEntry(domain=PLUS, entry_id="g-" + i, data={"art": "messgeraet"}, options={"person": "e-" + i}, state=ConfigEntryState.LOADED)
        g.add_to_hass(hass)
        for art, teil in (("sensor", "status"), ("sensor", "gelesen"), ("button", "lesen")):
            x = reg.async_get_or_create(art, PLUS, f"{i}_{teil}", config_entry=g, suggested_object_id=f"{i}_{teil}")
            hass.states.async_set(x.entity_id, "bereit" if teil == "status" else "unknown")
    person = (await hass.services.async_call(PLUS, "einstellungen", {}, blocking=True, return_response=True))["personen"][1]
    person["messwerte"].append({"key": "blood_glucose", "name": "Blutzucker", "erfassen": True})
    wann = dt_util.start_of_local_day().isoformat()
    zucker = {"metric": "blood_glucose", "value": 118, "measured_at": wann, "context": "fasting"}

    async def messwerte(call):
        return {"people": [{"measurements": [zucker]}]}

    async def blutwerte(call):
        plus.append((call.service, dict(call.data), call.context.user_id))
        w = {"zeit": wann, "rohwert": 90, "mahlzeit": None, "kontrolle": False, "uhr_falsch": False, "umrechnung_belegt": True}
        eins = {**w, "id": "b1", "art": "blood_glucose", "wert": 118.0, "einheit": "mg/dL"}
        return {"blutwerte": [eins, {**w, "id": "b2", "art": "unbekannt_5", "wert": None, "einheit": None}]}

    async def merken(call):
        plus.append((call.service, dict(call.data), call.context.user_id))

    hass.services.async_register(PLUS, "get_measurements", messwerte, supports_response=SupportsResponse.ONLY)
    hass.services.async_register(PLUS, "blutwerte", blutwerte, supports_response=SupportsResponse.ONLY)
    hass.services.async_register(PLUS, "blutwert_loeschen", merken)
    hass.services.async_register("button", "press", merken)
    await web.rein()
    d = (await web.ruf("gesundheit"))[1]
    m = d["messwerte"][-1]
    wert, bis = (118, 600) if einheit == "mg/dL" else (6.5499, 33.3)  # 118 / 18,0156 wie in Home Assistant, mit 18 wären es 6,5556
    feld = m["felder"][0]
    assert (m["key"], m["blut"], feld["einheit"], feld["max"], feld["werte"][0][1:]) == ("blood_glucose", True, einheit, bis, [wert, "fasting"])
    assert d["blut"]["geraete"] == [{"id": "g-mama", "status": "bereit", "gelesen": ""}]
    assert [(x["id"], x["wert"], x["einheit"]) for x in d["blut"]["messungen"]] == [("b1", wert, einheit), ("b2", None, "")]

    async def ruf(**befehl):
        plus.clear()
        st, _ = await web.ruf("gesundheit", befehl)
        return st, [r for r in plus if r[0] in ("blutwert_loeschen", "press", "add_measurement")]

    assert await ruf(aktion="blut_weg", id="b1") == (200, [("blutwert_loeschen", {"id": "b1"}, mama.id)])
    assert await ruf(aktion="blut_lesen", geraet="g-mama") == (200, [("press", {"entity_id": "button.mama_lesen"}, mama.id)])
    assert await ruf(aktion="messen", key="blood_glucose", werte={"blood_glucose": wert}) == (
        200, [("add_measurement", {"config_entry_id": "e-mama", "metric": "blood_glucose", "value": 118.0}, mama.id)])  # fmt: skip
    for falsch in ({"aktion": "blut_weg", "id": "fremd"}, {"aktion": "blut_weg"}, {"aktion": "blut_lesen", "geraet": "g-fremd"}, {"aktion": "blut_lesen"}):
        assert await ruf(**falsch) == (400, []), falsch


@pytest.fixture
def dosis(hass, plus):
    """Gesundheit+ ab 3.2.0: Dosisverlauf und Medikationsplan. „Bald“ nimmt auch jemand anderes."""

    def phase(i):
        return {"id": "p-" + i, "ab": "2026-01-01", "art": "dosis", "gaben": [{"zeit": "12:00", "dosis": "1 Stück"}], "tage": "", "notiz": "", "quelle": "auto"}

    def medi(name, ids):
        return {"name": name, "phasen": [phase(ids[0])], "jetzt": {"eintraege": [{"id": x} for x in ids]}, "gilt": "p-" + ids[0], "fragen": [], "zurueck": None}

    antworten = {
        "dosis_verlauf": {"medis": [medi("Jetzt", ["jetzt"]), medi("Bald", ["bald", "fremd"]), medi("Fremd", ["fremd"]), medi("Bedarf (bei Bedarf)", ["bed"])]},
        "medikationsplan": {"person": "Mama", "zeilen": [], "stand": "2026-12-27T10:00+01:00", "pdf": "JVBERg=="},
    }

    async def dienst(call):
        plus.append((call.service, dict(call.data), call.context.user_id))
        return antworten.get(call.service)

    for name in antworten:
        hass.services.async_register(PLUS, name, dienst, supports_response=SupportsResponse.ONLY)
    for name in ("undo", "medikament_speichern", "dosis_eintragen", "dosis_loeschen", "dosis_antworten", "dosis_rueckgaengig", "plan_angaben"):
        hass.services.async_register(PLUS, name, dienst, supports_response=SupportsResponse.OPTIONAL)
    return plus


async def test_medikamente(hass, plus, dosis, web, mama) -> None:
    await web.rein()
    d = (await web.ruf("gesundheit"))[1]
    m = {x["name"]: x for x in d["medikamente"]}
    assert "Fremd" not in m
    assert [(n, m[n]["aenderbar"], len(m[n]["phasen"])) for n in ("Jetzt", "Bald", "Bedarf (bei Bedarf)")] == [
        ("Jetzt", True, 1), ("Bald", False, 0), ("Bedarf (bei Bedarf)", True, 1)]  # fmt: skip
    assert d["plan"]["person"] == "Mama"
    assert (m["Jetzt"]["zusatz"], m["Jetzt"]["handelsname"], m["Bald"]["zusatz"]) == ("Teststoff · Testmarke", "Testmarke", "")
    assert {x["name"]: x["zusatz"] for x in d["dosen"]}["Jetzt"] == "Teststoff · Testmarke"

    async def ruf(**befehl):
        dosis.clear()
        st, _ = await web.ruf("gesundheit", befehl)
        lesen = ("einstellungen", "schmerz_eintraege", "dosis_verlauf", "medikationsplan")
        return st, [(n, w) for n, w, u in dosis if n not in lesen and not n.startswith("get_") and u == mama.id]

    gaben = [{"zeit": "08:00", "dosis": "5 mg"}]
    neu = {"aktion": "dosis", "name": "Jetzt", "art": "dosis", "ab": "2027-01-01", "gaben": gaben, "tage": "Mo", "notiz": "", "umstellen": True}
    ein = {k: v for k, v in neu.items() if k != "aktion"}
    assert await ruf(**neu) == (200, [("dosis_eintragen", ein)])
    assert await ruf(**neu, id="p-jetzt") == (200, [("dosis_eintragen", ein | {"id": "p-jetzt"})])
    assert await ruf(aktion="dosis_antwort", name="Jetzt", id="p-jetzt", ja=False) == (200, [("dosis_antworten", {"id": "p-jetzt", "antwort": "nein"})])
    assert await ruf(aktion="dosis_weg", name="Jetzt", id="p-jetzt") == (200, [("dosis_loeschen", {"id": "p-jetzt"})])
    assert await ruf(aktion="dosis_rueckgaengig", name="Jetzt") == (200, [("dosis_rueckgaengig", {"name": "Jetzt"})])
    assert await ruf(aktion="med_erinnern", id="jetzt", an=False) == (200, [("medikament_speichern", {"id": "jetzt", "aktiv": False})])
    assert await ruf(aktion="plan_angaben", name="Jetzt", angaben={"form": "Tablette"}) == (
        200, [("plan_angaben", {"person": "e-mama", "name": "Jetzt", "form": "Tablette"})])  # fmt: skip
    assert await ruf(aktion="plan_angaben", geburtsdatum="1980-01-01") == (200, [("plan_angaben", {"person": "e-mama", "geburtsdatum": "1980-01-01"})])
    for falsch in (
        neu | {"name": "Bald"}, neu | {"name": "Fremd"}, neu | {"id": "p-fremd"}, neu | {"ab": "x"}, neu | {"gaben": []}, neu | {"umstellen": 1},
        neu | {"art": "x"},
        neu | {"gaben": [{"zeit": "Bedarf", "dosis": "1"}]}, {"aktion": "dosis_weg", "name": "Jetzt", "id": "p-fremd"},
        {"aktion": "dosis_rueckgaengig", "name": "Fremd"},
        {"aktion": "dosis_antwort", "name": "Jetzt", "id": "p-jetzt"}, {"aktion": "med_erinnern", "id": "fremd", "an": True},
        {"aktion": "med_zurueck", "id": "jetzt"},
        {"aktion": "plan_angaben", "name": "Jetzt", "angaben": {"person": "e-fremd"}}, {"aktion": "plan_angaben"},
    ):  # fmt: skip
        assert await ruf(**falsch) == (400, []), falsch


async def test_ohne_neue_dienste(plus, web) -> None:
    await web.rein()
    d = (await web.ruf("gesundheit"))[1]
    assert (d["medikamente"], d["plan"], d["blut"]) == (None, None, None)
    assert (await web.ruf("gesundheit", {"aktion": "dosis_rueckgaengig", "name": "Jetzt"}))[0] == 400
    assert (await web.ruf("gesundheit/medikationsplan.pdf"))[0] == 404


async def test_pdf(portal, dosis, web, mama) -> None:
    assert (await web.ruf("gesundheit/medikationsplan.pdf"))[0] == 401
    await web.rein()
    for zusatz, art in (("", "inline"), ("?laden", "attachment")):
        async with web.s.get("/api/gesundheit/medikationsplan.pdf" + zusatz) as r:
            assert (r.status, r.content_type, await r.read()) == (200, "application/pdf", b"%PDF")
            assert r.headers["Content-Disposition"] == f'{art}; filename="Medikationsplan_2026-12-27.pdf"'
            assert (r.headers["Cache-Control"], r.headers["Content-Security-Policy"]) == ("no-store", "frame-ancestors 'none'")
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    assert (await web.ruf("gesundheit/medikationsplan.pdf"))[0] == 403


async def test_frueherer_plan(hass, portal, dosis, web, mama) -> None:
    """Gesundheit+ ab 3.5.0 liefert frühere Pläne. Gefragt wird immer nur für die eigene Person."""
    pfad = "gesundheit/medikationsplan?stand="

    async def dienst(call):
        dosis.append((call.service, dict(call.data), call.context.user_id))
        if call.data.get("stand") == "2025-01-01":
            raise ServiceValidationError("Für den 01.01.25 gibt es keinen Medikationsplan.")
        alt = {"aktuell": False, "ab": "2026-11-01", "bis": "2026-12-09"} if "stand" in call.data else {}
        return {"person": "Mama", "zeilen": [], "stand": "2026-12-27T10:00+01:00", "pdf": "JVBERg==", **alt}

    hass.services.async_register(PLUS, "medikationsplan", dienst, supports_response=SupportsResponse.ONLY)
    assert (await web.ruf(pfad + "2026-11-05"))[0] == 401
    await web.rein()
    dosis.clear()
    st, d = await web.ruf(pfad + "2026-11-05")
    assert (st, d["aktuell"], d["ab"]) == (200, False, "2026-11-01")
    assert dosis == [("medikationsplan", {"person": "e-mama", "stand": "2026-11-05"}, mama.id)]
    for falsch in ("", "x", "2026-13-01"):
        assert (await web.ruf(pfad + falsch))[0] == 400
    assert await web.ruf(pfad + "2025-01-01") == (502, {"fehler": "Für den 01.01.25 gibt es keinen Medikationsplan."})
    async with web.s.get("/api/gesundheit/medikationsplan.pdf?stand=2026-11-05&laden") as r:
        assert (r.status, await r.read()) == (200, b"%PDF")
        assert r.headers["Content-Disposition"] == 'attachment; filename="Medikationsplan_frueher_2026-11-01_bis_2026-12-09.pdf"'
    async with web.s.get("/api/gesundheit/medikationsplan.pdf?stand=x") as r:
        assert r.status == 404
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    assert (await web.ruf(pfad + "2026-11-05"))[0] == 403


async def test_erster_blutwert(hass, plus, web, mama) -> None:
    """Blutwerte stehen auch ohne Messgerät da. Der erste Wert schaltet die Messart ein, ein falscher ändert nichts."""
    person = (await hass.services.async_call(PLUS, "einstellungen", {}, blocking=True, return_response=True))["personen"][1]
    person["messwerte"] += [{"key": k, "name": k, "erfassen": False} for k in ("blood_glucose", "ketone")]
    await web.rein()
    assert not any(m["blut"] for m in (await web.ruf("gesundheit"))[1]["messwerte"])  # altes Gesundheit+ ohne den Dienst

    async def einschalten(call):
        plus.append((call.service, dict(call.data), call.context.user_id))

    hass.services.async_register(PLUS, "messwert_speichern", einschalten)
    m = [m for m in (await web.ruf("gesundheit"))[1]["messwerte"] if m["blut"]]
    assert [(x["key"], x["felder"][0]["einheit"], x["felder"][0]["werte"]) for x in m] == [("blood_glucose", "mg/dL", []), ("ketone", "mmol/L", [])]

    async def ruf(**befehl):
        plus.clear()
        st, _ = await web.ruf("gesundheit", befehl)
        return st, [r for r in plus if r[0] in ("messwert_speichern", "add_measurement")]

    assert await ruf(aktion="messen", key="ketone", werte={"ketone": 0.4}) == (200, [
        ("messwert_speichern", {"person": "e-mama", "key": "ketone", "erfassen": True}, mama.id),
        ("add_measurement", {"config_entry_id": "e-mama", "metric": "ketone", "value": 0.4}, mama.id)])  # fmt: skip
    for falsch in ({"werte": {"ketone": 99}}, {"werte": {}}, {"werte": {"weight": 5}}):
        assert await ruf(aktion="messen", key="ketone", **falsch) == (400, []), falsch
    assert await ruf(aktion="messung_weg", key="ketone") == (400, [])
    assert await ruf(aktion="messen", key="waist", werte={"waist": 90}) == (400, [])
