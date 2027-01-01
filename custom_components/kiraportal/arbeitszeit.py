"""Arbeitszeit: stempeln, Rest und Überstunden rechnen, Stundenzettel. Jeder sieht und ändert nur seine eigene.

Gestempelt wird auf volle Minuten, damit die Summen zu den gezeigten Uhrzeiten passen. Zeiten sind Unixzeiten, ein
Eintrag zählt zu dem Tag, an dem er beginnt. Gerechnet wird in Sekunden, in den Einstellungen stehen Minuten.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from copy import deepcopy
import csv
from datetime import date, datetime, time as uhrzeit, timedelta
from io import StringIO
import secrets
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .pdf import BREIT, HOCH, Pdf, breite, umbrechen
from .termine import WORTE, Termine

STD = 3600
ARTEN = {"urlaub": "Urlaub", "krank": "Krank", "feiertag": "Feiertag", "ausgleich": "Überstunden frei"}
STATUS = ("geplant", "eingereicht", "genehmigt", "abgelehnt")
_GRUPPEN = ((1, 2), (3, 5), (6, 10), (11, 15))  # so viele Urlaubstage kosten die Vorschläge
_RUECK = 600  # so lange lässt sich ein Stempel zurücknehmen
_VERGESSEN = 14 * STD
_TAGE_MAX = 366
_WOCHE = ("Mo", "Di", "Mi", "Do", "Fr", "Sa", "So")
_MONATE = ("Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember")
_LAENDER = ("", "keine", "BW", "BY", "BE", "BB", "HB", "HH", "HE", "MV", "NI", "NW", "RP", "SL", "SN", "ST", "SH", "TH")

# Was von einem Arbeitgeber abhängt. Nach einem Wechsel bleibt das Alte für die Zeit davor bestehen
STELLE: dict[str, Any] = {
    "ab": "", "ende": "",  # erster Tag ("": schon immer) und letzter, falls danach eine Lücke ist
    "person": {"name": "", "nummer": ""},
    "arbeitgeber": {k: "" for k in ("firma", "abteilung", "strasse", "ort", "ansprechpartner", "email", "telefon")},
    "rechnen": {"pflichtpause": True, "land": "", "land2": "", "konto_ab": "", "konto_start": 0},
    "grenzen": {
        "kern": {"an": False, "von": "09:00", "bis": "15:00", "tage": [0, 1, 2, 3, 4]},  # da muss man arbeiten
        "rahmen": {"an": False, "von": "06:00", "bis": "20:00", "kappen": False},  # nur da darf man arbeiten
        "hoechst": 600,  # Minuten am Tag, 0: keine Grenze
    },
    # ab: Jahr, für das rest eingetragen ist. Danach ergibt sich der Resturlaub von selbst. tage 0: noch nicht eingestellt
    # heilig: so viel Prozent zählen Heiligabend und Silvester. tausch: einen ganz arbeiten, den anderen frei. wahl: Jahr -> Tag, der gearbeitet wird
    "urlaub": {"tage": 0, "jahre": {}, "ab": 2000, "rest": 0, "verfall": "03-31", "vorlauf": 14, "heilig": 100, "tausch": False, "wahl": {}},
}  # fmt: skip
VORGABE: dict[str, Any] = {
    "stellen": [STELLE],
    "modelle": [{"ab": "", "modus": "woche", "woche": 2400, "tage": [0, 1, 2, 3, 4], "je_tag": [480] * 5 + [0, 0]}],
    "stufen": {"an": False, "liste": []},
    "antraege": [],  # id, von, bis, art (urlaub, ausgleich), status, am, notiz, tage (was davon eingetragen ist)
    "zeiten": [],  # id, von, bis (None: läuft), pausen [[von, bis]], notiz
    "tage": {},  # Datum -> Urlaub, krank ...
    # ziel: dahin kommt genehmigter Urlaub. tage: was in den Kalendern aus lesen steht. nicht: Tage, an denen das nicht zählt
    # weg: Termine zu gelöschten Anträgen, die noch aus dem Kalender müssen
    "kalender": {"ziel": "", "lesen": [], "worte": WORTE, "tage": {}, "nicht": [], "weg": []},
    "rueck": None,
}


# ----- Prüfen
def _datum(x: Any) -> str:
    try:
        t = date.fromisoformat(x)
    except (TypeError, ValueError):
        raise vol.Invalid("Bitte ein Datum wählen.") from None
    if not 2000 <= t.year <= 2100:
        raise vol.Invalid("Bitte ein Datum zwischen 2000 und 2100 wählen.")
    return t.isoformat()


def _uhr(x: Any) -> uhrzeit:
    try:
        return datetime.strptime(x, "%H:%M").time()
    except (TypeError, ValueError):
        raise ValueError("Bitte eine Uhrzeit eintragen.") from None


def _uhrtext(x: Any) -> str:
    try:
        return _uhr(x).strftime("%H:%M")
    except ValueError as err:
        raise vol.Invalid(str(err)) from None


def _ganz(x: Any) -> int:
    if type(x) is not int:
        raise vol.Invalid("Bitte eine Zahl eintragen.")
    return x


def _text(n: int) -> vol.All:
    return vol.All(str, vol.Strip, vol.Length(max=n))


_TAG_MIN = vol.All(_ganz, vol.Range(min=0, max=1440))
_TAGE = vol.All([vol.All(_ganz, vol.Range(min=0, max=6))], vol.Length(min=1, max=7), lambda x: sorted(set(x)))
_ALLES = {"required": True, "extra": vol.PREVENT_EXTRA}
_MODELL = vol.Schema({
    "ab": vol.Any("", _datum), "modus": vol.In(("woche", "tag")), "woche": vol.All(_ganz, vol.Range(min=0, max=10080)),
    "tage": _TAGE, "je_tag": vol.All([_TAG_MIN], vol.Length(min=7, max=7)),
}, **_ALLES)  # fmt: skip
_STUFEN = vol.Schema({
    "an": bool,
    "liste": vol.All([{
        vol.Required("von"): _datum, vol.Required("bis"): _datum, vol.Required("min"): _TAG_MIN, vol.Required("tage"): _TAGE,
        vol.Optional("woche", default=0): vol.All(_ganz, vol.Range(min=0, max=10080)),  # höchstens in der Woche, 0: keine Grenze
    }], vol.Length(max=20)),
}, **_ALLES)  # fmt: skip
_ANGABEN = vol.Schema({
    "person": {vol.Required("name"): _text(80), vol.Required("nummer"): _text(40)},
    "arbeitgeber": {vol.Required(k): _text(120) for k in STELLE["arbeitgeber"]},
}, **_ALLES)  # fmt: skip
_RECHNEN = vol.Schema({
    "pflichtpause": bool, "land": vol.In(_LAENDER), vol.Optional("land2", default=""): vol.In([x for x in _LAENDER if x != "keine"]),
    "konto_ab": vol.Any("", _datum), "konto_start": vol.All(_ganz, vol.Range(min=-600000, max=600000)),
}, **_ALLES)  # fmt: skip

_GRENZEN = vol.Schema({
    "kern": {vol.Required("an"): bool, vol.Required("von"): _uhrtext, vol.Required("bis"): _uhrtext, vol.Required("tage"): _TAGE},
    "rahmen": {vol.Required("an"): bool, vol.Required("von"): _uhrtext, vol.Required("bis"): _uhrtext, vol.Required("kappen"): bool},
    "hoechst": _TAG_MIN,
}, **_ALLES)  # fmt: skip

_JAHR = vol.All(_ganz, vol.Range(min=2000, max=2100))


def _halbe(x: Any) -> float:
    if type(x) not in (int, float) or not 0 <= x <= 366 or x * 2 % 1:
        raise vol.Invalid("Bitte die Urlaubstage in ganzen oder halben Tagen eintragen.")
    return x


_URLAUB = vol.Schema({
    "tage": _halbe, "jahre": vol.All({vol.All(str, vol.Match(r"^2\d{3}$")): _halbe}, vol.Length(max=110)), "ab": _JAHR, "rest": _halbe,
    "verfall": vol.In(("", "03-31", "06-30", "09-30", "12-31")), "vorlauf": vol.All(_ganz, vol.Range(min=0, max=365)),
    "heilig": vol.All(_ganz, vol.Range(min=0, max=100)), "tausch": bool,
}, **_ALLES)  # fmt: skip
_ANTRAG = vol.Schema({
    "von": _datum, "bis": _datum, "art": vol.In(("urlaub", "ausgleich")), "status": vol.In(STATUS), "notiz": _text(200),
}, **_ALLES)  # fmt: skip
_KALENDER = vol.Schema({
    "ziel": _text(255), "lesen": vol.All([_text(255)], vol.Length(max=20), lambda x: list(dict.fromkeys(x))),
    "worte": {vol.Required(k): vol.All([vol.All(_text(40), vol.Length(min=2))], vol.Length(max=40)) for k in WORTE},
}, **_ALLES)  # fmt: skip


def _pruefen(schema: vol.Schema, x: Any) -> Any:
    try:
        return schema(x)
    except vol.Invalid as err:
        text = str(err.errors[0].msg if isinstance(err, vol.MultipleInvalid) else err.msg)
        raise ValueError(text if text.startswith("Bitte") else "Da stimmt eine Angabe nicht.") from None


# ----- Feiertage
def _ostern(j: int) -> date:
    a, b, c = j % 19, j // 100, j % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    f = d + e - 7 * ((a + 11 * d + 22 * e) // 451) + 114
    return date(j, f // 31, f % 31 + 1)


def feiertage(j: int, land: str) -> dict[date, str]:
    if land == "keine":
        return {}
    o = _ostern(j)
    tage = {
        date(j, 1, 1): "Neujahr", o - timedelta(2): "Karfreitag", o + timedelta(1): "Ostermontag", date(j, 5, 1): "Tag der Arbeit",
        o + timedelta(39): "Christi Himmelfahrt", o + timedelta(50): "Pfingstmontag", date(j, 10, 3): "Tag der Deutschen Einheit",
        date(j, 12, 25): "1. Weihnachtstag", date(j, 12, 26): "2. Weihnachtstag",
    }  # fmt: skip
    busstag = date(j, 11, 22) - timedelta((date(j, 11, 22).weekday() - 2) % 7)
    for laender, tag, name in (
        ("BW BY ST", date(j, 1, 6), "Heilige Drei Könige"), ("BE MV", date(j, 3, 8), "Frauentag"), ("BB", o, "Ostersonntag"),
        ("BB", o + timedelta(49), "Pfingstsonntag"), ("BW BY HE NW RP SL", o + timedelta(60), "Fronleichnam"), ("SL", date(j, 8, 15), "Mariä Himmelfahrt"),
        ("TH", date(j, 9, 20), "Weltkindertag"), ("BB HB HH MV NI SN ST SH TH", date(j, 10, 31), "Reformationstag"),
        ("BW BY NW RP SL", date(j, 11, 1), "Allerheiligen"), ("SN", busstag, "Buß- und Bettag"),
    ):  # fmt: skip
        if land in laender.split():
            tage[tag] = name
    return tage


# ----- Rechnen
def stelle_am(d: dict[str, Any], tag: str) -> dict[str, Any]:
    return [x for x in d["stellen"] if x["ab"] <= tag][-1]


def stelle_bis(d: dict[str, Any], s: dict[str, Any]) -> str:
    """Der letzte Tag bei diesem Arbeitgeber, leer ohne Ende."""
    danach = next((x["ab"] for x in d["stellen"] if x["ab"] > s["ab"]), "")
    return s["ende"] or ((date.fromisoformat(danach) - timedelta(1)).isoformat() if danach else "")


def _rund(x: float) -> float:
    return int(x) if x == int(x) else round(x, 2)


def tag_von(t: float) -> date:
    return dt_util.as_local(dt_util.utc_from_timestamp(t)).date()


def _hm(t: float) -> str:
    return dt_util.as_local(dt_util.utc_from_timestamp(t)).strftime("%H:%M")


def dauer(s: float, plus: bool = False) -> str:
    m = int(abs(s) // 60)
    return ("-" if s <= -60 else "+" if plus and m else "") + f"{m // 60}:{m % 60:02d}"


def pflichtpause(netto: float) -> int:
    """Nach dem Arbeitszeitgesetz: über 6 Stunden 30 Minuten, über 9 Stunden 45 Minuten."""
    return 2700 if netto > 9 * STD else 1800 if netto > 6 * STD else 0


def mit_pflichtpause(netto: float, pausen: float) -> float:
    """Was von der Zeit bleibt, wenn eine fehlende Pflichtpause abgezogen wird."""
    if netto > 6 * STD:
        netto = max(6 * STD, netto - max(0, 1800 - pausen))
    if netto > 9 * STD:
        netto = max(9 * STD, netto - max(0, 2700 - max(pausen, 1800)))
    return netto


def _schnitt(a: list[tuple[float, float]], b: list[tuple[float, float]]) -> float:
    """Sekunden, die in beiden Listen vorkommen. In sich überschneiden sich die Zeiten einer Liste nicht."""
    return sum(max(0, min(e, f) - max(s, t)) for s, e in a for t, f in b)


class Rechner:
    """Alles, was sich aus den Daten einer Person ergibt. Ändert nichts."""

    def __init__(self, d: dict[str, Any], jetzt: float) -> None:
        self.d, self.jetzt, self.heute = d, jetzt, tag_von(jetzt)
        self._frei: dict[tuple[int, str], dict[date, str]] = {}
        self.je_tag: dict[date, list[dict[str, Any]]] = {}
        for z in sorted(d["zeiten"], key=lambda z: z["von"]):
            self.je_tag.setdefault(tag_von(z["von"]), []).append(z)
        self.mit_heute = False  # der Stundenzettel zählt auch heute, wenn die Arbeit getan ist
        self.tage: dict[str, str] = dict(d["tage"])
        self.termine = {t: {**e, "grund": self._grund(t, e)} for t, e in d["kalender"]["tage"].items()}
        self.tage |= {t: e["art"] for t, e in self.termine.items() if not e["grund"]}
        self.plan = {t: a for a in d["antraege"] if a["status"] in STATUS[:2] for t in self.antragstage(a)}
        self._konto_ab = {s["ab"]: self._konto_anfang(s) for s in d["stellen"]}
        self.konto_ab = self._konto_ab[self.st(self.heute)["ab"]]

    def _grund(self, i: str, e: dict[str, str]) -> str:
        """Warum ein Kalendertag nicht zählt, leer, wenn er zählt. Die eigene Angabe geht vor, nur krank im Urlaub gibt den Urlaubstag zurück."""
        t = date.fromisoformat(i)
        if i in self.d["kalender"]["nicht"]:
            return "eigen"
        if (art := self.d["tage"].get(i)) and not (e["art"] == "krank" and art == "urlaub"):
            return "eigen"
        # In der Wiedereingliederung ist man weiter krankgeschrieben und arbeitet trotzdem
        if e["art"] == "krank" and self.stufe(t) and e["von"] <= self.d["stufen"]["liste"][0]["von"]:
            return "stufe"
        return "" if self._normal(t) and not self.arbeitsfrei(t) else "frei"

    def _konto_anfang(self, s: dict[str, Any]) -> date | None:
        """Bei jedem Arbeitgeber beginnt das Überstundenkonto neu."""
        if ab := s["rechnen"]["konto_ab"]:
            return date.fromisoformat(max(ab, s["ab"]))
        bis = stelle_bis(self.d, s) or "9"
        return min((t for t in self.je_tag if s["ab"] <= t.isoformat() <= bis), default=None)

    def st(self, t: date) -> dict[str, Any]:
        """Der Arbeitgeber an diesem Tag mit allem, was dort gilt."""
        return stelle_am(self.d, t.isoformat())

    def stufe(self, t: date) -> dict[str, Any] | None:
        s, i = self.d["stufen"], t.isoformat()
        return next(({"nr": n, "von_allen": len(s["liste"]), **x} for n, x in enumerate(s["liste"], 1) if x["von"] <= i <= x["bis"]), None) if s["an"] else None

    def _normal(self, t: date) -> int:
        """Minuten, die an diesem Tag ohne Urlaub und Feiertag zu arbeiten wären."""
        if s := self.stufe(t):
            if t.weekday() not in s["tage"]:
                return 0
            if not s.get("woche"):
                return s["min"]
            # Die Höchststunden der Woche füllen sich von vorn, für die letzten Tage bleibt der Rest
            davor = sum(s["von"] <= (t - timedelta(t.weekday() - i)).isoformat() for i in s["tage"] if i < t.weekday())
            return max(0, min(s["min"], s["woche"] - davor * s["min"]))
        return self._modell(t)

    def _modell(self, t: date) -> int:
        """Die normale Arbeitszeit, auch wenn gerade Wiedereingliederung ist."""
        ende = self.st(t)["ende"]
        if ende and t.isoformat() > ende:
            return 0
        m = [x for x in self.d["modelle"] if x["ab"] <= t.isoformat()][-1]
        if m["modus"] == "tag":
            return round(m["je_tag"][t.weekday()] * self.gewicht(t))
        if t.weekday() not in m["tage"]:
            return 0
        # Der Rest beim Teilen kommt auf die ersten Tage, damit die Woche genau aufgeht
        je, rest = divmod(m["woche"], len(m["tage"]))
        return round((je + (m["tage"].index(t.weekday()) < rest)) * self.gewicht(t))

    def _voll(self, t: date) -> bool:
        """Ob an diesem Wochentag sonst gearbeitet würde."""
        m = [x for x in self.d["modelle"] if x["ab"] <= t.isoformat()][-1]
        return m["je_tag"][t.weekday()] > 0 if m["modus"] == "tag" else t.weekday() in m["tage"]

    def gewicht(self, t: date) -> float:
        """Wie viel ein Arbeitstag zählt. Nur Heiligabend und Silvester können weniger sein als ein ganzer."""
        if t.month != 12 or t.day not in (24, 31):
            return 1
        u = self.st(t)["urlaub"]
        if u["tausch"] and (wahl := u["wahl"].get(str(t.year))):
            return float(wahl == str(t.day))
        return u["heilig"] / 100

    def _tage(self, tage: list[date]) -> float:
        return _rund(sum(self.gewicht(t) for t in tage))

    def arbeitsfrei(self, t: date) -> str:
        """Der Name des Feiertags, wenn er am Ort der Arbeit gilt."""
        return self._feiertage(t, self.st(t)["rechnen"]["land"]).get(t) or ("" if self.gewicht(t) else "Heiligabend" if t.day == 24 else "Silvester")

    def frei(self, t: date) -> tuple[str, str]:
        if art := self.tage.get(t.isoformat()):
            return art, ARTEN[art]
        name = self.arbeitsfrei(t)
        return ("feiertag", name) if name else ("", "")

    def _feiertage(self, t: date, land: str) -> dict[date, str]:
        if (k := (t.year, land)) not in self._frei:
            self._frei[k] = feiertage(*k)
        return self._frei[k]

    def feiertag(self, t: date) -> dict[str, Any] | None:
        """Ob Feiertag ist und ob er auch arbeitsfrei ist. Frei ist nur, was im Bundesland der Arbeit gilt."""
        r, art = self.st(t)["rechnen"], self.tage.get(t.isoformat())
        if name := self.arbeitsfrei(t):
            ueberall = (*feiertage(t.year, "").values(), "Heiligabend", "Silvester")
            return {"name": name, "land": "" if name in ueberall else r["land"], "frei": art != "ausgleich"}
        if art == "feiertag":
            return {"name": "", "land": "", "frei": True}
        if (g := self.gewicht(t)) != 1 and self._modell(t):
            return {"name": "Heiligabend" if t.day == 24 else "Silvester", "land": "", "frei": False, "anteil": round(g * 100)}
        if (zwei := r.get("land2")) and (name := self._feiertage(t, zwei).get(t)):
            return {"name": name, "land": zwei, "frei": False}
        return None

    def soll(self, t: date) -> int:
        return 0 if self.frei(t)[0] in ("urlaub", "krank", "feiertag") else self._normal(t) * 60

    # Kernarbeitszeit und erlaubte Arbeitszeit. Liegt das Ende vor dem Anfang, ist es am nächsten Tag
    def _fenster(self, t: date, g: dict[str, Any]) -> tuple[float, float]:
        zone = dt_util.get_default_time_zone()
        von, bis = _uhr(g["von"]), _uhr(g["bis"])
        return (datetime.combine(t, von, zone).timestamp(), datetime.combine(t + timedelta(bis <= von), bis, zone).timestamp())

    def _rundum(self, t: date) -> list[dict[str, Any]]:
        return [z for n in (-1, 0, 1) for z in self.je_tag.get(t + timedelta(n), [])]

    def kern(self, t: date) -> tuple[float, float] | None:
        """Die Kernarbeitszeit dieses Tages. In der Wiedereingliederung und an freien Tagen gilt keine."""
        g = self.st(t)["grenzen"]["kern"]
        gilt = g["an"] and t.weekday() in g["tage"] and not self.frei(t)[0] and not self.stufe(t) and self._normal(t) and self.gewicht(t) == 1
        return self._fenster(t, g) if gilt else None

    def erlaubt(self, t: date) -> list[tuple[float, float]] | None:
        """Was rund um diesen Tag erlaubt ist, mit den Tagen daneben für Arbeit über Mitternacht."""
        g = self.st(t)["grenzen"]["rahmen"]
        if not g["an"]:
            return None
        aus: list[tuple[float, float]] = []
        for n in (-1, 0, 1):
            a, b = self._fenster(t + timedelta(n), g)
            if aus and a <= aus[-1][1]:  # schließt an, zum Beispiel von 0 bis 0 Uhr
                a = aus.pop()[0]
            aus.append((a, b))
        return aus

    def _kern_fehlt(self, t: date) -> float:
        """Pausen sind in der Kernzeit erlaubt, hier zählt nur, ob man da war. Ohne Eintrag fehlt schon der ganze Tag."""
        if not (k := self.kern(t)) or not self.je_tag.get(t):
            return 0
        k = (k[0], min(k[1], self.jetzt))
        return max(0, k[1] - k[0] - _schnitt([(z["von"], z["bis"] or self.jetzt) for z in self._rundum(t)], [k]))

    def tag(self, t: date) -> dict[str, Any]:
        brutto = pausen = luecken = 0.0
        vorher = None
        arbeit: list[tuple[float, float]] = []
        for z in self.je_tag.get(t, []):
            bis, ab = z["bis"] or self.jetzt, z["von"]
            for a, b in z["pausen"]:
                arbeit.append((ab, a))
                ab = b or self.jetzt
            arbeit.append((ab, bis))
            brutto += bis - z["von"]
            pausen += sum((b or self.jetzt) - a for a, b in z["pausen"])
            if vorher:
                luecken += max(0, z["von"] - vorher)
            vorher = bis
        roh = max(0, brutto - pausen)
        erlaubt = self.erlaubt(t)
        ausserhalb = max(0, roh - _schnitt(arbeit, erlaubt)) if erlaubt else 0
        if kappt := self.st(t)["grenzen"]["rahmen"]["kappen"]:
            roh -= ausserhalb
        hoechst = self.st(t)["grenzen"]["hoechst"] * 60
        ist = mit_pflichtpause(roh, pausen + luecken) if self.st(t)["rechnen"]["pflichtpause"] else roh
        soll, (art, name) = self.soll(t), self.frei(t)
        if art == "krank" and ist:  # krank nach Hause gegangen: Der Rest des Tages gilt als erledigt
            soll = int(min(ist, self._normal(t) * 60))
        zeiten = self.je_tag.get(t, [])
        vorbei = t < self.heute or (self.mit_heute and t == self.heute and bool(zeiten))
        ab = self._konto_ab[self.st(t)["ab"]]
        zaehlt = ab is not None and ab <= t and vorbei and not any(z["bis"] is None for z in zeiten)
        plan = {k: p[k] for k in ("art", "status")} if (p := self.plan.get(t)) else None
        termin = {k: e[k] for k in ("art", "titel", "grund")} if (e := self.termine.get(t.isoformat())) else None
        return {"tag": t.isoformat(), "termin": termin, "feiertag": self.feiertag(t), "plan": plan,
                "art": art, "name": name, "soll": soll, "ist": int(ist), "roh": int(roh),
                "pause": int(pausen + luecken), "abzug": int(roh - ist),
                "diff": int(ist - soll) if zaehlt else None, "stufe": self.stufe(t), "zeiten": zeiten,
                "kern_fehlt": int(self._kern_fehlt(t)), "ausserhalb": int(ausserhalb), "gekappt": bool(kappt and ausserhalb >= 60),
                "zu_lang": int(max(0, ist - hoechst)) if hoechst else 0}  # fmt: skip

    def spanne(self, von: date, bis: date) -> list[dict[str, Any]]:
        return [self.tag(von + timedelta(i)) for i in range((bis - von).days + 1)]

    def konto(self) -> int | None:
        if self.konto_ab is None:
            return None
        summe = self.st(self.heute)["rechnen"]["konto_start"] * 60
        return summe + sum(t["diff"] or 0 for t in self.spanne(self.konto_ab, self.heute - timedelta(1)))

    def stand(self) -> dict[str, Any]:
        """Heute, diese Woche und das Konto. Wer über Mitternacht arbeitet, sieht noch den Tag, an dem er begonnen hat."""
        offen = next((z for z in self.d["zeiten"] if z["bis"] is None), None)
        bezug = tag_von(offen["von"]) if offen else self.heute
        h = self.tag(bezug)
        rest, pause_seit = max(0, h["soll"] - h["ist"]), offen["pausen"][-1][0] if offen and offen["pausen"] and offen["pausen"][-1][1] is None else None
        fehlt = max(0, pflichtpause(h["soll"]) - h["pause"]) if self.st(bezug)["rechnen"]["pflichtpause"] else 0
        ende = self.jetzt + h["soll"] - h["roh"] + fehlt if offen and rest else None
        erlaubt, g = self.erlaubt(bezug), self.st(bezug)["grenzen"]
        drin = not erlaubt or any(a <= self.jetzt < b for a, b in erlaubt)
        if ende:
            ende = self._zaehlt_bis(bezug, ende - self.jetzt)
        if (s := h["stufe"]) and s.get("woche"):
            s["woche_ist"] = self._stufe_woche(bezug, s) + h["ist"]
        montag = bezug - timedelta(bezug.weekday())
        woche = self.spanne(montag, montag + timedelta(6))
        ws, wi = sum(t["soll"] for t in woche if t["art"] != "ausgleich"), sum(t["ist"] for t in woche)
        kurz = ("tag", "feiertag", "art", "name", "soll", "ist")
        return {
            "jetzt": self.jetzt,
            "laeuft": {"id": offen["id"], "von": offen["von"], "pause": pause_seit, "zaehlt": drin or not g["rahmen"]["kappen"]} if offen else None,
            "heute": {**h, "rest": rest, "ende": ende, "pause_fehlt": fehlt if ende else 0,
                      "kern": [g["kern"]["von"], g["kern"]["bis"]] if self.kern(bezug) else None,
                      "erlaubt": [g["rahmen"]["von"], g["rahmen"]["bis"]] if erlaubt else None},
            "woche": {"soll": ws, "ist": wi, "rest": max(0, ws - wi), "tage": [{k: t[k] for k in kurz} for t in woche]},
            "feierabend": self._feierabend(bezug, h, offen, pause_seit),
            "konto": {"stand": self.konto(), "ab": self.konto_ab.isoformat() if self.konto_ab else ""},
            "hinweise": self._hinweise(h, offen, pause_seit) + self._grenzhinweise(bezug, h, offen, pause_seit),
            "rueck": bool((r := self.d["rueck"]) and self.jetzt - r["zeit"] < _RUECK),
        }

    def _zaehlt_bis(self, t: date, s: float) -> float | None:
        """Wann ab jetzt s Sekunden vorbei sind. Zählt Zeit außerhalb der erlaubten nicht, beginnt das erst mit ihr und muss bis zu ihrem Ende reichen."""
        if not (self.st(t)["grenzen"]["rahmen"]["kappen"] and (erlaubt := self.erlaubt(t))):
            return self.jetzt + s
        a, b = next(((a, b) for a, b in erlaubt if self.jetzt < b), (0, 0))
        start = max(a, self.jetzt)
        return start + s if b and tag_von(start) <= t + timedelta(a <= self.jetzt) and start + s <= b else None

    def _stufe_woche(self, t: date, s: dict[str, Any]) -> float:
        """Was in dieser Woche und Stufe an den anderen Tagen gearbeitet ist."""
        woche = (t + timedelta(i - t.weekday()) for i in range(7))
        return sum(self.tag(x)["ist"] for x in woche if x != t and s["von"] <= x.isoformat() <= s["bis"])

    def _feierabend(self, t: date, h: dict[str, Any], offen: dict[str, Any] | None, pause_seit: float | None) -> dict[str, Any] | None:
        """Wann man frühestens gehen kann und spätestens gehen muss. Wer noch nicht da ist, sieht es für den Fall, dass es jetzt losgeht.

        fest: Die Uhrzeit steht, auch wenn gerade Pause ist. fehlt: Pflichtpause, die bis dahin noch zu machen ist und schon mitzählt.
        """
        if offen and self.jetzt - offen["von"] > _VERGESSEN:
            return None
        rest = h["soll"] - h["ist"]
        if not offen and (h["soll"] <= 0 or rest < 60):
            return None
        pause = h["pause"] + (self.jetzt - h["zeiten"][-1]["bis"] if not offen and h["zeiten"] else 0)

        def wann(ziel: float, grund: str) -> dict[str, Any] | None:
            """Wann das Ziel an gezählter Arbeit erreicht ist."""
            if h["ist"] >= ziel:
                return {"zeit": self.jetzt, "fest": False, "fehlt": 0, "grund": grund, "erreicht": True}
            fehlt = max(0, pflichtpause(ziel) - pause) if self.st(t)["rechnen"]["pflichtpause"] else 0
            z = self._zaehlt_bis(t, max(0, ziel - h["roh"]) + fehlt)
            return {"zeit": z, "fest": False, "fehlt": fehlt, "grund": grund, "erreicht": False} if z else None

        kann = wann(h["soll"], "Dann ist dein Soll geschafft") if h["soll"] else None
        if (k := self.kern(t)) and kann and kann["zeit"] < k[1]:
            kann = {"zeit": k[1], "fest": True, "fehlt": 0, "grund": "Dann endet die Kernarbeitszeit", "erreicht": False}

        muss = []
        if s := h["stufe"]:
            muss.append(wann(s["min"] * 60, f"Wiedereingliederung: höchstens {dauer(s['min'] * 60)} Std. am Tag"))
            if s.get("woche"):
                uebrig = max(0, s["woche"] * 60 - self._stufe_woche(t, s))
                muss.append(wann(uebrig, f"Wiedereingliederung: höchstens {dauer(s['woche'] * 60)} Std. in der Woche"))
        if hoechst := self.st(t)["grenzen"]["hoechst"] * 60:
            muss.append(wann(hoechst, f"Höchstens {dauer(hoechst)} Std. am Tag"))
        if erlaubt := self.erlaubt(t):
            schluss = next((b for _, b in erlaubt if self.jetzt < b), 0)
            drin = any(a <= self.jetzt < b for a, b in erlaubt)
            # Nach dem letzten Ende heute beginnt erst morgen wieder erlaubte Zeit
            vorbei = not drin and not any(self.jetzt < a and tag_von(a) == t for a, _ in erlaubt)
            grund = "Außerhalb der erlaubten Arbeitszeit" if vorbei else "Dann endet die erlaubte Arbeitszeit"
            muss.append({"zeit": self.jetzt if vorbei else schluss, "fest": True, "fehlt": 0, "grund": grund, "erreicht": vorbei})
        erst = min((m for m in muss if m), key=lambda m: m["zeit"], default=None)

        # Länger als sechs Stunden am Stück geht nicht ohne Pause von mindestens 15 Minuten
        am_stueck, vorher = 0.0, None
        for z in h["zeiten"]:
            ab = z["von"]
            if vorher is not None and ab - vorher >= 900:
                am_stueck = 0
            for a, b in z["pausen"]:
                am_stueck += a - ab
                ab = b or self.jetzt
                if ab - a >= 900:
                    am_stueck = 0
            vorher = z["bis"] or self.jetzt
            am_stueck += vorher - ab
        bis = self.jetzt + max(0, 6 * STD - am_stueck)
        ziel = max((x["zeit"] for x in (kann, erst) if x), default=0) if not (kann and erst) else min(kann["zeit"], erst["zeit"])
        return {"da": bool(offen), "kann": kann, "muss": erst, "pause_bis": bis if not pause_seit and bis < ziel - 60 else None}

    def _hinweise(self, h: dict[str, Any], offen: dict[str, Any] | None, pause: float | None) -> list[str]:
        if offen and self.jetzt - offen["von"] > _VERGESSEN:
            return ["Du bist seit über 14 Stunden eingestempelt. Hast du das Ausstempeln vergessen? Stemple aus und berichtige die Zeit unter „Zeiten“."]
        out = []
        if (s := h["stufe"]) and h["ist"] > s["min"] * 60 + 59:
            mehr = dauer(h["ist"] - s["min"] * 60)
            out.append(f"Deine Stufe der Wiedereingliederung sieht {dauer(s['min'] * 60)} Stunden am Tag vor. Du bist {mehr} darüber.")
        if s and s.get("woche") and s["woche_ist"] > s["woche"] * 60 + 59:
            mehr = dauer(s["woche_ist"] - s["woche"] * 60)
            out.append(f"Deine Stufe der Wiedereingliederung sieht höchstens {dauer(s['woche'] * 60)} Stunden in der Woche vor. Du bist {mehr} darüber.")
        if offen and not pause and h["roh"] >= 5.75 * STD and h["pause"] < 1800:
            out.append("Denk an deine Pause: Bei mehr als 6 Stunden Arbeit sind mindestens 30 Minuten vorgeschrieben.")
        return out

    def _grenzhinweise(self, t: date, h: dict[str, Any], offen: dict[str, Any] | None, pause: float | None) -> list[str]:
        out, g, arbeitet = [], self.st(t)["grenzen"], bool(offen and not pause)
        if offen and self.jetzt - offen["von"] > _VERGESSEN:
            return out
        if (k := self.kern(t)) and not offen and k[0] <= self.jetzt < k[1]:
            out.append(f"Gerade ist Kernarbeitszeit, noch bis {_hm(k[1])} Uhr. Du bist nicht eingestempelt.")
        if arbeitet and (erlaubt := self.erlaubt(t)):
            r, bis = g["rahmen"], next((b for a, b in erlaubt if a <= self.jetzt < b), None)
            if bis is None:
                mit = " Das zählt nicht mit." if r["kappen"] else ""
                out.append(f"Du arbeitest außerhalb der erlaubten Arbeitszeit ({r['von']} bis {r['bis']} Uhr).{mit}")
            elif bis - self.jetzt <= 1800:
                out.append(f"Die erlaubte Arbeitszeit endet um {_hm(bis)} Uhr.")
        if hoechst := g["hoechst"] * 60:
            if h["ist"] > hoechst:
                out.append(f"Du bist über der erlaubten Arbeitszeit von {dauer(hoechst)} Stunden am Tag.")
            elif arbeitet and hoechst - h["ist"] <= 1800:
                out.append(f"Gleich erreichst du die erlaubte Arbeitszeit von {dauer(hoechst)} Stunden am Tag.")
        return out

    # ----- Urlaub planen
    def arbeitstag(self, t: date) -> bool:
        """Ob für diesen Tag Urlaub nötig wäre."""
        return self._modell(t) > 0 and not self.arbeitsfrei(t) and self.tage.get(t.isoformat()) != "feiertag"

    def antragstage(self, a: dict[str, Any]) -> list[date]:
        """Die Arbeitstage eines Antrags. Was inzwischen krank oder anders eingetragen ist, zählt nicht."""
        if a["status"] == "genehmigt":
            return [date.fromisoformat(t) for t in a["tage"] if self.tage.get(t) == a["art"]]
        von = date.fromisoformat(a["von"])
        tage = (von + timedelta(i) for i in range((date.fromisoformat(a["bis"]) - von).days + 1))
        return [t for t in tage if self.arbeitstag(t) and t.isoformat() not in self.tage]

    def bilanz(self, jahr: int, s: dict[str, Any]) -> dict[str, Any]:
        """Was vom Urlaub eines Jahres bei diesem Arbeitgeber übrig ist. Resturlaub wird zuerst verbraucht und verfällt am eingestellten Tag."""
        u = s["urlaub"]
        von = max(date(jahr, 1, 1), date.fromisoformat(s["ab"] or "2000-01-01"))
        bis = min(date(jahr, 12, 31), date.fromisoformat(stelle_bis(self.d, s) or "2100-12-31"))
        fest = [t for i, art in self.tage.items() if art == "urlaub" and von <= (t := date.fromisoformat(i)) <= bis and self.arbeitstag(t)]
        offen = {k: [t for t, a in self.plan.items() if a["art"] == "urlaub" and a["status"] == k and von <= t <= bis] for k in STATUS[:2]}
        alle = [*fest, *offen["geplant"], *offen["eingereicht"]]
        # Im Jahr des Wechsels gibt es für jeden vollen Monat ein Zwölftel, halbe Tage werden aufgerundet
        nach = bis + timedelta(1)
        monate = max(0, (nach.year - von.year) * 12 + nach.month - von.month - (nach.day < von.day))
        anspruch = u["jahre"].get(str(jahr), u["tage"] if monate == 12 else int(u["tage"] * monate / 12 + 0.5))
        rest = u["rest"] if jahr == u["ab"] else 0
        if jahr > u["ab"] and jahr > self.heute.year - 5 and u["tage"] and s["ab"] < f"{jahr}":
            davor = self.bilanz(jahr - 1, s)
            # Was schon selbst Resturlaub war, geht nicht noch einmal ins nächste Jahr
            rest = max(0, min(davor["uebrig"], davor["anspruch"]) if u["verfall"] else davor["uebrig"])
        ende = date.fromisoformat(f"{jahr}-{u['verfall']}") if u["verfall"] else None
        offen_rest = max(0, rest - self._tage([t for t in alle if t <= ende])) if ende else 0
        weg = offen_rest if ende and self.heute > ende else 0
        return {"jahr": jahr, "stelle": s["ab"], "eingestellt": bool(u["tage"]), "anteilig": monate != 12 and str(jahr) not in u["jahre"],
                "anspruch": anspruch, "rest": _rund(rest), "genommen": self._tage([t for t in fest if t <= self.heute]),
                "genehmigt": self._tage([t for t in fest if t > self.heute]), **{k: self._tage(x) for k, x in offen.items()},
                "verfallen": _rund(weg), "verfaellt": _rund(offen_rest - weg), "verfall": ende.isoformat() if ende else "",
                "uebrig": _rund(anspruch + rest - weg - self._tage(alle))}  # fmt: skip

    def stellen(self) -> list[dict[str, Any]]:
        """Alle Arbeitgeber mit dem, was die Einstellungen dazu anzeigen."""
        aus = []
        for s in self.d["stellen"]:
            bis = stelle_bis(self.d, s)
            jahr = min(max(self.heute.year, int(s["ab"][:4] or 0)), int(bis[:4] or 9999))
            aus.append({**s, "bis": bis, "jahr": jahr, "bilanz": self.bilanz(jahr, s)})
        return aus

    def planer(self, jahr: int, konto: float | None) -> dict[str, Any]:
        da, heute = [s for s in self.d["stellen"] if s["ab"] <= f"{jahr}-12-31" and (stelle_bis(self.d, s) or "9") >= f"{jahr}"], self.st(self.heute)
        # Zuerst der Arbeitgeber von heute, in einem anderen Jahr der nächste oder letzte
        da = da or [self.st(date(jahr, 12, 31))]
        erster = next((s for s in da if s is heute), da[0] if jahr > self.heute.year else da[-1])
        # Überstunden, die schon für kommende freie Tage gebraucht werden
        fest = sum(self._normal(t) * 60 for i, art in self.tage.items()
                   if art == "ausgleich" and (t := date.fromisoformat(i)) >= self.heute and self.st(t) is heute)  # fmt: skip
        offen = sum(self._normal(t) * 60 for t, a in self.plan.items() if a["art"] == "ausgleich" and t >= self.heute and self.st(t) is heute)
        antraege = []
        for a in self.d["antraege"]:
            if str(jahr) not in (a["von"][:4], a["bis"][:4]):
                continue
            tage = self.antragstage(a)
            x = {k: a[k] for k in ("id", "von", "bis", "art", "status", "am", "notiz")}
            x |= {"n": self._tage(tage), "zeit": sum(self._normal(t) * 60 for t in tage), "stufe": any(self.stufe(t) for t in tage),
                  "termin": bool(a.get("termin"))}
            antraege.append(x)
        heilig = date(jahr, 12, 24)
        u = self.st(heilig)["urlaub"]
        return {
            "jahr": jahr, "bilanz": self.bilanz(jahr, erster), "weitere": [self.bilanz(jahr, s) for s in da if s is not erster],
            "antraege": sorted(antraege, key=lambda a: a["von"]), "vorschlaege": self._vorschlaege(jahr),
            "konto": None if konto is None else {"stand": konto, "fest": fest, "offen": offen, "frei": konto - fest - offen},
            "heilig": {"wahl": u["wahl"].get(str(jahr), ""), "prozent": u["heilig"]} if u["tausch"] and self._voll(heilig) else None,
            "tage": "".join(self._zeichen(date(jahr, 1, 1) + timedelta(i)) for i in range((date(jahr + 1, 1, 1) - date(jahr, 1, 1)).days)),
        }

    def _zeichen(self, t: date) -> str:
        """Ein Tag im Jahreskalender. Ein Punkt ist ein ganz normaler Arbeitstag."""
        if p := self.plan.get(t):
            return "e" if p["status"] == "eingereicht" else "p"
        if (art := self.tage.get(t.isoformat())) in ("urlaub", "krank", "ausgleich") and self.arbeitstag(t):
            return art[0]
        if f := self.feiertag(t):
            return "f" if f["frei"] else "x" if not self.arbeitstag(t) else "h" if "anteil" in f else "g"
        return "." if self.arbeitstag(t) else "x"

    def _vorschlaege(self, jahr: int) -> list[dict[str, Any]]:
        """Wo wenige Urlaubstage viel freie Zeit ergeben: rund um Feiertage."""
        ab = max(self.heute + timedelta(1 + self.st(self.heute)["urlaub"]["vorlauf"]), date(jahr, 1, 1))
        if ab.year > jahr:
            return []
        anfang = ab - timedelta(21)
        frei = {*self.plan, *(date.fromisoformat(i) for i, art in self.tage.items() if art in ("urlaub", "ausgleich"))}
        arbeit = [t for i in range((date(jahr, 12, 31) - anfang).days + 50) if self.arbeitstag(t := anfang + timedelta(i))]
        uebrig: dict[tuple[int, str], float] = {}

        def reicht(nimm: list[date], bis: date) -> bool:
            """Alles bei einem Arbeitgeber und nicht mehr Urlaub, als dort übrig ist."""
            s = self.st(nimm[0])
            ende = stelle_bis(self.d, s)
            if not s["ab"] <= nimm[0].isoformat() or (ende and bis.isoformat() > ende):
                return False
            for j in {t.year for t in nimm} if s["urlaub"]["tage"] else ():
                if (k := (j, s["ab"])) not in uebrig:
                    uebrig[k] = self.bilanz(j, s)["uebrig"]
                if self._tage([t for t in nimm if t.year == j]) > uebrig[k]:
                    return False
            return True

        alle: list[dict[str, Any]] = []
        for i, erster in enumerate(arbeit[:-1]):
            if erster < ab or erster.year != jahr or not i:
                continue
            for n in range(1, _GRUPPEN[-1][1] + 1):
                # Nicht, was schon geplant ist, und in der Wiedereingliederung gibt es keinen Urlaub
                if i + n >= len(arbeit) or (t := arbeit[i + n - 1]) in frei or self.stufe(t):
                    break
                nimm = arbeit[i : i + n]
                von, bis = arbeit[i - 1] + timedelta(1), arbeit[i + n] - timedelta(1)
                lang = (bis - von).days + 1
                kostet = self._tage(nimm)
                if lang < n + 3:
                    continue
                namen = [name for k in range(lang) if (name := self.arbeitsfrei(t := von + timedelta(k))) and self._voll(t)]
                if namen and reicht(nimm, bis):
                    alle.append({"von": von.isoformat(), "bis": bis.isoformat(), "ab": nimm[0].isoformat(), "ende": nimm[-1].isoformat(),
                                 "n": kostet, "lang": lang, "namen": namen, "zeit": sum(self._modell(t) for t in nimm) * 60})  # fmt: skip
        aus = []
        for klein, gross in ((a - 1, b) for a, b in _GRUPPEN):
            gut: list[dict[str, Any]] = []
            for v in sorted((v for v in alle if klein < v["n"] <= gross), key=lambda v: (-v["lang"] / v["n"], -v["lang"], v["von"])):
                if len(gut) < 6 and all(v["bis"] < g["von"] or g["bis"] < v["von"] for g in gut):
                    gut.append(v)
            aus += sorted(gut, key=lambda v: v["von"])
        return aus

    def monat(self, m: str) -> dict[str, Any]:
        von, bis = monat_grenzen(m)
        tage = self.spanne(von, bis)
        return {"monat": m, "tage": tage, **summen(tage)}


def summen(tage: list[dict[str, Any]]) -> dict[str, Any]:
    return {k: sum(t[k] or 0 for t in tage) for k in ("soll", "ist", "pause", "abzug", "diff")}


def monat_grenzen(m: Any) -> tuple[date, date]:
    try:
        von = date.fromisoformat(f"{m}-01")
    except ValueError:
        raise ValueError("Diesen Monat gibt es nicht.") from None
    if not 2000 <= von.year <= 2100:
        raise ValueError("Diesen Monat gibt es nicht.")
    return von, (von + timedelta(32)).replace(day=1) - timedelta(1)


# ----- Stundenzettel
def _fuer_zettel(r: Rechner, von: date, bis: date) -> list[dict[str, Any]]:
    """Ein Soll steht nur da, wo auch abgerechnet wird. So geht die Summe auf."""
    r.mit_heute = True
    return [t if t["diff"] is not None else {**t, "soll": 0} for t in r.spanne(von, bis)]


def _de(t: date | str) -> str:
    return (date.fromisoformat(t) if isinstance(t, str) else t).strftime("%d.%m.%Y")


def zeitraum(von: date, bis: date) -> str:
    return f"{_MONATE[von.month - 1]} {von.year}" if (von, bis) == monat_grenzen(f"{von:%Y-%m}") else f"{_de(von)} bis {_de(bis)}"


def _bemerkung(t: dict[str, Any], z: dict[str, Any] | None, erste: bool) -> str:
    teile = []
    if erste:
        halb = f"{f['name']}, zählt zu {f['anteil']} %" if (f := t["feiertag"]) and "anteil" in f else ""
        teile = [t["name"], halb, f"Wiedereingliederung Stufe {t['stufe']['nr']}" if t["stufe"] and (t["soll"] or t["ist"]) else "",
                 f"{dauer(t['abzug'])} Pflichtpause abgezogen" if t["abzug"] >= 60 else "",
                 f"{dauer(t['ausserhalb'])} außerhalb der erlaubten Arbeitszeit, zählt nicht" if t["gekappt"] else ""]  # fmt: skip
    return ", ".join(x for x in [*teile, z["notiz"] if z else "", "läuft noch" if z and z["bis"] is None else ""] if x)


def als_csv(r: Rechner, von: date, bis: date) -> bytes:
    """Für Excel: Semikolon, Komma bei Zahlen, mit Kennung für Umlaute."""
    f = StringIO()
    w = csv.writer(f, delimiter=";", lineterminator="\r\n")
    w.writerow(["Datum", "Tag", "Kommen", "Gehen", "Pause (Min.)", "Arbeitszeit (Std.)", "Soll (Std.)", "Differenz (Std.)", "Bemerkung"])

    def std(s: float | None) -> str:
        return "" if s is None else f"{s / STD:.2f}".replace(".", ",")

    for t in _fuer_zettel(r, von, bis):
        for i, z in enumerate(t["zeiten"] or [None]):
            text = _bemerkung(t, z, not i)
            w.writerow([_de(t["tag"]), _WOCHE[date.fromisoformat(t["tag"]).weekday()], _hm(z["von"]) if z else "", _hm(z["bis"]) if z and z["bis"] else "",
                        *([t["pause"] // 60, std(t["ist"]), std(t["soll"]), std(t["diff"])] if not i else [""] * 4),
                        "'" + text if text[:1] in tuple("=+-@") else text])  # fmt: skip
    return ("\ufeff" + f.getvalue()).encode()


_SPALTEN = (("Datum", 66), ("Kommen", 50), ("Gehen", 46), ("Pause", 42), ("Arbeitszeit", 58), ("Soll", 42), ("+/-", 46), ("Bemerkung", 165))
_LINKS, _UNTEN = 40, HOCH - 42


def als_pdf(r: Rechner, von: date, bis: date, name: str) -> bytes:
    d, tage = r.st(bis), _fuer_zettel(r, von, bis)
    pdf = Pdf(f"Arbeitszeitnachweis {zeitraum(von, bis)}")
    voll = BREIT - 2 * _LINKS
    wer = d["person"]["name"] or name
    a = d["arbeitgeber"]

    def zellen(y: float, werte: list[str], fett: bool = False) -> None:
        x = _LINKS
        for i, ((_, b), w) in enumerate(zip(_SPALTEN, werte, strict=True)):
            pdf.text(x + b - 6 - breite(w, 9, fett) if 3 <= i <= 6 else x + 4, y, w, 9, fett=fett)
            x += b

    def kopf() -> float:
        pdf.seite()
        pdf.text(_LINKS, 56, "Arbeitszeitnachweis", 18, fett=True)
        pdf.text(_LINKS, 74, zeitraum(von, bis), 11, grau=0.3)
        y = 96.0
        if len(pdf.seiten) == 1:
            links = [wer, f"Personalnummer: {d['person']['nummer']}" if d["person"]["nummer"] else ""]
            rechts = [a["firma"], a["abteilung"], a["strasse"], a["ort"], f"Ansprechpartner: {a['ansprechpartner']}" if a["ansprechpartner"] else ""]
            hoch = []
            for x, titel, zeilen in ((_LINKS, "Beschäftigt", links), (_LINKS + voll / 2, "Arbeitgeber", rechts)):
                if not any(zeilen):
                    continue
                pdf.text(x, y, titel, 8, grau=0.4)
                texte = [u for z in zeilen if z for u in umbrechen(z, voll / 2 - 10, 10)]
                for i, z in enumerate(texte):
                    pdf.text(x, y + 14 + 13 * i, z, 10, fett=not i)
                hoch.append(len(texte))
            y += 14 + 13 * max(hoch, default=0) + 8
        else:
            pdf.text(_LINKS, y - 6, wer, 9)
            y += 6
        pdf.flaeche(_LINKS, y, voll, 18, 0.88)
        zellen(y + 12.5, [s for s, _ in _SPALTEN], True)
        return y + 18

    y = kopf()
    for t in tage:
        tag = date.fromisoformat(t["tag"])
        for i, z in enumerate(t["zeiten"] or [None]):
            text = umbrechen(_bemerkung(t, z, not i), _SPALTEN[-1][1] - 8, 8)
            h = max(15.0, 5 + 10 * len(text))
            if y + h > _UNTEN:
                y = kopf()
            if tag.weekday() > 4 or t["art"]:
                pdf.flaeche(_LINKS, y, voll, h, 0.95)
            pdf.flaeche(_LINKS, y + h, voll, 0.4, 0.75)
            zahlen = [dauer(t["pause"]) if t["pause"] >= 60 else "", dauer(t["ist"]) if t["zeiten"] else "", dauer(t["soll"]) if t["soll"] else "",
                      dauer(t["diff"], True) if t["diff"] is not None and (t["diff"] or t["zeiten"]) else ""]  # fmt: skip
            zellen(y + 11, [f"{_WOCHE[tag.weekday()]} {tag:%d.%m.%y}" if not i else "", _hm(z["von"]) if z else "", _hm(z["bis"]) if z and z["bis"] else "",
                              *(zahlen if not i else [""] * 4), ""])  # fmt: skip
            for n, teil in enumerate(text):
                pdf.text(BREIT - _LINKS - _SPALTEN[-1][1] + 4, y + 11 + 10 * n, teil, 8)
            y += h
    if y + 100 > _UNTEN:
        y = kopf()
    s = summen(tage)
    pdf.flaeche(_LINKS, y, voll, 20, 0.88)
    zellen(y + 13.5, ["Summe", "", "", dauer(s["pause"]), dauer(s["ist"]), dauer(s["soll"]), dauer(s["diff"], True), ""], True)
    y += 34
    frei = []
    for k in ("urlaub", "krank"):
        if n := _rund(sum(r.gewicht(date.fromisoformat(t["tag"])) if k == "urlaub" else 1 for t in tage if t["art"] == k)):
            frei.append(f"{str(n).replace('.', ',')} {'Tag' if n == 1 else 'Tage'} {ARTEN[k]}")
    pdf.text(_LINKS, y, "Angaben in Stunden:Minuten. Die Pause ist schon abgezogen." + (" Im Zeitraum: " + ", ".join(frei) + "." if frei else ""), 8, grau=0.3)
    for i, text in enumerate(("Datum, Unterschrift Beschäftigt", "Datum, Unterschrift Arbeitgeber")):
        x = _LINKS + i * (voll / 2 + 10)
        pdf.flaeche(x, y + 52, voll / 2 - 10, 0.6, 0.2)
        pdf.text(x, y + 63, text, 8, grau=0.3)
    for i in range(len(pdf.seiten)):
        fuss = f"Erstellt am {_de(r.heute)} mit KiraPortal"
        pdf.seiten.append(pdf.seiten.pop(0))  # text() schreibt immer auf die letzte Seite
        pdf.text(_LINKS, HOCH - 28, fuss, 7.5, grau=0.4)
        nr = f"Seite {i + 1} von {len(pdf.seiten)}"
        pdf.text(BREIT - _LINKS - breite(nr, 7.5), HOCH - 28, nr, 7.5, grau=0.4)
    return pdf.fertig()


# ----- Speichern und Befehle
class Arbeitszeit:
    def __init__(self, hass: HomeAssistant, kalender: Callable[[list[str]], Awaitable[list[dict[str, Any]]]]) -> None:
        self._kalender = kalender  # welche Kalender jemand wählen darf
        self.termine = Termine(hass, self)
        self._store: Store[dict[str, Any]] = Store(hass, 1, "kiraportal.arbeitszeit", private=True, atomic_writes=True)
        self._alle: dict[str, dict[str, Any]] = {}
        self._schloss = asyncio.Lock()

    async def laden(self) -> None:
        self._alle = await self._store.async_load() or {}

    def alle_ids(self) -> list[str]:
        return list(self._alle)

    def daten(self, i: str) -> dict[str, Any]:
        return self._von([i])[1]

    async def merken(self, i: str, tun: Callable[[dict[str, Any]], None]) -> None:
        """Was der Abgleich mit dem Kalender ergeben hat. Gespeichert wird nur, wenn sich etwas ändert."""
        async with self._schloss:
            if i not in self._alle:
                return
            vorher, d = self.daten(i), self.daten(i)
            tun(d)
            if d != vorher:
                alle = {**self._alle, i: d}
                await self._store.async_save(alle)
                self._alle = alle

    def _von(self, ids: list[str]) -> tuple[str, dict[str, Any]]:
        """Bei zusammengefassten Benutzern gilt, wer schon Zeiten hat, zuerst der Login, der bleibt."""
        i = next((i for i in ids if i in self._alle), ids[0])
        alt = self._alle.get(i, {})
        d = {k: deepcopy(alt.get(k, v)) for k, v in VORGABE.items()}
        if "stellen" not in alt:  # bis 0.47 gab es nur einen Arbeitgeber
            d["stellen"] = [deepcopy({k: alt.get(k, v) for k, v in STELLE.items()})]
        for s in d["stellen"]:
            u = {**STELLE["urlaub"], **s["urlaub"]}
            if u.pop("heiligabend", False):
                u["heilig"] = 0
            s["urlaub"] = deepcopy(u)
        return i, d

    async def _antwort(self, i: str, ids: list[str], d: dict[str, Any], monat: str | None = None, jahr: int | None = None) -> dict[str, Any]:
        r = Rechner(d, dt_util.utcnow().timestamp())
        da = r.st(r.heute)
        einst = {k: d[k] for k in ("modelle", "stufen")} | {k: da[k] for k in ("person", "arbeitgeber", "rechnen", "grenzen", "urlaub")}
        s = r.stand()
        k, liste = d["kalender"], await self._kalender(ids)
        namen, schon = {x["id"]: x["name"] for x in self.termine.liste()}, {"", *(x["id"] for x in liste)}
        liste += [{"id": x, "name": namen.get(x, x), "schreiben": x == k["ziel"]} for x in dict.fromkeys([k["ziel"], *k["lesen"]]) if x not in schon]
        kalender = {n: k[n] for n in ("ziel", "lesen", "worte")} | {"liste": liste, **self.termine.stand.get(i, {"fehler": "", "zuletzt": None})}
        return {**s, "kalender": kalender, "stelle": da["ab"], "stellen": r.stellen(), "planer": r.planer(jahr or r.heute.year, s["konto"]["stand"]),
                "monat": r.monat(monat or f"{r.heute:%Y-%m}"), "einst": einst}

    async def stand(self, ids: list[str]) -> dict[str, Any]:
        i, d = self._von(ids)
        return await self._antwort(i, ids, d)

    def kurz(self, ids: list[str]) -> dict[str, Any]:
        s = Rechner(self._von(ids)[1], dt_util.utcnow().timestamp()).stand()
        return {"an": bool(s["laeuft"]), "pause": bool(s["laeuft"] and s["laeuft"]["pause"]), "ist": s["heute"]["ist"], "rest": s["heute"]["rest"],
                "feiertag": s["heute"]["feiertag"]}

    def datei(self, ids: list[str], von: Any, bis: Any, art: str, name: str) -> tuple[bytes, str]:
        try:
            a, b = date.fromisoformat(_datum(von)), date.fromisoformat(_datum(bis))
        except vol.Invalid as err:
            raise ValueError(err.msg) from None
        if not 0 <= (b - a).days < _TAGE_MAX:
            raise ValueError("Der Zeitraum muss zwischen einem Tag und einem Jahr liegen.")
        r = Rechner(self._von(ids)[1], dt_util.utcnow().timestamp())
        if r.st(a) is not r.st(b):  # der neue Arbeitgeber soll die Zeiten beim alten nicht sehen
            raise ValueError(f"Am {_de(r.st(b)['ab'])} wechselt dein Arbeitgeber. Bitte für jeden einen eigenen Zeitraum wählen.")
        datei = f"Arbeitszeit_{a:%Y-%m}" if (a, b) == monat_grenzen(f"{a:%Y-%m}") else f"Arbeitszeit_{a}_bis_{b}"
        return als_pdf(r, a, b, name) if art == "pdf" else als_csv(r, a, b), f"{datei}.{art}"

    async def vergessen(self, user: str) -> None:
        """Zu einem gelöschten Benutzer nichts aufheben."""
        async with self._schloss:
            if self._alle.pop(user, None):
                await self._store.async_save(self._alle)

    async def befehl(self, b: Any, ids: list[str]) -> dict[str, Any]:
        if not isinstance(b, dict) or not (tun := getattr(self, f"_b_{b.get('aktion')}", None)):
            raise ValueError("Anfrage abgelehnt")
        monat = b.get("monat")
        if monat is not None:
            monat_grenzen(monat)
        jahr = b.get("jahr")
        if jahr is not None and (type(jahr) is not int or abs(jahr - dt_util.now().year) > 5):
            raise ValueError("Dieses Jahr lässt sich nicht planen.")
        if b["aktion"] == "kalender":
            b = {**b, "darf": await self._kalender(ids)}
        async with self._schloss:
            i, d = self._von(ids)
            if tun(d, b) is not False:
                alle = {**self._alle, i: d}
                await self._store.async_save(alle)
                self._alle = alle
        if b["aktion"] in ("antrag", "antrag_status", "antrag_weg", "kalender", "abgleichen"):
            await self.termine.gleich(i)
            d = self.daten(i) if i in self._alle else d
        return await self._antwort(i, ids, d, monat, jahr)

    def _b_monat(self, d: dict[str, Any], b: dict[str, Any]) -> bool:
        return False

    def _b_abgleichen(self, d: dict[str, Any], b: dict[str, Any]) -> bool:
        return False

    def _b_kalender(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        """Aus welchen Kalendern gelesen und in welchen geschrieben wird. Nur was jemand sehen darf oder schon gewählt ist."""
        neu, k = _pruefen(_KALENDER, b.get("kalender")), d["kalender"]
        lesen, schreiben = {x["id"] for x in b["darf"]} | {*k["lesen"]}, {x["id"] for x in b["darf"] if x["schreiben"]} | {"", k["ziel"]}
        if not {*neu["lesen"]} <= lesen or neu["ziel"] not in schreiben:
            raise ValueError("Diesen Kalender kannst du nicht wählen.")
        k |= neu
        k["tage"] = {t: e for t, e in k["tage"].items() if e["k"] in k["lesen"]}

    # Stempeln. Jeder Stempel merkt sich den Eintrag davor, damit er sich zurücknehmen lässt
    def _stempel(self, d: dict[str, Any], laeuft: bool) -> tuple[dict[str, Any] | None, int]:
        t = int(dt_util.utcnow().timestamp())
        z = next((z for z in d["zeiten"] if z["bis"] is None), None)
        if laeuft and not z:
            raise ValueError("Du bist nicht eingestempelt.")
        if not laeuft and z:
            raise ValueError("Du bist schon eingestempelt.")
        d["rueck"] = {"zeit": t, "id": z["id"] if z else "", "vorher": deepcopy(z)}
        return z, t - t % 60

    def _b_kommen(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        _, t = self._stempel(d, False)
        t = max([t, *(z["bis"] for z in d["zeiten"] if z["bis"] <= t + 60)])
        d["zeiten"].append({"id": (i := secrets.token_hex(6)), "von": t, "bis": None, "pausen": [], "notiz": ""})
        d["rueck"]["id"] = i

    def _b_pause(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        z, t = self._stempel(d, True)
        if z["pausen"] and z["pausen"][-1][1] is None:
            raise ValueError("Deine Pause läuft schon.")
        z["pausen"].append([max(t, z["von"], z["pausen"][-1][1] if z["pausen"] else 0), None])

    def _b_weiter(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        z, t = self._stempel(d, True)
        if not z["pausen"] or z["pausen"][-1][1] is not None:
            raise ValueError("Du hast gerade keine Pause.")
        self._pause_zu(z, t)

    @staticmethod
    def _pause_zu(z: dict[str, Any], t: int) -> None:
        if z["pausen"] and z["pausen"][-1][1] is None:
            if t > z["pausen"][-1][0]:
                z["pausen"][-1][1] = t
            else:  # keine volle Minute
                z["pausen"].pop()

    def _b_gehen(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        z, t = self._stempel(d, True)
        self._pause_zu(z, t)
        if t > z["von"]:
            z["bis"] = t
        else:
            d["zeiten"].remove(z)

    def _b_rueckgaengig(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        r = d["rueck"]
        if not r or dt_util.utcnow().timestamp() - r["zeit"] >= _RUECK:
            raise ValueError("Das lässt sich nicht mehr zurücknehmen. Berichtige es unter „Zeiten“.")
        d["zeiten"] = [z for z in d["zeiten"] if z["id"] != r["id"]] + ([r["vorher"]] if r["vorher"] else [])
        d["rueck"] = None

    # Nachtragen und berichtigen
    def _b_eintrag(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        """Datum und Uhrzeiten wie eingetippt. Was vor dem Kommen liegt, gehört zum nächsten Tag."""
        i, notiz, roh = b.get("id") or "", _pruefen(vol.Schema(_text(200)), b.get("notiz", "")), b.get("pausen", [])
        if not isinstance(roh, list) or len(roh) > 12 or not all(isinstance(p, list) and len(p) == 2 for p in roh):
            raise ValueError("Da stimmt eine Angabe nicht.")
        alt = next((z for z in d["zeiten"] if z["id"] == i), None)
        if i and not alt:
            raise ValueError("Diesen Eintrag gibt es nicht mehr.")
        tag, zone = date.fromisoformat(_pruefen(vol.Schema(_datum), b.get("datum"))), dt_util.get_default_time_zone()

        def wann(u: Any, nach: int | None = None) -> int:
            z, t = _uhr(u), tag
            s = int(datetime.combine(t, z, zone).timestamp())
            return s if nach is None or s >= nach else int(datetime.combine(t + timedelta(1), z, zone).timestamp())

        jetzt = int(dt_util.utcnow().timestamp())
        von = wann(b.get("von"))
        laeuft = bool(alt and alt["bis"] is None and not b.get("bis"))
        bis = None if laeuft else wann(b.get("bis"), von)
        if von > jetzt or (bis or 0) > jetzt + 60:
            raise ValueError("Die Zeit liegt in der Zukunft.")
        if bis is not None and bis <= von:
            raise ValueError("Das Gehen muss nach dem Kommen liegen.")
        ende, pausen = bis or jetzt, []
        for n, (a, e) in enumerate(roh):
            pa = wann(a, von)
            offen = laeuft and not e and n == len(roh) - 1
            pausen.append([pa, None if offen else wann(e, pa)])
        pausen.sort(key=lambda p: p[0])
        grenze = von
        for pa, pe in pausen:
            if pa < grenze or pa > ende or (pe is not None and not pa < pe <= ende):
                raise ValueError("Die Pausen müssen zwischen Kommen und Gehen liegen und dürfen sich nicht überschneiden.")
            grenze = pe or ende
        for z in d["zeiten"]:
            if z["id"] != i and von < (z["bis"] or jetzt) and z["von"] < ende:
                raise ValueError(f"Das überschneidet sich mit dem Eintrag vom {_de(tag_von(z['von']))}, {_hm(z['von'])} Uhr.")
        neu = {"id": i or secrets.token_hex(6), "von": von, "bis": bis, "pausen": pausen, "notiz": notiz}
        d["zeiten"] = sorted([*(z for z in d["zeiten"] if z["id"] != i), neu], key=lambda z: z["von"])
        d["rueck"] = None

    def _b_eintrag_weg(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        rest = [z for z in d["zeiten"] if z["id"] != b.get("id")]
        if len(rest) == len(d["zeiten"]):
            raise ValueError("Diesen Eintrag gibt es nicht mehr.")
        d["zeiten"], d["rueck"] = rest, None

    def _b_tage(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        """Urlaub, krank und so weiter. Über mehrere Tage nur da, wo auch gearbeitet würde."""
        von, bis = (date.fromisoformat(_pruefen(vol.Schema(_datum), b.get(k))) for k in ("von", "bis"))
        art = b.get("art")
        if art not in ("", "kalender", *ARTEN):  # kalender: wieder so, wie es dort steht
            raise ValueError("Anfrage abgelehnt")
        if not 0 <= (bis - von).days < _TAGE_MAX:
            raise ValueError("Das Ende muss nach dem Anfang liegen, höchstens ein Jahr später.")
        tage = [von + timedelta(i) for i in range((bis - von).days + 1)]
        k = d["kalender"]
        if art in ARTEN:
            r = Rechner({**d, "tage": {}, "kalender": {**k, "tage": {}}}, dt_util.utcnow().timestamp())
            if len(tage) > 1 and not (tage := [t for t in tage if r.soll(t)]):
                raise ValueError("In diesem Zeitraum hast du keinen Arbeitstag.")
        for t in tage:
            d["tage"].pop(t.isoformat(), None)
            if art in ARTEN:
                d["tage"][t.isoformat()] = art
        namen = {t.isoformat() for t in tage}
        k["nicht"] = sorted({*k["nicht"]} - namen | (namen & k["tage"].keys() if art != "kalender" else set()))

    # Urlaub planen. Erst was genehmigt ist, steht als freier Tag in den Zeiten
    @staticmethod
    def _austragen(d: dict[str, Any], a: dict[str, Any]) -> None:
        for t in a["tage"]:
            if d["tage"].get(t) == a["art"]:
                del d["tage"][t]
        a["tage"] = []

    def _eintragen(self, d: dict[str, Any], a: dict[str, Any]) -> None:
        jetzt = dt_util.utcnow().timestamp()
        # Steht der Urlaub schon von Hand im Kalender, lässt er sich trotzdem beantragen
        tage = Rechner({**d, "antraege": [], "kalender": {**d["kalender"], "tage": {}}}, jetzt).antragstage({**a, "status": "geplant"})
        if a["status"] == "abgelehnt":
            return
        if stelle_am(d, a["von"]) is not stelle_am(d, a["bis"]):
            raise ValueError("In dieser Zeit wechselst du den Arbeitgeber. Bitte für jeden einen eigenen Antrag anlegen.")
        if not tage:
            raise ValueError("In diesem Zeitraum hast du keinen Arbeitstag, oder er ist schon eingetragen.")
        for x in d["antraege"]:
            if x["id"] != a["id"] and x["status"] != "abgelehnt" and x["von"] <= a["bis"] and a["von"] <= x["bis"]:
                raise ValueError(f"Das überschneidet sich mit dem Antrag vom {_de(x['von'])} bis {_de(x['bis'])}.")
        if a["status"] == "genehmigt":
            a["tage"] = [t.isoformat() for t in tage]
            d["tage"] |= dict.fromkeys(a["tage"], a["art"])

    @staticmethod
    def _antrag(d: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
        if not (a := next((a for a in d["antraege"] if a["id"] == b.get("id")), None)):
            raise ValueError("Diesen Antrag gibt es nicht mehr.")
        return a

    def _b_planer(self, d: dict[str, Any], b: dict[str, Any]) -> bool:
        return False

    def _b_antrag(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        neu = _pruefen(_ANTRAG, b.get("antrag"))
        if not 0 <= (date.fromisoformat(neu["bis"]) - date.fromisoformat(neu["von"])).days < _TAGE_MAX:
            raise ValueError("Das Ende muss nach dem Anfang liegen, höchstens ein Jahr später.")
        if b.get("id"):
            a = self._antrag(d, b)
            self._austragen(d, a)
        elif len(d["antraege"]) >= 500:
            raise ValueError("Das sind zu viele Anträge. Lösch bitte alte.")
        else:
            a = {"id": secrets.token_hex(6), "status": "", "tage": []}
            d["antraege"].append(a)
        am = a["am"] if a["status"] == neu["status"] else dt_util.now().date().isoformat()
        a |= neu | {"am": am}
        self._eintragen(d, a)

    def _b_antrag_status(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        a = self._antrag(d, b)
        if b.get("status") not in STATUS:
            raise ValueError("Anfrage abgelehnt")
        self._austragen(d, a)
        a |= {"status": b["status"], "am": dt_util.now().date().isoformat()}
        self._eintragen(d, a)

    def _b_antrag_weg(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        a = self._antrag(d, b)
        self._austragen(d, a)
        d["antraege"].remove(a)
        if a.get("termin"):
            d["kalender"]["weg"].append({"id": a["id"], "termin": a["termin"]})

    def _b_heilig(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        """Welcher der beiden Tage in diesem Jahr gearbeitet wird. Der andere ist dann frei."""
        wahl, jahr = b.get("wahl"), b.get("jahr")
        if wahl not in ("", "24", "31") or not jahr:
            raise ValueError("Anfrage abgelehnt")
        w = stelle_am(d, f"{jahr}-12-24")["urlaub"]["wahl"]
        w.pop(str(jahr), None)
        if wahl:
            w[str(jahr)] = wahl

    # Arbeitgeber wechseln
    @staticmethod
    def _stelle(d: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
        """Für welchen Arbeitgeber eine Einstellung gilt. Ohne Angabe für den von heute."""
        if (ab := b.get("stelle")) is None:
            return stelle_am(d, dt_util.now().date().isoformat())
        if not (s := next((s for s in d["stellen"] if s["ab"] == ab), None)):
            raise ValueError("Diesen Arbeitgeber gibt es nicht mehr.")
        return s

    @staticmethod
    def _stellen_pruefen(d: dict[str, Any]) -> None:
        for s, danach in zip(d["stellen"], [*d["stellen"][1:], None], strict=True):
            if s["ende"] and s["ende"] < s["ab"]:
                raise ValueError("Der letzte Tag liegt vor dem ersten.")
            if danach and (danach["ab"] <= s["ab"] or s["ende"] >= danach["ab"]):
                raise ValueError("Der neue Arbeitgeber muss nach dem letzten Tag beim vorigen beginnen.")
        for a in d["antraege"]:
            if a["status"] != "abgelehnt" and stelle_am(d, a["von"]) is not stelle_am(d, a["bis"]):
                raise ValueError(f"Der Antrag vom {_de(a['von'])} bis {_de(a['bis'])} geht über den Wechsel. Bitte ändere ihn zuerst.")

    def _b_stelle_neu(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        """Ein neuer Arbeitgeber. Pausen, Feiertage und Zeiten werden übernommen, Urlaub und Überstunden beginnen neu."""
        ab, ende, firma = _pruefen(vol.Schema(_datum), b.get("ab")), b.get("ende") or "", _pruefen(vol.Schema(_text(120)), b.get("firma", ""))
        if len(d["stellen"]) >= 30:
            raise ValueError("Das sind zu viele Arbeitgeber.")
        alt = d["stellen"][-1]
        alt["ende"] = _pruefen(vol.Schema(_datum), ende) if ende else alt["ende"]
        neu = deepcopy({**STELLE, "ab": ab, "grenzen": alt["grenzen"]})
        neu["person"]["name"], neu["arbeitgeber"]["firma"] = alt["person"]["name"], firma
        neu["rechnen"] |= {k: alt["rechnen"][k] for k in ("pflichtpause", "land")} | {"land2": alt["rechnen"].get("land2", "")}
        neu["urlaub"] |= {"ab": int(ab[:4]), "verfall": alt["urlaub"]["verfall"], "vorlauf": alt["urlaub"]["vorlauf"]}
        d["stellen"].append(neu)
        self._stellen_pruefen(d)
        if not any(m["ab"] == ab for m in d["modelle"]):  # damit sich die Stunden für jeden getrennt ändern lassen
            m = [m for m in d["modelle"] if m["ab"] <= ab][-1]
            d["modelle"] = sorted([*d["modelle"], {**deepcopy(m), "ab": ab}], key=lambda x: x["ab"])

    def _eigene_modelle(self, d: dict[str, Any], s: dict[str, Any]) -> list[dict[str, Any]]:
        danach = next((x["ab"] for x in d["stellen"] if x["ab"] > s["ab"]), "9")
        return [m for m in d["modelle"] if s["ab"] <= m["ab"] < danach]

    def _b_stelle_daten(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        s = self._stelle(d, b)
        eigene, ab = self._eigene_modelle(d, s), _pruefen(vol.Schema(_datum), b.get("ab")) if s["ab"] else ""
        s["ende"] = _pruefen(vol.Schema(_datum), b["ende"]) if b.get("ende") else ""
        if ab != s["ab"]:
            # Die Arbeitszeit vom neuen Anfang gilt ab dann, was davor läge, entfällt
            erstes = [m for m in eigene if m["ab"] <= max(ab, s["ab"])][-1]
            andere = [m for m in d["modelle"] if m not in eigene]
            d["modelle"] = sorted([*andere, {**erstes, "ab": ab}, *(m for m in eigene if m["ab"] > max(ab, s["ab"]))], key=lambda x: x["ab"])
            if s["urlaub"]["ab"] == int(s["ab"][:4]):
                s["urlaub"]["ab"] = int(ab[:4])
            s["ab"] = ab
        self._stellen_pruefen(d)

    def _b_stelle_weg(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        s = self._stelle(d, b)
        if not s["ab"]:
            raise ValueError("Der erste Arbeitgeber lässt sich nicht löschen, nur ändern.")
        weg = self._eigene_modelle(d, s)
        d["modelle"] = [m for m in d["modelle"] if m not in weg]
        davor = d["stellen"][d["stellen"].index(s) - 1]
        d["stellen"].remove(s)
        davor["ende"] = ""
        self._stellen_pruefen(d)

    # Einstellungen, jede für einen Arbeitgeber
    def _b_urlaub(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        s = self._stelle(d, b)
        s["urlaub"] = _pruefen(_URLAUB, b.get("urlaub")) | {"wahl": s["urlaub"]["wahl"]}

    def _b_modell(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        """Ein neues Modell gilt ab seinem Datum. Was davor war, bleibt, wie es gerechnet wurde. Ohne Datum gilt es für alles."""
        m, s = _pruefen(_MODELL, b.get("modell")), self._stelle(d, b)
        eigene, bis = self._eigene_modelle(d, s), stelle_bis(d, s)
        if m["ab"] and (m["ab"] < s["ab"] or (bis and m["ab"] > bis)):
            raise ValueError("Dieser Tag liegt nicht in der Zeit bei diesem Arbeitgeber.")
        weg = [x for x in eigene if x["ab"] == m["ab"]] if m["ab"] else eigene
        rest = [x for x in d["modelle"] if x not in weg]
        if len(rest) > 80:
            raise ValueError("Das sind zu viele Änderungen.")
        d["modelle"] = sorted([*rest, {**m, "ab": m["ab"] or s["ab"]}], key=lambda x: x["ab"])

    def _b_modell_weg(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        if any(s["ab"] == b.get("ab") for s in d["stellen"]) or not any(x["ab"] == b.get("ab") for x in d["modelle"]):
            raise ValueError("Das lässt sich nicht löschen.")
        d["modelle"] = [x for x in d["modelle"] if x["ab"] != b["ab"]]

    def _b_stufen(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        s = _pruefen(_STUFEN, b.get("stufen"))
        s["liste"].sort(key=lambda x: x["von"])
        ende = ""
        for x in s["liste"]:
            if x["bis"] < x["von"]:
                raise ValueError("Bei einer Stufe liegt das Ende vor dem Anfang.")
            if x["von"] <= ende:
                raise ValueError("Die Stufen dürfen sich nicht überschneiden.")
            ende = x["bis"]
        if s["an"] and not s["liste"]:
            raise ValueError("Bitte mindestens eine Stufe eintragen.")
        d["stufen"] = s

    def _b_angaben(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        s = self._stelle(d, b)
        s |= _pruefen(_ANGABEN, b.get("angaben"))

    def _b_rechnen(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        self._stelle(d, b)["rechnen"] = _pruefen(_RECHNEN, b.get("rechnen"))

    def _b_grenzen(self, d: dict[str, Any], b: dict[str, Any]) -> None:
        g = _pruefen(_GRENZEN, b.get("grenzen"))
        k, r = g["kern"], g["rahmen"]

        def minuten(x: dict[str, Any], nach: int = 0) -> tuple[int, int]:
            a, e = (int(x[n][:2]) * 60 + int(x[n][3:]) for n in ("von", "bis"))
            a += 1440 * (a < nach)
            return a, a + ((e - a) % 1440 or 1440)

        if k["an"] and k["von"] == k["bis"]:
            raise ValueError("Bei der Kernarbeitszeit sind Anfang und Ende gleich.")
        if k["an"] and r["an"]:
            a, e = minuten(r)
            ka, ke = minuten(k, a)
            if e - a < 1440 and not (a <= ka and ke <= e):
                raise ValueError("Die Kernarbeitszeit muss in der erlaubten Arbeitszeit liegen.")
        self._stelle(d, b)["grenzen"] = g
