"""Silvester am Lichtvorhang: eigene Bilder für den Abend und eine Vorschau auf den Countdown.

Die Bilder liegen als gewöhnliche Entwürfe auf der Platte, das Jahr darin stimmt immer. Den Countdown selbst zeigt Home Assistant.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from datetime import date, timedelta
import math
from typing import Any

from .pixel import _BUNT, BREIT, EFFEKTE, HOCH, Farbe, Film, _Bild, _dunkler, _maske

AUTOMATION = "automation.lichtvorhang_silvester_abend"  # zeigt die Inhalte vor und nach dem Countdown
ROT, GELB, GRUEN, TUERKIS, GOLD, WEISS = (255, 0, 0), (255, 200, 0), (0, 255, 0), (0, 200, 255), (255, 140, 0), (255, 255, 255)
_N = 5  # mehr Bilder zeigt der Vorhang nicht
_KENNUNG = "51fe57e200"


def _schrift(b: _Bild, text: str, y: int, f: Farbe, breit: int = 5, hoch: int = 7) -> None:
    maske, weit = _maske(text, breit, hoch)
    b.schrift({(x + (BREIT - weit) // 2, z + y) for x, z in maske}, f, True)


def _oval(b: _Bild, mx: float, my: float, rx: float, ry: float, f: Farbe) -> None:
    for y in range(HOCH):
        for x in range(BREIT):
            if ((x - mx) / rx) ** 2 + ((y - my) / ry) ** 2 <= 1:
                b.punkt(x, y, f)


def _strich(b: _Bild, x1: float, y1: float, x2: float, y2: float, f: Farbe) -> None:
    n = max(1, round(max(abs(x2 - x1), abs(y2 - y1))))
    for i in range(n + 1):
        b.punkt(round(x1 + (x2 - x1) * i / n), round(y1 + (y2 - y1) * i / n), f)


def _rahmen(malen: Callable[[_Bild, int], None], ms: int = 500) -> Film:
    out = []
    for i in range(_N):
        b = _Bild()
        malen(b, i)
        out.append((ms, bytes(b.px)))
    return out


def _worte(zeilen: list[tuple[str, int, Farbe, int, int]], hinter: str, ms: int = 400) -> Film:
    def malen(b: _Bild, i: int) -> None:
        EFFEKTE[hinter][1](b, i, _N)
        for text, y, f, breit, hoch in zeilen:
            _schrift(b, text, y, f, breit, hoch)

    return _rahmen(malen, ms)


def _sekt(b: _Bild, i: int) -> None:
    ab = (3, 1, 0, 1, 3)[i]  # die Gläser stoßen an
    for seite in (-1, 1):
        mitte = 19.5 + seite * (5 + ab)
        for y in range(5, 17):
            weit = 4 if y < 12 else 4 - (y - 11) * 0.7
            for x in range(BREIT):
                d = abs(x - mitte)
                if d <= weit:
                    b.punkt(x, y, (150, 190, 220) if d > weit - 1 or y == 16 else (255, 170, 20) if y > 7 else (10, 20, 30))
        _strich(b, mitte, 17, mitte, 22, (150, 190, 220))
        _strich(b, mitte - 3, 23, mitte + 3, 23, (150, 190, 220))
        for k in range(3):
            b.punkt(round(mitte + (k - 1) * 1.6), 15 - (i * 2 + k * 3) % 8, (255, 250, 200))
    if i == 2:
        for w in range(9):
            a = math.pi * (1 + w / 8)
            for r in (3, 5):
                b.punkt(round(19.5 + math.cos(a) * r), round(5 + math.sin(a) * r * 0.9), GELB if r == 3 else WEISS)


def _schwein(b: _Bild, i: int) -> None:
    rosa, dunkel = (255, 110, 150), (200, 50, 95)
    for s in (-1, 1):
        ohr = 1 if i in (1, 3) else 0
        for k in range(6):
            _strich(b, 19.5 + s * (6 + k), 7 - k // 2 + ohr, 19.5 + s * (9 + k // 3), 1 + k + ohr, dunkel)
    _oval(b, 19.5, 13.5, 12.5, 11, rosa)
    for s in (-1, 1):
        if i == 3:  # zwinkert
            _strich(b, 19.5 + s * 6 - 1.5, 10, 19.5 + s * 6 + 1.5, 10, (30, 0, 10))
        else:
            _oval(b, 19.5 + s * 6, 10, 1.6, 2, (20, 0, 10))
            b.punkt(round(19.5 + s * 6), 9, WEISS)
    _oval(b, 19.5, 15.5, 5.5, 3.6, (255, 160, 185))
    for s in (-1, 1):
        _oval(b, 19.5 + s * 2, 15.5, 0.9, 1.6, dunkel)
    _strich(b, 16, 21, 23, 21, dunkel)
    _strich(b, 23, 21, 30, 22, (0, 130, 30))  # ein Kleeblatt im Maul
    for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
        _oval(b, 33 + dx, 20 + dy + (1 if i in (2, 4) else 0), 1.8, 1.8, (0, 220, 60))


def _klee(b: _Bild, i: int) -> None:
    _strich(b, 19.5, 8, 19.5, 16, (0, 130, 40))
    for sx in (-1, 1):
        for sy in (-1, 1):
            hell = (0, 230, 70) if (sx * sy > 0) == (i % 2 == 0) else (0, 175, 50)
            _oval(b, 19.5 + sx * 4.5, 8 + sy * 3.7, 3.9, 3.3, hell)
    for k in range(6):
        if (k + i) % 3 == 0:
            x, y = ((5, 3), (33, 2), (9, 12), (35, 11), (2, 9), (28, 14))[k]
            for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1)):
                b.punkt(x + dx, y + dy, WEISS if not (dx or dy) else GELB)
    _schrift(b, "GLÜCK", 18, GELB)


def _rakete(b: _Bild, i: int) -> None:
    if i < 3:
        y = 15 - i * 6
        for k in range(12):
            f = ((255, 240, 160), (255, 160, 0), (200, 50, 0))[min(2, k // 3)]
            b.punkt(19 + (k * 7 + i) % 3 - (k % 2), y + 8 + k, f)
            b.punkt(20 + (k * 5 + i) % 3 - 1, y + 8 + k, f)
        for r in range(8):
            for x in range(18, 22):
                if r > 1 or 18 < x < 21:
                    b.punkt(x, y + r, ROT if r < 3 else WEISS if r % 2 else TUERKIS)
        _strich(b, 22, y + 4, 22, y + 14, (150, 90, 30))
        return
    for ring, f in enumerate((GELB, (255, 60, 160), TUERKIS)):
        r = (3 + ring * 2.5) if i == 3 else (6 + ring * 4)
        for w in range(8 + ring * 6):
            a = w * 2 * math.pi / (8 + ring * 6)
            b.punkt(round(19.5 + math.cos(a) * r), round(11 + math.sin(a) * r * 0.75), f)
            if i == 3:
                b.punkt(round(19.5 + math.cos(a) * r * 0.8), round(11 + math.sin(a) * r * 0.6), _dunkler(f, 0.5))


def _uhr(b: _Bild, i: int) -> None:
    _oval(b, 19.5, 12.5, 13, 13, GOLD)
    _oval(b, 19.5, 12.5, 11.4, 11.4, (12, 18, 50))
    for k in range(12):
        a = k * math.pi / 6
        f = WEISS if k % 3 == 0 else (110, 130, 180)
        b.punkt(round(19.5 + math.sin(a) * 10), round(12.5 - math.cos(a) * 10), f)
    for lang, vor, f in ((6, (4 - i) / 60, WEISS), (8.5, (4 - i) / 12, GELB)):  # die letzten Minuten vor zwölf
        a = -vor * 2 * math.pi
        for s in (0, 1):
            _strich(b, 19 + s, 12.5, 19 + s + math.sin(a) * lang, 12.5 - math.cos(a) * lang, f)
    if i == 4:
        for k in range(12):
            a = k * math.pi / 6 + 0.26
            for r in (15, 17, 19):
                b.punkt(round(19.5 + math.cos(a) * r), round(12.5 + math.sin(a) * r), _BUNT[k % 6])


def _disco(b: _Bild, i: int) -> None:
    for k in range(6):
        a = math.pi * (0.08 + 0.168 * k) + (i % 5) * 0.034
        for r in range(8, 40):
            for d in (-0.05, 0, 0.05):
                b.punkt(round(19.5 + math.cos(a + d) * r), round(8 + math.sin(a + d) * r), _dunkler(_BUNT[(k + i) % 6], 0.7))
    _strich(b, 19, 0, 19, 2, (120, 120, 120))
    _strich(b, 20, 0, 20, 2, (120, 120, 120))
    for y in range(1, 17):
        for x in range(BREIT):
            if (x - 19.5) ** 2 + (y - 9) ** 2 <= 56:
                z = ((x // 2) * 7 + (y // 2) * 5 + i * 3) % 9
                b.punkt(x, y, WEISS if z == 0 else (150, 170, 210) if z < 4 else (70, 85, 125))


def _musik(b: _Bild, i: int) -> None:
    for k in range(10):
        hoch = 3 + (k * 5 + i * 7 + k * i * 3) % 12
        for y in range(hoch):
            for x in range(3):
                b.punkt(k * 4 + x, 25 - y, GRUEN if y < 5 else GELB if y < 9 else ROT)
    _schrift(b, "PARTY", 1, _BUNT[i], 6, 9)


def jahr(tag: date) -> int:
    """Das Jahr, das als Nächstes beginnt, im Januar das laufende."""
    return (tag + timedelta(days=330)).year


def bilder(neu: int) -> dict[str, tuple[str, Film]]:
    """Kennung, Name und Animation. Die Kennungen stehen auch in den Listen von Home Assistant und bleiben immer gleich."""
    return {
        _KENNUNG + k: v
        for k, v in {
            "01": ("Guten Rutsch", _worte([("GUTEN", 2, GELB, 5, 10), ("RUTSCH", 14, TUERKIS, 5, 10)], "konfetti")),
            "02": ("Sektgläser stoßen an", _rahmen(_sekt)),
            "03": ("Glücksschwein", _rahmen(_schwein, 700)),
            "04": ("Glücksklee", _rahmen(_klee)),
            "05": ("Rakete steigt auf", _rahmen(_rakete, 350)),
            "06": ("Kurz vor zwölf", _rahmen(_uhr, 900)),
            "07": ("Discokugel", _rahmen(_disco, 400)),
            "08": ("Party", _rahmen(_musik, 250)),
            "09": (f"Bye bye {neu - 1}", _worte([("BYE BYE", 3, TUERKIS, 5, 8), (str(neu - 1), 13, (255, 80, 170), 8, 11)], "sterne")),
            "10": (f"Hallo {neu}", _worte([("HALLO", 1, WEISS, 6, 10), (str(neu), 13, GELB, 8, 12)], "feuerwerk")),
            "11": (f"{neu} mit Feuerwerk", _worte([(str(neu), 5, GELB, 9, 16)], "feuerwerk")),
            "12": ("Frohes neues Jahr", _worte([("FROHES", 1, ROT, 5, 7), ("NEUES", 9, GELB, 5, 7), ("JAHR", 17, GRUEN, 5, 7)], "sterne")),
            "13": (f"Prosit {neu}", _worte([("PROSIT", 2, WEISS, 5, 9), (str(neu), 13, GOLD, 8, 11)], "goldregen", 250)),
        }.items()
    }


NACHT = ["e" + _KENNUNG + "11", "0293", "e" + _KENNUNG + "12", "0109", "e" + _KENNUNG + "13", "5057"]  # ab 0:05 Uhr, alle 10 Minuten


# ----- Vorschau auf den Countdown, gemalt wie von silvester.py in Home Assistant
_ZIFFERN = ("111101101101111", "010110010010111", "111001111100111", "111001111001111", "101101111001001", "111100111001111", "111100111101111",
            "111001001001001", "111101111101111", "111101111001111")  # fmt: skip


def _zahl(b: _Bild, t: str, f: Farbe) -> None:
    sx, luecke = (3, 1) if len(t) == 4 else (5, 5)
    links = (BREIT - len(t) * 3 * sx - (len(t) - 1) * luecke) // 2
    for i, c in enumerate(t):
        for k, v in enumerate(_ZIFFERN[int(c)]):
            for p in range(5 * sx if v == "1" else 0):
                b.punkt(links + i * (3 * sx + luecke) + k % 3 * sx + p % sx, k // 3 * 5 + p // sx, f)


def _einzeln(malen: Callable[[_Bild], None], ms: int) -> tuple[int, bytes]:
    b = _Bild()
    malen(b)
    return ms, bytes(b.px)


def _minute(m: int) -> tuple[int, bytes]:
    def malen(b: _Bild) -> None:
        _schrift(b, f"{m} MIN", 4, TUERKIS if m > 5 else GELB, 5, 14)
        for x in range(m * 4):
            b.punkt(x, 21, GOLD)
            b.punkt(x, 22, GOLD)

    return _einzeln(malen, 900)


def _sekunde(n: int) -> tuple[int, bytes]:
    return _einzeln(lambda b: _zahl(b, str(n), ROT if n <= 10 else GELB if n <= 30 else TUERKIS), 1000)


def _wort(w: str, f: Farbe) -> tuple[int, bytes]:
    return _einzeln(lambda b: _schrift(b, w, 6, f, 5, 14), 2000)


def _jahreszahl(neu: int) -> tuple[int, bytes]:
    return _einzeln(lambda b: _zahl(b, str(neu), GOLD), 2000)


def _schluss(neu: int) -> Film:
    def malen(b: _Bild, i: int) -> None:
        EFFEKTE["feuerwerk"][1](b, i, _N)
        _schrift(b, str(neu), 6, (GOLD, (255, 190, 60), GOLD, (255, 80, 0), GOLD)[i], 7, 14)

    return _rahmen(malen, 700)


def _feuerwerk() -> Film:
    return _rahmen(lambda b, i: EFFEKTE["feuerwerk"][1](b, i, _N), 500)


_TEILE: dict[str, tuple[str, str, Callable[[int], Film]]] = {
    "pminuten": ("23:50", "Countdown: die letzten 10 Minuten", lambda _: [_minute(m) for m in range(10, 0, -1)]),
    "psekunden": ("23:59", "Countdown: die letzten 60 Sekunden", lambda _: [_sekunde(n) for n in (60, 59, 58, 30, 29, *range(10, 0, -1))]),
    "pjahr": ("00:00", "Mitternacht: die neue Jahreszahl", lambda neu: [_jahreszahl(neu)]),
    "pfeuerwerk": ("00:00", "Großes Feuerwerk", lambda _: _feuerwerk()),
    "pgruss": ("00:00", "Frohes neues Jahr, Wort für Wort", lambda neu: [_wort("FROHES", ROT), _wort("NEUES", GELB), _wort("JAHR", GRUEN), _jahreszahl(neu)]),
    "pschluss": ("00:01", "Jahreszahl im Feuerwerk", _schluss),
}  # fmt: skip


def programm() -> list[dict[str, Any]]:
    """Was nach den eigenen Inhalten kommt: der Countdown und die Bilder nach Mitternacht."""
    teile = [{"n": n, "ab": ab, "name": name} for n, (ab, name, _) in _TEILE.items()]
    return teile + [{"n": NACHT[i % len(NACHT)], "ab": f"{(5 + 10 * i) // 60:02}:{(5 + 10 * i) % 60:02}"} for i in range(9)]  # um 1:30 Uhr geht er aus


def vorschau(n: str, neu: int) -> Film | None:
    return _TEILE[n][2](neu) if n in _TEILE else None


def als_bilder(film: Film) -> list[dict[str, Any]]:
    return [{"ms": ms, "rgb": base64.b64encode(px).decode()} for ms, px in film]
