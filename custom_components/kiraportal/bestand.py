"""Bestandsliste: Vorräte und Einkaufsliste aus Grocy, aufbereitet für die Seite im Portal.

Grocy selbst bleibt die Quelle, hier wird nichts gespeichert. Angemeldet wird über die App in Home Assistant. Dafür muss dort
„grocy_ingress_user“ gesetzt sein, sonst verlangt Grocy eine eigene Anmeldung.
"""

from __future__ import annotations

import asyncio
from datetime import date, timedelta
from typing import Any

from homeassistant.auth.models import User
from homeassistant.util import dt as dt_util

from .ha_apps import HaApps
from .konten import Konto

_NIE = "2999-12-31"  # so schreibt Grocy „läuft nie ab“
_BALD = 7
_TABELLEN = ("products", "stock", "locations", "product_groups", "quantity_units", "shopping_list")


class GrocyFehler(Exception):
    """Der Text ist für den Besucher gedacht."""


def _menge(x: Any) -> float:
    try:
        return round(float(x), 3)
    except (TypeError, ValueError):
        return 0.0


def _ganz(d: dict[str, Any], feld: str) -> int:
    w = d.get(feld)
    if isinstance(w, bool) or not isinstance(w, int) or w < 1:
        raise ValueError("Anfrage abgelehnt")
    return w


def _anzahl(d: dict[str, Any]) -> float:
    w = d.get("menge")
    if isinstance(w, bool) or not isinstance(w, int | float) or not 0 < w <= 100000:
        raise ValueError("Diese Menge geht nicht.")
    return round(float(w), 3)


def _frist(d: dict[str, Any], produkt: dict[str, Any]) -> str:
    """Haltbar bis. Ohne Angabe gilt die Vorgabe am Produkt. Lässt man das Datum weg, nähme Grocy den heutigen Tag."""
    if d.get("bis"):
        try:
            return date.fromisoformat(str(d["bis"])).isoformat()
        except ValueError:
            raise ValueError("Das Datum stimmt nicht.") from None
    tage = int(_menge(produkt.get("default_best_before_days")))
    return (dt_util.now().date() + timedelta(days=tage)).isoformat() if 0 < tage < 36500 else _NIE


class Bestand:
    def __init__(self, apps: HaApps) -> None:
        self._apps = apps

    async def _ruf(self, user: User | Konto, weg: str, daten: dict[str, Any] | None = None, art: str = "") -> Any:
        status, antwort = await self._apps.json("grocy", user, "api/" + weg, daten, art)
        if status == 401:
            raise GrocyFehler("Grocy verlangt eine eigene Anmeldung. In der App Grocy muss dafür „grocy_ingress_user“ eingetragen sein.")
        if status >= 400:
            raise GrocyFehler("Grocy hat das abgelehnt.")
        return antwort

    async def stand(self, user: User | Konto) -> dict[str, Any]:
        *tabellen, fehlt = await asyncio.gather(*(self._ruf(user, "objects/" + t) for t in _TABELLEN), self._ruf(user, f"stock/volatile?due_soon_days={_BALD}"))
        t = dict(zip(_TABELLEN, tabellen, strict=True))
        einheit = {e["id"]: (e["name"], e.get("name_plural") or e["name"]) for e in t["quantity_units"]}
        gruppe = {g["id"]: g["name"] for g in t["product_groups"]}
        knapp = {p["id"]: _menge(p["amount_missing"]) for p in fehlt.get("missing_products", [])}
        einkauf = {e["product_id"] for e in t["shopping_list"] if e.get("product_id") and not int(e.get("done") or 0)}
        lager: dict[int, list[dict[str, Any]]] = {}
        for s in t["stock"]:
            lager.setdefault(s["product_id"], []).append(s)

        produkte = []
        for p in t["products"]:
            da = lager.get(p["id"], [])
            if not int(p.get("active", 1)) or (not da and int(p.get("no_own_stock") or 0)):
                continue
            fristen = [s["best_before_date"] for s in da if s.get("best_before_date") and s["best_before_date"] != _NIE]
            name, viele = einheit.get(p["qu_id_stock"], ("", ""))
            produkte.append(
                {
                    "id": p["id"],
                    "name": p["name"],
                    "gruppe": gruppe.get(p.get("product_group_id"), ""),
                    "orte": list(dict.fromkeys(s.get("location_id") or p["location_id"] for s in da)) or [p["location_id"]],
                    "menge": round(sum(_menge(s["amount"]) for s in da), 3),
                    "offen": round(sum(_menge(s["amount"]) for s in da if int(s.get("open") or 0)), 3),
                    "einheit": [name, viele],
                    "bis": min(fristen, default=None),
                    "verbrauch": int(p.get("due_type") or 1) == 2,  # Verbrauchsdatum statt Mindesthaltbarkeit
                    "schritt": _menge(p.get("quick_consume_amount")) or 1,
                    "auf": not int(p.get("disable_open") or 0),
                    "knapp": knapp.get(p["id"], 0),
                    "liste": p["id"] in einkauf,
                    "nurlesen": bool(int(p.get("enable_tare_weight_handling") or 0)),  # wird mit Behälter gewogen, das kann nur Grocy
                }
            )
        namen = {p["id"]: p for p in t["products"]}
        return {
            "heute": dt_util.now().date().isoformat(),
            "orte": [{"id": o["id"], "name": o["name"]} for o in t["locations"]],
            "produkte": sorted(produkte, key=lambda p: p["name"].casefold()),
            "einkauf": [
                {
                    "id": e["id"],
                    "name": namen[e["product_id"]]["name"] if e.get("product_id") in namen else e.get("note") or "Ohne Namen",
                    "notiz": (e.get("note") or "") if e.get("product_id") in namen else "",
                    "menge": _menge(e["amount"]) if e.get("product_id") in namen else 0,
                    "einheit": list(einheit.get(namen[e["product_id"]]["qu_id_stock"], ("", ""))) if e.get("product_id") in namen else ["", ""],
                    "fertig": bool(int(e.get("done") or 0)),
                }
                for e in t["shopping_list"]
            ],
        }

    async def kurz(self, user: User | Konto) -> dict[str, Any]:
        """Für die Startseite. Ist Grocy nicht erreichbar, steht dort eben nichts."""
        try:
            async with asyncio.timeout(5):
                liste, v = await asyncio.gather(self._ruf(user, "objects/shopping_list"), self._ruf(user, f"stock/volatile?due_soon_days={_BALD}"))
        except (GrocyFehler, TimeoutError):
            return {}
        return {
            "einkauf": sum(not int(e.get("done") or 0) for e in liste),
            "bald": len({p["product_id"] for k in ("due_products", "overdue_products", "expired_products") for p in v.get(k, [])}),
        }

    async def antwort(self, d: Any, user: User | Konto) -> dict[str, Any]:
        """Befehl ausführen und danach den neuen Stand liefern. „lesen“ liefert nur den Stand."""
        ergebnis = {} if isinstance(d, dict) and d.get("aktion") == "lesen" else await self.befehl(d, user)
        return {**await self.stand(user), **ergebnis}

    async def befehl(self, d: Any, user: User | Konto) -> dict[str, Any]:
        """Eine Buchung. Zurück kommt die Nummer zum Rückgängigmachen, wenn es eine gibt."""
        if not isinstance(d, dict):
            raise ValueError("Anfrage abgelehnt")
        match d.get("aktion"):
            case "nehmen" | "oeffnen" as was:
                daten: dict[str, Any] = {"amount": _anzahl(d)}
                if was == "nehmen":
                    daten |= {"transaction_type": "consume", "spoiled": d.get("verdorben") is True}
                return self._buchung(await self._ruf(user, f"stock/products/{_ganz(d, 'id')}/{'consume' if was == 'nehmen' else 'open'}", daten))
            case "dazu":
                i = _ganz(d, "id")
                menge = _anzahl(d)
                produkt = await self._ruf(user, f"objects/products/{i}")
                daten = {"amount": menge, "transaction_type": "purchase", "best_before_date": _frist(d, produkt)}
                return self._buchung(await self._ruf(user, f"stock/products/{i}/add", daten))
            case "zurueck":
                nr = d.get("buchung")
                if not isinstance(nr, str) or not nr.isalnum() or len(nr) > 40:
                    raise ValueError("Anfrage abgelehnt")
                await self._ruf(user, f"stock/transactions/{nr}/undo", {})
            case "einkaufen":
                await self._ruf(user, "stock/shoppinglist/add-product", {"product_id": _ganz(d, "id"), "product_amount": _anzahl(d)})
            case "notiz":
                text = str(d.get("text") or "").strip()[:200]
                if not text:
                    raise ValueError("Bitte etwas eintragen.")
                await self._ruf(user, "objects/shopping_list", {"note": text, "amount": 1, "shopping_list_id": 1})
            case "abhaken":
                await self._ruf(user, f"objects/shopping_list/{_ganz(d, 'id')}", {"done": int(d.get("fertig") is True)}, "PUT")
            case "aufraeumen":
                await self._ruf(user, "stock/shoppinglist/clear", {"done_only": True})
            case "knappes":
                await self._ruf(user, "stock/shoppinglist/add-missing-products", {})
            case _:
                raise ValueError("Anfrage abgelehnt")
        return {}

    @staticmethod
    def _buchung(antwort: Any) -> dict[str, Any]:
        nr = antwort[0].get("transaction_id") if isinstance(antwort, list) and antwort else None
        return {"buchung": nr} if nr else {}
