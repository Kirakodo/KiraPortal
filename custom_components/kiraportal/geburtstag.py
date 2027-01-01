"""Geburtstag am Lichtvorhang: eigene Bilder für Menschen und für den Hund. Sie liegen wie die von Silvester als Entwürfe auf der Platte."""

from __future__ import annotations

import math

from .neujahr import GRAU, ROSA, _flaeche, _funkeln, _muster
from .pixel import _BUNT, BREIT, EFFEKTE, Farbe, Film, _Bild, _dunkler
from .silvester import _N, GELB, GOLD, GRUEN, ROT, TUERKIS, WEISS, _oval, _rahmen, _schrift, _strich, _worte

_KENNUNG = "6eb0275a00"
_PFOTE = ("..#.#..", "..#.#..", "#.....#", "#.###.#", "..###..", ".#####.", ".#####.")
_KNOCHEN = (".##......##.", "############", "############", ".##......##.")


def _flamme(b: _Bild, x: int, y: int, i: int) -> None:
    b.punkt(x + (-1, 0, 1, 0, 0)[i % 5], y - 2, (255, 120, 0))
    b.punkt(x, y - 1, GELB)
    b.punkt(x, y, (255, 240, 170))


def _torte(b: _Bild, i: int) -> None:
    _flaeche(b, 4, 24, 35, 24, GRAU)
    _flaeche(b, 6, 16, 33, 23, (255, 120, 165))
    _flaeche(b, 11, 9, 28, 15, (255, 225, 190))
    for x in range(6, 34):  # Zuckerguss
        _flaeche(b, x, 16, x, 17 + (x % 4 in (1, 2)), WEISS)
    for x in range(11, 29):
        _flaeche(b, x, 9, x, 10 + (x % 4 in (2, 3)), ROSA)
    for k, x in enumerate(range(8, 33, 4)):
        _flaeche(b, x, 21, x + 1, 22, _BUNT[(k + i) % 6])
    for k, x in enumerate((13, 17, 22, 26)):
        _flaeche(b, x, 5, x, 8, (TUERKIS, GELB, GRUEN, WEISS)[k])
        _flamme(b, x, 4, i + k)


def _geschenk(b: _Bild, i: int) -> None:
    """Der Deckel springt auf und Konfetti fliegt heraus."""
    auf = (0, 1, 6, 8, 7)[i]
    if i > 1:
        for k in range(26):
            a, r = math.pi * (1.1 + (k * 0.37) % 0.8), 3 + (k * 3.1 + i * 3) % 13
            b.punkt(round(19.5 + math.cos(a) * r * 1.4), round(13 + math.sin(a) * r), _BUNT[k % 6])
    _flaeche(b, 10, 14, 29, 25, (40, 90, 255))
    _flaeche(b, 18, 14, 21, 25, GELB)
    y = 10 - auf
    _flaeche(b, 8, y, 31, y + 3, (80, 130, 255))
    _flaeche(b, 18, y, 21, y + 3, GELB)
    for s in (-1, 1):  # Schleife
        for dx, dy in ((1, -1), (2, -2), (3, -3), (4, -3), (5, -2), (4, -1), (3, -1), (2, -1)):
            b.punkt(round(19.5 + s * (dx + 0.5)), y + dy, GOLD)


def _ballons(b: _Bild, i: int) -> None:
    for k, (x, y) in enumerate(((7, 9), (32, 8), (14, 7), (26, 9), (20, 8))):
        y += round(math.sin((i / _N + k * 0.3) * 2 * math.pi) * 2)
        f = (ROT, (0, 140, 255), GELB, (0, 200, 70), (200, 60, 255))[k]
        _strich(b, x, y + 7, 19.5 + (x - 19.5) * 0.15, 25, GRAU)
        _oval(b, x, y, 4.9, 6.4, f)
        b.punkt(x, y + 7, f)
        _flaeche(b, x - 2, y - 3, x - 2, y - 2, WEISS)


def _toertchen(b: _Bild, i: int) -> None:
    for y in range(17, 26):
        weit = 8 - (y - 17) * 0.35
        for x in range(BREIT):
            if abs(x - 19.5) <= weit:
                b.punkt(x, y, (0, 170, 220) if x % 3 else (0, 105, 150))
    for y, weit in ((15, 10), (12, 8), (9, 5.5)):
        _oval(b, 19.5, y, weit, 2.6, (255, 130, 180) if y != 12 else (255, 165, 200))
    for k, (x, y) in enumerate(((12, 15), (17, 13), (24, 15), (22, 10), (27, 14), (16, 9), (20, 15), (14, 12), (25, 11))):
        b.punkt(x, y, _BUNT[(k + i) % 6])
    _flaeche(b, 19, 4, 20, 7, WEISS)
    b.punkt(19, 5, ROT)
    b.punkt(20, 6, ROT)
    _flamme(b, 19 + i % 2, 3, i)
    _funkeln(b, i, ((5, 5), (34, 6), (4, 18), (35, 19), (8, 11), (32, 13)))


def _krone(b: _Bild, i: int) -> None:
    for x in range(8, 32):
        spitze = min(abs(x - k) for k in (8, 15.5, 23.5, 31))
        glanz = (x - i * 7) % 35 < 3  # ein Lichtstreif wandert darüber
        _flaeche(b, x, 6 + round(spitze * 2.1), x, 21, WEISS if glanz else (255, 185, 0))
    _flaeche(b, 8, 19, 31, 21, GOLD)
    for k, x in enumerate((8, 15, 24, 31)):
        _oval(b, x, 4.5, 1.4, 1.4, (ROT, TUERKIS, GRUEN, ROSA)[(k + i) % 4])
    for k, x in enumerate((12, 19, 26)):
        _flaeche(b, x, 15, x + 1, 16, (ROSA, ROT, (60, 110, 255))[k])
    _funkeln(b, i, ((3, 8), (36, 10), (19, 2), (4, 21), (35, 22), (28, 2)))


def _blumen(b: _Bild, i: int) -> None:
    for k, (x, y) in enumerate(((9, 9), (30, 9), (14, 5), (25, 5), (19, 9))):
        x += (i + k) % 2
        _strich(b, x, y, 19.5 + (x - 19.5) * 0.15, 20, (0, 150, 50))
        f = (ROSA, (255, 110, 0), (190, 70, 255), ROT, GELB)[k]
        for w in range(6):
            _oval(b, x + math.cos(w * math.pi / 3) * 2.6, y + math.sin(w * math.pi / 3) * 2.6, 1.3, 1.3, f)
        _oval(b, x, y, 1.3, 1.3, (255, 240, 150) if f != GELB else (160, 80, 0))
    for y in range(15, 26):
        weit = abs(y - 20) * 0.9 + 1.5
        for x in range(BREIT):
            if abs(x - 19.5) <= weit:
                b.punkt(x, y, ROSA if y in (20, 21) else (235, 235, 250) if (x + y) % 4 else (170, 190, 230))


def _wimpel(b: _Bild, i: int) -> None:
    EFFEKTE["konfetti"][1](b, i, _N)
    _flaeche(b, 0, 0, BREIT - 1, 9, (0, 0, 0))
    for x in range(BREIT):
        b.punkt(x, round(1.5 * math.sin(x / (BREIT - 1) * math.pi)), WEISS)
    for k in range(5):
        mitte = 3.5 + k * 8
        for y in range(6):
            for x in range(BREIT):
                if abs(x - mitte) <= 3 - y * 0.55:
                    b.punkt(x, y + 2, _BUNT[(k + i) % 6])
    _schrift(b, "HURRA!", 13, GELB, 5, 10)


def _kopf(b: _Bild, mx: float, my: float, i: int, zunge: bool) -> None:
    """Hundekopf von vorn mit Schlappohren."""
    hell, dunkel = (225, 150, 70), (135, 70, 20)
    _oval(b, mx, my, 8.5, 8, hell)
    for s in (-1, 1):
        _oval(b, mx + s * 8.5, my + (1 if i % 2 else 0), 2.9, 6.2, dunkel)
    _oval(b, mx + 3.5, my - 2, 2.8, 3.2, (255, 235, 205))
    for s in (-1, 1):
        if i == 3 and s > 0:  # zwinkert
            _strich(b, mx + 2.5, my - 2, mx + 4.5, my - 2, (40, 15, 0))
        else:
            _flaeche(b, round(mx + s * 3.5 - 0.5), round(my - 3), round(mx + s * 3.5 + 0.4), round(my - 1.5), (25, 10, 0))
    _oval(b, mx, my + 3.4, 4.6, 3.4, (255, 235, 205))
    _oval(b, mx, my + 1.6, 1.8, 1.2, (20, 10, 10))
    _strich(b, mx - 2.5, my + 5, mx + 2.5, my + 5, dunkel)
    if zunge:
        _flaeche(b, round(mx - 0.5), round(my + 5), round(mx + 0.5), round(my + 7 + i % 2), (255, 70, 110))


def _hund(b: _Bild, i: int) -> None:
    EFFEKTE["konfetti"][1](b, i, _N)
    _oval(b, 19.5, 16.5, 13, 10, (0, 0, 0))
    _kopf(b, 19.5, 17, i, True)
    for k in range(8):  # Partyhut
        _strich(b, 19.5 - k * 0.55, 2 + k, 19.5 + k * 0.55, 2 + k, (TUERKIS, ROSA)[(k // 2 + i) % 2])
    _oval(b, 19.5, 1, 1.5, 1.3, GELB)


def _knochentorte(b: _Bild, i: int) -> None:
    _flaeche(b, 5, 24, 34, 24, GRAU)
    _flaeche(b, 8, 15, 31, 23, (165, 95, 40))
    for x in range(8, 32):
        _flaeche(b, x, 15, x, 16 + (x % 5 in (1, 2)), (255, 235, 200))
    for k, x in enumerate(range(10, 31, 4)):
        _flaeche(b, x, 20, x + 1, 21, _BUNT[(k + i) % 6])
    _muster(b, 14, 10, _KNOCHEN, {"#": WEISS})
    for k, x in enumerate((10, 29)):
        _flaeche(b, x, 9, x, 14, (ROT, TUERKIS)[k])
        _flamme(b, x, 8, i + k)
    _funkeln(b, i, ((19, 4), (4, 6), (35, 7), (25, 5), (3, 16), (36, 18)))


def _pfoten(b: _Bild, i: int) -> None:
    """Pfotenspuren laufen über den Vorhang, die neueste leuchtet am hellsten."""
    for k, (x, y) in enumerate(((0, 18), (8, 7), (16, 18), (24, 7), (32, 18))):
        alter = (i - k) % _N
        _muster(b, x, y, _PFOTE, {"#": _dunkler((255, 165, 60), (1, 0.7, 0.45, 0.25, 0.1)[alter])})
    for x in range(1, BREIT, 6):
        b.punkt(x + i % 3, 3, _BUNT[(x + i) % 6])


def _ball(b: _Bild, i: int) -> None:
    """Ein Hund rennt dem Ball hinterher."""
    _flaeche(b, 0, 23, BREIT - 1, 25, (0, 130, 40))
    for x in range(0, BREIT + 5, 5):
        b.punkt(x - i, 22, (0, 200, 70))
    hell, dunkel = (225, 150, 70), (135, 70, 20)
    hoch = i % 2
    _oval(b, 12, 15 - hoch, 7, 3.4, hell)
    for x, vor in ((7, -1), (9, 1), (15, -1), (17, 1)):
        _strich(b, x, 17 - hoch, x + vor * (3 if hoch else 1), 22 - hoch, hell if vor > 0 else dunkel)
    _strich(b, 5, 14 - hoch, 2, (9, 11, 8, 11, 9)[i], dunkel)  # er wedelt
    _oval(b, 20, 10.5 - hoch, 3.8, 3.3, hell)
    _flaeche(b, 22, 11 - hoch, 25, 12 - hoch, hell)
    b.punkt(25, 10 - hoch, (40, 20, 10))
    b.punkt(25, 11 - hoch, (40, 20, 10))
    b.punkt(21, 9 - hoch, (20, 5, 0))
    _oval(b, 17.5, 11 - hoch, 1.4, 3.2, dunkel)
    _flaeche(b, 23, 13 - hoch, 24, 14 - hoch, (255, 70, 110))
    _flaeche(b, 17, 14 - hoch, 19, 14 - hoch, ROT)
    y = (19, 12, 8, 12, 19)[i]
    _oval(b, 34, y, 2.7, 2.7, (200, 255, 0))
    _strich(b, 33, y - 2, 33 + i % 2, y + 2, WEISS)


def _napf(b: _Bild, i: int) -> None:
    for k in range(4):  # Leckerli fallen hinein
        y = (k * 5 + i * 4) % 15 - 2
        _muster(b, 9 + k * 6, y, ("#.#", "###", "#.#"), {"#": ((255, 190, 100), WEISS)[k % 2]})
    _oval(b, 19.5, 15.5, 12, 3, (150, 80, 30))
    for k in range(9):
        b.punkt(10 + k * 2 + (k + i) % 2, 13 + k % 2, (215, 135, 60))
    for y in range(16, 25):
        _strich(b, 7 - (y - 16) // 3, y, 32 + (y - 16) // 3, y, (225, 25, 35) if y < 23 else (150, 10, 20))
    _muster(b, 14, 18, _KNOCHEN, {"#": WEISS})


def _wuff(b: _Bild, i: int) -> None:
    EFFEKTE["herzen"][1](b, i, _N)
    _schrift(b, "WUFF", 2, GELB if i % 2 == 0 else WEISS, 7, 10)
    _schrift(b, "WUFF", 15, WEISS if i % 2 == 0 else (255, 150, 40), 7, 10)


_ZEILE: Farbe = (255, 110, 190)


def bilder() -> dict[str, tuple[str, Film]]:
    """Kennung, Name und Animation. Die Kennungen stehen auch in den Events von Home Assistant und bleiben immer gleich."""
    return {
        _KENNUNG + k: v
        for k, v in {
            "01": ("Geburtstagstorte", _rahmen(_torte, 300)),
            "02": ("Geschenk springt auf", _rahmen(_geschenk)),
            "03": ("Bunte Luftballons", _rahmen(_ballons)),
            "04": ("Happy Birthday", _worte([("HAPPY", 1, GELB, 5, 7), ("BIRTH", 10, _ZEILE, 5, 7), ("DAY", 19, TUERKIS, 5, 7)], "konfetti")),
            "05": ("Törtchen mit Kerze", _rahmen(_toertchen, 300)),
            "06": ("Krone", _rahmen(_krone)),
            "07": ("Blumenstrauß", _rahmen(_blumen, 600)),
            "08": ("Hurra mit Wimpeln", _rahmen(_wimpel)),
            "09": ("Alles Gute mit Herzen", _worte([("ALLES", 2, WEISS, 6, 10), ("GUTE", 14, GELB, 6, 10)], "herzen", 500)),
            "10": ("Hund mit Partyhut", _rahmen(_hund)),
            "11": ("Torte für den Hund", _rahmen(_knochentorte, 300)),
            "12": ("Pfotenspuren", _rahmen(_pfoten)),
            "13": ("Hund jagt Ball", _rahmen(_ball, 250)),
            "14": ("Napf mit Leckerli", _rahmen(_napf, 350)),
            "15": ("Wuff wuff", _rahmen(_wuff, 600)),
        }.items()
    }
