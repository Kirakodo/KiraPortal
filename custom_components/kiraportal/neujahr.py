"""Neujahr am Lichtvorhang: eigene Bilder für den 1. Januar. Sie liegen wie die von Silvester als Entwürfe auf der Platte."""

from __future__ import annotations

import math

from .pixel import BREIT, EFFEKTE, HOCH, Farbe, Film, _Bild, _dunkler, _maske
from .silvester import _KENNUNG, _N, GELB, GOLD, GRUEN, ROT, TUERKIS, WEISS, _oval, _rahmen, _schrift, _strich, _worte

ROSA, GRAU, BRAUN = (255, 80, 170), (120, 130, 150), (150, 80, 25)


def _flaeche(b: _Bild, x1: int, y1: int, x2: int, y2: int, f: Farbe) -> None:
    for y in range(y1, y2 + 1):
        for x in range(x1, x2 + 1):
            b.punkt(x, y, f)


def _muster(b: _Bild, x: int, y: int, zeilen: tuple[str, ...], farben: dict[str, Farbe]) -> None:
    for dy, zeile in enumerate(zeilen):
        for dx, z in enumerate(zeile):
            if z in farben:
                b.punkt(x + dx, y + dy, farben[z])


def _funkeln(b: _Bild, i: int, orte: tuple[tuple[int, int], ...]) -> None:
    for k, (x, y) in enumerate(orte):
        if (k + i) % 3 == 0:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                b.punkt(x + dx, y + dy, GELB)
            b.punkt(x, y, WEISS)


def _kalender(b: _Bild, i: int) -> None:
    """Das Blatt vom 31. Dezember fliegt weg, darunter kommt der 1. Januar."""
    _flaeche(b, 8, 3, 31, 25, (200, 205, 215))
    _flaeche(b, 8, 3, 31, 11, (220, 20, 20))
    for x in (13, 26):
        _flaeche(b, x, 1, x + 1, 4, GRAU)
    alt = i == 0
    for x, y in _maske("DEZ" if alt else "JAN")[0]:
        b.punkt(x + 11, y + 4, WEISS)
    zahl, weit = _maske("31" if alt else "1", 8, 12)
    for x, y in zahl:
        b.punkt(x + (BREIT - weit) // 2, y + 13, (25, 30, 60) if alt else (220, 20, 20))
    if i in (1, 2):
        x, y = ((15, 5), (27, 0))[i - 1]
        for dy in range(12):
            _strich(b, x + dy // 2, y + dy, x + 11 + dy // 2, y + dy - 3, (245, 245, 255) if dy % 4 else GRAU)
    if i > 2:
        _funkeln(b, i, ((4, 5), (35, 8), (4, 19), (35, 21), (3, 12), (36, 15)))


def _morgen(neu: int) -> Film:
    """Die Sonne geht über dem neuen Jahr auf."""

    def malen(b: _Bild, i: int) -> None:
        for y in range(16):
            _flaeche(b, 0, y, BREIT - 1, y, (18 + y * 5, 4 + y * 2, 45 - y * 2))
        mitte = 16 - (0, 2, 4, 5, 5)[i]
        for k in range(13):
            a = math.pi * (1 + k / 12) + (0.13 if i % 2 else 0)
            _strich(b, 19.5 + math.cos(a) * 10, mitte + math.sin(a) * 10, 19.5 + math.cos(a) * 14, mitte + math.sin(a) * 14, (255, 130, 0))
        _oval(b, 19.5, mitte, 7.5, 7.5, (255, 190, 0))
        _oval(b, 19.5, mitte, 5, 5, (255, 225, 90))
        _flaeche(b, 0, 15, BREIT - 1, HOCH - 1, (0, 14, 40))
        _schrift(b, str(neu), 16, WEISS, 8, 9)

    return _rahmen(malen, 800)


def _stadt(b: _Bild, i: int) -> None:
    EFFEKTE["feuerwerk"][1](b, i, _N)
    for k, (x, breit, hoch) in enumerate(((0, 6, 8), (6, 5, 12), (11, 7, 6), (18, 5, 10), (23, 6, 7), (29, 5, 13), (34, 6, 8))):
        _flaeche(b, x, HOCH - hoch, x + breit - 1, HOCH - 1, ((22, 28, 60), (34, 40, 80))[k % 2])
        for y in range(HOCH - hoch + 2, HOCH - 1, 2):
            for dx in range(1, breit - 1, 2):
                if (x + dx * 3 + y * 5 + (i if (y + dx) % 7 == 0 else 0)) % 3:
                    b.punkt(x + dx, y, (255, 200, 80))
    _strich(b, 31, 9, 31, 13, GRAU)
    b.punkt(31, 9, ROT if i % 2 else (90, 0, 0))


def _korken(b: _Bild, i: int) -> None:
    """Die Flasche schäumt über, der Korken fliegt."""
    for y in range(8, HOCH):
        weit = 1.5 if y < 14 else min(5, 1.5 + (y - 13) * 1.2)
        for x in range(BREIT):
            if abs(x - 12.5) <= weit:
                b.punkt(x, y, GOLD if y < 13 else (0, 150, 60) if x - 12.5 < weit - 2 else (0, 95, 40))
    _flaeche(b, 9, 19, 16, 23, (255, 235, 180))
    _flaeche(b, 11, 21, 14, 21, GOLD)
    if i == 0:
        _flaeche(b, 11, 5, 14, 7, (200, 140, 70))
        return
    x, y = ((16, 1), (23, 2), (30, 6), (35, 13))[i - 1]
    _flaeche(b, x, y, x + 2, y + 2, (200, 140, 70))
    _flaeche(b, x, y, x + 2, y, (240, 190, 120))
    for k in range(7 + i * 4):  # Schaum
        a, r = math.pi * (1.12 + (k * 0.37) % 0.76), 2 + (k * 2.3 + i * 2) % (4 + i * 2.5)
        b.punkt(round(12.5 + math.cos(a) * r), round(8 + math.sin(a) * r * 0.8), WEISS if k % 3 else (255, 230, 120))
    for k in range(i * 3):
        b.punkt(9 + k % 2 * 7 + (k % 3 - 1), 9 + (k * 2 + i) % 12, WEISS)
    if i > 1:
        b.schrift({(x + 17, y + 18) for x, y in _maske("PLOP")[0]}, GELB, True)


def _marienkaefer(b: _Bild, i: int) -> None:
    for x in range(BREIT):  # er krabbelt über ein Blatt
        h = round(3.5 * math.sin(x / (BREIT - 1) * math.pi))
        _strich(b, x, 22 - h, x, 22 + h // 2, (0, 150, 45) if (x + 2) % 6 else (0, 95, 30))
    x = 13 + i * 2
    for k in (-5, 0, 5):
        _strich(b, x + k, 16, x + k + (1 if (i + k) % 2 else -1), 19, (90, 90, 110))
    _oval(b, x + 9, 12.5, 3.6, 3.8, (45, 45, 65))
    _oval(b, x, 11.5, 9.5, 7, (235, 15, 15))
    for dx, dy in ((-5, -1), (-1.5, -4), (-2, 2), (3, 0), (-6, 3), (4, 4)):
        _oval(b, x + dx, 11.5 + dy, 1.4, 1.4, (0, 0, 0))
    _strich(b, x - 9, 17, x + 8, 17, (130, 0, 0))
    _flaeche(b, round(x + 10), 11, round(x + 11), 12, WEISS)
    b.punkt(round(x + 11), 12, (0, 0, 40))
    for k in (0, 2):
        _strich(b, x + 10 + k, 8, x + 12 + k + i % 2, 4, GRAU)


def _hufeisen(b: _Bild, i: int) -> None:
    for y in range(HOCH):
        for x in range(BREIT):
            dx, dy = x - 19.5, y - 11
            r = math.hypot(dx, dy * 1.05) if dy > 0 else abs(dx)
            if 6 <= r <= 11 and y > 0:
                glanz = (x + y * 2 - i * 14) % 70 < 5  # ein Lichtstreif wandert darüber
                b.punkt(x, y, WEISS if glanz else (255, 165, 20) if r < 10 else (175, 95, 0))
    for x, y in ((11, 3), (11, 8), (12, 14), (16, 19), (23, 19), (27, 14), (28, 8), (28, 3)):
        _flaeche(b, x, y, x, y + 1, (70, 30, 0))
    _funkeln(b, i, ((4, 4), (35, 6), (5, 20), (34, 20), (19, 6), (20, 11)))


def _pilz(b: _Bild, i: int) -> None:
    _flaeche(b, 0, 24, BREIT - 1, 25, (0, 120, 35))
    for x in range(0, BREIT, 3):
        b.punkt(x + (i + x) % 2, 23, (0, 190, 60))
    for mx, my, g in ((15.5, 13, 1.0), (31.5, 18, 0.5)):
        _flaeche(b, round(mx - 2.5 * g), round(my), round(mx + 2.5 * g), 24, (245, 235, 205))
        for y in range(HOCH):
            for x in range(BREIT):
                if y <= my and ((x - mx) / (12.5 * g)) ** 2 + ((y - my) / (11.5 * g)) ** 2 <= 1:
                    b.punkt(x, y, (240, 15, 10))
        _strich(b, mx - 11 * g, my + 1, mx + 11 * g, my + 1, (165, 110, 80))
    for x, y, r in ((9, 9, 1.6), (15, 5, 1.9), (21, 9, 1.7), (14.5, 11, 1.2), (4.9, 12, 0.8), (26, 12, 0.8), (29, 16, 0.8), (33, 15, 0.8)):
        _oval(b, x, y, r, r, WEISS)
    _funkeln(b, i, ((3, 4), (29, 4), (36, 8), (27, 8), (36, 2), (4, 18)))


def _feger(b: _Bild, i: int) -> None:
    """Ein Schornsteinfeger winkt vom Dach."""
    for y in range(18, HOCH):
        _strich(b, 20 - (y - 17) * 3, y, 19 + (y - 17) * 3, y, (170, 45, 20) if y % 2 else (120, 30, 15))
    _flaeche(b, 29, 11, 35, 22, (150, 60, 35))
    for y in range(13, 22, 3):
        _flaeche(b, 29, y, 35, y, (85, 30, 20))
    _flaeche(b, 28, 10, 36, 11, GRAU)
    for k in range(3):
        y = 8 - (k * 3 + i * 2) % 10
        _oval(b, 32 + math.sin(k + i) * 1.5, y, 1.6, 1.2, _dunkler((170, 175, 190), 0.35 + y / 14 if y > 0 else 0.3))
    anzug = (55, 65, 105)
    _flaeche(b, 17, 11, 22, 17, anzug)  # Jacke
    for y in (12, 14, 16):
        b.punkt(19, y, GELB)
        b.punkt(21, y, GELB)
    _flaeche(b, 17, 18, 18, 21, anzug)
    _flaeche(b, 21, 18, 22, 21, anzug)
    _flaeche(b, 17, 5, 22, 10, (255, 185, 135))
    b.punkt(18, 7, (0, 0, 30))
    b.punkt(21, 7, (0, 0, 30))
    _flaeche(b, 19, 9, 20, 9, ROT)
    _flaeche(b, 15, 4, 24, 4, (90, 100, 150))  # Zylinder
    _flaeche(b, 17, 0, 22, 3, (70, 80, 125))
    _flaeche(b, 17, 3, 22, 3, ROT)
    _strich(b, 23, 12, 26, (8, 6, 5, 6, 8)[i], anzug)  # die Hand winkt
    b.punkt(26, (7, 5, 4, 5, 7)[i], (255, 185, 135))
    _strich(b, 16, 12, 12, 14, anzug)
    _strich(b, 11, 5, 11, 20, BRAUN)  # Leiter über der Schulter
    _strich(b, 7, 5, 7, 20, BRAUN)
    for y in range(6, 21, 3):
        _strich(b, 7, y, 11, y, (210, 130, 50))


def _cent(b: _Bild, i: int) -> None:
    """Der Glückscent dreht sich."""
    weit = (11.5, 8, 2.2, 8, 11.5)[i]
    _oval(b, 19.5, 12.5, weit, 11.5, (190, 85, 20))
    if weit > 3:
        _oval(b, 19.5, 12.5, weit - 1.6, 9.9, (255, 140, 50))
        maske, lang = _maske("1", round(weit * 0.7), 12)
        for x, y in maske:
            b.punkt(x + round(19.5 - lang / 2), y + 7, (110, 40, 0))
    else:
        _flaeche(b, 19, 2, 19, 23, (255, 180, 100))
    _funkeln(b, i, ((4, 5), (35, 4), (5, 18), (35, 19), (13, 2), (28, 22)))


def _schneemann(b: _Bild, i: int) -> None:
    EFFEKTE["schnee"][1](b, i, _N)
    _flaeche(b, 0, 24, BREIT - 1, 25, (150, 180, 220))
    _oval(b, 19.5, 19.5, 8, 6.5, (225, 235, 255))
    _oval(b, 19.5, 10.5, 5.2, 4.7, WEISS)
    for k in range(6):  # Partyhut
        _strich(b, 19.5 - k * 0.7, k + 1, 19.5 + k * 0.7, k + 1, (ROSA, TUERKIS)[(k // 2 + i) % 2])
    _flaeche(b, 19, 0, 20, 0, GELB)
    b.punkt(17, 9, (0, 0, 20))
    b.punkt(22, 9, (0, 0, 20))
    _strich(b, 20, 11, 24, 12, (255, 110, 0))
    _strich(b, 17, 13, 21, 13, (60, 60, 90))
    _flaeche(b, 15, 15, 24, 15, ROT)
    _flaeche(b, 22, 16, 23, 19, ROT)
    for y in (18, 21):
        b.punkt(19, y, (0, 0, 20))
    _strich(b, 12, 18, 6, 14 + i % 2, BRAUN)
    _strich(b, 27, 18, 32, 13 - i % 2 * 2, BRAUN)
    _strich(b, 32, 12 - i % 2 * 2, 32, 7 - i % 2 * 2, GRAU)  # er hält eine Wunderkerze
    for k in range(8):
        a = k * math.pi / 4 + i * 0.5
        for r in (1, 3):
            b.punkt(round(32 + math.cos(a) * r), round(6 - i % 2 * 2 + math.sin(a) * r), WEISS if r == 1 else GELB)


def _wunderkerzen(b: _Bild, i: int) -> None:
    for n, (x, neigung) in enumerate(((9, -2), (20, 0), (31, 2))):
        y = 6 + i + n % 2 * 2
        _strich(b, x, 25, x + neigung, y, (110, 110, 125))
        _strich(b, x + neigung * 0.4, 18, x + neigung, y, (190, 110, 50))
        for k in range(16):
            a, r = k * math.pi / 8 + i * 0.7 + n, 2 + (k * 7 + i * 5 + n * 3) % 5
            for s in range(1, r + 1):
                if s > r - 2:
                    b.punkt(round(x + neigung + math.cos(a) * s), round(y + math.sin(a) * s), (WEISS, GELB, (255, 120, 0))[min(2, r - 2)])
        _oval(b, x + neigung, y, 1.2, 1.2, WEISS)


def _ballons(neu: int) -> Film:
    """Vier Luftballons tragen die Jahreszahl."""

    def malen(b: _Bild, i: int) -> None:
        for k, z in enumerate(str(neu)):
            x, y = 4.5 + k * 10.3, 9 + round(math.sin((i / _N + k / 4) * 2 * math.pi) * 2)
            f = (ROT, (0, 130, 255), (0, 190, 60), (190, 50, 255))[k]
            _strich(b, x, y + 7, x + (1 if (i + k) % 2 else -1), 25, GRAU)
            _oval(b, x, y, 4.9, 7.4, f)
            b.punkt(round(x), y + 8, f)
            for dx, dy in _maske(z, 5, 7)[0]:
                b.punkt(round(x - 2) + dx, y - 3 + dy, WEISS)

    return _rahmen(malen, 600)


def _wechsel(neu: int) -> Film:
    """Die letzten Ziffern rollen vom alten zum neuen Jahr."""
    alt, jetzt = str(neu - 1), str(neu)
    gleich = next(k for k in range(4) if alt[k] != jetzt[k])

    def malen(b: _Bild, i: int) -> None:
        weg = (0, 7, 14, 20, 20)[i]
        if i == 4:
            EFFEKTE["konfetti"][1](b, i, _N)
        for k in range(4):
            for z, dy in ((alt[k], -weg), (jetzt[k], 20 - weg)) if k >= gleich else ((jetzt[k], 0),):
                for x, y in _maske(z, 9, 16)[0]:
                    if 2 <= (hoch := y + 5 + dy) <= 23:
                        b.punkt(k * 10 + x, hoch, GELB if k < gleich else GRUEN if z == jetzt[k] else ROT)
        for y in (1, 24):
            _flaeche(b, 0, y, BREIT - 1, y, GOLD)

    return _rahmen(malen, 700)


def _kater(b: _Bild, i: int) -> None:
    """Der Kater am Neujahrsmorgen, mit Eisbeutel auf dem Kopf."""
    fell, dunkel = (255, 135, 20), (185, 75, 0)
    for s in (-1, 1):
        for k in range(6):
            _strich(b, 19.5 + s * (4 + k), 11 - k, 19.5 + s * 10.5, 11 - k, fell)
    _oval(b, 19.5, 16, 12, 9, fell)
    for s in (-1, 1):
        for y in (14, 17):
            _strich(b, 19.5 + s * 11.5, y, 19.5 + s * 9, y, dunkel)
        _strich(b, 19.5 + s * 7, 13, 19.5 + s * 3, 14, dunkel)  # schwere Lider
        _strich(b, 19.5 + s * 6.5, 15, 19.5 + s * 3.5, 15, (255, 255, 180) if i != 3 else fell)
        b.punkt(round(19.5 + s * 4.5), 15, (0, 40, 0) if i != 3 else dunkel)
        for y in (18, 20):
            _strich(b, 19.5 + s * 8, y, 19.5 + s * 15, y + (y - 19), (220, 220, 230))
    _flaeche(b, 19, 17, 20, 18, (255, 90, 130))
    _strich(b, 17, 21, 19, 20, dunkel)
    _strich(b, 20, 20, 22, 21, dunkel)
    wackelt = i % 2
    _oval(b, 19.5 + wackelt, 6.5, 6, 3.4, (60, 150, 255))
    _flaeche(b, 18 + wackelt, 1, 21 + wackelt, 3, (150, 205, 255))
    _flaeche(b, 16 + wackelt, 5, 17 + wackelt, 6, WEISS)
    for k, (x, y) in enumerate(((5, 2), (32, 1), (1, 8), (36, 8))):
        if (k + i) % 2:
            _strich(b, x, y, x + 3, y, GELB)
            _strich(b, x + 3, y, x, y + 3, GELB)
            _strich(b, x, y + 3, x + 3, y + 3, GELB)


def _wuensche(b: _Bild, i: int) -> None:
    EFFEKTE["herzen"][1](b, i, _N)
    for k, (wort, f) in enumerate((("GLÜCK", GELB), ("LIEBE", ROSA), ("ERFOLG", TUERKIS))):
        _schrift(b, wort, 1 + k * 9, WEISS if k == i else f)


def bilder(neu: int) -> dict[str, tuple[str, Film]]:
    """Kennung, Name und Animation. Zählt die Kennungen von Silvester weiter, sie bleiben immer gleich."""
    return {
        _KENNUNG + k: v
        for k, v in {
            "14": ("1. Januar", _rahmen(_kalender, 900)),
            "15": (f"Sonnenaufgang {neu}", _morgen(neu)),
            "16": ("Feuerwerk über der Stadt", _rahmen(_stadt)),
            "17": ("Sektkorken knallt", _rahmen(_korken)),
            "18": ("Marienkäfer", _rahmen(_marienkaefer)),
            "19": ("Hufeisen", _rahmen(_hufeisen)),
            "20": ("Fliegenpilz", _rahmen(_pilz, 600)),
            "21": ("Schornsteinfeger", _rahmen(_feger)),
            "22": ("Glückscent", _rahmen(_cent, 400)),
            "23": ("Schneemann feiert", _rahmen(_schneemann)),
            "24": ("Wunderkerzen", _rahmen(_wunderkerzen, 300)),
            "25": (f"Luftballons {neu}", _ballons(neu)),
            "26": (f"Aus {neu - 1} wird {neu}", _wechsel(neu)),
            "27": ("Kater am Neujahrsmorgen", _rahmen(_kater, 700)),
            "28": ("Glück, Liebe, Erfolg", _rahmen(_wuensche, 700)),
            "29": (f"Alles Gute {neu}", _worte([("ALLES", 0, GRUEN, 5, 8), ("GUTE", 9, TUERKIS, 5, 8), (str(neu), 18, GELB, 6, 8)], "konfetti")),
        }.items()
    }


