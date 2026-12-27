"""Abläufe für den Lichtvorhang: mehrere Schritte nacheinander, von Hand oder nach der Uhr gestartet.

Abgespielt wird in Home Assistant, ein offener Browser ist nicht nötig. Jeder Ablauf wird in Stücke mit festen Uhrzeiten zerlegt.
Nach einem Neustart geht es deshalb an der richtigen Stelle weiter. Das Senden dauert einige Sekunden, darum beginnt es vor der Zeit.
"""

from __future__ import annotations

import asyncio
import base64
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
import math
import random
import re
import secrets
import time
from typing import TYPE_CHECKING, Any

from homeassistant.const import STATE_OFF, STATE_ON
from homeassistant.core import CoreState, Event, HomeAssistant, ServiceCall, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_track_point_in_time, async_track_state_change_event, async_track_time_interval
from homeassistant.helpers.start import async_at_started
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
import voluptuous as vol

from . import pixel
from .const import DOMAIN, VorhangFehler
from .designs import SKRIPT as DESIGN, Designs
from .entwuerfe import BILDER, SKRIPT as ENTWURF, Entwuerfe

if TYPE_CHECKING:
    from .senden import Sender

_LOGGER = logging.getLogger(__name__)
SPEICHER = DOMAIN + "_ablaeufe"
LICHT = "light.lichtvorhang"
GROSS = "lichtvorhang_gross"
ZEITPLAN = "schedule.govee_vorhang_zeitplan"  # wann der Vorhang an sein soll
PAUSE = "input_boolean.lichtvorhang_zeitplan_pause"  # solange an, schaltet der Zeitplan nichts aus
LAEUFT = "input_boolean.lichtvorhang_ablauf_laeuft"  # an, solange irgendein Ablauf läuft. Andere Automationen warten dann
SICHER = "lichtvorhang_sicher_an"  # schaltet ein und wartet, bis der Vorhang wirklich an ist
STARTEN, STOPPEN = "ablauf_starten", "ablauf_stoppen"  # Dienste für eigene Automationen
BEENDET = DOMAIN + "_ablauf_beendet"  # Ereignis mit „ablauf“ und „grund“: fertig, fremd oder fehler
_FREMD = ("lichtvorhang_szene", "lichtvorhang_paar", "lichtvorhang_farbe", GROSS, DESIGN, ENTWURF)
_HOECHSTENS, _SCHRITTE = 60, 30
_ENDLOS = 366 * 86400
_VORLAUF = 13.0  # Sekunden, bis ein Bild nach dem Start zu sehen ist. Wird mit jedem Senden nachgemessen
_TAKT = 5  # Sekunden
_LIVE = 60  # So viele Sekunden zählt der Countdown einzeln, davor steht je Minute ein Bild
_VORHER = 45  # Sekunden vor der ersten Zahl alles vorbereiten
_NACHKLANG = 15  # Sekunden, die das Ergebnis nach der Null mindestens steht

_farbe = vol.All(str, vol.Match(r"^#[0-9a-fA-F]{6}\Z"))
_sek = vol.All(int, vol.Range(min=0, max=43200))
_text = vol.All(str, vol.Strip, vol.Length(min=1, max=60))
_hinter = vol.In(["", *pixel.EFFEKTE])
_STARTEN = vol.Schema({
    vol.Required("ablauf"): vol.All(str, vol.Match(r"^[0-9a-f]{12}\Z")),
    vol.Optional("bis"): vol.All(vol.Coerce(float), vol.Range(min=0, max=4e9)),
})  # fmt: skip
_uhr = vol.All(str, vol.Match(r"^([01]\d|2[0-3]):[0-5]\d\Z"))
_tag = vol.All(str, vol.Match(r"^\d{4}-\d\d-\d\d\Z"), lambda s: datetime.fromisoformat(s).date().isoformat())
_kennung = vol.All(str, vol.Length(min=1, max=80))


def _art(typ: str, **felder: Any) -> vol.Schema:
    return vol.Schema({vol.Required("typ"): typ, **{vol.Required(k): v for k, v in felder.items()}})


SCHRITT = {
    "text": _art("text", text=_text, farbe=_farbe, hinter=_hinter, lauf=bool, sek=_sek),
    "countdown": _art("countdown", ziel=_uhr, farbe=_farbe, danach=vol.All(str, vol.Strip, vol.Length(max=20))),
    "tage": _art("tage", ziel=_tag, text=vol.All(str, vol.Strip, vol.Length(max=20)), farbe=_farbe, hinter=_hinter, sek=_sek),
    "uhr": _art("uhr", farbe=_farbe, hinter=_hinter, sek=_sek),
    "wetter": _art("wetter", sek=_sek),
    "effekt": _art("effekt", effekt=vol.In(list(pixel.EFFEKTE)), sek=_sek),
    "design": _art("design", nr=_kennung, sek=_sek),
    "entwurf": _art("entwurf", entwurf=_kennung, sek=_sek),
    "szene": _art("szene", szene=_kennung, sek=_sek),
    "zufall": _art("zufall", sek=_sek),
    "aus": _art("aus"),
}


def _schritt(d: Any) -> dict[str, Any]:
    if not isinstance(d, dict) or d.get("typ") not in SCHRITT:
        raise vol.Invalid("Schritt")
    return SCHRITT[d["typ"]](d)


_PLAN = vol.Schema({
    vol.Required("an"): bool,
    vol.Required("art"): vol.In(["einmal", "taeglich", "jaehrlich"]),
    vol.Required("datum"): vol.Any("", _tag),
    vol.Required("uhr"): _uhr,
    vol.Required("tage"): vol.All([vol.All(int, vol.Range(min=0, max=6))], vol.Length(max=7)),
    vol.Optional("trotz", default=False): bool,  # auch starten und an bleiben, wenn der Zeitplan „aus“ sagt
})
_ABLAUF = vol.Schema({
    vol.Optional("id", default=""): vol.Any("", vol.All(str, vol.Match(r"^[0-9a-f]{12}\Z"))),
    vol.Required("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=40)),
    vol.Required("wiederholen"): bool,
    vol.Required("schritte"): vol.All([_schritt], vol.Length(min=1, max=_SCHRITTE)),
    vol.Required("plan"): _PLAN,
})


@dataclass
class Stueck:
    """Was von einer Zeit bis zur nächsten auf dem Vorhang steht. „machen“ liefert einen Film oder den Aufruf eines Skripts."""

    ab: datetime
    bis: datetime
    schritt: int
    ende: datetime  # Ende des ganzen Schritts
    machen: Callable[[], pixel.Film | tuple[str, dict[str, Any]] | None]
    live: bool = False  # die letzten Sekunden: jede Zahl einzeln nach der Uhr. „machen“ ist dann nur die Vorschau


def _paket(film: pixel.Film) -> dict[str, Any]:
    return {"bilder": [{"ms": ms, "rgb": base64.b64encode(px).decode()} for ms, px in film]}


def _rgb(s: str) -> pixel.Farbe:
    return (int(s[1:3], 16), int(s[3:5], 16), int(s[5:7], 16))


def _ziel(uhr: str, ab: datetime) -> datetime:
    """Das nächste Mal diese Uhrzeit nach „ab“, in Ortszeit."""
    h, m = map(int, uhr.split(":"))
    z = ab.replace(hour=h, minute=m, second=0, microsecond=0)
    return z if z > ab else z + timedelta(days=1)


def _sek_bis(a: datetime, b: datetime) -> float:
    """Echte Sekunden, auch über die Zeitumstellung hinweg."""
    return dt_util.as_utc(b).timestamp() - dt_util.as_utc(a).timestamp()


def _plus(t: datetime, sek: float) -> datetime:
    return dt_util.as_local(dt_util.as_utc(t) + timedelta(seconds=sek))


def fuellen(text: str, t: datetime) -> str:
    """Platzhalter einsetzen, so wie sie zu dieser Zeit gelten."""
    werte = {"{jahr}": str(t.year), "{uhr}": f"{t:%H:%M}", "{datum}": f"{t.day}.{t.month}."}
    return re.sub(r"\{[a-z]+\}", lambda m: werte.get(m[0].lower(), m[0]), text, flags=re.IGNORECASE)


def termine(plan: dict[str, Any], jetzt: datetime) -> tuple[datetime | None, datetime | None]:
    """Der letzte vergangene und der nächste Start."""
    h, m = map(int, plan["uhr"].split(":"))

    def um(tag: datetime) -> datetime:
        return tag.replace(hour=h, minute=m, second=0, microsecond=0)

    alle: list[datetime] = []
    if plan["art"] == "taeglich":
        alle = [t for n in range(-8, 9) if (t := um(jetzt + timedelta(days=n))).weekday() in (plan["tage"] or range(7))]
    elif plan["datum"]:
        tag = datetime.fromisoformat(plan["datum"]).replace(tzinfo=jetzt.tzinfo)
        for jahr in [tag.year] if plan["art"] == "einmal" else range(jetzt.year - 1, jetzt.year + 9):
            try:
                alle.append(um(tag.replace(year=jahr)))
            except ValueError:  # 29. Februar
                continue
    return max((t for t in alle if t <= jetzt), default=None), min((t for t in alle if t > jetzt), default=None)


class Ablaeufe:
    def __init__(self, hass: HomeAssistant, designs: Designs, entwuerfe: Entwuerfe) -> None:
        self.hass, self.designs, self.entwuerfe = hass, designs, entwuerfe
        self._store: Store[dict[str, Any]] = Store(hass, 1, SPEICHER, atomic_writes=True)
        self._alle: dict[str, dict[str, Any]] = {}
        self._lauf: dict[str, Any] | None = None  # {"id", "start", "selbst", "pause", "bis"}. „bis“ setzt nur der Dienst
        self._schritt = 0
        self._bis: datetime | None = None
        self._meldung = ""
        self._auftrag: asyncio.Task[None] | None = None
        self._sendet = False
        self._ruhe = 0.0
        self._vorlauf = _VORLAUF
        self.sender: Sender | None = None
        self._uhr: Callable[[], None] | None = None  # beendet den Ablauf bei „bis“
        self._weg: list[Callable[[], None]] = []
        self._szenen: Callable[[], Any] | None = None  # liefert die großen Szenen aus dem Dashboard

    # ----- Speichern und Uhr
    async def starten(self, szenen: Callable[[], Any]) -> None:
        self._szenen = szenen
        d = await self._store.async_load() or {}
        self._alle = {a["id"]: a for a in d.get("ablaeufe", [])}
        self._vorlauf = d.get("vorlauf", _VORLAUF)
        self._weg = [
            async_track_state_change_event(self.hass, [LICHT, *("script." + s for s in _FREMD)], self._fremd),
            async_track_state_change_event(self.hass, [ZEITPLAN], self._zeitplan),
            async_track_time_interval(self.hass, self._ticken, timedelta(seconds=_TAKT)),
        ]

        async def weiter(_hass: HomeAssistant) -> None:  # erst dann gibt es Skripte und Helfer
            if self._lauf:
                return
            if (lauf := d.get("lauf")) and (a := self._alle.get(lauf["id"])):
                ende = lauf.get("bis")
                if ende > time.time() if ende else not lauf.get("selbst") or self._trotz(a) or self._zeitplan_an(dt_util.now()):
                    self._los(lauf["id"], dt_util.as_local(datetime.fromisoformat(lauf["start"])), bool(lauf.get("selbst")), True, ende)
                    return
                self._lauf = lauf
                await self._halt("" if ende else f"„{a['name']}“ wurde beendet, weil der Zeitplan den Vorhang ausgeschaltet hat.", "fertig")
            await self._helfer(PAUSE, False)
            await self._helfer(LAEUFT, False)

        self._weg.append(async_at_started(self.hass, weiter))
        self.hass.services.async_register(DOMAIN, STARTEN, self._dienst_starten, schema=_STARTEN)
        self.hass.services.async_register(DOMAIN, STOPPEN, self._dienst_stoppen, schema=vol.Schema({}))

    async def stoppen(self) -> None:
        """Beim Beenden von Home Assistant. Ein laufender Ablauf bleibt vorgemerkt."""
        for weg in self._weg:
            weg()
        self._weg = []
        self._uhr_weg()
        for dienst in (STARTEN, STOPPEN):
            self.hass.services.async_remove(DOMAIN, dienst)
        if self._auftrag:
            self._auftrag.cancel()
            await asyncio.gather(self._auftrag, return_exceptions=True)

    async def _dienst_starten(self, ruf: ServiceCall) -> None:
        """Kehrt gleich zurück. Mit „bis“ endet der Ablauf spätestens dann und das letzte Bild bleibt stehen."""
        i, ende = ruf.data["ablauf"], ruf.data.get("bis")
        if i not in self._alle:
            raise VorhangFehler("Diesen Ablauf gibt es nicht mehr.")
        if not self.hass.services.has_service("script", ENTWURF):
            raise VorhangFehler("Das Senden an den Vorhang ist noch nicht eingerichtet.")
        if ende is not None and ende <= time.time():
            raise VorhangFehler("„bis“ ist schon vorbei.")
        self._los(i, _plus(dt_util.now(), self._vorlauf), True, bis=ende)

    async def _dienst_stoppen(self, _ruf: ServiceCall) -> None:
        await self._halt(grund="fertig")

    def _beendet(self, i: str, grund: str) -> None:
        self.hass.bus.async_fire(BEENDET, {"ablauf": i, "grund": grund})

    def _uhr_weg(self) -> None:
        if self._uhr:
            self._uhr()
            self._uhr = None

    async def _merken(self) -> None:
        await self._store.async_save({"ablaeufe": list(self._alle.values()), "lauf": self._lauf, "vorlauf": self._vorlauf})

    async def _ticken(self, _jetzt: datetime) -> None:
        if self.hass.state is not CoreState.running:
            return
        jetzt = dt_util.now()
        for a in list(self._alle.values()):
            if not a["plan"]["an"]:
                continue
            letzter, _ = termine(a["plan"], jetzt + timedelta(seconds=self._vorlauf + _TAKT))  # rechtzeitig vorher
            if letzter is None or letzter.timestamp() <= a["zuletzt"]:
                continue
            a["zuletzt"] = letzter.timestamp()
            if a["plan"]["art"] == "einmal":
                a["plan"]["an"] = False
            ende = self._ende(a, letzter)
            if ende <= jetzt:  # Home Assistant war die ganze Zeit aus
                pass
            elif self._trotz(a) or self._zeitplan_an(letzter):
                self._los(a["id"], letzter, True)
            else:
                self._meldung = f"„{a['name']}“ ist um {letzter:%H:%M} Uhr nicht gestartet, weil der Vorhang laut Zeitplan aus sein soll."
            await self._merken()

    # ----- Zeitplan des Vorhangs
    @staticmethod
    def _trotz(a: dict[str, Any]) -> bool:
        return bool(a["plan"].get("trotz"))

    def _zeitplan_an(self, wann: datetime) -> bool:
        """Ob der Vorhang dann laut Zeitplan an ist. Gestartet wird kurz vorher, darum zählt auch der nächste Wechsel."""
        z = self.hass.states.get(ZEITPLAN)
        if z is None or z.state not in (STATE_ON, STATE_OFF):
            return True
        wechsel = z.attributes.get("next_event")
        if isinstance(wechsel, str):
            wechsel = dt_util.parse_datetime(wechsel)
        return (z.state == STATE_ON) != (wechsel is not None and wechsel <= wann)

    @callback
    def _zeitplan(self, e: Event[Any]) -> None:
        """Der Zeitplan schaltet aus: Dann endet auch, was von selbst gestartet ist."""
        alt, neu = e.data["old_state"], e.data["new_state"]
        if not (self._lauf and self._lauf.get("selbst") and not self._lauf.get("bis") and alt and neu and (alt.state, neu.state) == (STATE_ON, STATE_OFF)):
            return
        if (a := self._alle.get(self._lauf["id"])) and not self._trotz(a):
            self.hass.async_create_task(self._halt(f"„{a['name']}“ wurde beendet, weil der Zeitplan den Vorhang ausgeschaltet hat.", "fertig"))

    async def _helfer(self, helfer: str, an: bool) -> None:
        z = self.hass.states.get(helfer)
        if z is None or z.state == (STATE_ON if an else STATE_OFF):
            return
        try:
            await self.hass.services.async_call("input_boolean", "turn_on" if an else "turn_off", {"entity_id": helfer}, blocking=True)
        except HomeAssistantError as err:
            _LOGGER.warning("%s ließ sich nicht umschalten: %s", helfer, err)

    async def _stehen_lassen(self) -> None:
        """Das letzte Bild soll bleiben: Die Pause gilt, bis der Zeitplan den Vorhang das nächste Mal selbst einschaltet."""
        war = True
        while (z := self.hass.states.get(ZEITPLAN)) is not None:  # noqa: ASYNC110
            if z.state in (STATE_ON, STATE_OFF):
                if z.state == STATE_ON and not war:
                    return
                war = z.state == STATE_ON
            await asyncio.sleep(20)

    # ----- Zerlegen
    def _dauer(self, s: dict[str, Any], ab: datetime) -> float:
        if s["typ"] == "aus":
            return 0
        if s["typ"] == "countdown":
            return _sek_bis(ab, _ziel(s["ziel"], ab))
        return s["sek"] or _ENDLOS

    def _ende(self, a: dict[str, Any], start: datetime) -> datetime:
        if a["wiederholen"]:
            return _plus(start, _ENDLOS)
        for s in a["schritte"]:
            start = _plus(start, self._dauer(s, start))
        return start

    def stuecke(self, a: dict[str, Any], start: datetime) -> Iterator[Stueck]:
        t = start
        while _sek_bis(start, t) < _ENDLOS:
            anfang = t
            for nr, s in enumerate(a["schritte"]):
                bis = _plus(t, self._dauer(s, t))
                yield from self._zerlegen(s, nr, t, bis)
                t = bis
                if s["typ"] == "aus":
                    return
            if not a["wiederholen"] or t == anfang:
                return

    def _zerlegen(self, s: dict[str, Any], nr: int, ab: datetime, bis: datetime) -> Iterator[Stueck]:
        typ = s["typ"]
        if typ == "countdown":
            t = ab
            while (rest := _sek_bis(t, bis)) > _LIVE + 0.5:
                weit = (rest - 0.001) % 60 + 0.001
                yield Stueck(t, _plus(t, weit), nr, bis, lambda r=rest: self._minuten(s, r))
                t = _plus(t, weit)
            yield Stueck(t, bis, nr, bis, lambda: self._kostprobe(s, bis), live=True)
        elif typ == "uhr":
            t = ab
            while (rest := _sek_bis(t, bis)) > 0:
                weit = min(rest, 60 - t.second - t.microsecond / 1e6)
                yield Stueck(t, _plus(t, weit), nr, bis, lambda t=t: pixel.text(f"{t:%H:%M}", _rgb(s["farbe"]), s["hinter"], False, BILDER))
                t = _plus(t, weit)
        else:
            yield Stueck(ab, bis, nr, bis, lambda: self._bild(s, ab))

    @staticmethod
    def _minuten(s: dict[str, Any], rest: float) -> pixel.Film:
        m = math.ceil(round(rest) / 60)
        return pixel.text(f"{m // 60} Std {m % 60} Min" if m >= 60 else f"Noch {m} Min", _rgb(s["farbe"]), "", False, 1)

    @staticmethod
    def _ergebnis(s: dict[str, Any], ziel: datetime) -> tuple[pixel.Film, pixel.Film]:
        """Was zur Null kommt: sofort ein Standbild, gleich danach dasselbe mit Feuerwerk."""
        danach = fuellen(s["danach"], ziel)
        if not danach:
            film = pixel.film(set(), (0, 0, 0), "feuerwerk", BILDER)
            return film[:1], film
        return pixel.text(danach, (255, 255, 255), "", False, 1), pixel.text(danach, (255, 255, 255), "feuerwerk", False, BILDER)

    def _kostprobe(self, s: dict[str, Any], ziel: datetime) -> pixel.Film:
        return [(1000, pixel.zahl(n, _rgb(s["farbe"]))) for n in range(10, 0, -1)] + self._ergebnis(s, ziel)[1] * 3

    def _live(self, s: dict[str, Any], ab: datetime, ziel: datetime) -> list[tuple[float, float, dict[str, Any]]]:
        """Der Plan der letzten Sekunden: wann ein Bild kommt, bis wann es noch Sinn hat, und das Bild."""
        null = dt_util.as_utc(ziel).timestamp()
        zahlen = range(min(_LIVE, math.floor(_sek_bis(ab, ziel) + 0.01)), 0, -1)
        steht, film = self._ergebnis(s, ziel)
        return [
            *((null - n, null - n + 0.5, _paket([(1000, pixel.zahl(n, _rgb(s["farbe"])))])) for n in zahlen),
            (null, null + 30, _paket(steht)),
            (null + 4, null + 60, _paket(film)),
        ]

    def _bild(self, s: dict[str, Any], t: datetime) -> pixel.Film | tuple[str, dict[str, Any]] | None:
        match s["typ"]:
            case "text":
                return pixel.text(fuellen(s["text"], t), _rgb(s["farbe"]), s["hinter"], s["lauf"], BILDER)
            case "tage":
                n = max(0, (datetime.fromisoformat(s["ziel"]).date() - t.date()).days)
                wort = "Heute" if n == 0 else f"{n} Tag{'' if n == 1 else 'e'}"
                return pixel.text(f"{wort} {s['text']}".strip(), _rgb(s["farbe"]), s["hinter"], False, BILDER)
            case "wetter":
                return self._wetter()
            case "effekt":
                return pixel.film(set(), (0, 0, 0), s["effekt"], BILDER)
            case "design":
                return DESIGN, {"nr": s["nr"]}
            case "entwurf":
                return ENTWURF, {"entwurf": s["entwurf"]}
            case "szene":
                return GROSS, {"szene": s["szene"]}
        return None

    def _wetter(self) -> pixel.Film:
        z = next((x for x in self.hass.states.async_all("weather") if isinstance(x.attributes.get("temperature"), int | float)), None)
        if z is None:
            return pixel.text("Kein Wetter", (255, 255, 255), "", False, BILDER)
        grad = z.attributes["temperature"]
        farbe = (120, 180, 255) if grad < 3 else (90, 230, 200) if grad < 14 else (255, 190, 60) if grad < 25 else (255, 80, 40)
        hinter = "schnee" if "snow" in z.state else {"rainy": "regen", "pouring": "regen", "lightning-rainy": "regen", "clear-night": "sterne"}.get(z.state, "")
        return pixel.text(f"{round(grad)}°", farbe, hinter, False, BILDER)

    async def _zufall(self) -> tuple[str, dict[str, Any]] | None:
        """Ein Liebling aus Fan-Designs und großen Szenen, ohne Lieblinge irgendeines."""
        liste, lieb = await self.designs.liste(), await self.designs.lieblinge()
        szenen = await self.szenen()
        moeglich = [(DESIGN, {"nr": n}) for n in lieb if n in liste] + [(GROSS, {"szene": s["id"]}) for s in szenen if s["herz"]]
        moeglich = moeglich or [(DESIGN, {"nr": n}) for n in liste] or [(GROSS, {"szene": s["id"]}) for s in szenen]
        return random.choice(moeglich) if moeglich else None

    # ----- Abspielen
    def _los(self, i: str, start: datetime, selbst: bool = False, pause: bool = False, bis: float | None = None) -> None:
        if self._auftrag:
            self._auftrag.cancel()
        a = dict(self._alle[i])
        pause = pause or bool(self._lauf and self._lauf.get("pause"))  # vom Ablauf davor
        if self._lauf and self._lauf["id"] != i:
            self._beendet(self._lauf["id"], "fremd")
        self._uhr_weg()
        self._lauf, self._meldung = {"id": i, "start": start.isoformat(), "selbst": selbst, "pause": self._trotz(a) and not bis}, ""
        if bis:
            self._lauf["bis"] = bis

            async def um(_jetzt: datetime) -> None:
                self._uhr = None
                await self._halt(self._meldung, "fertig")

            self._uhr = async_track_point_in_time(self.hass, um, dt_util.utc_from_timestamp(bis))
        self._auftrag = self.hass.async_create_background_task(self._spielen(a, start, pause, bis), "kiraportal_ablauf")

    async def _halt(self, meldung: str = "", grund: str = "fremd") -> None:
        self._uhr_weg()
        i = self._lauf["id"] if self._lauf else ""
        if self._auftrag and self._auftrag is not asyncio.current_task():
            self._auftrag.cancel()
        pause = bool(self._lauf and self._lauf.get("pause"))
        self._auftrag, self._lauf, self._meldung, self._bis = None, None, meldung, None
        await self._merken()
        # Inzwischen kann schon der nächste Ablauf laufen
        if pause and not (self._lauf and self._lauf.get("pause")):
            await self._helfer(PAUSE, False)
        if not self._lauf:
            await self._helfer(LAEUFT, False)
        if i:
            self._beendet(i, grund)

    @callback
    def _fremd(self, e: Event[Any]) -> None:
        """Wer den Vorhang selbst bedient, beendet den Ablauf."""
        if not self._lauf or self._sendet or time.monotonic() < self._ruhe:
            return
        alt, neu = e.data["old_state"], e.data["new_state"]
        if not alt or not neu:
            return
        if (neu.entity_id == LICHT and alt.state == "on" and neu.state == "off") or (
            neu.entity_id != LICHT and neu.attributes.get("last_triggered") not in (None, alt.attributes.get("last_triggered"))
        ):
            self.hass.async_create_task(self._halt("Der Ablauf wurde beendet, weil der Vorhang anders benutzt wurde."))

    async def _spielen(self, a: dict[str, Any], start: datetime, pause: bool = False, bis: float | None = None) -> None:
        trotz, schluss = self._trotz(a) and not bis, dt_util.as_local(dt_util.utc_from_timestamp(bis)) if bis else None
        try:
            await self._merken()
            await self._helfer(LAEUFT, True)
            if trotz or pause:
                await self._helfer(PAUSE, trotz)
            if a["schritte"][0]["typ"] != "aus":
                try:
                    await self._sicher_an()
                except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
                    _LOGGER.warning("Ablauf „%s“: Der Lichtvorhang geht nicht an. %s", a["name"], err or type(err).__name__)
                    await self._halt(f"„{a['name']}“ konnte nicht starten, weil der Lichtvorhang nicht angeht.", "fehler")
                    return
            fehler, davor = 0, ""
            for x in self.stuecke(a, start):
                s = a["schritte"][x.schritt]
                if schluss and max(x.ab, _plus(dt_util.now(), self._vorlauf)) >= schluss:
                    await self._warten(schluss, 0)  # käme erst nach dem Ende an
                    break
                if x.bis != x.ab and _sek_bis(dt_util.now(), x.bis) <= (0 if x.live else self._vorlauf):
                    davor = s["typ"]
                    continue  # schon vorbei oder zu kurz zum Senden
                # Nach einem Countdown erst senden, wenn das Ergebnis zu sehen war
                frueher = -_NACHKLANG if davor == "countdown" != s["typ"] else 0 if s["typ"] == "aus" else _VORHER if x.live else self._vorlauf
                await self._warten(x.ab, frueher)
                davor = s["typ"]
                spaet = _plus(dt_util.now(), self._vorlauf)
                if s["typ"] in ("countdown", "uhr") and not x.live and _sek_bis(x.ab, spaet) > 1:  # nach einem Neustart mittendrin: ab jetzt richtig weiter
                    x = next(self._zerlegen(s, x.schritt, spaet, x.ende))
                self._schritt, self._bis = x.schritt, x.bis
                try:
                    await self._zeigen(a, x)
                    fehler = 0
                except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
                    fehler += 1
                    _LOGGER.warning("Ablauf „%s“, Schritt %s: %s", a["name"], x.schritt + 1, err or type(err).__name__)
                    self._meldung = f"Schritt {x.schritt + 1} kam nicht am Vorhang an."
                    if fehler >= 5:
                        break
                zuletzt = x.bis
                if s.get("sek") == 0 or s["typ"] == "aus":  # bleibt stehen, der Ablauf ist fertig
                    if s["typ"] != "aus" and trotz:
                        await self._stehen_lassen()
                    break
            else:
                if self._bis:
                    await self._warten(zuletzt, 0)
            await self._halt(self._meldung, "fehler" if fehler else "fertig")
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception("Ablauf „%s“ abgebrochen", a["name"])
            await self._halt("Der Ablauf ist abgebrochen, der Grund steht im Protokoll von Home Assistant.", "fehler")

    @staticmethod
    async def _warten(bis: datetime, frueher: float) -> None:
        """In kurzen Stücken warten, damit eine gestellte Uhr nichts durcheinanderbringt."""
        while (rest := _sek_bis(dt_util.now(), bis) - frueher) > 0:  # noqa: ASYNC110
            await asyncio.sleep(min(rest, 20))

    async def _sicher_an(self) -> None:
        """Vor dem Start: einschalten und nachsehen, ob er wirklich an ist."""
        self._sendet = True
        try:
            async with asyncio.timeout(150):
                if not self.hass.services.has_service("script", SICHER):
                    await self._einschalten()
                    return
                await self.hass.services.async_call("script", SICHER, blocking=True)
            if (z := self.hass.states.get(LICHT)) and z.state != STATE_ON:
                raise HomeAssistantError(f"Zustand: {z.state}")
        finally:
            self._sendet, self._ruhe = False, time.monotonic() + 3

    async def _einschalten(self) -> None:
        if (z := self.hass.states.get(LICHT)) and z.state == "off":
            if self.hass.services.has_service("script", SICHER):
                await self.hass.services.async_call("script", SICHER, blocking=True)
                return
            await self.hass.services.async_call("light", "turn_on", {"entity_id": LICHT}, blocking=True)

    async def _zaehlen(self, s: dict[str, Any], x: Stueck) -> None:
        """Ohne Skript und mit offener Verbindung. Wer den Vorhang dabei bedient, beendet auch das."""
        if self.sender is None:
            raise HomeAssistantError("Der Countdown braucht Bluetooth")
        plan = await self.hass.async_add_executor_job(self._live, s, x.ab, x.bis)
        async with asyncio.timeout(75):
            await self._einschalten()
        await self.sender.reihe(plan)

    async def _zeigen(self, a: dict[str, Any], x: Stueck) -> None:
        if x.live:
            await self._zaehlen(a["schritte"][x.schritt], x)
            return
        typ = a["schritte"][x.schritt]["typ"]
        was = await self._zufall() if typ == "zufall" else await self.hass.async_add_executor_job(x.machen) if typ != "wetter" else x.machen()
        self._sendet = True
        t0 = time.monotonic()
        try:
            async with asyncio.timeout(75):
                if typ == "aus":
                    await self.hass.services.async_call("light", "turn_off", {"entity_id": LICHT}, blocking=True)
                    return
                if was is None:
                    raise HomeAssistantError("Es gibt noch keine Designs oder Szenen")
                await self._einschalten()
                if isinstance(was, list):
                    i = await self.entwuerfe.zwischen(a["name"], _paket(was)["bilder"])
                    was = ENTWURF, {"entwurf": i}
                skript, daten = was
                if not self.hass.services.has_service("script", skript):
                    raise HomeAssistantError(f"Das Skript {skript} fehlt")
                await self.hass.services.async_call("script", skript, daten, blocking=True)
                if skript != GROSS:
                    self._vorlauf = max(2.0, min(30.0, 0.5 * self._vorlauf + 0.5 * (time.monotonic() - t0)))
        finally:
            self._sendet, self._ruhe = False, time.monotonic() + 3

    # ----- Befehle
    def laeuft(self) -> dict[str, Any] | None:
        if not self._lauf or self._lauf["id"] not in self._alle:
            return None
        a = self._alle[self._lauf["id"]]
        return {"id": a["id"], "name": a["name"], "schritt": self._schritt, "bis": self._bis.isoformat() if self._bis else None}

    def namen(self) -> list[dict[str, str]]:
        return [{"id": a["id"], "name": a["name"]} for a in sorted(self._alle.values(), key=lambda a: a["name"].casefold())]

    async def szenen(self) -> list[dict[str, Any]]:
        return await self._szenen() if self._szenen else []

    async def befehl(self, d: Any, wer: str, name: str, alles: bool) -> dict[str, Any]:
        if not isinstance(d, dict):
            raise ValueError("Anfrage abgelehnt")
        aktion, i = d.get("aktion"), d.get("id")
        out: dict[str, Any] = {}
        if aktion in ("speichern", "vorschau"):
            try:
                neu = _ABLAUF(d.get("ablauf"))
            except vol.Invalid as err:
                raise ValueError("In dem Ablauf fehlt noch etwas.") from err
            if neu["plan"]["an"] and neu["plan"]["art"] != "taeglich" and not neu["plan"]["datum"]:
                raise ValueError("Für den Start fehlt noch das Datum.")
            jetzt = dt_util.now()
            if aktion == "vorschau":
                return {"schritte": await self._vorschau(neu, termine(neu["plan"], jetzt)[1] if neu["plan"]["an"] else None)}
            alt = self._alle.get(neu["id"])
            if alt and not (alles or alt["von"] == wer):
                alt = None  # fremde Abläufe bleiben, wie sie sind: es wird eine Kopie
            if not alt and len(self._alle) >= _HOECHSTENS:
                raise ValueError(f"Es gibt schon {_HOECHSTENS} Abläufe. Bitte erst einen löschen.")
            if neu["plan"]["an"] and termine(neu["plan"], jetzt)[1] is None:
                raise ValueError("Dieser Zeitpunkt ist schon vorbei.")
            neu |= {"id": alt["id"] if alt else secrets.token_hex(6), "von": alt["von"] if alt else wer, "von_name": alt["von_name"] if alt else name}
            neu["zuletzt"] = jetzt.timestamp()  # ein Termin von vorhin startet nicht nachträglich
            self._alle[neu["id"]] = neu
            out["id"] = neu["id"]
            await self._merken()
        elif aktion in ("starten", "loeschen"):
            if not isinstance(i, str) or i not in self._alle:
                raise ValueError("Diesen Ablauf gibt es nicht mehr.")
            if aktion == "starten":
                if not self.hass.services.has_service("script", ENTWURF):
                    raise ValueError("Das Senden an den Vorhang ist noch nicht eingerichtet.")
                self._los(i, _plus(dt_util.now(), self._vorlauf))
            else:
                if not (alles or self._alle[i]["von"] == wer):
                    raise ValueError("Löschen kann nur, wer den Ablauf gemacht hat.")
                if self._lauf and self._lauf["id"] == i:
                    await self._halt()
                del self._alle[i]
                await self._merken()
        elif aktion == "stoppen":
            await self._halt()
        elif aktion != "liste":
            raise ValueError("Anfrage abgelehnt")
        jetzt = dt_util.now()
        return out | {
            "senden": self.hass.services.has_service("script", ENTWURF),
            "laeuft": self.laeuft(),
            "meldung": self._meldung,
            "effekte": [{"id": k, "titel": t} for k, (t, _) in pixel.EFFEKTE.items()],
            "szenen": [{"id": s["id"], "name": s["name"]} for s in await self.szenen()],
            "designs": [
                {"id": e["nr"], "name": e["name"], "such": f"{e['titel']} {self.designs.gruppe(e)} {e['suchworte']}"}
                for e in (await self.designs.liste()).values()
            ],
            "entwuerfe": await self.entwuerfe.namen(),
            "ablaeufe": [
                {k: a[k] for k in ("id", "name", "wiederholen", "schritte", "plan")}
                | {"mein": alles or a["von"] == wer, "von": a["von_name"]}
                | {"naechster": n.isoformat() if a["plan"]["an"] and (n := termine(a["plan"], jetzt)[1]) else None}
                for a in sorted(self._alle.values(), key=lambda a: a["name"].casefold())
            ],
        }

    async def _vorschau(self, a: dict[str, Any], start: datetime | None) -> list[dict[str, Any]]:
        """Je Schritt ein kurzer Film. Beim Countdown das Ende, denn darauf kommt es an."""
        je: dict[int, Stueck] = {}
        kurz = [{**s, "sek": min(s["sek"] or 60, 60)} if "sek" in s else s for s in a["schritte"]]
        for x in self.stuecke({**a, "wiederholen": False, "schritte": kurz}, start or dt_util.now()):
            je[x.schritt] = x if a["schritte"][x.schritt]["typ"] == "countdown" else je.get(x.schritt, x)
        out = []
        for nr, s in enumerate(a["schritte"]):
            if nr not in je or s["typ"] in ("zufall", "aus"):
                out.append({})
                continue
            was = je[nr].machen() if s["typ"] == "wetter" else await self.hass.async_add_executor_job(je[nr].machen)
            out.append(_paket(was) if isinstance(was, list) else {})
        return out
