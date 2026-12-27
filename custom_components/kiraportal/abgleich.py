"""Hält den „Einkaufszettel“ in Google Tasks und die Einkaufsliste in Grocy gleich, in beide Richtungen.

Zu jedem Eintragspaar ist gemerkt, wie es beim letzten Abgleich auf beiden Seiten aussah. Nur so ist erkennbar,
welche Seite etwas geändert hat. Haben beide denselben Text geändert, gilt Grocy.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
import logging
from time import monotonic
from typing import TYPE_CHECKING, Any

from aiohttp import ClientError
from homeassistant.components.todo import DOMAIN as TODO, TodoItem, TodoItemStatus
from homeassistant.const import STATE_UNAVAILABLE
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_component import async_update_entity
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store

from .const import DOMAIN

if TYPE_CHECKING:
    from .const import KiraPortalEntry
    from .einkaufsliste import Einkaufsliste

_LOGGER = logging.getLogger(__name__)
SPEICHER = DOMAIN + "_einkauf"
_NAME = "einkaufszettel"  # nur die Google-Liste mit diesem Namen wird angefasst
_TAKT = timedelta(seconds=60)
_VOLL = 100  # mehr Einträge liefert Home Assistant aus Google Tasks nicht. Dann heißt „fehlt“ nicht „gelöscht“
_WARTEN = 300  # Sekunden, bis ein Eintrag, der in Google nicht auftaucht, noch einmal angelegt wird
_FEHLER = (HomeAssistantError, ClientError, TimeoutError, OSError)

type Stand = tuple[str, bool]  # Text und ob abgehakt


class Abgleich:
    def __init__(self, hass: HomeAssistant, liste: Einkaufsliste) -> None:
        self._hass = hass
        self._liste = liste
        self._speicher: Store[dict[str, Any]] = Store(hass, 1, SPEICHER)
        self._d: dict[str, Any] = {}
        self.tor = asyncio.Lock()
        self._weg: set[str] = set()  # hier in Google gelöscht. Ein alter Stand von dort legt es sonst in Grocy wieder an
        self._wartet: dict[str, float] = {}
        self._gemeldet = False
        self._gesehen: Any = None
        self._entry: KiraPortalEntry | None = None
        self._nochmal = False  # während eines Abgleichs kam etwas Neues
        self._lesung = 0  # zählt, wie oft der Stand aus Google geholt wurde
        self._fehlt: dict[str, int] = {}  # Eintrag in Google: bei welcher Lesung er zum ersten Mal fehlte

    async def starten(self, entry: KiraPortalEntry) -> None:
        self._d = await self._speicher.async_load() or {"liste": "", "paare": []}
        self._entry = entry

        async def takt(_jetzt: datetime) -> None:
            await self.abgleichen()

        @callback
        def grocy_neu() -> None:
            daten = self._liste.coordinator.data
            if daten is not self._gesehen:  # derselbe Stand ist dasselbe Objekt
                self._gesehen = daten
                entry.async_create_background_task(self._hass, self.abgleichen(google=False), "kiraportal Einkaufszettel")

        self._gesehen = self._liste.coordinator.data
        entry.async_on_unload(async_track_time_interval(self._hass, takt, _TAKT, cancel_on_shutdown=True))
        entry.async_on_unload(self._liste.coordinator.async_add_listener(grocy_neu))

    @staticmethod
    def ist_zettel(name: str | None) -> bool:
        return (name or "").strip().casefold() == _NAME

    @property
    def nachsehen(self) -> bool:
        """Fehlt ein Eintrag in Google, zählt erst der zweite Blick. Der soll bald kommen."""
        return bool(self._fehlt)

    @callback
    def google_neu(self) -> None:
        """Home Assistant hat den Einkaufszettel gerade neu aus Google gelesen."""
        self._lesung += 1
        if self.tor.locked():
            self._nochmal = True
        elif self._entry:
            self._entry.async_create_background_task(self._hass, self.abgleichen(google=False), "kiraportal Einkaufszettel")

    async def nachholen(self) -> None:
        if self._nochmal:
            await self.abgleichen(google=False)

    # ---------- die beiden Seiten

    def _google(self) -> er.RegistryEntry | None:
        return next(
            (
                e
                for e in er.async_get(self._hass).entities.values()
                if e.domain == TODO and e.platform == "google_tasks" and not e.disabled and self.ist_zettel(e.original_name)
            ),
            None,
        )

    async def _dienst(self, ziel: str, dienst: str, **daten: Any) -> Any:
        lesen = dienst == "get_items"
        return await self._hass.services.async_call(TODO, dienst, {"entity_id": ziel, **daten}, blocking=True, return_response=lesen)

    async def _google_lesen(self, ziel: str) -> dict[str, Stand]:
        z = self._hass.states.get(ziel)
        antwort = await self._dienst(ziel, "get_items") if z and z.state != STATE_UNAVAILABLE else None
        if not antwort or ziel not in antwort:
            raise HomeAssistantError("Die Liste in Google Tasks ist gerade nicht erreichbar.")
        return {i["uid"]: (i.get("summary") or "", i.get("status") == TodoItemStatus.COMPLETED) for i in antwort[ziel]["items"]}

    def _grocy(self) -> dict[str, Stand]:
        k = self._liste.coordinator
        if not k.last_update_success or k.data is None:
            raise HomeAssistantError("Grocy ist gerade nicht erreichbar.")
        return {i.uid: (i.summary, i.status == TodoItemStatus.COMPLETED) for i in self._liste.todo_items or []}

    # ---------- der Abgleich

    async def abgleichen(self, google: bool = True) -> None:
        """Mit „google“ den Stand dort vorher neu holen. Grocy wird immer gefragt, sonst überschreibt ein alter Stand einen neuen."""
        if self.tor.locked():
            self._nochmal = True
            return
        for _ in range(3):  # beim Schreiben entsteht ein neuer Stand, der noch einmal angesehen wird
            self._nochmal = False
            await self._abgleichen(google)
            google = False
            if not self._nochmal or self.tor.locked():
                break

    async def _abgleichen(self, holen: bool) -> None:
        if not (google := self._google()):
            return
        async with self.tor:
            try:
                if self._d["liste"] != google.unique_id:  # andere Liste: die alten Paare gelten dort nicht
                    self._d = {"liste": google.unique_id, "paare": []}
                await self._liste.coordinator.async_refresh()
                self._grocy()
                if holen:
                    await async_update_entity(self._hass, google.entity_id)
                    self._lesung += 1
                for _ in range(3):  # eine Änderung kann eine zweite nach sich ziehen, etwa „2 Milch“ wird „Milch (2 Packungen)“
                    if not await self._runde(google.entity_id):
                        break
                self._gemeldet = False
            except _FEHLER as err:
                if not self._gemeldet:
                    _LOGGER.warning("Einkaufszettel: Abgleich mit Google Tasks klappt gerade nicht, nächster Versuch in einer Minute. %s", err)
                self._gemeldet = True

    async def _runde(self, ziel: str) -> bool:
        grocy, tasks = self._grocy(), await self._google_lesen(ziel)
        vorher = [dict(p) for p in self._d["paare"]]
        try:
            geaendert = await self._paare(ziel, grocy, tasks)
            geaendert |= await self._neue_aus_google(ziel, tasks)
            geaendert |= await self._neue_aus_grocy(ziel)
        finally:
            if self._d["paare"] != vorher:
                await self._speicher.async_save(self._d)
        return geaendert

    async def _paare(self, ziel: str, grocy: dict[str, Stand], tasks: dict[str, Stand]) -> bool:
        paare: list[dict[str, Any]] = self._d["paare"]
        fehlen = [p for p in paare if p["t"] not in tasks and p["g"] in grocy]
        # Ist auf einmal alles weg, war es eher eine Störung als Absicht. Dann neu anlegen statt löschen
        alles_weg = len(fehlen) > 2 and not any(p["t"] in tasks for p in paare)
        geaendert = False
        self._fehlt = {p["t"]: self._fehlt[p["t"]] for p in fehlen if p["t"] in self._fehlt}
        for p in list(paare):
            g, t = grocy.get(p["g"]), tasks.get(p["t"])
            g_alt, t_alt = (p["gt"], p["gd"]), (p["tt"], p["td"])
            if g and t:
                geaendert |= await self._paar(ziel, p, g, t)
            elif g:
                if len(tasks) >= _VOLL or self._fehlt.setdefault(p["t"], self._lesung) == self._lesung:
                    continue
                if not g[1] and g == g_alt and not alles_weg:
                    _LOGGER.info("Einkaufszettel: „%s“ in Google gelöscht, also auch in Grocy", g[0])
                    await self._liste.async_delete_todo_items([p["g"]])
                self._fehlt.pop(p["t"])
                paare.remove(p)
                geaendert = True
            else:
                if t and (t == t_alt or t[1]):  # in Grocy gelöscht oder eingeräumt
                    await self._dienst(ziel, "remove_item", item=[p["t"]])
                    self._weg.add(p["t"])
                paare.remove(p)  # in Google inzwischen geändert und offen: gilt als neuer Eintrag
                geaendert = True
        return geaendert

    async def _paar(self, ziel: str, p: dict[str, Any], g: Stand, t: Stand) -> bool:
        p.pop("fehlt", None)
        t = (t[0] if t[0].strip() else p["tt"], t[1])
        fertig = g[1] if g[1] != p["gd"] else t[1]
        text = g[0] if g[0] != p["gt"] or t[0] == p["tt"] else t[0]
        geaendert = False
        # Ein Paar, dessen Texte sich nur in der Schreibweise unterscheiden, bekommt den Text aus Grocy
        if (text, fertig) != t:
            neu = {"rename": text} if text != t[0] else {}
            await self._dienst(ziel, "update_item", item=p["t"], status=TodoItemStatus.COMPLETED if fertig else TodoItemStatus.NEEDS_ACTION, **neu)
            geaendert = True
        if (text, fertig) != g:
            status = TodoItemStatus.COMPLETED if fertig else TodoItemStatus.NEEDS_ACTION
            await self._liste.async_update_todo_item(TodoItem(uid=p["g"], summary=text, status=status))
            geaendert = True
        p |= {"gt": text, "gd": fertig, "tt": text, "td": fertig}
        return geaendert

    async def _neue_aus_google(self, ziel: str, tasks: dict[str, Stand]) -> bool:
        paare: list[dict[str, Any]] = self._d["paare"]
        self._weg &= tasks.keys()
        bekannt = {p["t"] for p in paare} | self._weg
        geaendert = False
        for uid, (text, fertig) in tasks.items():
            if uid in bekannt or fertig or not text.strip():
                continue
            await self._liste.async_create_todo_item(TodoItem(summary=text))  # legt nichts doppelt an
            vergeben = {p["g"] for p in paare}
            gleiche = self._liste.gleiche(text)
            if frei := [i for i in gleiche if i not in vergeben]:
                # Grocy schreibt den Text vielleicht anders. Das fällt in der nächsten Runde als Änderung auf
                paare.append({"g": frei[0], "t": uid, "gt": text, "gd": False, "tt": text, "td": False})
                self._wartet.pop(frei[0], None)
            elif verwaist := next((p for p in paare if p["g"] in gleiche and p["t"] not in tasks), None):
                self._fehlt.pop(verwaist["t"], None)  # in Google gelöscht und gleich wieder eingetragen
                verwaist |= {"t": uid, "tt": text, "td": False}
            elif gleiche:
                await self._dienst(ziel, "remove_item", item=[uid])  # steht schon auf dem Zettel
                self._weg.add(uid)
            geaendert = True
        return geaendert

    async def _neue_aus_grocy(self, ziel: str) -> bool:
        paare: list[dict[str, Any]] = self._d["paare"]
        vergeben = {p["g"] for p in paare}
        geaendert = False
        for i, (text, fertig) in self._grocy().items():
            if i in vergeben or fertig or monotonic() < self._wartet.get(i, 0):
                continue
            vorher = await self._google_lesen(ziel)
            self._wartet[i] = monotonic() + _WARTEN
            await self._dienst(ziel, "add_item", item=text)
            neu = [u for u, s in (await self._google_lesen(ziel)).items() if u not in vorher and s[0] == text]
            if neu:
                paare.append({"g": i, "t": neu[0], "gt": text, "gd": False, "tt": text, "td": False})
                self._wartet.pop(i)
            geaendert = True
        return geaendert
