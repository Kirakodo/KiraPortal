"""Rezepte und Speiseplan aus Grocy. Ansehen, kochen und planen darf jeder, Rezepte schreiben nur ein Verwalter."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import date, timedelta
from typing import Any

from .grocy_stamm import klartext, pruefen

_REZEPT = {
    "name": ["Name", "text!"],
    "base_servings": ["Portionen", "zahl!"],
    "not_check_shoppinglist": ["Zutaten auf der Einkaufsliste nicht mitzählen", "haken"],
    "product_id": ["Ergibt Produkt", "wahl:products"],
    "description": ["Zubereitung", "lang"],
}
_ZUTAT = {
    "product_id": ["Produkt", "wahl:products!"],
    "amount": ["Menge", "zahl"],
    "qu_id": ["Einheit", "wahl:quantity_units!"],
    "variable_amount": ["Ungefähre Menge, zum Beispiel eine Prise", "text"],
    "note": ["Notiz", "text"],
    "ingredient_group": ["Abschnitt, zum Beispiel Teig", "text"],
    "not_check_stock_fulfillment": ["Vorrat nicht prüfen", "haken"],
    "only_check_single_unit_in_stock": ["Es reicht, wenn etwas da ist", "haken"],
}


def _z(x: Any) -> float:
    try:
        return round(float(x), 4)
    except (TypeError, ValueError):
        return 0.0


def _nr(d: dict[str, Any], feld: str) -> int:
    w = d.get(feld)
    if isinstance(w, bool) or not isinstance(w, int) or w < 1:
        raise ValueError("Anfrage abgelehnt")
    return w


def _tag(w: Any) -> date:
    try:
        return date.fromisoformat(str(w))
    except ValueError:
        raise ValueError("Das Datum stimmt nicht.") from None


class Rezepte:
    """Teil von Bestand."""

    _ruf: Callable[..., Awaitable[Any]]
    _nur_verwalter: Callable[[Any], None]

    async def rezepte(self, user: Any) -> dict[str, Any]:
        namen = ("recipes", "recipes_pos", "recipes_pos_resolved", "recipes_nestings", "products", "quantity_units", "quantity_unit_conversions_resolved")
        *tabellen, stand = await asyncio.gather(*(self._ruf(user, "objects/" + n) for n in namen), self._ruf(user, "recipes/fulfillment"))
        rezepte, pos, geloest, drin, produkte, einheiten, um = tabellen
        produkt = {p["id"]: p for p in produkte}
        einheit = {e["id"]: [e["name"], e.get("name_plural") or e["name"]] for e in einheiten}
        faktor = {(u["product_id"], u["from_qu_id"], u["to_qu_id"]): float(u["factor"]) for u in um}
        fehlt = {(g["recipe_id"], g["recipe_pos_id"]): _z(g.get("missing_amount")) for g in geloest}
        erfuellt = {s["recipe_id"]: s for s in stand}
        normal = {r["id"]: r for r in rezepte if r.get("type") == "normal"}

        def zutat(r: int, z: dict[str, Any]) -> dict[str, Any]:
            p = produkt.get(z["product_id"], {})
            eh = z.get("qu_id") or p.get("qu_id_stock")
            f = faktor.get((z["product_id"], p.get("qu_id_stock"), eh), 1.0)  # Grocy speichert die Menge in der Lagereinheit
            weg = fehlt.get((r, z["id"]), 0)
            return {
                "id": z["id"],
                "produkt": z["product_id"],
                "name": p.get("name", "?"),
                "menge": _z(_z(z["amount"]) * f),
                "eh": eh,
                "einheit": einheit.get(eh, ["", ""]),
                "ungefaehr": z.get("variable_amount") or "",
                "notiz": z.get("note") or "",
                "abschnitt": z.get("ingredient_group") or "",
                "fehlt": _z(weg * f),
                "egal": bool(int(z.get("not_check_stock_fulfillment") or 0)),
                "etwas": bool(int(z.get("only_check_single_unit_in_stock") or 0)),
            }

        out = []
        for r in normal.values():
            s = erfuellt.get(r["id"], {})
            out.append({
                "id": r["id"],
                "name": r["name"],
                "text": klartext(r.get("description")),
                "portionen": _z(r.get("desired_servings")) or 1,
                "basis": _z(r.get("base_servings")) or 1,
                "ergibt": r.get("product_id"),
                "ohneliste": bool(int(r.get("not_check_shoppinglist") or 0)),
                "geht": bool(int(s.get("need_fulfilled") or 0)),
                "gehtmitliste": bool(int(s.get("need_fulfilled_with_shopping_list") or 0)),
                "fehlen": int(s.get("missing_products_count") or 0),
                "kosten": _z(s.get("costs")),
                "kalorien": _z(s.get("calories")),
                "zutaten": [zutat(r["id"], z) for z in pos if z["recipe_id"] == r["id"]],
                "drin": [{"id": n["id"], "rezept": n["includes_recipe_id"], "portionen": _z(n["servings"])} for n in drin if n["recipe_id"] == r["id"]],
            })
        return {
            "rezepte": sorted(out, key=lambda r: r["name"].casefold()),
            "einheiten": [{"id": i, "name": n[0]} for i, n in einheit.items()],
            "waren": sorted(({"id": p["id"], "name": p["name"]} for p in produkte if int(p.get("active", 1))), key=lambda p: p["name"].casefold()),
        }

    async def woche(self, d: dict[str, Any], user: Any) -> dict[str, Any]:
        """Der Speiseplan ab Montag der Woche, in der „tag“ liegt."""
        tag = _tag(d.get("tag"))
        montag = tag - timedelta(days=tag.weekday())
        plan, abschnitte = await asyncio.gather(self._ruf(user, "objects/meal_plan"), self._ruf(user, "objects/meal_plan_sections"))
        tage = [(montag + timedelta(days=i)).isoformat() for i in range(7)]
        return {
            "tage": tage,
            "abschnitte": [{"id": a["id"], "name": a.get("name") or ""} for a in sorted(abschnitte, key=lambda a: a.get("sort_number") or 0)],
            "plan": [
                {
                    "id": e["id"],
                    "tag": e["day"],
                    "art": e["type"],
                    "rezept": e.get("recipe_id"),
                    "portionen": _z(e.get("recipe_servings")),
                    "notiz": e.get("note") or "",
                    "produkt": e.get("product_id"),
                    "menge": _z(e.get("product_amount")),
                    "abschnitt": e.get("section_id"),
                    "fertig": bool(int(e.get("done") or 0)),
                }
                for e in plan
                if e["day"] in tage
            ],
        }

    async def _lagermenge(self, user: Any, produkt: int, menge: float, eh: int) -> float:
        p = await self._ruf(user, f"objects/products/{produkt}")
        if p["qu_id_stock"] == eh:
            return menge
        for u in await self._ruf(user, "objects/quantity_unit_conversions_resolved"):
            if u["product_id"] == produkt and u["from_qu_id"] == eh and u["to_qu_id"] == p["qu_id_stock"]:
                return round(menge * float(u["factor"]), 6)
        raise ValueError("Für diese Einheit fehlt bei dem Produkt eine Umrechnung.")

    async def rezept_befehl(self, d: dict[str, Any], user: Any) -> dict[str, Any]:
        match d["aktion"].removeprefix("rezept_"):
            case "kochen":
                await self._ruf(user, f"recipes/{_nr(d, 'id')}/consume", {})
            case "fehlendes":
                await self._ruf(user, f"recipes/{_nr(d, 'id')}/add-not-fulfilled-products-to-shoppinglist", {})
            case "portionen":
                w = d.get("menge")
                if isinstance(w, bool) or not isinstance(w, int | float) or not 0 < w <= 1000:
                    raise ValueError("Diese Menge geht nicht.")
                await self._ruf(user, f"objects/recipes/{_nr(d, 'id')}", {"desired_servings": w}, "PUT")
            case "planen":
                eintrag: dict[str, Any] = {"day": _tag(d.get("tag")).isoformat()} | ({"section_id": _nr(d, "abschnitt")} if d.get("abschnitt") else {})
                if d.get("rezept"):
                    eintrag |= {"type": "recipe", "recipe_id": _nr(d, "rezept"), "recipe_servings": max(1, min(1000, int(_z(d.get("portionen")) or 1)))}
                elif text := str(d.get("text") or "").strip()[:300]:
                    eintrag |= {"type": "note", "note": text}
                else:
                    raise ValueError("Bitte ein Rezept oder eine Notiz angeben.")
                await self._ruf(user, "objects/meal_plan", eintrag)
            case "geplant":
                await self._ruf(user, f"objects/meal_plan/{_nr(d, 'id')}", {"done": int(d.get("fertig") is True)}, "PUT")
            case "ausplanen":
                await self._ruf(user, f"objects/meal_plan/{_nr(d, 'id')}", None, "DELETE")
            case was:
                self._nur_verwalter(user)
                return await self._schreiben(was, d, user)
        return {}

    async def _schreiben(self, was: str, d: dict[str, Any], user: Any) -> dict[str, Any]:
        match was:
            case "speichern":
                neu = not d.get("id")
                werte = pruefen(_REZEPT, d.get("werte"), neu)
                if neu:
                    werte |= {"type": "normal", "desired_servings": werte["base_servings"]}
                    return {"neu": int((await self._ruf(user, "objects/recipes", werte))["created_object_id"])}
                await self._ruf(user, f"objects/recipes/{_nr(d, 'id')}", werte, "PUT")
            case "loeschen":
                await self._ruf(user, f"objects/recipes/{_nr(d, 'id')}", None, "DELETE")
            case "kopieren":
                await self._ruf(user, f"recipes/{_nr(d, 'id')}/copy", {})
            case "zutat":
                werte = pruefen(_ZUTAT, d.get("werte"), True)
                werte["amount"] = await self._lagermenge(user, werte["product_id"], werte.get("amount") or 0, werte["qu_id"])
                if d.get("id"):
                    await self._ruf(user, f"objects/recipes_pos/{_nr(d, 'id')}", werte, "PUT")
                else:
                    await self._ruf(user, "objects/recipes_pos", werte | {"recipe_id": _nr(d, "rezept")})
            case "zutat_weg":
                await self._ruf(user, f"objects/recipes_pos/{_nr(d, 'id')}", None, "DELETE")
            case "dazu":
                if _nr(d, "rezept") == _nr(d, "drin"):
                    raise ValueError("Ein Rezept kann sich nicht selbst enthalten.")
                daten = {"recipe_id": d["rezept"], "includes_recipe_id": d["drin"], "servings": max(1, int(_z(d.get("portionen")) or 1))}
                await self._ruf(user, "objects/recipes_nestings", daten)
            case "raus":
                await self._ruf(user, f"objects/recipes_nestings/{_nr(d, 'id')}", None, "DELETE")
            case _:
                raise ValueError("Anfrage abgelehnt")
        return {}
