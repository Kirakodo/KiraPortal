"""Stammdaten in Grocy: welche Felder es gibt, prüfen, speichern, löschen. Nur für Verwalter."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
import html
import re
from typing import Any

_UEBLICH = {"active": ["Wird benutzt", "haken"], "description": ["Beschreibung", "lang"]}
# Feld -> Bezeichnung und Art. „wahl:x“ zeigt auf eine andere Tabelle, „!“ am Ende heißt: muss ausgefüllt sein
TABELLEN: dict[str, dict[str, Any]] = {
    "products": {
        "titel": ["Produkt", "Produkte"],
        "felder": {
            "name": ["Name", "text!"],
            "product_group_id": ["Gruppe", "wahl:product_groups"],
            "location_id": ["Lagerort", "wahl:locations!"],
            "shopping_location_id": ["Geschäft", "wahl:shopping_locations"],
            "qu_id_stock": ["Einheit im Vorrat", "wahl:quantity_units!"],
            "min_stock_amount": ["Mindestens da haben", "zahl"],
            "default_best_before_days": ["Haltbar in Tagen (0 = immer)", "ganz"],
            "due_type": ["Art des Datums", "fest", [[1, "Mindestens haltbar bis"], [2, "Zu verbrauchen bis"]]],
            "active": ["Wird benutzt", "haken"],
            "qu_id_purchase": ["Einheit beim Einkauf", "wahl:quantity_units!", "mehr"],
            "qu_id_consume": ["Einheit beim Verbrauch", "wahl:quantity_units!", "mehr"],
            "qu_id_price": ["Einheit für den Preis", "wahl:quantity_units!", "mehr"],
            "quick_consume_amount": ["Menge bei − und +", "zahl", "mehr"],
            "quick_open_amount": ["Menge beim Öffnen", "zahl", "mehr"],
            "default_best_before_days_after_open": ["Nach dem Öffnen haltbar (Tage)", "ganz", "mehr"],
            "default_best_before_days_after_freezing": ["Nach dem Einfrieren haltbar (Tage)", "ganz", "mehr"],
            "default_best_before_days_after_thawing": ["Nach dem Auftauen haltbar (Tage)", "ganz", "mehr"],
            "default_consume_location_id": ["Zuerst verbrauchen aus", "wahl:locations", "mehr"],
            "parent_product_id": ["Gehört zu Produkt", "wahl:products", "mehr"],
            "calories": ["Kalorien je Einheit", "zahl", "mehr"],
            "tare_weight": ["Gewicht des Behälters", "zahl", "mehr"],
            "enable_tare_weight_handling": ["Wird mit Behälter gewogen", "haken", "mehr"],
            "disable_open": ["Öffnen ausblenden", "haken", "mehr"],
            "move_on_open": ["Beim Öffnen umlagern", "haken", "mehr"],
            "treat_opened_as_out_of_stock": ["Geöffnetes zählt nicht zum Mindestbestand", "haken", "mehr"],
            "should_not_be_frozen": ["Nicht einfrieren", "haken", "mehr"],
            "not_check_stock_fulfillment_for_recipes": ["Bei Rezepten nicht prüfen", "haken", "mehr"],
            "cumulate_min_stock_amount_of_sub_products": ["Mindestbestand der Unterprodukte zusammenzählen", "haken", "mehr"],
            "no_own_stock": ["Hat keinen eigenen Vorrat", "haken", "mehr"],
            "hide_on_stock_overview": ["In Grocy nicht in der Übersicht zeigen", "haken", "mehr"],
            "description": ["Beschreibung", "lang", "mehr"],
        },
    },
    "product_barcodes": {
        "titel": ["Strichcode", "Strichcodes"],
        "felder": {
            "barcode": ["Strichcode", "text!"],
            "product_id": ["Produkt", "wahl:products!"],
            "amount": ["Menge", "zahl"],
            "qu_id": ["Einheit", "wahl:quantity_units"],
            "shopping_location_id": ["Geschäft", "wahl:shopping_locations"],
            "note": ["Notiz", "text"],
        },
    },
    "locations": {
        "titel": ["Lagerort", "Lagerorte"],
        "felder": {"name": ["Name", "text!"], "is_freezer": ["Ist ein Gefrierschrank", "haken"], **_UEBLICH},
    },
    "shopping_locations": {
        "titel": ["Geschäft", "Geschäfte"],
        "felder": {"name": ["Name", "text!"], "active": ["Wird benutzt", "haken"], "description": ["Beschreibung", "lang"]},
    },
    "product_groups": {
        "titel": ["Produktgruppe", "Produktgruppen"],
        "felder": {"name": ["Name", "text!"], "active": ["Wird benutzt", "haken"], "description": ["Beschreibung", "lang"]},
    },
    "quantity_units": {
        "titel": ["Einheit", "Einheiten"],
        "felder": {"name": ["Einzahl", "text!"], "name_plural": ["Mehrzahl", "text"], **_UEBLICH},
    },
    "quantity_unit_conversions": {
        "titel": ["Umrechnung", "Umrechnungen"],
        "felder": {
            "from_qu_id": ["Eine", "wahl:quantity_units!"],
            "factor": ["sind so viele", "zahl!"],
            "to_qu_id": ["Einheit", "wahl:quantity_units!"],
            "product_id": ["Nur für Produkt", "wahl:products"],
        },
    },
    "shopping_lists": {"titel": ["Einkaufsliste", "Einkaufslisten"], "felder": {"name": ["Name", "text!"], "description": ["Beschreibung", "lang"]}},
}
# Was noch auf einen Eintrag zeigt. Grocy selbst löscht ohne Rückfrage
_BENUTZT = {
    "locations": (("products", "location_id", "Produkte"), ("stock", "location_id", "Vorräte")),
    "quantity_units": (
        *(("products", f, "Produkte") for f in ("qu_id_stock", "qu_id_purchase", "qu_id_consume", "qu_id_price")),
        ("recipes_pos", "qu_id", "Rezepte"),
    ),
    "product_groups": (("products", "product_group_id", "Produkte"),),
    "shopping_locations": (("products", "shopping_location_id", "Produkte"),),
    "shopping_lists": (("shopping_list", "shopping_list_id", "Punkte auf dem Zettel"),),
    "products": (("stock", "product_id", "Vorräte"), ("recipes_pos", "product_id", "Rezepte"), ("products", "parent_product_id", "andere Produkte")),
}


def klartext(s: Any) -> str:
    """Beschreibungen speichert Grocy als HTML."""
    t = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h\d|tr)>", "\n", str(s or ""))
    return re.sub(r"\n{3,}", "\n\n", html.unescape(re.sub(r"<[^>]*>", "", re.sub(r"(?i)<li[^>]*>", "• ", t)))).strip()


def als_html(t: str) -> str:
    return "".join(f"<p>{html.escape(z)}</p>" if z.strip() else "<p><br></p>" for z in t.strip().split("\n")) if t.strip() else ""


def pruefen(felder: dict[str, list[Any]], werte: Any, neu: bool) -> dict[str, Any]:
    """Nur bekannte Felder mit passenden Werten."""
    if not isinstance(werte, dict) or not set(werte) <= set(felder):
        raise ValueError("Anfrage abgelehnt")
    out: dict[str, Any] = {}
    for feld, (titel, art, *rest) in felder.items():
        muss = art.endswith("!")
        art = art.rstrip("!")
        if feld not in werte:
            if muss and neu:
                raise ValueError(f"Bitte „{titel}“ ausfüllen.")
            continue
        w = werte[feld]
        if art in ("text", "lang"):
            w = str(w or "").strip()[: 200 if art == "text" else 20000]
        elif art == "haken":
            w = int(w is True or w == 1)
        elif art in ("zahl", "ganz"):
            if w in (None, ""):
                w = 0
            if isinstance(w, bool) or not isinstance(w, int | float) or not -1 <= w <= 10_000_000:
                raise ValueError(f"„{titel}“ ist keine gültige Zahl.")
            w = int(w) if art == "ganz" else round(float(w), 6)
        elif art == "fest":
            if w not in [x[0] for x in rest[0]]:
                raise ValueError("Anfrage abgelehnt")
        elif w in (None, ""):
            w = None
        elif isinstance(w, bool) or not isinstance(w, int) or w < 1:
            raise ValueError("Anfrage abgelehnt")
        if muss and not w:
            raise ValueError(f"Bitte „{titel}“ ausfüllen.")
        out[feld] = als_html(w) if art == "lang" else w
    return out


class Stamm:
    """Teil von Bestand."""

    _ruf: Callable[..., Awaitable[Any]]

    async def stamm(self, user: Any) -> dict[str, Any]:
        daten = await asyncio.gather(*(self._ruf(user, "objects/" + t) for t in TABELLEN))
        return {
            "tabellen": [
                {
                    "id": t,
                    "titel": d["titel"],
                    "felder": d["felder"],
                    "daten": [{"id": z["id"], **{f: klartext(z.get(f)) if a[1] == "lang" else z.get(f) for f, a in d["felder"].items()}} for z in zeilen],
                }
                for (t, d), zeilen in zip(TABELLEN.items(), daten, strict=True)
            ]
        }

    async def stamm_befehl(self, d: dict[str, Any], user: Any) -> dict[str, Any]:
        if d["aktion"] == "produkt_kopieren":
            antwort = await self._ruf(user, f"stock/products/{_nr(d, 'id')}/copy", {})
            return {"neu": antwort.get("created_object_id") if isinstance(antwort, dict) else None}
        if d["aktion"] == "produkt_zusammen":
            bleibt, weg = _nr(d, "bleibt"), _nr(d, "weg")
            if bleibt == weg:
                raise ValueError("Bitte zwei verschiedene Produkte wählen.")
            await self._ruf(user, f"stock/products/{bleibt}/merge/{weg}", {})
            return {}
        t = d.get("tabelle")
        if not isinstance(t, str) or t not in TABELLEN:
            raise ValueError("Anfrage abgelehnt")
        if d["aktion"] == "stamm_loeschen":
            i = _nr(d, "id")
            for tabelle, feld, was in _BENUTZT.get(t, ()):
                if any(z.get(feld) == i for z in await self._ruf(user, "objects/" + tabelle)):
                    rat = " Nimm stattdessen den Haken bei „Wird benutzt“ heraus." if "active" in TABELLEN[t]["felder"] else ""
                    raise ValueError(f"Das wird noch benutzt ({was}).{rat}")
            await self._ruf(user, f"objects/{t}/{i}", None, "DELETE")
            return {}
        neu = not d.get("id")
        werte = d.get("werte")
        if t == "products" and neu and isinstance(werte, dict) and werte.get("qu_id_stock"):
            einheit = dict.fromkeys(("qu_id_purchase", "qu_id_consume", "qu_id_price"), werte["qu_id_stock"])
            werte = {**einheit, "quick_consume_amount": 1, "quick_open_amount": 1, **werte}
        werte = pruefen(TABELLEN[t]["felder"], werte, neu)
        if not neu:
            await self._ruf(user, f"objects/{t}/{_nr(d, 'id')}", werte, "PUT")
            return {}
        antwort = await self._ruf(user, "objects/" + t, werte)
        return {"neu": int(antwort["created_object_id"])}


def _nr(d: dict[str, Any], feld: str) -> int:
    w = d.get(feld)
    if isinstance(w, bool) or not isinstance(w, int) or w < 1:
        raise ValueError("Anfrage abgelehnt")
    return w
