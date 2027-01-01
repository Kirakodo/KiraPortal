"""Kleiner PDF-Schreiber für Tabellen: Standardschrift Helvetica, keine Zusatzpakete.

Eine Zusatzbibliothek müsste Home Assistant bei jedem Benutzer nachladen. Gebraucht werden nur Text, Linien und
Flächen auf A4; Zeichen außerhalb von Windows-1252 werden so gut es geht ersetzt.
"""

from __future__ import annotations

import unicodedata

BREIT, HOCH = 595.28, 841.89  # A4 hoch in Punkt

# Zeichenbreiten aus den Helvetica-Tabellen (AFM), Zeichen 32 bis 126, in Tausendstel der Schriftgröße
_NORMAL = (
    "278 278 355 556 556 889 667 191 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 278 278 "
    "584 584 584 556 1015 667 667 722 722 667 611 778 722 278 500 667 556 833 722 778 667 778 722 667 611 722 667 944 "
    "667 667 611 278 278 278 469 556 333 556 556 500 556 556 278 556 556 222 222 500 222 833 556 556 556 556 333 500 "
    "278 556 500 722 500 500 500 334 260 334 584"
)
_FETT = (
    "278 333 474 556 556 889 722 238 333 333 389 584 278 333 278 278 556 556 556 556 556 556 556 556 556 556 333 333 "
    "584 584 584 611 975 722 722 722 722 667 611 778 722 278 556 722 611 833 722 778 667 778 722 667 611 722 667 944 "
    "667 667 611 333 278 333 584 556 333 556 611 556 611 556 333 611 611 278 278 556 278 889 611 611 611 611 389 556 "
    "333 611 556 778 556 556 500 389 280 389 584"
)
_BREITEN = [{chr(32 + i): int(b) for i, b in enumerate(t.split())} for t in (_NORMAL, _FETT)]
_SONST = {"ß": 611, "×": 584, "µ": 556, "½": 834, "¼": 834, "¾": 834, "–": 556, "„": 500, "“": 500, "·": 278, "…": 1000}
_ERSATZ = str.maketrans({"μ": "µ", "→": "-", "≥": ">", "≤": "<", "\u202f": " ", "\u00a0": " ", "\n": " ", "\r": " "})


def _sauber(text: str) -> str:
    text = unicodedata.normalize("NFC", str(text)).translate(_ERSATZ)
    return "".join(z for z in text.encode("cp1252", "replace").decode("cp1252") if z >= " ")


def breite(text: str, groesse: float, fett: bool = False) -> float:
    b = _BREITEN[fett]
    return sum(b.get(z) or _SONST.get(z) or b.get(unicodedata.normalize("NFD", z)[0], 600)
               for z in _sauber(text)) * groesse / 1000


def umbrechen(text: str, platz: float, groesse: float, fett: bool = False) -> list[str]:
    """Text auf die Spaltenbreite verteilen; zu lange Wörter werden geteilt, nichts wird abgeschnitten."""
    zeilen, zeile = [], ""
    for wort in _sauber(text).split():
        versuch = f"{zeile} {wort}".strip()
        if breite(versuch, groesse, fett) <= platz:
            zeile = versuch
            continue
        if zeile:
            zeilen.append(zeile)
        while breite(wort, groesse, fett) > platz and len(wort) > 1:
            n = next(i for i in range(len(wort) - 1, 0, -1) if i == 1 or breite(wort[:i], groesse, fett) <= platz)
            zeilen.append(wort[:n])
            wort = wort[n:]
        zeile = wort
    return [*zeilen, zeile] if zeile or not zeilen else zeilen


class Pdf:
    """Seiten mit Text, Linien und Flächen; Ursprung oben links."""

    def __init__(self, titel: str) -> None:
        self.titel = titel
        self.seiten: list[list[str]] = []

    def seite(self) -> None:
        self.seiten.append([])

    def text(self, x: float, y: float, text: str, groesse: float = 9, *, fett: bool = False, grau: float = 0) -> None:
        """y ist die Grundlinie."""
        t = _sauber(text).replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
        self.seiten[-1].append(
            f"{grau:.2f} g BT /F{2 if fett else 1} {groesse:.2f} Tf {x:.2f} {HOCH - y:.2f} Td ({t}) Tj ET")

    def flaeche(self, x: float, y: float, b: float, h: float, grau: float) -> None:
        self.seiten[-1].append(f"{grau:.2f} g {x:.2f} {HOCH - y - h:.2f} {b:.2f} {h:.2f} re f")

    def rahmen(self, x: float, y: float, b: float, h: float) -> None:
        self.seiten[-1].append(f"0.35 G 0.6 w {x:.2f} {HOCH - y - h:.2f} {b:.2f} {h:.2f} re S")

    def fertig(self) -> bytes:
        n = len(self.seiten)
        titel = _sauber(self.titel).encode("utf-16-be").hex()
        objekte = [
            b"<< /Type /Catalog /Pages 2 0 R /Lang (de-DE) >>",
            f"<< /Type /Pages /Count {n} /Kids [{' '.join(f'{6 + 2 * i} 0 R' for i in range(n))}] >>".encode(),
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
            b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>",
            f"<< /Title <FEFF{titel}> /Producer (KiraPortal) >>".encode(),
        ]
        for i, befehle in enumerate(self.seiten):
            inhalt = "\n".join(befehle).encode("cp1252", "replace")
            objekte.append(
                f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {BREIT} {HOCH}] /Contents {7 + 2 * i} 0 R "
                "/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> >>".encode())
            objekte.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(inhalt), inhalt))
        out, stellen = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n"), []
        for i, o in enumerate(objekte, 1):
            stellen.append(len(out))
            out += b"%d 0 obj\n%s\nendobj\n" % (i, o)
        start = len(out)
        out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objekte) + 1)
        out += b"".join(b"%010d 00000 n \n" % s for s in stellen)
        out += b"trailer\n<< /Size %d /Root 1 0 R /Info 5 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objekte) + 1, start)
        return bytes(out)
