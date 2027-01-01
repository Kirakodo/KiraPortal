"""Arbeitszeit: stempeln, rechnen, Stundenzettel, jeder nur seine eigene."""

from __future__ import annotations

from datetime import date, datetime
import logging

from homeassistant.components.calendar import CalendarEntity, CalendarEntityFeature, CalendarEvent
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_component import EntityComponent
from homeassistant.util import dt as dt_util
import pytest

from custom_components.kiraportal.arbeitszeit import feiertage, mit_pflichtpause
from custom_components.kiraportal.termine import WORTE

STD = 3600


@pytest.fixture
async def uhr(hass, portal, mama, freezer):
    """Ein Mittwoch, 8:00:40 Uhr in Berlin."""
    await hass.config.async_set_time_zone("Europe/Berlin")

    def stelle(text: str) -> None:
        freezer.move_to(datetime.fromisoformat(text).replace(tzinfo=dt_util.get_default_time_zone()))

    stelle("2027-01-13 08:00:40")
    await portal.aendern({"aktiv": ["arbeitszeit", "geraete"], "benutzer": {mama.id: {"an": True, "seiten": ["arbeitszeit"], "geraete": []}}})
    return stelle


@pytest.fixture
async def ruf(web, uhr):
    await web.rein()

    async def r(aktion: str, **d):
        st, a = await web.ruf("arbeitszeit", {"aktion": aktion, **d})
        return a if st == 200 else a["fehler"]

    return r


async def test_stempeln(ruf, uhr, web, portal) -> None:
    assert "nicht eingestempelt" in await ruf("gehen")
    d = await ruf("kommen")
    assert (d["heute"]["soll"], d["heute"]["ist"], d["laeuft"]["pause"]) == (8 * STD, 40, None)
    # 8 Stunden ab 8:00 und die 30 Minuten Pflichtpause
    assert dt_util.as_local(dt_util.utc_from_timestamp(d["heute"]["ende"])).strftime("%H:%M") == "16:30"
    assert "schon eingestempelt" in await ruf("kommen")
    assert "keine Pause" in await ruf("weiter")
    uhr("2027-01-13 12:00:10")
    assert (await ruf("pause"))["laeuft"]["pause"]
    assert "läuft schon" in await ruf("pause")
    uhr("2027-01-13 12:45:30")
    d = await ruf("weiter")
    assert (d["heute"]["pause"], d["heute"]["pause_fehlt"], d["heute"]["rest"]) == (45 * 60, 0, 4 * STD - 30)
    assert (await web.ruf("start"))[1]["kurz"]["arbeitszeit"] == {"an": True, "pause": False, "ist": 4 * STD + 30, "rest": 4 * STD - 30, "feiertag": None}
    uhr("2027-01-13 17:00:00")
    d = await ruf("gehen")
    assert (d["laeuft"], d["heute"]["ist"], d["heute"]["rest"], d["rueck"]) == (None, 8 * STD + 900, 0, True)
    assert (await ruf("rueckgaengig"))["laeuft"]
    await ruf("gehen")
    uhr("2027-01-14 09:00:00")
    assert "nicht mehr zurücknehmen" in await ruf("rueckgaengig")
    d = await ruf("monat", monat="2027-01")
    assert (d["konto"], d["monat"]["diff"]) == ({"stand": 900, "ab": "2027-01-13"}, 900)
    # Alles liegt auf der Platte
    alt = portal.arbeitszeit._alle
    portal.arbeitszeit._alle = {}
    await portal.arbeitszeit.laden()
    assert portal.arbeitszeit._alle == alt != {}


async def test_pause_beim_gehen_und_sekunden(ruf, uhr) -> None:
    await ruf("kommen")
    assert (await ruf("gehen"))["heute"]["zeiten"] == []  # keine volle Minute
    await ruf("kommen")
    uhr("2027-01-13 10:00:00")
    await ruf("pause")
    uhr("2027-01-13 10:20:00")
    d = await ruf("gehen")
    assert (d["heute"]["ist"], d["heute"]["pause"]) == (2 * STD, 1200)


def test_pflichtpause() -> None:
    for netto, pause, soll in (
        (6, 0, 6), (6.25, 0, 6), (8, 0, 7.5), (8, 0.25, 7.75), (8, 0.5, 8), (9.25, 0.5, 9), (10, 0, 9.25), (10, 0.5, 9.75), (10, 0.75, 10),
    ):  # fmt: skip
        assert mit_pflichtpause(netto * STD, pause * STD) == soll * STD, (netto, pause)


def test_feiertage() -> None:
    assert feiertage(2027, "")[date(2027, 3, 26)] == "Karfreitag"
    assert date(2027, 3, 8) in feiertage(2027, "BE") and date(2027, 3, 8) not in feiertage(2027, "BB")
    assert feiertage(2026, "SN")[date(2026, 11, 18)] == feiertage(2023, "SN")[date(2023, 11, 22)] == "Buß- und Bettag"
    assert feiertage(2027, "BY")[date(2027, 5, 27)] == "Fronleichnam"
    assert feiertage(2027, "keine") == {}


async def test_nachtragen(ruf) -> None:
    def e(**m):
        return {"datum": "2027-01-12", "von": "08:00", "bis": "16:30", "pausen": [["12:00", "12:30"]], "notiz": " Büro "} | m

    d = await ruf("eintrag", **e())
    t = next(t for t in d["monat"]["tage"] if t["tag"] == "2027-01-12")
    assert (t["ist"], t["diff"], t["zeiten"][0]["notiz"]) == (8 * STD, 0, "Büro")
    i = t["zeiten"][0]["id"]
    assert "überschneidet" in await ruf("eintrag", **e(von="16:00", bis="18:00", pausen=[]))
    assert "Pausen" in await ruf("eintrag", **e(id=i, pausen=[["07:00", "07:30"]]))
    assert "Pausen" in await ruf("eintrag", **e(id=i, pausen=[["12:00", "13:00"], ["12:30", "13:30"]]))
    assert "Zukunft" in await ruf("eintrag", **e(datum="2027-01-14"))
    assert "Uhrzeit" in await ruf("eintrag", **e(datum="2027-01-11", bis=""))
    assert "Datum" in await ruf("eintrag", **e(datum="x"))
    assert "nicht mehr" in await ruf("eintrag", **e(id="weg"))
    # Nachtschicht: zählt zum Tag, an dem sie beginnt
    d = await ruf("eintrag", **e(datum="2027-01-10", von="22:00", bis="06:00", pausen=[["01:00", "01:30"]]))
    assert next(t for t in d["monat"]["tage"] if t["tag"] == "2027-01-10")["ist"] == 7.5 * STD
    d = await ruf("eintrag", **e(id=i, von="09:00"))
    assert next(t for t in d["monat"]["tage"] if t["tag"] == "2027-01-12")["ist"] == 7 * STD
    assert len([t for t in (await ruf("eintrag_weg", id=i))["monat"]["tage"] if t["zeiten"]]) == 1
    # Die laufende Zeit berichtigen
    d = await ruf("kommen")
    d = await ruf("eintrag", **e(id=d["laeuft"]["id"], datum="2027-01-13", von="07:15", bis="", pausen=[]))
    assert d["laeuft"] and d["heute"]["ist"] == 45 * 60 + 40


async def test_modelle_und_freie_tage(ruf, uhr) -> None:
    m = {"ab": "", "modus": "woche", "woche": 2310, "tage": [0, 1, 2, 3, 4], "je_tag": [0] * 7}
    d = await ruf("modell", modell=m)
    assert (d["woche"]["soll"], d["heute"]["soll"]) == (38.5 * STD, 7.7 * STD)
    d = await ruf("modell", modell={**m, "ab": "2027-01-13", "modus": "tag", "je_tag": [480, 480, 300, 480, 240, 0, 0]})
    assert [t["soll"] / STD for t in d["woche"]["tage"]] == [7.7, 7.7, 5, 8, 4, 0, 0]
    assert len(d["einst"]["modelle"]) == 2 and len((await ruf("modell_weg", ab="2027-01-13"))["einst"]["modelle"]) == 1
    for falsch in ({**m, "tage": []}, {**m, "woche": 1.5}, {**m, "je_tag": [0]}, {**m, "x": 1}, None):
        assert isinstance(await ruf("modell", modell=falsch), str)
    d = await ruf("tage", von="2027-01-14", bis="2027-01-19", art="urlaub")
    assert [t["tag"][-2:] for t in d["monat"]["tage"] if t["art"] == "urlaub"] == ["14", "15", "18", "19"]
    assert d["woche"]["soll"] == 3 * 7.7 * STD
    assert d["monat"]["tage"][0]["name"] == "Neujahr" and d["monat"]["tage"][0]["soll"] == 0
    d = await ruf("tage", von="2027-01-14", bis="2027-01-19", art="")
    assert not any(t["art"] == "urlaub" for t in d["monat"]["tage"])
    assert isinstance(await ruf("tage", von="2027-01-19", bis="2027-01-14", art="urlaub"), str)
    # Überstunden frei zieht vom Konto ab, krank nicht
    await ruf("rechnen", rechnen={"pflichtpause": True, "land": "BE", "konto_ab": "2027-01-11", "konto_start": 600})
    await ruf("tage", von="2027-01-11", bis="2027-01-11", art="krank")
    d = await ruf("tage", von="2027-01-12", bis="2027-01-12", art="ausgleich")
    assert d["konto"]["stand"] == 10 * STD - 7.7 * STD


async def test_wiedereingliederung(ruf) -> None:
    s = {"von": "2027-01-04", "bis": "2027-01-17", "min": 120, "tage": [0, 1, 2, 3, 4]}
    d = await ruf("stufen", stufen={"an": True, "liste": [{**s, "von": "2027-01-18", "bis": "2027-01-31", "min": 240, "tage": [0, 2, 4]}, s]})
    assert (d["heute"]["soll"], d["heute"]["stufe"]["nr"], d["heute"]["stufe"]["von_allen"], d["woche"]["soll"]) == (2 * STD, 1, 2, 10 * STD)
    d = await ruf("eintrag", datum="2027-01-13", von="05:00", bis="07:30", pausen=[])
    assert "0:30 darüber" in d["hinweise"][0]
    d = await ruf("monat", monat="2027-02")
    assert d["monat"]["tage"][0]["soll"] == 8 * STD  # danach wieder normal
    assert "überschneiden" in await ruf("stufen", stufen={"an": True, "liste": [s, {**s, "von": "2027-01-17", "bis": "2027-01-20"}]})
    assert "Anfang" in await ruf("stufen", stufen={"an": True, "liste": [{**s, "bis": "2027-01-01"}]})
    assert "mindestens" in await ruf("stufen", stufen={"an": True, "liste": []})
    assert (await ruf("stufen", stufen={"an": False, "liste": [s]}))["heute"]["soll"] == 8 * STD


async def test_vergessen(ruf, uhr) -> None:
    await ruf("kommen")
    uhr("2027-01-13 14:30:00")
    assert "Pause" in (await ruf("monat"))["hinweise"][0]
    uhr("2027-01-14 07:00:00")
    d = await ruf("monat")
    assert "vergessen" in d["hinweise"][0] and d["heute"]["tag"] == "2027-01-13"


async def test_dateien(ruf, web, portal) -> None:
    await ruf("angaben", angaben={"person": {"name": "Mia (Muster)", "nummer": "12"}, "arbeitgeber": dict.fromkeys(
        ("firma", "abteilung", "strasse", "ort", "ansprechpartner", "email", "telefon"), "") | {"firma": "Bäckerei Süß"}})  # fmt: skip
    await ruf("eintrag", datum="2027-01-12", von="08:00", bis="16:30", pausen=[], notiz="=1+1")

    async def holen(pfad):
        async with web.s.get("/api/arbeitszeit/" + pfad) as r:
            return r.status, r.headers.get("Content-Disposition", ""), await r.read()

    st, kopf, roh = await holen("zeiten.pdf?von=2027-01-01&bis=2027-01-31")
    assert (st, kopf) == (200, 'inline; filename="Arbeitszeit_2027-01.pdf"')
    assert roh.startswith(b"%PDF") and "Bäckerei Süß".encode("cp1252") in roh and rb"Mia \(Muster\)" in roh and b"Seite 1 von 1" in roh
    assert "attachment" in (await holen("zeiten.pdf?von=2027-01-01&bis=2027-12-31&laden"))[1]
    st, kopf, roh = await holen("zeiten.csv?von=2027-01-12&bis=2027-01-12")
    assert roh.decode("utf-8-sig").splitlines()[1] == "12.01.2027;Di;08:00;16:30;0;8,00;8,00;0,00;0:30 Pflichtpause abgezogen, =1+1"
    assert "attachment" in kopf
    for falsch in ("zeiten.pdf", "zeiten.pdf?von=2027-02-01&bis=2027-01-01", "zeiten.pdf?von=2020-01-01&bis=2027-01-01"):
        assert (await holen(falsch))[0] == 400


async def test_nur_eigene(hass, ruf, web, portal, mama) -> None:
    await ruf("kommen")
    assert set(portal.arbeitszeit._alle) == {mama.id}
    assert (await portal.arbeitszeit.stand(["papa"]))["laeuft"] is None
    assert (await portal.arbeitszeit.stand(["papa", mama.id]))["laeuft"]  # zusammengefasst
    for falsch in ({}, {"aktion": "_von"}, {"aktion": "kommen", "monat": "2027-13"}, {"aktion": "eintrag", "pausen": "x"}, []):
        assert (await web.ruf("arbeitszeit", falsch))[0] == 400
    await portal.arbeitszeit.vergessen(mama.id)
    assert portal.arbeitszeit._alle == {}
    await portal.aendern({"benutzer": {mama.id: {"an": True, "seiten": ["geraete"], "geraete": []}}})
    assert (await web.ruf("arbeitszeit"))[0] == 403
    async with web.s.get("/api/arbeitszeit/zeiten.pdf?von=2027-01-01&bis=2027-01-31") as r:
        assert r.status == 403


async def test_karte_in_home_assistant(hass, portal, uhr, mama, hass_ws_client, hass_client_no_auth, hass_admin_user) -> None:
    """Die Karte teilt sich die Zeiten mit dem Portal, jeder sieht nur die eigenen."""
    async def verbinden(user):
        ws = await hass_ws_client(hass, hass.auth.async_create_access_token(await hass.auth.async_create_refresh_token(user, "https://example.com/app")))

        async def ruf(typ, **d):
            await ws.send_json_auto_id({"type": typ, **d})
            return await ws.receive_json()

        return ruf

    def anfrage(aktion, **d):
        return {"anfrage": {"aktion": aktion, **d}}

    admin, sie = await verbinden(hass_admin_user), await verbinden(mama)
    assert (await sie("kiraportal/arbeitszeit", **anfrage("kommen")))["result"]["laeuft"]
    assert (await admin("kiraportal/arbeitszeit", **anfrage("lesen")))["result"]["laeuft"] is None
    assert "nicht eingestempelt" in (await admin("kiraportal/arbeitszeit", **anfrage("gehen")))["error"]["message"]
    assert not (await admin("kiraportal/arbeitszeit", **anfrage("__init__")))["success"]
    assert set(portal.arbeitszeit._alle) == {mama.id}

    # Der Stundenzettel braucht eine unterschriebene Adresse und gilt nur für den, der sie geholt hat
    pfad = "/api/kiraportal/arbeitszeit/zeiten.%s?von=2027-01-01&bis=2027-01-31"
    c = await hass_client_no_auth()
    assert (await c.get(pfad % "pdf")).status == 401
    for art, typ in (("pdf", "application/pdf"), ("csv", "text/csv")):
        u = (await sie("auth/sign_path", path=pfad % art + "&laden=1", expires=60))["result"]["path"]
        r = await c.get(u)
        assert (r.status, r.content_type) == (200, typ)
        assert "attachment" in r.headers["Content-Disposition"]
        assert (await c.get(u.replace("01-31", "01-30"))).status == 401

    # Ohne Freigabe nichts, zusammengefasste Logins teilen sich die Zeiten
    u = (await sie("auth/sign_path", path=pfad % "pdf", expires=60))["result"]["path"]
    ohne = {"an": True, "seiten": ["geraete"], "geraete": []}
    await portal.aendern({"benutzer": {mama.id: ohne}})
    assert "nicht freigegeben" in (await sie("kiraportal/arbeitszeit", **anfrage("lesen")))["error"]["message"]
    assert (await c.get(u)).status == 403
    await portal.aendern({"benutzer": {mama.id: ohne, hass_admin_user.id: {**ohne, "zu": mama.id}}})
    assert (await admin("kiraportal/arbeitszeit", **anfrage("lesen")))["result"]["laeuft"]


async def test_kernzeit_und_erlaubte_zeit(ruf, uhr) -> None:
    kern, rahmen = {"an": True, "von": "09:00", "bis": "15:00", "tage": [0, 1, 2, 3, 4]}, {"an": True, "von": "06:00", "bis": "20:00", "kappen": False}

    async def setze(k=None, r=None, hoechst=600):
        return await ruf("grenzen", grenzen={"kern": kern | (k or {}), "rahmen": rahmen | (r or {}), "hoechst": hoechst})

    async def tag(t: str):
        return next(x for x in (await ruf("monat", monat=t[:7]))["monat"]["tage"] if x["tag"] == t)

    assert "muss in der erlaubten" in await setze({"von": "05:00"})
    assert "muss in der erlaubten" in await setze({"bis": "21:00"})
    assert "gleich" in await setze({"bis": "09:00"})
    assert "Uhrzeit" in await setze({"bis": ""})
    assert not isinstance(await setze({"von": "23:00", "bis": "02:00"}, {"von": "22:00", "bis": "06:00"}), str)
    d = await setze()
    assert (d["heute"]["kern"], d["heute"]["erlaubt"], d["hinweise"]) == (["09:00", "15:00"], ["06:00", "20:00"], [])
    uhr("2027-01-13 09:10:00")
    assert "Gerade ist Kernarbeitszeit" in (await ruf("monat"))["hinweise"][0]
    assert (await ruf("kommen"))["hinweise"] == []
    uhr("2027-01-13 14:00:00")
    assert "noch bis 15:00" in (await ruf("gehen"))["hinweise"][0]
    uhr("2027-01-14 05:30:00")
    assert (await tag("2027-01-13"))["kern_fehlt"] == 70 * 60

    # Vor dem erlaubten Anfang: Hinweis, und ohne Mitzählen verschiebt sich der Feierabend
    d = await ruf("kommen")
    assert "außerhalb" in d["hinweise"][0] and d["laeuft"]["zaehlt"]
    d = await setze(r={"kappen": True})
    assert "zählt nicht mit" in d["hinweise"][0] and not d["laeuft"]["zaehlt"]
    assert dt_util.as_local(dt_util.utc_from_timestamp(d["heute"]["ende"])).strftime("%H:%M") == "14:30"
    uhr("2027-01-14 19:30:00")
    d = await ruf("monat")
    assert any("endet um 20:00" in h for h in d["hinweise"]) and any("über der erlaubten" in h for h in d["hinweise"])
    uhr("2027-01-14 20:30:00")
    await ruf("gehen")
    t = await tag("2027-01-14")
    # 5:30 bis 20:30 sind 15 Stunden, 14 davon erlaubt, ohne Pause gehen 45 Minuten ab
    assert (t["ausserhalb"], t["gekappt"], t["ist"], t["zu_lang"], t["kern_fehlt"]) == (STD, True, 13 * STD + 900, 3 * STD + 900, 0)
    await setze(hoechst=0)
    t = await tag("2027-01-14")
    assert (t["ausserhalb"], t["gekappt"], t["ist"], t["zu_lang"]) == (STD, False, 14 * STD + 900, 0)

    # Urlaub und Wiedereingliederung: keine Kernzeit
    await ruf("tage", von="2027-01-13", bis="2027-01-13", art="ausgleich")
    assert (await tag("2027-01-13"))["kern_fehlt"] == 0
    await ruf("tage", von="2027-01-13", bis="2027-01-13", art="")
    await ruf("stufen", stufen={"an": True, "liste": [{"von": "2027-01-11", "bis": "2027-01-22", "min": 240, "tage": [0, 1, 2, 3, 4]}]})
    assert (await tag("2027-01-13"))["kern_fehlt"] == 0


async def test_erlaubte_zeit_ueber_mitternacht(ruf, uhr) -> None:
    kern, rahmen = {"an": True, "von": "23:00", "bis": "03:00", "tage": [2]}, {"an": True, "von": "22:00", "bis": "06:00", "kappen": True}
    await ruf("grenzen", grenzen={"kern": kern, "rahmen": rahmen, "hoechst": 600})
    uhr("2027-01-14 12:00:00")
    d = await ruf("eintrag", datum="2027-01-13", von="21:30", bis="06:30", pausen=[["02:00", "02:30"]])
    t = next(x for x in d["monat"]["tage"] if x["tag"] == "2027-01-13")
    assert (t["ausserhalb"], t["ist"], t["kern_fehlt"]) == (STD, 7.5 * STD, 0)


def _um(x) -> str | None:
    return x and dt_util.as_local(dt_util.utc_from_timestamp(x["zeit"])).strftime("%H:%M")


async def test_zwei_bundeslaender(ruf, uhr, web) -> None:
    rechnen = {"pflichtpause": True, "land": "BE", "land2": "BY", "konto_ab": "", "konto_start": 0}

    async def tag(t: str):
        x = next(x for x in (await ruf("monat", monat=t[:7]))["monat"]["tage"] if x["tag"] == t)
        return x["feiertag"], x["soll"], x["art"]

    assert not isinstance(await ruf("rechnen", rechnen=rechnen), str)
    # Frauentag nur in Berlin: arbeitsfrei. Heilige Drei Könige nur in Bayern: Feiertag, aber Arbeit
    assert await tag("2027-03-08") == ({"name": "Frauentag", "land": "BE", "frei": True}, 0, "feiertag")
    assert await tag("2027-01-06") == ({"name": "Heilige Drei Könige", "land": "BY", "frei": False}, 8 * STD, "")
    assert (await tag("2027-01-01"))[0] == {"name": "Neujahr", "land": "", "frei": True}
    assert (await tag("2027-01-04"))[0] is None
    uhr("2027-01-06 08:00:00")
    d = await ruf("kommen")
    assert d["heute"]["feiertag"]["name"] == "Heilige Drei Könige" and not d["heute"]["feiertag"]["frei"]
    assert next(t for t in d["woche"]["tage"] if t["tag"] == "2027-01-06")["feiertag"]["land"] == "BY"
    assert (await web.ruf("start"))[1]["kurz"]["arbeitszeit"]["feiertag"]["land"] == "BY"
    # Ältere Daten kennen das zweite Bundesland nicht
    del rechnen["land2"]
    await ruf("rechnen", rechnen=rechnen)
    assert (await tag("2027-01-06"))[0] is None


async def test_feierabend(ruf, uhr) -> None:
    f = (await ruf("monat"))["feierabend"]
    # 40 Sekunden nach acht, noch nicht da: 8 Stunden und die Pflichtpause. Spätestens nach 10 Stunden und 45 Minuten
    assert (f["da"], _um(f["kann"]), f["kann"]["fehlt"], _um(f["muss"]), _um({"zeit": f["pause_bis"]})) == (False, "16:30", 1800, "18:45", "14:00")
    await ruf("kommen")
    uhr("2027-01-13 12:00:00")
    await ruf("pause")
    uhr("2027-01-13 13:00:00")
    f = (await ruf("weiter"))["feierabend"]
    assert (f["da"], _um(f["kann"]), f["kann"]["fehlt"], _um(f["muss"]), f["pause_bis"]) == (True, "17:00", 0, "19:00", None)
    # Kernzeit hält länger, erlaubte Zeit endet früher
    kern, rahmen = {"an": True, "von": "09:00", "bis": "17:30", "tage": [0, 1, 2, 3, 4]}, {"an": True, "von": "06:00", "bis": "18:00", "kappen": False}
    f = (await ruf("grenzen", grenzen={"kern": kern, "rahmen": rahmen, "hoechst": 600}))["feierabend"]
    assert (_um(f["kann"]), f["kann"]["fest"], _um(f["muss"]), f["muss"]["grund"]) == ("17:30", True, "18:00", "Dann endet die erlaubte Arbeitszeit")
    uhr("2027-01-13 18:10:00")
    f = (await ruf("monat"))["feierabend"]
    assert f["kann"]["erreicht"] and f["muss"]["erreicht"]
    await ruf("gehen")
    assert (await ruf("monat"))["feierabend"] is None


async def test_wiedereingliederung_mit_woche(ruf, uhr) -> None:
    async def stufe(**x):
        return await ruf("stufen", stufen={"an": True, "liste": [{"von": "2027-01-11", "bis": "2027-01-24", "min": 120, "tage": [0, 1, 2, 3, 4], **x}]})

    def soll(d):
        return [t["soll"] / STD for t in d["woche"]["tage"]]

    assert soll(await stufe()) == [2, 2, 2, 2, 2, 0, 0]
    assert soll(await stufe(woche=600)) == [2, 2, 2, 2, 2, 0, 0]
    assert soll(await stufe(woche=300)) == [2, 2, 1, 0, 0, 0, 0]
    assert isinstance(await stufe(woche=-1), str)
    d = await stufe(woche=600, tage=[0, 1, 2, 3, 4, 5])
    assert soll(d) == [2, 2, 2, 2, 2, 0, 0]
    # Montag und Dienstag zusammen 9 Stunden: heute ist nach einer Stunde Schluss
    await ruf("eintrag", datum="2027-01-11", von="08:00", bis="13:00", pausen=[])
    await ruf("eintrag", datum="2027-01-12", von="08:00", bis="12:00", pausen=[])
    f = (await ruf("kommen"))["feierabend"]
    assert (_um(f["kann"]), _um(f["muss"])) == ("10:00", "09:00") and "in der Woche" in f["muss"]["grund"]
    uhr("2027-01-13 09:30:00")
    d = await ruf("monat")
    assert d["heute"]["stufe"]["woche_ist"] == 10.5 * STD and any("in der Woche" in h for h in d["hinweise"])
    assert d["feierabend"]["muss"]["erreicht"]


_REGELN = {"tage": 30, "jahre": {}, "ab": 2027, "rest": 3, "verfall": "03-31", "vorlauf": 14, "heilig": 100, "tausch": False}


async def test_urlaubskonto(ruf, uhr, web) -> None:
    async def antrag(von, bis, status="geplant", art="urlaub", **x):
        return await ruf("antrag", antrag={"von": von, "bis": bis, "art": art, "status": status, "notiz": ""}, **x)

    def konto(d):
        return tuple(d["planer"]["bilanz"][k] for k in ("geplant", "eingereicht", "genehmigt", "genommen", "uebrig"))

    assert "halben" in await ruf("urlaub", urlaub=_REGELN | {"tage": 27.3})
    d = await ruf("urlaub", urlaub=_REGELN)
    assert konto(d) == (0, 0, 0, 0, 33) and d["planer"]["bilanz"]["verfaellt"] == 3
    # Ostern 2027: 26. bis 29. März, also nur die vier Arbeitstage der Karwoche
    d = await antrag("2027-03-22", "2027-03-29")
    a = d["planer"]["antraege"][0]
    assert (a["n"], konto(d), d["planer"]["bilanz"]["verfaellt"]) == (4, (4, 0, 0, 0, 29), 0)
    assert "überschneidet" in await antrag("2027-03-23", "2027-03-24")
    assert "keinen Arbeitstag" in await antrag("2027-03-27", "2027-03-29")
    assert (await ruf("monat", monat="2027-03"))["monat"]["tage"][21]["plan"] == {"art": "urlaub", "status": "geplant"}
    d = await ruf("antrag_status", id=a["id"], status="eingereicht")
    assert konto(d) == (0, 4, 0, 0, 29) and d["planer"]["tage"][80:88] == "eeeefxxf"
    # Erst genehmigt steht er in den Zeiten
    assert (await ruf("monat", monat="2027-03"))["monat"]["tage"][21]["soll"] == 8 * STD
    d = await ruf("antrag_status", id=a["id"], status="genehmigt", monat="2027-03")
    assert konto(d) == (0, 0, 4, 0, 29) and [t["art"] for t in d["monat"]["tage"][21:25]] == ["urlaub"] * 4
    # Krank im Urlaub gibt den Tag zurück, und er bleibt krank, auch wenn der Antrag geht
    d = await ruf("tage", von="2027-03-23", bis="2027-03-23", art="krank")
    assert konto(d) == (0, 0, 3, 0, 30) and d["planer"]["antraege"][0]["n"] == 3
    d = await ruf("antrag_weg", id=a["id"], monat="2027-03")
    assert konto(d) == (0, 0, 0, 0, 33) and [t["art"] for t in d["monat"]["tage"][21:25]] == ["", "krank", "", ""]
    assert "nicht mehr" in await ruf("antrag_status", id=a["id"], status="genehmigt")
    # Abgelehntes zählt nicht und steht nicht im Weg
    await antrag("2027-06-07", "2027-06-11", "abgelehnt")
    d = await antrag("2027-06-07", "2027-06-11", "genehmigt")
    assert konto(d) == (0, 0, 5, 0, 28)
    # Ins nächste Jahr geht, was übrig ist, aber kein Resturlaub vom Jahr davor
    assert (await ruf("planer", jahr=2028))["planer"]["bilanz"]["rest"] == 28
    uhr("2027-04-02 09:00:00")
    await web.rein()
    d = await ruf("planer", jahr=2027)
    assert konto(d) == (0, 0, 5, 0, 25) and d["planer"]["bilanz"]["verfallen"] == 3
    assert "nicht planen" in await ruf("planer", jahr=2050)


async def test_ueberstunden_planen(ruf) -> None:
    await ruf("rechnen", rechnen={"pflichtpause": True, "land": "", "land2": "", "konto_ab": "2027-01-13", "konto_start": 600})
    d = await ruf("antrag", antrag={"von": "2027-02-01", "bis": "2027-02-01", "art": "ausgleich", "status": "geplant", "notiz": ""})
    assert d["planer"]["konto"] == {"stand": 10 * STD, "fest": 0, "offen": 8 * STD, "frei": 2 * STD}
    d = await ruf("antrag_status", id=d["planer"]["antraege"][0]["id"], status="genehmigt")
    assert (d["planer"]["konto"]["fest"], d["planer"]["konto"]["frei"], d["planer"]["tage"][31]) == (8 * STD, 2 * STD, "a")


async def test_urlaubsvorschlaege(ruf) -> None:
    def suche(d, ab):
        return next((v for v in d["planer"]["vorschlaege"] if v["ab"] == ab), None)

    d = await ruf("urlaub", urlaub=_REGELN)
    # Himmelfahrt am Donnerstag, 6. Mai: ein Tag, vier frei
    v = suche(d, "2027-05-07")
    assert (v["von"], v["bis"], v["n"], v["lang"], v["namen"], v["zeit"]) == ("2027-05-06", "2027-05-09", 1, 4, ["Christi Himmelfahrt"], 8 * STD)
    assert any(v["n"] == 8 and v["lang"] == 16 and "Karfreitag" in v["namen"] for v in d["planer"]["vorschlaege"])
    assert all(v["ab"] >= "2027-01-28" and v["namen"] for v in d["planer"]["vorschlaege"])
    # Was geplant ist, wird nicht noch einmal vorgeschlagen, und mehr als übrig ist auch nicht
    d = await ruf("antrag", antrag={"von": "2027-05-07", "bis": "2027-05-07", "art": "urlaub", "status": "geplant", "notiz": ""})
    assert not suche(d, "2027-05-07")
    d = await ruf("urlaub", urlaub=_REGELN | {"tage": 2, "rest": 0})
    assert {v["n"] for v in d["planer"]["vorschlaege"]} == {1}
    # Keiner in der Wiedereingliederung
    stufe = {"von": "2027-01-11", "bis": "2027-12-31", "min": 120, "tage": [0, 1, 2, 3, 4]}
    assert (await ruf("stufen", stufen={"an": True, "liste": [stufe]}))["planer"]["vorschlaege"] == []
    d = await ruf("urlaub", urlaub=_REGELN | {"heilig": 0})
    assert d["planer"]["tage"][-8] == d["planer"]["tage"][-1] == "f"


async def test_heiligabend_und_silvester(ruf) -> None:
    async def tage(**x):
        d = await ruf("monat", monat="2027-12", jahr=2027)
        return [(t["soll"] / STD, t["art"], (t["feiertag"] or {}).get("anteil")) for t in d["monat"]["tage"] if t["tag"][8:] in ("24", "31")], d["planer"]

    assert "halben" in await ruf("urlaub", urlaub=_REGELN | {"tage": -1})
    assert isinstance(await ruf("urlaub", urlaub=_REGELN | {"heilig": 101}), str)
    # 2027 sind beide ein Freitag
    d = await ruf("urlaub", urlaub=_REGELN | {"heilig": 50, "tausch": True})
    t, p = await tage()
    assert t == [(4, "", 50), (4, "", 50)] and p["heilig"] == {"wahl": "", "prozent": 50} and p["tage"][-8] == "h"
    # Ein halber Tag kostet einen halben Urlaubstag
    d = await ruf("antrag", antrag={"von": "2027-12-23", "bis": "2027-12-31", "art": "urlaub", "status": "geplant", "notiz": ""})
    a = d["planer"]["antraege"][0]
    assert (a["n"], a["zeit"], d["planer"]["bilanz"]["uebrig"]) == (6, 48 * STD, 27)
    # Heiligabend ganz gearbeitet, Silvester frei, und im Jahr darauf wieder offen
    await ruf("heilig", jahr=2027, wahl="24")
    t, p = await tage()
    assert t == [(8, "", None), (0, "feiertag", None)] and p["antraege"][0]["n"] == 6 and p["tage"][-1] == "f"
    assert (await ruf("planer", jahr=2028))["planer"]["heilig"] is None  # Sonntag
    await ruf("heilig", jahr=2027, wahl="31")
    assert (await tage())[0] == [(0, "feiertag", None), (8, "", None)]
    # Die Wahl bleibt beim Speichern der Regeln, gilt aber nur mit der Tauschregel
    await ruf("urlaub", urlaub=_REGELN | {"heilig": 50, "tausch": False})
    assert (await tage())[0] == [(4, "", 50), (4, "", 50)]
    assert "abgelehnt" in await ruf("heilig", jahr=2027, wahl="26")


async def test_arbeitgeber_wechseln(ruf, uhr, web) -> None:
    def soll(d):
        return {t["tag"][8:]: t["soll"] / STD for t in d["monat"]["tage"]}

    await ruf("urlaub", urlaub=_REGELN)
    await ruf("rechnen", rechnen={"pflichtpause": True, "land": "BE", "land2": "BB", "konto_ab": "2027-01-13", "konto_start": 600})
    await ruf("angaben", angaben={"person": {"name": "Kim", "nummer": "7"}, "arbeitgeber": {k: "Alt" for k in
              ("firma", "abteilung", "strasse", "ort", "ansprechpartner", "email", "telefon")}})  # fmt: skip
    assert "nach dem letzten Tag" in await ruf("stelle_neu", ab="2027-02-15", ende="2027-02-20", firma="Neu")
    d = await ruf("stelle_neu", ab="2027-02-15", ende="2027-02-10", firma="Neu", monat="2027-02")
    assert [(s["ab"], s["bis"], s["arbeitgeber"]["firma"]) for s in d["stellen"]] == [("", "2027-02-10", "Alt"), ("2027-02-15", "", "Neu")]
    assert d["stelle"] == "" and d["stellen"][1]["person"] == {"name": "Kim", "nummer": ""}
    # In der Lücke gibt es kein Soll, der neue hat eigene Stunden und Feiertage
    neu_modell = {"ab": "", "modus": "woche", "woche": 1800, "tage": [0, 1, 2, 3, 4], "je_tag": [0] * 7}
    d = await ruf("modell", stelle="2027-02-15", monat="2027-02", modell=neu_modell)
    assert [soll(d)[t] for t in ("10", "11", "12", "15", "16")] == [8, 0, 0, 6, 6]
    d = await ruf("rechnen", stelle="2027-02-15", monat="2027-03", rechnen={"pflichtpause": True, "land": "BY", "land2": "", "konto_ab": "", "konto_start": 0})
    assert soll(d)["08"] == 6 and d["einst"]["rechnen"]["land"] == "BE"  # Frauentag nur beim alten
    assert "nicht in der Zeit" in await ruf("modell", stelle="", modell={"ab": "2027-03-01", "modus": "woche", "woche": 60, "tage": [0], "je_tag": [0] * 7})
    assert "nicht löschen" in await ruf("modell_weg", ab="2027-02-15")
    # Urlaub: beim alten ein voller Monat, beim neuen zehn
    d = await ruf("urlaub", stelle="2027-02-15", urlaub=_REGELN | {"tage": 24, "rest": 0})
    alt, neu = d["planer"]["bilanz"], d["planer"]["weitere"][0]
    assert (alt["anspruch"], alt["anteilig"], neu["anspruch"], neu["uebrig"]) == (3, True, 20, 20)
    assert "eigenen Antrag" in await ruf("antrag", antrag={"von": "2027-02-08", "bis": "2027-02-16", "art": "urlaub", "status": "geplant", "notiz": ""})
    d = await ruf("antrag", antrag={"von": "2027-02-16", "bis": "2027-02-16", "art": "urlaub", "status": "geplant", "notiz": ""})
    assert (d["planer"]["bilanz"]["uebrig"], d["planer"]["weitere"][0]["uebrig"]) == (6, 19)

    # Nach dem Wechsel: neues Konto, alte Zeiten wie vorher, Stundenzettel getrennt
    await ruf("eintrag", datum="2027-01-12", von="07:00", bis="07:30", pausen=[])
    uhr("2027-02-17 18:00:00")
    await web.rein()
    assert (await ruf("monat"))["konto"] == {"stand": None, "ab": ""}
    await ruf("eintrag", datum="2027-02-15", von="08:00", bis="15:00", pausen=[["12:00", "12:30"]])
    d = await ruf("monat", monat="2027-01")
    assert d["stelle"] == "2027-02-15" and d["konto"] == {"stand": 1800 - 6 * STD, "ab": "2027-02-15"} and soll(d)["14"] == 8
    assert (await web.s.get("/api/arbeitszeit/zeiten.pdf?von=2027-02-01&bis=2027-02-28")).status != 200
    assert (await web.s.get("/api/arbeitszeit/zeiten.pdf?von=2027-02-15&bis=2027-02-28")).status == 200
    # Verschieben und löschen
    assert "geht über den Wechsel" not in str(d := await ruf("stelle_daten", stelle="2027-02-15", ab="2027-02-12", ende="", monat="2027-02"))
    assert [soll(d)[t] for t in ("10", "11", "12", "15")] == [8, 0, 6, 6]
    assert "nicht löschen" in await ruf("stelle_weg", stelle="")
    d = await ruf("stelle_weg", stelle="2027-02-12", monat="2027-02")
    assert len(d["stellen"]) == 1 and [soll(d)[t] for t in ("10", "11", "15")] == [8, 8, 8]


async def test_daten_von_frueher(ruf, portal, mama) -> None:
    """Bis 0.47 gab es nur einen Arbeitgeber und nur ganz oder frei an Heiligabend."""
    alt = {"rechnen": {"pflichtpause": False, "land": "BE", "konto_ab": "", "konto_start": 60}, "tage": {"2027-01-11": "urlaub"},
           "person": {"name": "Kim", "nummer": ""},
           "urlaub": {"tage": 30, "jahre": {}, "ab": 2027, "rest": 2, "verfall": "", "vorlauf": 7, "heiligabend": True}}  # fmt: skip
    portal.arbeitszeit._alle[mama.id] = alt
    d = await ruf("monat", monat="2027-12")
    assert (d["einst"]["person"]["name"], d["einst"]["rechnen"]["pflichtpause"], d["planer"]["bilanz"]["uebrig"]) == ("Kim", False, 31)
    assert d["monat"]["tage"][23]["art"] == "feiertag" and d["einst"]["urlaub"]["heilig"] == 0
    await ruf("kommen")
    assert set(portal.arbeitszeit._alle[mama.id]) >= {"stellen", "tage"} and "rechnen" not in portal.arbeitszeit._alle[mama.id]


# ----- Kalender
class Kalender(CalendarEntity):
    _attr_supported_features = CalendarEntityFeature.CREATE_EVENT | CalendarEntityFeature.DELETE_EVENT

    def __init__(self, name: str, nur_lesen: bool = False) -> None:
        self._attr_name, self.entity_id, self.termine, self.kaputt, self._n = name, f"calendar.{name.lower()}", [], False, 0
        if nur_lesen:
            self._attr_supported_features = CalendarEntityFeature(0)

    @property
    def event(self) -> None:
        return None

    async def async_get_events(self, hass, start_date, end_date):
        if self.kaputt:
            raise HomeAssistantError("weg")
        return [e for e in self.termine if e.start_datetime_local < end_date and e.end_datetime_local > start_date]

    async def async_create_event(self, **d) -> None:
        if self.kaputt:
            raise HomeAssistantError("weg")
        self.dazu(d["summary"], d["dtstart"], d["dtend"], d.get("description"))

    async def async_delete_event(self, uid, recurrence_id=None, recurrence_range=None) -> None:
        self.termine = [e for e in self.termine if e.uid != uid]

    def dazu(self, titel: str, von, bis, text: str | None = None) -> None:
        self._n += 1
        self.termine.append(CalendarEvent(start=von, end=bis, summary=titel, description=text, uid=f"u{self._n}"))

    def stand(self) -> list[tuple[str, str, str]]:
        return [(e.summary, str(e.start), str(e.end)) for e in self.termine]


@pytest.fixture
async def kalender(hass, uhr):
    k = EntityComponent(logging.getLogger(__name__), "calendar", hass)
    hass.data["calendar"] = k
    alle = Kalender("Privat"), Kalender("Arbeit"), Kalender("Fest", True)
    await k.async_add_entities(alle)
    yield alle
    await k._async_reset()


WAHL = {"ziel": "calendar.arbeit", "lesen": ["calendar.privat", "calendar.arbeit"], "worte": WORTE}


@pytest.fixture
async def chef(hass, mama):
    """Nur Administratoren dürfen alle Kalender wählen."""
    await hass.auth.async_update_user(mama, group_ids=["system-admin"])


async def test_urlaub_kommt_in_den_kalender(ruf, uhr, kalender, chef, portal, mama) -> None:
    _, arbeit, _ = kalender
    d = await ruf("monat")
    assert [(k["name"], k["schreiben"]) for k in d["kalender"]["liste"]] == [("Arbeit", True), ("Fest", False), ("Privat", True)]
    assert "nicht wählen" in await ruf("kalender", kalender={**WAHL, "ziel": "calendar.fest"})
    await ruf("kalender", kalender=WAHL)
    a = {"von": "2027-02-01", "bis": "2027-02-05", "art": "urlaub", "status": "eingereicht", "notiz": "geheim"}
    d = await ruf("antrag", antrag=a)
    assert arbeit.stand() == []
    nr = d["planer"]["antraege"][0]["id"]
    d = await ruf("antrag_status", id=nr, status="genehmigt")
    assert arbeit.stand() == [("Urlaub", "2027-02-01", "2027-02-06")] and "geheim" not in arbeit.termine[0].description
    assert d["planer"]["antraege"][0]["termin"]
    # Eigene Termine werden nicht zurückgelesen, und ein zweiter Abgleich legt nichts doppelt an
    d = await ruf("abgleichen", monat="2027-02")
    assert len(arbeit.termine) == 1 and not any(t["termin"] for t in d["monat"]["tage"])
    # Abgebrochen, bevor es gespeichert war: Der Termin wird wiedergefunden
    portal.arbeitszeit._alle[mama.id]["antraege"][0]["termin"] = None
    await ruf("abgleichen")
    assert len(arbeit.termine) == 1
    await ruf("antrag", id=nr, antrag={**a, "bis": "2027-02-03", "status": "genehmigt"})
    assert arbeit.stand() == [("Urlaub", "2027-02-01", "2027-02-04")]
    # Ohne Verbindung wird es nachgeholt
    arbeit.kaputt = True
    d = await ruf("antrag_weg", id=nr)
    assert d["planer"]["antraege"] == [] and "noch einmal" in d["kalender"]["fehler"] and len(arbeit.termine) == 1
    arbeit.kaputt = False
    d = await ruf("abgleichen")
    assert (arbeit.termine, d["kalender"]["fehler"]) == ([], "")
    assert portal.arbeitszeit._alle[mama.id]["kalender"]["weg"] == []
    # Von Hand steht er schon drin
    arbeit.dazu("Urlaub", date(2027, 3, 1), date(2027, 3, 3))
    await ruf("antrag", antrag={**a, "von": "2027-03-01", "bis": "2027-03-02", "status": "genehmigt"})
    assert len(arbeit.termine) == 1
    # Ein anderer Kalender: Der Termin zieht um
    await ruf("antrag", antrag={**a, "von": "2027-04-01", "bis": "2027-04-01", "status": "genehmigt"})
    await ruf("kalender", kalender={**WAHL, "ziel": "calendar.privat"})
    assert ("Urlaub", "2027-04-01", "2027-04-02") in kalender[0].stand() and len(arbeit.termine) == 1


async def test_krank_aus_dem_kalender(ruf, uhr, kalender, chef) -> None:
    privat = kalender[0]
    zone = dt_util.get_default_time_zone()
    privat.dazu("Krank", date(2027, 1, 14), date(2027, 1, 19))  # Donnerstag bis Montag
    privat.dazu("🤒 krank (Erkältung)", date(2027, 1, 21), date(2027, 1, 22))
    privat.dazu("Mama krank", date(2027, 1, 20), date(2027, 1, 21))
    privat.dazu("Urlaub beantragen", date(2027, 1, 20), date(2027, 1, 21))
    privat.dazu("Krankengymnastik", date(2027, 1, 20), date(2027, 1, 21))
    privat.dazu("Krank melden", datetime(2027, 1, 20, 8, tzinfo=zone), datetime(2027, 1, 20, 9, tzinfo=zone))
    privat.dazu("Urlaub", datetime(2027, 1, 22, 8, tzinfo=zone), datetime(2027, 1, 22, 17, tzinfo=zone))
    await ruf("kalender", kalender={**WAHL, "ziel": ""})
    d = await ruf("monat", monat="2027-01")

    def arten(d):
        return {t["tag"][8:]: t["art"] for t in d["monat"]["tage"] if t["art"] and t["art"] != "feiertag"}

    soll = {"14": "krank", "15": "krank", "18": "krank", "21": "krank", "22": "urlaub"}
    assert arten(d) == soll
    t = next(t for t in d["monat"]["tage"] if t["tag"] == "2027-01-14")
    assert (t["soll"], t["termin"]) == (0, {"art": "krank", "titel": "Krank", "grund": ""})
    assert d["planer"]["bilanz"]["genehmigt"] == 1
    # Die eigene Angabe geht vor und lässt sich zurücknehmen
    d = await ruf("tage", von="2027-01-14", bis="2027-01-14", art="", monat="2027-01")
    assert arten(d) == {k: v for k, v in soll.items() if k != "14"} and d["monat"]["tage"][13]["termin"]["grund"] == "eigen"
    d = await ruf("abgleichen", monat="2027-01")
    assert "14" not in arten(d)
    assert arten(await ruf("tage", von="2027-01-14", bis="2027-01-14", art="kalender", monat="2027-01")) == soll
    # Ausfall: Der letzte Stand bleibt. Danach verschwindet, was nicht mehr im Kalender steht
    privat.kaputt = True
    d = await ruf("abgleichen", monat="2027-01")
    assert arten(d) == soll and "letzte Stand" in d["kalender"]["fehler"]
    privat.kaputt, privat.termine = False, privat.termine[:1]
    assert arten(await ruf("abgleichen", monat="2027-01")) == {k: "krank" for k in ("14", "15", "18")}
    # Krank im genehmigten Urlaub gibt die Tage zurück
    await ruf("urlaub", urlaub={"tage": 30, "jahre": {}, "ab": 2027, "rest": 0, "verfall": "03-31", "vorlauf": 14, "heilig": 100, "tausch": False})
    d = await ruf("antrag", antrag={"von": "2027-01-14", "bis": "2027-01-20", "art": "urlaub", "status": "genehmigt", "notiz": ""}, monat="2027-01")
    assert arten(d) == {"14": "krank", "15": "krank", "18": "krank", "19": "urlaub", "20": "urlaub"}
    assert (d["planer"]["bilanz"]["uebrig"], d["planer"]["antraege"][0]["n"]) == (28, 2)
    await ruf("antrag_weg", id=d["planer"]["antraege"][0]["id"])
    # In der Wiedereingliederung bleibt die Stufe, auch wenn die Krankschreibung weiterläuft
    await ruf("stufen", stufen={"an": True, "liste": [{"von": "2027-01-15", "bis": "2027-01-31", "min": 120, "tage": [0, 1, 2, 3, 4]}]})
    t = (await ruf("monat", monat="2027-01"))["monat"]["tage"][17]
    assert (t["termin"]["grund"], t["art"]) == ("stufe", "")
    await ruf("kalender", kalender={**WAHL, "ziel": "", "lesen": []})
    assert not any(t["termin"] for t in (await ruf("monat", monat="2027-01"))["monat"]["tage"])


async def test_kalender_nur_freigegebene(ruf, kalender, portal, mama) -> None:
    assert (await ruf("monat"))["kalender"]["liste"] == []
    assert "nicht wählen" in await ruf("kalender", kalender={**WAHL, "ziel": ""}, darf=[{"id": "calendar.privat", "schreiben": True}])
    b = {mama.id: {"an": True, "seiten": ["arbeitszeit", "kalender"], "geraete": []}}
    await portal.aendern({"aktiv": ["arbeitszeit", "kalender"], "quellen": {"kalender": ["calendar.privat"]}, "benutzer": b})
    assert [(k["id"], k["schreiben"]) for k in (await ruf("monat"))["kalender"]["liste"]] == [("calendar.privat", False)]
    assert "nicht wählen" in await ruf("kalender", kalender={**WAHL, "ziel": "calendar.privat", "lesen": []})
    assert (await ruf("kalender", kalender={**WAHL, "ziel": "", "lesen": ["calendar.privat"]}))["kalender"]["lesen"] == ["calendar.privat"]
