"""Bilder für die Abläufe des Lichtvorhangs: Schrift, Uhr, Countdown und Effekte auf 40 x 26 Punkten.

Reine Rechnerei ohne Home Assistant. Ein Bild sind 40 * 26 * 3 Bytes, eine Animation ist eine Liste aus (Millisekunden, Bild).
"""

from __future__ import annotations

from collections.abc import Callable
import colorsys
import math
import random

BREIT, HOCH = 40, 26
type Farbe = tuple[int, int, int]
type Film = list[tuple[int, bytes]]
type Maske = set[tuple[int, int]]

# Fünf Spalten je Zeichen, unterstes Bit ist oben
_SCHRIFT = {
    "A": "7E1111117E", "B": "7F49494936", "C": "3E41414122", "D": "7F4141221C", "E": "7F49494941", "F": "7F09090901", "G": "3E4149497A",
    "H": "7F0808087F", "I": "00417F4100", "J": "2040413F01", "K": "7F08142241", "L": "7F40404040", "M": "7F020C027F", "N": "7F0408107F",
    "O": "3E4141413E", "P": "7F09090906", "Q": "3E4151215E", "R": "7F09192946", "S": "4649494931", "T": "01017F0101", "U": "3F4040403F",
    "V": "1F2040201F", "W": "3F4038403F", "X": "6314081463", "Y": "0708700807", "Z": "6151494543", "Ä": "7D1212127D", "Ö": "3D4242423D",
    "Ü": "3D4040403D", "0": "3E5149453E", "1": "00427F4000", "2": "4261514946", "3": "2141454B31", "4": "1814127F10", "5": "2745454539",
    "6": "3C4A494930", "7": "0171090503", "8": "3649494936", "9": "064949291E", " ": "000000", ":": "3636", ".": "6060", ",": "5030",
    "!": "5F", "?": "0201510906", "-": "08080808", "+": "08083E0808", "'": "0503", "°": "06090906", "/": "2010080402", "&": "3649552250",
    "%": "2313086462", "(": "1C2241", ")": "41221C", "*": "14083E0814", "=": "1414141414", "♥": "0E1F3E1F0E", "€": "143E555541", "#": "147F147F14",
}  # fmt: skip


def _sauber(text: str) -> str:
    text = text.replace("❤️", "♥").replace("❤", "♥").replace("ß", "SS").replace("–", "-").replace("’", "'").upper()
    return "".join(z for z in text if z in _SCHRIFT)


def _maske(text: str, breit: int = 5, hoch: int = 7) -> tuple[Maske, int]:
    """Gesetzte Punkte und Breite einer Zeile. Größere Schrift entsteht durch Strecken."""
    punkte: Maske = set()
    x = 0
    for z in _sauber(text):
        spalten = bytes.fromhex(_SCHRIFT[z])
        b = max(1, round(len(spalten) * breit / 5))
        for i in range(b):
            for j in range(hoch):
                if spalten[i * len(spalten) // b] >> (j * 7 // hoch) & 1:
                    punkte.add((x + i, j))
        x += b + 1
    return punkte, max(0, x - 1)


def _zeilen(text: str) -> tuple[Maske, bool]:
    """Den Text mittig und so groß wie möglich setzen. False, wenn er nicht auf den Vorhang passt."""
    worte = _sauber(text).split()
    if not worte:
        return set(), True
    for breit, hoch in ((10, 20), (10, 14), (9, 16), (8, 14), (7, 12), (6, 10), (5, 7)):
        zeilen = [""]
        for w in worte:
            probe = f"{zeilen[-1]} {w}".strip()
            if _maske(probe, breit, hoch)[1] <= BREIT:
                zeilen[-1] = probe
            else:
                zeilen.append(w)
        abstand = 1 if hoch < 10 else 2
        hoehe = len(zeilen) * (hoch + abstand) - abstand
        teile = [_maske(z, breit, hoch) for z in zeilen]
        if hoehe > HOCH or any(b > BREIT for _, b in teile):
            continue
        oben = (HOCH - hoehe) // 2
        return {(x + (BREIT - b) // 2, y + oben + n * (hoch + abstand)) for n, (m, b) in enumerate(teile) for x, y in m}, True
    return set(), False


def _dunkler(f: Farbe, k: float) -> Farbe:
    return (int(f[0] * k), int(f[1] * k), int(f[2] * k))


class _Bild:
    def __init__(self) -> None:
        self.px = bytearray(BREIT * HOCH * 3)

    def punkt(self, x: int, y: int, f: Farbe) -> None:
        if 0 <= x < BREIT and 0 <= y < HOCH:
            i = (y * BREIT + x) * 3
            self.px[i : i + 3] = bytes(f)

    def schrift(self, maske: Maske, f: Farbe, rand: bool) -> None:
        if rand:  # dunkler Saum, damit man die Schrift vor einem Effekt lesen kann
            for x, y in maske:
                for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, 1), (-1, 1), (1, -1)):
                    self.punkt(x + dx, y + dy, (0, 0, 0))
        for x, y in maske:
            self.punkt(x, y, f)


# ----- Effekte: malen Bild i von n, das letzte geht wieder ins erste über
_BUNT: tuple[Farbe, ...] = ((255, 40, 40), (255, 170, 0), (60, 255, 60), (0, 190, 255), (200, 60, 255), (255, 80, 170))


def _feuerwerk(b: _Bild, i: int, n: int) -> None:
    z = random.Random(7)
    for r in range(6):
        x, y, f = z.randrange(5, 35), z.randrange(5, 13), _BUNT[r]
        t = (i / n + r / 6) % 1 * 1.6
        if t < 0.35:  # Rakete steigt auf
            hoch = round(HOCH - (HOCH - y) * t / 0.35)
            b.punkt(x, hoch, (255, 230, 160))
            b.punkt(x, hoch + 1, (140, 80, 20))
        elif t < 1.1:
            k = (t - 0.35) / 0.75
            for a in range(12):
                w = a * math.pi / 6
                for zurueck, hell in ((0, 1.0), (1.2, 0.45)):
                    rad = max(0.0, 9 * (1 - (1 - k) ** 2) - zurueck)
                    b.punkt(round(x + math.cos(w) * rad), round(y + math.sin(w) * rad * 0.9 + 3 * k * k), _dunkler(f, hell * (1 - k * 0.75)))


def _fallend(farben: tuple[Farbe, ...], anzahl: int, weit: int, lang: int = 1) -> Callable[[_Bild, int, int], None]:
    def malen(b: _Bild, i: int, n: int) -> None:
        z = random.Random(3)
        for k in range(anzahl):
            x, y, runden, f = z.randrange(BREIT), z.randrange(HOCH), z.randint(1, weit), farben[k % len(farben)]
            for s in range(lang):
                b.punkt(x, (y + round(i / n * runden * HOCH) - s) % HOCH, _dunkler(f, 1 - s / lang * 0.7))

    return malen


def _sterne(b: _Bild, i: int, n: int) -> None:
    z = random.Random(5)
    for _ in range(70):
        x, y, p, f = z.randrange(BREIT), z.randrange(HOCH), z.random(), z.choice(((255, 255, 255), (255, 220, 150), (150, 190, 255)))
        b.punkt(x, y, _dunkler(f, 0.15 + 0.85 * (0.5 + 0.5 * math.sin((i / n + p) * 2 * math.pi)) ** 2))


def _herzen(b: _Bild, i: int, n: int) -> None:
    z = random.Random(11)
    herz = ((1, 0), (3, 0), (0, 1), (1, 1), (2, 1), (3, 1), (4, 1), (0, 2), (1, 2), (2, 2), (3, 2), (4, 2), (1, 3), (2, 3), (3, 3), (2, 4))
    for k in range(9):
        x, y = (k * 9) % BREIT + z.randrange(3) - 2, (z.randrange(HOCH + 6) - round(i / n * (HOCH + 6))) % (HOCH + 6) - 5
        for dx, dy in herz:
            b.punkt(x + dx, y + dy, ((255, 30, 60), (255, 90, 150), (200, 0, 40))[k % 3])


def _regenbogen(b: _Bild, i: int, n: int) -> None:
    farben = [tuple(int(255 * c) for c in colorsys.hsv_to_rgb(h / 12, 1, 0.8)) for h in range(12)]
    for y in range(HOCH):
        for x in range(BREIT):
            b.punkt(x, y, farben[int((x + y) / 6 + i / n * 12) % 12])  # type: ignore[arg-type]


def _feuer(b: _Bild, i: int, n: int) -> None:
    w = i / n * 2 * math.pi
    for x in range(BREIT):
        h = 11 + 3 * math.sin(x * 0.7 + w * 2) + 3 * math.sin(x * 0.31 - w * 3) + 2 * math.sin(x * 1.7 + w * 5)
        for y in range(HOCH):
            k = (HOCH - y) / h
            if k < 1:
                b.punkt(x, y, (255, 220, 90) if k < 0.3 else (255, 130, 10) if k < 0.65 else (200, 40, 0))


EFFEKTE: dict[str, tuple[str, Callable[[_Bild, int, int], None]]] = {
    "feuerwerk": ("Feuerwerk", _feuerwerk),
    "konfetti": ("Konfetti", _fallend(_BUNT, 60, 2)),
    "sterne": ("Sternenhimmel", _sterne),
    "schnee": ("Schneefall", _fallend(((255, 255, 255), (160, 200, 255)), 45, 1)),
    "herzen": ("Herzen", _herzen),
    "regenbogen": ("Regenbogen", _regenbogen),
    "regen": ("Regen", _fallend(((60, 130, 255), (120, 180, 255)), 32, 3, 3)),
    "goldregen": ("Goldregen", _fallend(((255, 180, 40), (255, 230, 140)), 26, 2, 5)),
    "feuer": ("Feuer", _feuer),
}


def film(maske: Maske, farbe: Farbe, hinter: str, bilder: int) -> Film:
    """Stehende Schrift, auf Wunsch vor einem Effekt."""
    n = min(bilder, 20) if hinter in EFFEKTE else 1
    out = []
    for i in range(n):
        b = _Bild()
        if hinter in EFFEKTE:
            EFFEKTE[hinter][1](b, i, n)
        b.schrift(maske, farbe, hinter in EFFEKTE)
        out.append((200 if n > 1 else 1000, bytes(b.px)))
    return out


def text(t: str, farbe: Farbe, hinter: str, lauf: bool, bilder: int) -> Film:
    """Text so groß wie möglich. Laufschrift nur, wenn sie mit den erlaubten Bildern noch flüssig ist, sonst Wort für Wort."""
    maske, passt = _zeilen(t)
    if passt and not lauf:
        return film(maske, farbe, hinter, bilder)
    maske, breit = _maske(t, 10, 14)
    schritt = math.ceil((breit + BREIT) / bilder)
    if schritt > 3:
        maske, breit = _maske(t)
        schritt = math.ceil((breit + BREIT) / bilder)
    hoch = 14 if any(y > 6 for _, y in maske) else 7
    if schritt <= 3:
        n = math.ceil((breit + BREIT) / schritt)
        out = []
        for i in range(n):
            b = _Bild()
            if hinter in EFFEKTE:
                EFFEKTE[hinter][1](b, i, n)
            b.schrift({(x + BREIT - i * schritt, y + (HOCH - hoch) // 2) for x, y in maske}, farbe, hinter in EFFEKTE)
            out.append((max(100, 60 * schritt), bytes(b.px)))
        return out
    teile = [w[i : i + 6] for w in _sauber(t).split() for i in range(0, len(w), 6)][:bilder]
    je = max(1, min(5, bilder // len(teile))) if hinter in EFFEKTE else 1
    out = []
    for nr, w in enumerate(teile):
        for i in range(je):
            b = _Bild()
            if hinter in EFFEKTE:
                EFFEKTE[hinter][1](b, nr * je + i, len(teile) * je)
            b.schrift(_zeilen(w)[0], farbe, hinter in EFFEKTE)
            out.append((1000 // je, bytes(b.px)))
    return out


def rest(sek: int, farbe: Farbe, gross: bool) -> bytes:
    """Ein Bild des Countdowns: groß die Sekunden, sonst Minuten oder Stunden mit einem Balken für die laufende Minute."""
    b = _Bild()
    if gross:
        maske, _ = _zeilen(str(sek))
        b.schrift(maske, (255, 40, 30) if sek <= 10 else farbe, False)
        return bytes(b.px)
    s = f"{sek // 3600}:{sek // 60 % 60:02}:{sek % 60:02}" if sek >= 3600 else f"{sek // 60}:{sek % 60:02}"
    b.schrift(_zeilen(s)[0], farbe, False)
    for x in range(round((sek % 60 or 60) / 60 * BREIT)):
        b.punkt(x, HOCH - 1, _dunkler(farbe, 0.5))
    return bytes(b.px)
