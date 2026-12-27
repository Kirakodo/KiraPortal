"""Baut die Produktliste für KiraPortal aus freien Daten, alle unter der Lizenz ODbL 1.0.

- Open Food Facts, Open Beauty Facts, Open Products Facts, Open Pet Food Facts: alles, weltweit
- Nudger (open4goods): Elektronik, Haushalt, Werkzeug und mehr. Dort stehen auch über hundert Millionen Einträge von Marktplätzen,
  viele mit erfundenen Strichcodes. Hinein kommt nur, was nach einem echten Hersteller aussieht, siehe „echt“
- Bücher mit deutscher ISBN, ebenfalls von Nudger

Die Zeilen gehen über Dateien und das Programm „sort“, im Speicher wären sie zu groß.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator
import csv
import datetime
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from typing import IO, Any
import urllib.request
import zipfile

sys.path.insert(0, str(Path(__file__).parents[2] / "custom_components" / "kiraportal"))
from warenkunde import LAENGE, SPALTEN, ean, produkt, sauber  # noqa: E402

FACTS = (  # Was in einer der kleinen Listen steht, ist dort besser eingeordnet, deshalb stehen sie vorn
    ("Open Beauty Facts", "openbeautyfacts", "Körperpflege", 10_000),
    ("Open Products Facts", "openproductsfacts", "Haushalt", 5_000),
    ("Open Pet Food Facts", "openpetfoodfacts", "Tiernahrung", 5_000),
    ("Open Food Facts", "openfoodfacts", "", 1_000_000),
)
SPALTEN_ROH = ("code", "product_name", "brands|brands_en", "quantity", "categories|categories_en", "categories_tags")
HOECHSTENS = 12_000_000
WAREN = 5_000_000
NUDGER = "https://data.nudger.fr/"
KEINE_MARKE = {
    "OEM", "MANOMANO FR", "MARQUE AUCUNE", "UNIVERSAL", "GENERIC", "GENERIQUE", "GÉNÉRIQUE", "SANS MARQUE", "NO NAME", "AUCUNE", "NONAME", "UNBRANDED",
}  # fmt: skip


def oeffnen(adresse: str) -> Any:
    return urllib.request.urlopen(urllib.request.Request(adresse, headers={"User-Agent": "Barcode-List-Builder/1.0"}), timeout=120)


def schreiben(datei: IO[str], rang: int, p: dict[str, str]) -> None:
    datei.write("\t".join((p["ean"], str(rang), *(p[s] for s in SPALTEN[1:]))) + "\n")


def facts(datei: IO[str], rang: int, name: str, seite: str, gruppe: str) -> int:
    n = 0
    with oeffnen(f"https://static.{seite}.org/data/en.{seite}.org.products.csv.gz") as r, gzip.GzipFile(fileobj=r) as g:
        zeilen = csv.reader(io.TextIOWrapper(g, "utf-8", errors="replace", newline="\n"), delimiter="\t", quoting=csv.QUOTE_NONE)
        kopf = next(zeilen)
        # Die Geschwister von Open Food Facts lassen einige Spalten weg, dort gilt die zweite
        spalten = [next((x for x in w.split("|") if x in kopf), w) for w in SPALTEN_ROH]
        if fehlt := [x for x in spalten if x not in kopf]:
            sys.exit(f"{name} hat keine Spalten {fehlt}, sondern: {str(kopf)[:1500]}")
        code, titel, marke, menge, kategorien, tags = map(kopf.index, spalten)
        for z in zeilen:
            if len(z) != len(kopf):
                continue
            roh = {"code": z[code], "name": z[titel], "marke": z[marke], "menge": z[menge], "kategorien": z[kategorien], "tags": z[tags]}
            if p := produkt(roh, name, gruppe):
                schreiben(datei, rang, p)
                n += 1
    return n


def nudger(name: str, ordner: str) -> Iterator[dict[str, str]]:
    """Die Zeilen einer Datei von Nudger. Die Datei muss ganz da sein, das Verzeichnis eines Zip steht hinten."""
    with tempfile.TemporaryFile(dir=ordner) as f:
        with oeffnen(NUDGER + name) as r:
            while teil := r.read(1 << 22):
                f.write(teil)
        with zipfile.ZipFile(f) as z, z.open(next(i for i in z.infolist() if i.filename.endswith(".csv"))) as c:
            yield from csv.DictReader(io.TextIOWrapper(c, "utf-8", errors="replace", newline=""))


def deutsch(code: str) -> bool:
    return len(code) == 13 and (400 <= int(code[:3]) <= 440 or code[:2] in ("90", "91", "76"))


def marke_schoen(marke: str) -> str:
    return marke.title() if marke.isupper() and len(marke) > 4 else marke


def waren(datei: IO[str], rang: int, ordner: str) -> int:
    """Zweimal durch: erst zählen, wie viele Produkte eine Marke unter derselben Herstellernummer hat, dann auswählen.

    Ein Hersteller hat viele Strichcodes mit gleichem Anfang. Erfundene verteilen sich über alle Nummern. Zuerst kommt,
    was mehrere Läden verkaufen, dann der Rest danach, wie groß der Anteil der Marke mit demselben Anfang ist, bis WAREN erreicht ist.
    """
    paare: Counter[int] = Counter()
    marken: Counter[str] = Counter()
    n = 0
    with tempfile.TemporaryFile("w+", encoding="utf-8", dir=ordner) as zwischen:
        for z in nudger("gtin-open-data.zip", ordner):
            marke = sauber(z["brand"], LAENGE["marke"])
            if not marke or marke.upper() in KEINE_MARKE or not z["name"]:
                continue
            code = ean(z["gtin"])
            if len(code) != 13 or code.startswith(("978", "979")):
                continue
            paar = hash((code[:7], marke.casefold())) & 0xFFFFFFFFFFFF
            paare[paar] += 1
            marken[marke.casefold()] += 1
            angebote = int(z["offers_count"] or 0)
            if angebote >= (1 if deutsch(code) else 2):
                name = sauber(z["name"], LAENGE["name"])
                zwischen.write(f"{code}\t{paar}\t{angebote}\t{marke_schoen(marke)}\t{name[:1].upper()}{name[1:]}\n")

        def guete(paar: str, angebote: str, marke: str) -> int:
            """200 mehrere Läden, 0 bis 100 Anteil mit gleichem Anfang, -1 taugt nichts."""
            gleiche, anteil = paare[int(paar)], 100 * paare[int(paar)] // max(marken[marke.casefold()], 1)
            if gleiche < (2 if int(angebote) >= 3 else 5) or (anteil < 1 and int(angebote) < 3):
                return -1
            return 200 if int(angebote) >= 2 else min(anteil, 100)

        zwischen.seek(0)
        stufen: Counter[int] = Counter()
        for zeile in zwischen:
            _code, paar_, angebote_, marke, _name = zeile.rstrip("\n").split("\t")
            stufen[guete(paar_, angebote_, marke)] += 1
        ab, summe = 201, 0
        for g in sorted((g for g in stufen if g >= 0), reverse=True):
            if summe and summe + stufen[g] > WAREN:
                break
            ab, summe = g, summe + stufen[g]
        zwischen.seek(0)
        for zeile in zwischen:
            code, paar_, angebote_, marke, name = zeile.rstrip("\n").split("\t")
            if guete(paar_, angebote_, marke) >= ab and len(name) > 2:
                schreiben(datei, rang, dict.fromkeys(SPALTEN, "") | {"ean": code, "name": name, "marke": marke, "herkunft": "Nudger"})
                n += 1
        print(f"Ab Güte {ab}:", sorted(stufen.items(), reverse=True))
    return n


def buecher(datei: IO[str], rang: int, ordner: str) -> int:
    n = 0
    for z in nudger("isbn-open-data.zip", ordner):
        code, titel = ean(z["isbn"]), sauber(z["title"], LAENGE["name"])
        if code.startswith("9783") and len(titel) > 2:
            leer = dict.fromkeys(SPALTEN, "")
            marke = sauber(z["editeur"].strip("[] "), LAENGE["marke"])
            schreiben(datei, rang, leer | {"ean": code, "name": titel[:1].upper() + titel[1:], "marke": marke, "gruppe": "Bücher", "herkunft": "Nudger"})
            n += 1
    return n


def main() -> None:
    csv.field_size_limit(10_000_000)
    ziel = Path(sys.argv[1])
    ziel.mkdir(parents=True, exist_ok=True)
    ordner = os.environ.get("RUNNER_TEMP") or tempfile.gettempdir()
    roh, fertig = Path(ordner, "roh.tsv"), Path(ordner, "sortiert.tsv")
    start = time.monotonic()
    with roh.open("w", encoding="utf-8", newline="\n") as f:
        teile = [(name, mindestens, lambda i=i, a=(name, seite, gruppe): facts(f, i, *a)) for i, (name, seite, gruppe, mindestens) in enumerate(FACTS)]
        teile += [("Nudger, Waren", 1_000_000, lambda: waren(f, 8, ordner)), ("Nudger, Bücher", 100_000, lambda: buecher(f, 9, ordner))]
        for name, mindestens, los in teile:
            n = los()
            print(f"{name}: {n} nach {time.monotonic() - start:.0f} s", flush=True)
            if n < mindestens:
                sys.exit(f"{name} liefert zu wenig, die alte Liste bleibt.")
    subprocess.run(["sort", "-S", "3G", "-T", ordner, "-o", fertig, roh], check=True, env=os.environ | {"LC_ALL": "C"})  # noqa: S603, S607
    roh.unlink()

    anzahl, laenge, letzte = 0, 0, ""
    zaehler = {s: Counter() for s in ("gruppe", "lagerung", "herkunft")}
    proben: dict[str, list[str]] = {}
    with fertig.open(encoding="utf-8", newline="\n") as f, gzip.GzipFile(ziel / "produkte.tsv.gz", "wb", 9, mtime=0) as g:
        for zeile in f:
            code, _rang, *rest = zeile.rstrip("\n").split("\t")
            if code == letzte:
                continue
            letzte = code
            daten = ("\t".join((code, *rest)) + "\n").encode()
            g.write(daten)
            anzahl += 1
            laenge += len(daten)
            p = dict(zip(SPALTEN, (code, *rest), strict=True))
            for s, c in zaehler.items():
                c[p[s] or "(ohne)"] += 1
            if anzahl % 9973 == 0:
                proben.setdefault(f"{p['herkunft']} / {p['gruppe']}", []).append(f"{p['marke'][:20]}: {p['name'][:50]}")
    with (ziel / "produkte.tsv.gz").open("rb") as f:
        summe = hashlib.file_digest(f, "sha256").hexdigest()
    stand = {"stand": datetime.date.today().isoformat(), "anzahl": anzahl, "sha256": summe, "spalten": SPALTEN}
    (ziel / "produkte.json").write_text(json.dumps(stand, indent=1) + "\n")
    print(json.dumps(stand), f"{(ziel / 'produkte.tsv.gz').stat().st_size / 1e6:.0f} MB, ausgepackt {laenge / 1e6:.0f} MB, {time.monotonic() - start:.0f} s")
    for c in zaehler.values():
        print(c.most_common())
    if anzahl > HOECHSTENS:
        sys.exit("Das sind zu viele für einen kleinen Home-Assistant-Server, die alte Liste bleibt.")
    for g, namen in sorted(proben.items()):
        print(g, "::", " | ".join(namen[:: len(namen) // 25 + 1]))


if __name__ == "__main__":
    main()
