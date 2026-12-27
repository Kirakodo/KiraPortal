"""Baut die Produktliste für KiraPortal aus den freien Daten von Open Food Facts, Open Beauty Facts, Open Products Facts und Open Pet Food Facts.

Hinein kommt, was in Deutschland, Österreich oder der Schweiz verkauft wird oder dort seinen Strichcode bekommen hat.
Alles andere schlägt KiraPortal beim Scannen im Internet nach. Lizenz der Daten: ODbL 1.0.
"""

from __future__ import annotations

from collections import Counter
import csv
import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).parents[2] / "custom_components" / "kiraportal"))
from warenkunde import SPALTEN, produkt  # noqa: E402

QUELLEN = (
    ("Open Beauty Facts", "openbeautyfacts", "Körperpflege", 0),
    ("Open Products Facts", "openproductsfacts", "Haushalt", 0),
    ("Open Pet Food Facts", "openpetfoodfacts", "Tiernahrung", 0),
    ("Open Food Facts", "openfoodfacts", "", 100_000),
)
SPALTEN_ROH = ("code", "product_name", "brands|brands_en", "quantity", "categories|categories_en", "categories_tags", "countries_tags")
LAENDER = ("en:germany", "en:austria", "en:switzerland")


def hiesig(code: str, laender: str) -> bool:
    return any(land in laender for land in LAENDER) or (len(code) == 13 and (400 <= int(code[:3]) <= 440 or code[:2] in ("90", "91", "76")))


def lesen(name: str, seite: str, gruppe: str) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    anfrage = urllib.request.Request(f"https://static.{seite}.org/data/en.{seite}.org.products.csv.gz", headers={"User-Agent": "Barcode-List-Builder/1.0"})
    with urllib.request.urlopen(anfrage, timeout=120) as r, gzip.GzipFile(fileobj=r) as g:
        zeilen = csv.reader(io.TextIOWrapper(g, "utf-8", errors="replace", newline="\n"), delimiter="\t", quoting=csv.QUOTE_NONE)
        kopf = next(zeilen)
        # Die Geschwister von Open Food Facts lassen einige Spalten weg, dort gilt die zweite
        spalten = [next((x for x in w.split("|") if x in kopf), w) for w in SPALTEN_ROH]
        if fehlt := [x for x in spalten if x not in kopf]:
            sys.exit(f"{name} hat keine Spalten {fehlt}, sondern: {str(kopf)[:1500]}")
        code, titel, marke, menge, kategorien, tags, laender = map(kopf.index, spalten)
        for z in zeilen:
            if len(z) != len(kopf):
                continue
            roh = {"code": z[code], "name": z[titel], "marke": z[marke], "menge": z[menge], "kategorien": z[kategorien], "tags": z[tags]}
            p = produkt(roh, name, gruppe)
            if p and hiesig(p["ean"], z[laender]):
                out[p["ean"]] = p
    return out


def main() -> None:
    csv.field_size_limit(10_000_000)
    ziel = Path(sys.argv[1])
    ziel.mkdir(parents=True, exist_ok=True)
    alle: dict[str, dict[str, str]] = {}
    for name, seite, gruppe, mindestens in QUELLEN:
        neu = lesen(name, seite, gruppe)
        print(f"{name}: {len(neu)}")
        if len(neu) < mindestens:
            sys.exit(f"{name} liefert zu wenig, die alte Liste bleibt.")
        alle = neu | alle  # Was in einer der kleinen Listen steht, ist dort besser eingeordnet
    text = "".join("\t".join(alle[c][s] for s in SPALTEN) + "\n" for c in sorted(alle))
    daten = gzip.compress(text.encode(), 9, mtime=0)
    (ziel / "produkte.tsv.gz").write_bytes(daten)
    stand = {"stand": datetime.date.today().isoformat(), "anzahl": len(alle), "sha256": hashlib.sha256(daten).hexdigest(), "spalten": SPALTEN}
    (ziel / "produkte.json").write_text(json.dumps(stand, indent=1) + "\n")
    print(json.dumps(stand), f"{len(daten) / 1e6:.1f} MB, ausgepackt {len(text) / 1e6:.1f} MB")
    print(Counter(p["gruppe"] or "(ohne)" for p in alle.values()).most_common())
    print(Counter(p["lagerung"] or "(normal)" for p in alle.values()).most_common())
    for g in sorted({p["gruppe"] for p in alle.values()}):
        namen = [p["name"][:40] for p in alle.values() if p["gruppe"] == g]
        print(g or "(ohne)", "::", " | ".join(namen[:: len(namen) // 12 + 1]))


if __name__ == "__main__":
    main()
