"""Strichcodes und Warengruppen. Ohne Home Assistant, weil auch der Bau der Produktliste (.github/produkte) das hier benutzt."""

from __future__ import annotations

import html
import re

# Zeile in der Produktliste und Spalte in der Datenbank, in dieser Reihenfolge
SPALTEN = ("ean", "name", "marke", "menge", "gruppe", "kategorien", "lagerung", "herkunft")
LAENGE = {"name": 160, "marke": 80, "menge": 40, "gruppe": 40, "kategorien": 200, "lagerung": 12, "herkunft": 40}

TIEFGEKUEHLT = "tiefgekühlt"
KUEHL = "gekühlt"

# Schlagwörter in den englischen Kategorien von Open Food Facts. Die genaueste Kategorie steht hinten und entscheidet
_GRUPPEN = (
    ("Tiernahrung", r"pet-food|cat-food|dog-food|animal-food"),
    ("Babynahrung", r"baby-foods|baby-milks|infant-formulas"),
    ("Kaffee & Tee", r"coffees|(?<!iced-)teas\b|tea-bags|herbal-teas|instant-coffee|coffee-(?:pods|capsules)"),
    ("Fertig Suppen", r"soups|broths|bouillons"),
    ("Fertig Soßen", r"sauces|ketchup|mayonnaises|mustards|dressings|pestos|gravies|dips|guacamoles|hummus"),
    ("Fertig Gerichte", r"meals|pizzas|sandwiches|lasagnas|prepared-salads|ravioli|filled-pastas|instant-noodles|breaded-products"),
    ("Gewürze", r"spices|seasonings|salts|dried-herbs|aromatic-herbs|spice-mix"),
    ("Snacks", r"salty-snacks|crisps|crackers|popcorn|pretzels|nuts\b"),
    ("Süßigkeiten", r"chocolates|chocolate-(?!cereals)|candies|confectioneries|biscuits|cakes|sweet-snacks|ice-creams|desserts|bars\b|chewing-gum"),
    ("Getränke", r"beverages|waters|juices|sodas|beers|wines|alcoholic|syrups|drinks|nectars"),
    ("Fisch", r"fishes|seafood|fish-fillets|tunas|salmons"),
    ("Fleisch & Wurst", r"meats|sausages|hams|poultries|charcuterie|salami"),
    ("Milchprodukte & Eier", r"dairies|cheeses|yogurts|milks|butters|creams\b|quarks|eggs"),
    ("Brot & Backwaren", r"breads|bakery|pastries|toasts|buns|rolls\b"),
    ("Frühstück", r"breakfast-cereals|mueslis|jams|marmalades|honeys|spreads|cereal-flakes"),
)
# Zählen nur, wenn nichts Genaueres passt
_GROB = (
    ("Zutaten", r"flours|sugars|sweeteners|oils|fats|vinegars|pastas|noodles|rices?\b|cereals|baking|starches|yeasts"),
    ("Obst", r"fruits\b"),
    ("Gemüse", r"vegetables\b|legumes|potatoes|mushrooms|tomatoes|onions|olives|pickles"),
)
# Diese Oberbegriffe sagen nichts
_ALLERLEI = {
    "en:plant-based-foods-and-beverages", "en:plant-based-foods", "en:cereals-and-potatoes", "en:fruits-and-vegetables-based-foods", "en:snacks",
}  # fmt: skip
# Über die Hälfte der Produkte hat keine Kategorie. Dann hilft der Name: Im Deutschen steht das Entscheidende am Wortende
_WORTE = (
    ("Körperpflege", r"shampoo|duschgel|duschbad|handcreme|gesichtscreme|körpercreme|bodylotion|deo|deodorant|zahnpasta|zahncreme|sonnenmilch|seife|cleansing"),
    ("Tiernahrung", r"katzenfutter|hundefutter|tiernahrung|tierfutter|trockenfutter|nassfutter"),
    ("Kaffee & Tee", r"kaffee|café|cafe|coffee|espresso|cappuccino|(?<!eis)tee|\btea|\bpads"),
    ("Fertig Suppen", r"suppe|eintopf|brühe|bouillon|soup"),
    ("Fertig Soßen", r"soße|sauce|ketchup|senf|mayonnaise|mayo|dressing|pesto|aioli|hummus|guacamole"),
    ("Fertig Gerichte", r"pizza|lasagne|ravioli|tortellini|maultaschen|flammkuchen|burger|nuggets|gulasch|curry|salat|baguette|bolognese|frikadellen"),
    ("Gewürze", r"gewürz|gewürzsalz|meersalz|salz|pfeffer|oregano|basilikum|paprika edelsüß|kräuter"),
    ("Snacks", r"chips|nüsse|erdnüsse|cashewkerne|cashews|mandeln|pistazien|cracker|popcorn|salzstangen|flips|brezeln"),
    ("Süßigkeiten", r"schokolade|chocolate|schoko|kekse?|cookies?|bonbons?|fruchtgummi|lakritz|riegel|bar|waffeln|pudding|\beis|kuchen|pralinen|gummibärchen"),
    ("Getränke", r"saft|schorle|nektar|cola|limonade|limo|wasser|bier|pils|radler|(?<!sch)wein|sekt|drink|energy|smoothie|sirup|eistee|spezi|shake|juice"),
    ("Fisch", r"lachs|thunfisch|fisch|garnelen|hering|matjes|forelle|fischstäbchen|makrele"),
    ("Fleisch & Wurst", r"wurst|würstchen|schinken|salami|hähnchen|hähnchenbrust|putenbrust|hackfleisch|filet|steak|speck|bacon|schnitzel|aufschnitt|chicken"),
    ("Milchprodukte & Eier", r"joghurt|jogurt|yogurt|käse|milch|quark|skyr|butter|sahne|mozzarella|gouda|feta|camembert|kefir|eier|frischkäse|parmesan"),
    ("Brot & Backwaren", r"brot|brötchen|toast|wraps?|knäckebrot|ciabatta|croissants?"),
    ("Frühstück", r"müsli|marmelade|konfitüre|honig|cornflakes|haferflocken|porridge|aufstrich|granola"),
)
_WORTE_GROB = (
    ("Zutaten", r"mehl|zucker|öl|essig|nudeln|spaghetti|penne|tagliatelle|fusilli|reis|stärke|backpulver|hefe|couscous|bulgur"),
    ("Obst", r"äpfel|apfel|bananen?|beeren|erdbeeren|himbeeren|ananas|mango|aprikosen|pfirsiche|orangen|trauben|kirschen|datteln|rosinen"),
    ("Gemüse", r"tomaten|gurken|mais|bohnen|erbsen|linsen|zwiebeln|kartoffeln|möhren|karotten|spinat|kohl|oliven|champignons|gemüse|paprika|kichererbsen"),
)


def _bauen(gruppen: tuple[tuple[str, str], ...], muster: str) -> tuple[tuple[str, re.Pattern[str]], ...]:
    return tuple((g, re.compile(muster.format(r))) for g, r in gruppen)


_TAGS = tuple(_bauen(g, r"(?:^|[\-:])(?:{})") for g in (_GRUPPEN, _GROB))
_NAMEN = tuple(_bauen(g, r"(?:{})\b") for g in (_WORTE, _WORTE_GROB))
_KALT = re.compile(r"refrigerated|fresh-meats|cheeses|yogurts|butters|charcuterie|sausages|hams|quarks|chilled")
_FROST = re.compile(r"frozen|ice-creams")
_HALTBAR = re.compile(r"canned|preserves|uht|powder|h-milch|haltbar|kondens|pulver|dose|konserve", re.IGNORECASE)
_KALTE_GRUPPEN = {"Fleisch & Wurst", "Milchprodukte & Eier"}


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


def _aus_tags(tags: list[str]) -> str:
    for gruppen in _TAGS:
        for t in reversed(tags):
            for g, r in gruppen:
                if r.search(t):
                    return g
    return ""


def _aus_namen(name: str) -> str:
    """Das erste passende Wort zählt, und was hinter „mit“ oder „in“ steht, erst danach: „Oliven in Wasser“ sind kein Getränk."""
    ganz = name.lower()
    for text in dict.fromkeys((re.split(r"\s(?:in|mit|with|aus|&|und)\s", ganz)[0], ganz)):
        for gruppen in _NAMEN:
            treffer = [(m.end(), i, g) for i, (g, r) in enumerate(gruppen) if (m := r.search(text))]
            if treffer:
                return min(treffer)[2]
    return ""


def einordnen(tags: str, name: str = "") -> tuple[str, str]:
    """Gruppe und Lagerung aus den Kategorien, zum Beispiel „en:frozen-foods,en:pizzas“, sonst aus dem Namen."""
    t = tags.lower()
    gruppe = _aus_tags([x for x in t.split(",") if x not in _ALLERLEI]) or _aus_namen(name)
    if _FROST.search(t) or "tiefgefroren" in name.lower() or "tiefkühl" in name.lower():
        return gruppe, TIEFGEKUEHLT
    kalt = _KALT.search(t) or gruppe in _KALTE_GRUPPEN
    return gruppe, KUEHL if kalt and not _HALTBAR.search(t + " " + name) else ""


def sauber(s: object, laenge: int) -> str:
    return " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", html.unescape(str(s or ""))).split())[:laenge].strip()


def produkt(roh: dict[str, object], herkunft: str, vorgabe: str = "") -> dict[str, str] | None:
    """Ein Eintrag aus Open Food Facts und seinen Geschwistern. Ohne Name oder gültigen Strichcode gibt es nichts."""
    code, name = ean(str(roh.get("code") or "")), sauber(roh.get("name"), LAENGE["name"])
    if not code or len(name) < 2:
        return None
    gruppe, lagerung = einordnen(str(roh.get("tags") or ""), name)
    menge = sauber(roh.get("menge"), LAENGE["menge"])
    kategorien = re.sub(r"\b[a-z]{2}:", "", str(roh.get("kategorien") or ""))
    return {
        "ean": code,
        "name": name,
        "marke": sauber(str(roh.get("marke") or "").split(",")[0], LAENGE["marke"]),
        "menge": "" if re.fullmatch(r"\d+\s*(?:pcs?|st|stück|unit)?\.?", menge, re.IGNORECASE) else menge,
        "gruppe": vorgabe or gruppe,
        "kategorien": sauber(re.sub(r"\s*,\s*", ", ", kategorien), LAENGE["kategorien"]),
        "lagerung": "" if vorgabe else lagerung,
        "herkunft": herkunft,
    }


def anzeigename(p: dict[str, str]) -> str:
    """So heißt es im Vorrat: Marke voran, wenn sie nicht schon im Namen steht."""
    marke, name = p["marke"], p["name"]
    return (name if not marke or marke.casefold() in name.casefold() else f"{marke} {name}")[:160]
