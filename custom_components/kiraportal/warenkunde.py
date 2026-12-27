"""Strichcodes und Warengruppen. Ohne Home Assistant, weil auch der Bau der Produktliste (.github/produkte) das hier benutzt."""

from __future__ import annotations

import re

# Zeile in der Produktliste und Spalte in der Datenbank, in dieser Reihenfolge
SPALTEN = ("ean", "name", "marke", "menge", "gruppe", "kategorien", "lagerung", "herkunft")
LAENGE = {"name": 160, "marke": 80, "menge": 40, "gruppe": 40, "kategorien": 200, "lagerung": 12, "herkunft": 40}

TIEFGEKUEHLT = "tiefgekühlt"
KUEHL = "gekühlt"

# Die erste Gruppe, zu der ein Schlagwort passt, gilt. Die Schlagwörter stehen in den englischen Kategorien von Open Food Facts
_GRUPPEN = (
    ("Tiernahrung", r"pet-food|cat-food|dog-food|animal-food"),
    ("Babynahrung", r"baby-foods|baby-milks|infant-formulas"),
    ("Kaffee & Tee", r"coffees|(?<!iced-)teas\b|tea-bags|herbal-teas|instant-coffee|coffee-(?:pods|capsules)"),
    ("Fertig Suppen", r"soups|broths|bouillons|noodle-soups"),
    ("Fertig Soßen", r"sauces|ketchup|mayonnaises|mustards|dressings|pestos|gravies|dips"),
    ("Fertig Gerichte", r"meals|pizzas|sandwiches|lasagnas|prepared-salads|ravioli|filled-pastas|instant-noodles|breaded-products"),
    ("Gewürze", r"spices|condiments-mix|seasonings|salts|peppers-spice|dried-herbs|culinary-plants|aromatic-herbs"),
    ("Snacks", r"salty-snacks|crisps|chips-and-fries|crackers|popcorn|pretzels|appetizers|nuts-and-their-products|nuts\b"),
    ("Süßigkeiten", r"chocolates|candies|confectioneries|biscuits|cakes|sweet-snacks|ice-creams|desserts|bars\b|chewing-gum"),
    ("Getränke", r"beverages|waters|juices|sodas|beers|wines|alcoholic|syrups-for-drinks|drinks"),
    ("Fisch", r"fishes|seafood|fish-fillets|tunas|salmons"),
    ("Fleisch & Wurst", r"meats|sausages|hams|poultries|charcuterie|salami"),
    ("Milchprodukte & Eier", r"dairies|cheeses|yogurts|milks|butters|creams\b|quarks|eggs"),
    ("Brot & Backwaren", r"breads|bakery|pastries|toasts|buns|rolls\b"),
    ("Frühstück", r"breakfast-cereals|mueslis|jams|honeys|sweet-spreads|spreads|cereal-flakes"),
    ("Obst", r"fruits\b(?!-and-vegetables)"),
    ("Gemüse", r"vegetables\b|legumes|potatoes|mushrooms|tomatoes"),
    ("Zutaten", r"flours|sugars|sweeteners|oils|fats|vinegars|pastas|rices?\b|cereals|baking|starches|yeasts|plant-based-foods|groceries|canned-foods"),
)
_GRUPPEN_RE = tuple((g, re.compile(rf"(?:^|[,\-:])(?:{r})")) for g, r in _GRUPPEN)
_KALT = re.compile(r"refrigerated|fresh-meats|fresh-cheeses|cheeses|yogurts|butters|charcuterie|sausages|hams|quarks|chilled")
_FROST = re.compile(r"frozen|ice-creams")


def ean(code: str) -> str:
    """Einheitliche Schreibweise mit 8, 13 oder 14 Stellen. Leer, wenn es kein gültiger Strichcode ist (Prüfziffer)."""
    code = code.strip()
    if not re.fullmatch(r"\d{8,14}", code, re.ASCII):
        return ""
    if sum(int(z) * (3 if i % 2 else 1) for i, z in enumerate(reversed(code))) % 10:
        return ""
    kern = code.lstrip("0")
    if len(kern) < 6:
        return ""
    kern = kern.zfill(8 if len(kern) <= 8 else 13)
    return "" if len(kern) == 13 and kern[0] == "2" else kern  # 2… druckt jeder Laden selbst, etwa auf Käse von der Theke


def einordnen(tags: str) -> tuple[str, str]:
    """Gruppe und Lagerung aus den Kategorien, zum Beispiel „en:frozen-foods,en:pizzas“."""
    t = tags.lower()
    gruppe = next((g for g, r in _GRUPPEN_RE if r.search(t)), "")
    return gruppe, TIEFGEKUEHLT if _FROST.search(t) else KUEHL if _KALT.search(t) else ""


def sauber(s: object, laenge: int) -> str:
    return " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", str(s or "")).split())[:laenge].strip()


def produkt(roh: dict[str, object], herkunft: str, vorgabe: str = "") -> dict[str, str] | None:
    """Ein Eintrag aus Open Food Facts und seinen Geschwistern. Ohne Name oder gültigen Strichcode gibt es nichts."""
    code, name = ean(str(roh.get("code") or "")), sauber(roh.get("name"), LAENGE["name"])
    if not code or len(name) < 2:
        return None
    gruppe, lagerung = einordnen(str(roh.get("tags") or ""))
    kategorien = re.sub(r"\b[a-z]{2}:", "", str(roh.get("kategorien") or ""))
    return {
        "ean": code,
        "name": name,
        "marke": sauber(str(roh.get("marke") or "").split(",")[0], LAENGE["marke"]),
        "menge": sauber(roh.get("menge"), LAENGE["menge"]),
        "gruppe": vorgabe or gruppe,
        "kategorien": sauber(re.sub(r"\s*,\s*", ", ", kategorien), LAENGE["kategorien"]),
        "lagerung": "" if vorgabe else lagerung,
        "herkunft": herkunft,
    }


def anzeigename(p: dict[str, str]) -> str:
    """So heißt es im Vorrat: Marke voran, wenn sie nicht schon im Namen steht."""
    marke, name = p["marke"], p["name"]
    return (name if not marke or marke.casefold() in name.casefold() else f"{marke} {name}")[:160]
