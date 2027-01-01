"""Arbeitszeit und Kalender: genehmigten Urlaub eintragen, Krank und Ähnliches übernehmen.

Eigene Termine tragen in der Beschreibung ein Kennzeichen. Daran findet KiraPortal sie wieder, andere Termine fasst es nie an.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import date, datetime, timedelta
import logging
import re
from typing import TYPE_CHECKING, Any

import aiohttp
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later, async_track_time_interval
from homeassistant.util import dt as dt_util

if TYPE_CHECKING:
    from homeassistant.components.calendar import CalendarEntity, CalendarEvent

    from .arbeitszeit import Arbeitszeit

_LOGGER = logging.getLogger(__name__)
_MARKE = "KiraPortal Arbeitszeit · "
_TAKT = timedelta(minutes=10)
_LANG = timedelta(hours=6)  # ab da zählt auch ein Termin mit Uhrzeit für den ganzen Tag
_FEHLER = (HomeAssistantError, TimeoutError, aiohttp.ClientError, ValueError)
_NUR_NOTIZ = re.compile(r"\?\s*$|\b(beantragen|einreichen|eintragen|planen|buchen|abgeben|anfragen|klären)\b", re.I)
TITEL = {"urlaub": "Urlaub", "ausgleich": "Überstunden frei"}
WORTE = {
    "krank": ["Krank", "Kind krank", "Krankgeschrieben", "Krankschreibung", "Krankmeldung", "Arbeitsunfähig", "Krankenhaus", "Reha", "Kur"],
    "urlaub": ["Urlaub", "Jahresurlaub", "Resturlaub"],
    "ausgleich": ["Überstunden frei", "Überstunden abbauen", "Überstundenabbau", "Freizeitausgleich", "Zeitausgleich", "Gleittag"],
    "feiertag": ["Betriebsferien", "Betriebsruhe", "Arbeitsfrei", "Dienstfrei", "Sonderurlaub"],
}


def art_von(titel: str, worte: dict[str, list[str]]) -> str:
    """Was ein Termin bedeutet. Er muss mit dem Wort beginnen, damit „Mama krank“ nicht zählt. Das längste Wort gewinnt."""
    t = re.sub(r"^[\W_]+", "", titel)
    if _NUR_NOTIZ.search(t):
        return ""
    passt = [(len(w), art) for art, liste in worte.items() for w in liste if re.match(re.escape(w) + r"(?!\w)", t, re.I)]
    return max(passt, key=lambda x: x[0])[1] if passt else ""


def _tage(e: CalendarEvent) -> tuple[date, date] | None:
    """Erster und letzter Tag. Kurze Termine mit Uhrzeit sagen nichts über den Arbeitstag."""
    if not isinstance(e.start, datetime):
        return e.start, max(e.start, e.end - timedelta(1))
    a, b = e.start_datetime_local, e.end_datetime_local
    return (a.date(), (b - timedelta(seconds=1)).date()) if b - a >= _LANG else None


class Termine:
    def __init__(self, hass: HomeAssistant, zeit: Arbeitszeit) -> None:
        self.hass, self._zeit = hass, zeit
        self._einzeln = asyncio.Lock()
        self._laufend: set[asyncio.Task[None]] = set()
        self.stand: dict[str, dict[str, Any]] = {}  # je Benutzer: fehler, zuletzt

    def starten(self) -> Callable[[], None]:
        async def los(_jetzt: datetime) -> None:
            for i in self._zeit.alle_ids():
                self._anstossen(i)

        weg = [async_call_later(self.hass, 60, los), async_track_time_interval(self.hass, los, _TAKT)]

        @callback
        def halt() -> None:
            for w in weg:
                w()
            for t in list(self._laufend):
                t.cancel()

        return halt

    def _anstossen(self, i: str) -> asyncio.Task[None]:
        t = self.hass.async_create_background_task(self.abgleichen(i), "kiraportal_arbeitszeit_kalender")
        self._laufend.add(t)
        t.add_done_callback(self._laufend.discard)
        return t

    async def gleich(self, i: str) -> None:
        """Sofort abgleichen, aber niemanden lange warten lassen. Im Hintergrund geht es weiter."""
        await asyncio.wait([self._anstossen(i)], timeout=6)

    # ----- Kalender in Home Assistant
    def liste(self) -> list[dict[str, Any]]:
        aus = [
            {"id": z.entity_id, "name": z.name, "schreiben": z.attributes.get("supported_features", 0) & 3 == 3}  # anlegen und löschen
            for z in self.hass.states.async_all("calendar")
        ]
        return sorted(aus, key=lambda x: x["name"].lower())

    def _kalender(self, k: str) -> CalendarEntity | None:
        return c.get_entity(k) if (c := self.hass.data.get("calendar")) else None  # type: ignore[call-overload]

    async def _lesen(self, k: str, von: date, bis: date) -> list[CalendarEvent]:
        z = self.hass.states.get(k)
        if not (e := self._kalender(k)) or not z or z.state == STATE_UNAVAILABLE:  # sonst sähe ein Ausfall aus wie ein leerer Kalender
            raise HomeAssistantError(f"{k} ist nicht erreichbar")
        async with asyncio.timeout(30):
            return await e.async_get_events(self.hass, dt_util.start_of_local_day(von), dt_util.start_of_local_day(bis + timedelta(1)))

    async def _setzen(self, i: str, ist: dict[str, Any] | None, soll: dict[str, Any] | None) -> None:
        """Bringt den Termin zu einem Antrag auf den Stand. Was schon stimmt, bleibt, auch nach einem Abbruch mittendrin."""
        beide = [x for x in (ist, soll) if x]
        von, bis = date.fromisoformat(min(x["von"] for x in beide)), date.fromisoformat(max(x["bis"] for x in beide))
        for k in {x["k"] for x in beide}:
            if not (e := self._kalender(k)) and not (soll and soll["k"] == k):
                continue  # den alten Kalender gibt es nicht mehr
            da = False
            for t in await self._lesen(k, von, bis):
                eigen = (_MARKE + i) in (t.description or "")
                passt = soll and soll["k"] == k and (x := _tage(t)) and [d.isoformat() for d in x] == [soll["von"], soll["bis"]]
                if passt and not da and (t.summary == soll["titel"] if eigen else _MARKE not in (t.description or "") and t.summary.strip() in TITEL.values()):
                    da = True  # auch, wenn er schon von Hand eingetragen war
                elif eigen and t.uid and e:
                    async with asyncio.timeout(30):
                        await e.async_delete_event(t.uid)
            if soll and soll["k"] == k and not da and e:
                async with asyncio.timeout(30):
                    await e.async_create_event(
                        summary=soll["titel"], dtstart=date.fromisoformat(soll["von"]), dtend=date.fromisoformat(soll["bis"]) + timedelta(1),
                        description=f"Genehmigt, eingetragen von {_MARKE}{i}",
                    )  # fmt: skip

    # ----- Abgleich
    async def abgleichen(self, i: str) -> None:
        async with self._einzeln:
            k = self._zeit.daten(i)["kalender"]
            fehler = [x for x in (await self._schreiben(i), await self._holen(i)) if x]
            if fehler or k["ziel"] or k["lesen"]:
                alt = self.stand.get(i, {})
                self.stand[i] = {"fehler": " ".join(fehler), "zuletzt": alt.get("zuletzt") if fehler else dt_util.utcnow().timestamp()}

    @staticmethod
    def _soll(a: dict[str, Any], ziel: str, heute: str) -> dict[str, Any] | None:
        ist, vorbei = a.get("termin"), a["bis"] < heute
        if a["status"] != "genehmigt" or (vorbei and not ist):
            return None
        if vorbei:  # Vergangenes zieht nicht mehr um
            ziel = ist["k"]
        return {"k": ziel, "von": a["von"], "bis": a["bis"], "titel": TITEL[a["art"]]} if ziel else None

    async def _schreiben(self, i: str) -> str:
        d, heute, fehler = self._zeit.daten(i), dt_util.now().date().isoformat(), ""
        offen = [(x["id"], x["termin"], None) for x in d["kalender"]["weg"]]
        offen += [(a["id"], a.get("termin"), s) for a in d["antraege"] if a.get("termin") != (s := self._soll(a, d["kalender"]["ziel"], heute))]
        for nr, ist, soll in offen:
            try:
                await self._setzen(nr, ist, soll)
            except _FEHLER as err:
                _LOGGER.debug("Termin %s: %s", nr, err)
                fehler = "Ein Urlaub ließ sich nicht im Kalender ändern. KiraPortal versucht es in ein paar Minuten noch einmal."
                continue

            def merken(d: dict[str, Any], nr: str = nr, ist: Any = ist, soll: Any = soll) -> None:
                k = d["kalender"]
                k["weg"] = [x for x in k["weg"] if (x["id"], x["termin"]) != (nr, ist)]
                if a := next((a for a in d["antraege"] if a["id"] == nr), None):
                    a["termin"] = soll
                elif soll:  # inzwischen gelöscht
                    k["weg"].append({"id": nr, "termin": soll})

            await self._zeit.merken(i, merken)
        return fehler

    async def _holen(self, i: str) -> str:
        k = self._zeit.daten(i)["kalender"]
        if not k["lesen"]:
            return ""
        heute = dt_util.now().date()
        von, bis = min(date(heute.year, 1, 1), heute - timedelta(60)), heute + timedelta(400)
        neu: dict[str, dict[str, str]] = {}
        gelesen = set()
        for name in k["lesen"]:
            try:
                termine = await self._lesen(name, von, bis)
            except _FEHLER as err:
                _LOGGER.debug("Kalender %s: %s", name, err)
                continue
            gelesen.add(name)
            for t in termine:
                if _MARKE in (t.description or "") or not (art := art_von(t.summary or "", k["worte"])) or not (spanne := _tage(t)):
                    continue
                a, b = max(spanne[0], von), min(spanne[1], bis)
                for n in range((b - a).days + 1):
                    tag = (a + timedelta(n)).isoformat()
                    if tag not in neu or (art == "krank" and neu[tag]["art"] != "krank"):
                        neu[tag] = {"art": art, "titel": t.summary.strip()[:120], "k": name, "von": spanne[0].isoformat()}

        def merken(d: dict[str, Any]) -> None:
            x = d["kalender"]
            if (x["lesen"], x["worte"]) != (k["lesen"], k["worte"]):
                return  # inzwischen anders eingestellt, der nächste Abgleich holt es nach
            # Was lange her ist oder gerade nicht zu lesen war, bleibt, wie es war
            bleibt = {t: e for t, e in x["tage"].items() if e["k"] in x["lesen"] and (e["k"] not in gelesen or not von.isoformat() <= t <= bis.isoformat())}
            x["tage"] = dict(sorted((bleibt | neu).items()))
            x["nicht"] = [t for t in x["nicht"] if t in x["tage"]]

        await self._zeit.merken(i, merken)
        return "" if len(gelesen) == len(k["lesen"]) else "Ein Kalender war gerade nicht zu lesen. Es gilt der letzte Stand."
