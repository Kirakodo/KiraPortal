"""Bestandsliste: Vorräte und Einkaufsliste aus Grocy, aufbereitet für die Seite im Portal.

Grocy selbst bleibt die Quelle, hier wird nichts gespeichert. Angemeldet wird über die App in Home Assistant. Dafür muss dort
„grocy_ingress_user“ gesetzt sein, sonst verlangt Grocy eine eigene Anmeldung.
"""

from __future__ import annotations

import asyncio
from collections import Counter
from collections.abc import Callable
from datetime import date, timedelta
import re
from typing import Any

from homeassistant.auth.models import User
from homeassistant.util import dt as dt_util

from .const import GrocyFehler
from .grocy_stamm import Stamm
from .ha_apps import HaApps
from .konten import Konto
from .produktdaten import Produktdaten
from .rezepte import Rezepte
from .warenkunde import KUEHL, TIEFGEKUEHLT, anzeigename

_NIE = "2999-12-31"  # so schreibt Grocy „läuft nie ab“
_BALD = 7
_TABELLEN = (
    "products",
    "stock",
    "locations",
    "product_groups",
    "quantity_units",
    "shopping_list",
    "shopping_lists",
    "shopping_locations",
    "product_barcodes",
    "quantity_unit_conversions_resolved",
)
_LESEN = {"details", "verlauf", "stamm", "rezepte", "woche", "nachsehen"}  # liefern nur ihre eigenen Daten
# Was Grocy auf Englisch ablehnt
_GRUND = {
    "cannot be > current stock": "So viel ist nicht da.",
    "cannot equal the current stock": "Diese Menge ist schon eingetragen.",
    "has subsequent dependent bookings": "Das geht nicht mehr, weil danach schon etwas gebucht wurde.",
    "does not exist or was already undone": "Das ist schon rückgängig gemacht.",
    "UNIQUE constraint failed": "Das gibt es schon.",
    "already exists": "Das gibt es schon.",
}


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
    return round(float(w), 4)


def _wahl(d: dict[str, Any], feld: str, grocy: str) -> dict[str, int]:
    """Eine freiwillige Auswahl wie Lagerort oder Geschäft."""
    return {grocy: _ganz(d, feld)} if d.get(feld) else {}


def _zettel(d: dict[str, Any]) -> int:
    return _ganz(d, "zettel") if d.get("zettel") else 1


def _preis(d: dict[str, Any]) -> dict[str, float]:
    """Preis je Lagereinheit."""
    w = d.get("preis")
    if w is None:
        return {}
    if isinstance(w, bool) or not isinstance(w, int | float) or not 0 <= w <= 1000000:
        raise ValueError("Dieser Preis geht nicht.")
    return {"price": round(float(w), 4)}


def _code(d: dict[str, Any]) -> str:
    """Strichcode für eine Adresse, deshalb nur harmlose Zeichen."""
    code = str(d.get("code") or "").strip()
    if not re.fullmatch(r"[0-9A-Za-z\-]{1,60}", code):
        raise ValueError("Diesen Strichcode kann Grocy nicht nachschlagen.")
    return code


def _menge6(x: Any) -> float:
    try:
        return round(float(x), 8)
    except (TypeError, ValueError):
        return 0.0


def _frist(d: dict[str, Any], produkt: dict[str, Any]) -> str:
    """Haltbar bis. Ohne Angabe gilt die Vorgabe am Produkt. Lässt man das Datum weg, nähme Grocy den heutigen Tag."""
    if d.get("bis"):
        try:
            return date.fromisoformat(str(d["bis"])).isoformat()
        except ValueError:
            raise ValueError("Das Datum stimmt nicht.") from None
    tage = int(_menge(produkt.get("default_best_before_days")))
    return (dt_util.now().date() + timedelta(days=tage)).isoformat() if 0 < tage < 36500 else _NIE


def _haeufigstes(werte: list[int], erlaubt: list[int]) -> int | None:
    zaehlen = Counter(w for w in werte if w in erlaubt)
    return zaehlen.most_common(1)[0][0] if zaehlen else None


class Bestand(Stamm, Rezepte):
    def __init__(self, apps: HaApps, produktdaten: Produktdaten) -> None:
        self._apps = apps
        self._produktdaten = produktdaten
        self._anlegen = asyncio.Lock()
        self.geaendert: Callable[[], None] | None = None  # nach jeder Änderung in Grocy

    async def _ruf(self, user: User | Konto, weg: str, daten: dict[str, Any] | None = None, art: str = "") -> Any:
        status, antwort = await self._apps.json("grocy", user, "api/" + weg, daten, art)
        if status == 401:
            raise GrocyFehler("Grocy verlangt eine eigene Anmeldung. In der App Grocy muss dafür „grocy_ingress_user“ eingetragen sein.")
        if status >= 400:
            text = str(antwort.get("error_message") or "") if isinstance(antwort, dict) else ""
            raise GrocyFehler(next((d for e, d in _GRUND.items() if e in text), "Grocy hat das abgelehnt."))
        if (daten is not None or art) and self.geaendert:
            self.geaendert()
        return antwort

    async def stand(self, user: User | Konto) -> dict[str, Any]:
        *tabellen, fehlt = await asyncio.gather(*(self._ruf(user, "objects/" + t) for t in _TABELLEN), self._ruf(user, f"stock/volatile?due_soon_days={_BALD}"))
        t = dict(zip(_TABELLEN, tabellen, strict=True))
        einheit = {e["id"]: (e["name"], e.get("name_plural") or e["name"]) for e in t["quantity_units"]}
        gruppe = {g["id"]: g["name"] for g in t["product_groups"]}
        knapp = {p["id"]: _menge(p["amount_missing"]) for p in fehlt.get("missing_products", [])}
        einkauf = {e["product_id"] for e in t["shopping_list"] if e.get("product_id") and not int(e.get("done") or 0)}
        umrechnen = {(u["product_id"], u["from_qu_id"], u["to_qu_id"]): _menge6(u["factor"]) for u in t["quantity_unit_conversions_resolved"]}
        codes: dict[int, list[list[Any]]] = {}
        for c in t["product_barcodes"]:
            codes.setdefault(c["product_id"], []).append([str(c["barcode"]), _menge(c.get("amount")), c.get("qu_id")])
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
            # Faktor: so viele Lagereinheiten sind eine dieser Einheit
            einheiten = {von: f for (i, von, nach), f in umrechnen.items() if i == p["id"] and nach == p["qu_id_stock"] and f and von in einheit}
            einheiten[p["qu_id_stock"]] = 1
            produkte.append(
                {
                    "id": p["id"],
                    "name": p["name"],
                    "gruppe": gruppe.get(p.get("product_group_id"), ""),
                    "orte": list(dict.fromkeys(s.get("location_id") or p["location_id"] for s in da)) or [p["location_id"]],
                    "menge": round(sum(_menge(s["amount"]) for s in da), 3),
                    "offen": round(sum(_menge(s["amount"]) for s in da if int(s.get("open") or 0)), 3),
                    "einheit": [name, viele],
                    "einheiten": [{"id": u, "name": einheit[u][0], "viele": einheit[u][1], "faktor": f} for u, f in einheiten.items() if u in einheit],
                    "eh": p["qu_id_stock"],
                    "kaufeh": p.get("qu_id_purchase") if p.get("qu_id_purchase") in einheiten else p["qu_id_stock"],
                    "ort": p["location_id"],
                    "laden": p.get("shopping_location_id"),
                    "tage": int(_menge(p.get("default_best_before_days"))),
                    "mindest": _menge(p.get("min_stock_amount")),
                    "codes": [[c, round((menge or 1) * einheiten.get(eh, 1), 4)] for c, menge, eh in codes.get(p["id"], [])],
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
            "darf": bool(getattr(user, "is_admin", False)),  # Stammdaten ändern und Rezepte schreiben
            "laeden": [{"id": o["id"], "name": o["name"]} for o in t["shopping_locations"]],
            "zettel": [{"id": o["id"], "name": o["name"]} for o in t["shopping_lists"]],
            "orte": [{"id": o["id"], "name": o["name"]} for o in t["locations"]],
            "produkte": sorted(produkte, key=lambda p: p["name"].casefold()),
            "einkauf": [
                {
                    "id": e["id"],
                    "produkt": e["product_id"] if e.get("product_id") in namen else None,
                    "zettel": e.get("shopping_list_id") or 1,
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
        if isinstance(d, dict) and d.get("aktion") in _LESEN:
            return await self._nachlesen(d, user)
        ergebnis = {} if isinstance(d, dict) and d.get("aktion") == "lesen" else await self.befehl(d, user)
        return {**await self.stand(user), **ergebnis}

    async def _nachlesen(self, d: dict[str, Any], user: User | Konto) -> dict[str, Any]:
        match d["aktion"]:
            case "details":
                i = _ganz(d, "id")
                teile, verlauf = await asyncio.gather(
                    self._ruf(user, f"stock/products/{i}/entries"),
                    self._ruf(user, f"objects/stock_log?query[]=product_id={i}&order=id:desc&limit=20"),
                )
                return {
                    "teile": [
                        {
                            "id": s["id"],
                            "stock": s["stock_id"],
                            "menge": _menge(s["amount"]),
                            "bis": s.get("best_before_date") if s.get("best_before_date") != _NIE else None,
                            "gekauft": s.get("purchased_date"),
                            "ort": s.get("location_id"),
                            "laden": s.get("shopping_location_id"),
                            "preis": _menge(s.get("price")),
                            "offen": bool(int(s.get("open") or 0)),
                        }
                        for s in teile
                    ],
                    "verlauf": [self._zeile(z) for z in verlauf],
                }
            case "verlauf":
                return {"verlauf": [self._zeile(z) for z in await self._ruf(user, "objects/stock_log?order=id:desc&limit=100")]}
            case "nachsehen":
                self._nur_verwalter(user)
                code = _code(d)
                try:
                    p = await self._ruf(user, f"stock/barcodes/external-lookup/{code}")
                except GrocyFehler:
                    p = None
                return {"name": str(p.get("name") or "")[:120] if isinstance(p, dict) else ""}
            case "stamm":
                self._nur_verwalter(user)
                return await self.stamm(user)
            case "rezepte":
                return await self.rezepte(user)
            case _:
                return await self.woche(d, user)

    @staticmethod
    def _zeile(z: dict[str, Any]) -> dict[str, Any]:
        """Eine Zeile aus dem Verlauf."""
        return {
            "id": z["id"],
            "produkt": z["product_id"],
            "art": z["transaction_type"],
            "menge": _menge(z["amount"]),
            "zeit": z["row_created_timestamp"],
            "schlecht": bool(int(z.get("spoiled") or 0)),
            "weg": bool(int(z.get("undone") or 0)),
        }

    @staticmethod
    def _nur_verwalter(user: User | Konto) -> None:
        """Alle buchen über dasselbe Konto in Grocy, deshalb wird hier geprüft."""
        if not getattr(user, "is_admin", False):
            raise ValueError("Das darf nur ein Verwalter.")

    async def befehl(self, d: Any, user: User | Konto) -> dict[str, Any]:
        """Eine Buchung. Zurück kommt die Nummer zum Rückgängigmachen, wenn es eine gibt."""
        if not isinstance(d, dict):
            raise ValueError("Anfrage abgelehnt")
        match d.get("aktion"):
            case "nehmen" | "oeffnen" as was:
                daten: dict[str, Any] = {"amount": _anzahl(d)}
                if was == "nehmen":
                    daten |= {"transaction_type": "consume", "spoiled": d.get("verdorben") is True} | _wahl(d, "ort", "location_id")
                if isinstance(teil := d.get("teil"), str) and teil.isalnum():
                    daten["stock_entry_id"] = teil
                return self._buchung(await self._ruf(user, f"stock/products/{_ganz(d, 'id')}/{'consume' if was == 'nehmen' else 'open'}", daten))
            case "dazu":
                i = _ganz(d, "id")
                menge = _anzahl(d)
                produkt = await self._ruf(user, f"objects/products/{i}")
                daten = {"amount": menge, "transaction_type": "purchase", "best_before_date": _frist(d, produkt)}
                daten |= _wahl(d, "ort", "location_id") | _wahl(d, "laden", "shopping_location_id") | _preis(d)
                return self._buchung(await self._ruf(user, f"stock/products/{i}/add", daten))
            case "umlagern":
                daten = {"amount": _anzahl(d), "location_id_from": _ganz(d, "von"), "location_id_to": _ganz(d, "nach")}
                if daten["location_id_from"] == daten["location_id_to"]:
                    raise ValueError("Bitte zwei verschiedene Orte wählen.")
                return self._buchung(await self._ruf(user, f"stock/products/{_ganz(d, 'id')}/transfer", daten))
            case "inventur":
                i, w = _ganz(d, "id"), d.get("menge")
                if isinstance(w, bool) or not isinstance(w, int | float) or not 0 <= w <= 100000:
                    raise ValueError("Diese Menge geht nicht.")
                produkt = await self._ruf(user, f"objects/products/{i}")
                daten = {"new_amount": round(float(w), 4), "best_before_date": _frist(d, produkt)}
                daten |= _wahl(d, "ort", "location_id") | _wahl(d, "laden", "shopping_location_id") | _preis(d)
                return self._buchung(await self._ruf(user, f"stock/products/{i}/inventory", daten))
            case "inventur_viele":
                return {"inventur": await self._inventur(d.get("posten"), user)}
            case "teil":
                # Eine einzelne Packung berichtigen. Was nicht mitkommt, bleibt, wie es ist
                i = _ganz(d, "id")
                alt = await self._ruf(user, f"stock/entry/{i}")
                daten = {k: alt.get(k) for k in ("price", "location_id", "shopping_location_id", "purchased_date")}
                daten |= {"amount": _anzahl(d), "best_before_date": _frist(d, {}), "open": d.get("offen") is True} | _wahl(d, "ort", "location_id") | _preis(d)
                return self._buchung(await self._ruf(user, f"stock/entry/{i}", daten, "PUT"))
            case "stornieren":
                await self._ruf(user, f"stock/bookings/{_ganz(d, 'id')}/undo", {})
            case "zurueck":
                nr = d.get("buchung")
                if not isinstance(nr, str) or not nr.isalnum() or len(nr) > 40:
                    raise ValueError("Anfrage abgelehnt")
                await self._ruf(user, f"stock/transactions/{nr}/undo", {})
            case "einkaufen":
                await self._ruf(user, "stock/shoppinglist/add-product", {"product_id": _ganz(d, "id"), "product_amount": _anzahl(d), "list_id": _zettel(d)})
            case "notiz":
                text = str(d.get("text") or "").strip()[:200]
                if not text:
                    raise ValueError("Bitte etwas eintragen.")
                await self._ruf(user, "objects/shopping_list", {"note": text, "amount": 1, "shopping_list_id": _zettel(d)})
            case "punkt":
                neu = {"amount": _anzahl(d), "note": str(d.get("text") or "").strip()[:200]}
                await self._ruf(user, f"objects/shopping_list/{_ganz(d, 'id')}", neu, "PUT")
            case "streichen":
                await self._ruf(user, f"objects/shopping_list/{_ganz(d, 'id')}", None, "DELETE")
            case "einraeumen":
                return await self._einraeumen(_zettel(d), user)
            case "abhaken":
                await self._ruf(user, f"objects/shopping_list/{_ganz(d, 'id')}", {"done": int(d.get("fertig") is True)}, "PUT")
            case "aufraeumen":
                await self._ruf(user, "stock/shoppinglist/clear", {"done_only": True, "list_id": _zettel(d)})
            case "knappes":
                await self._ruf(user, "stock/shoppinglist/add-missing-products", {"list_id": _zettel(d)})
            case "abgelaufenes":
                for was in ("overdue", "expired"):
                    await self._ruf(user, f"stock/shoppinglist/add-{was}-products", {"list_id": _zettel(d)})
            case "scan_anlegen":
                self._nur_verwalter(user)
                async with self._anlegen:  # zweimal gescannt heißt nicht zweimal angelegt
                    return {"angelegt": await self._aus_datenbank(_code(d), user)}
            case "stamm_speichern" | "stamm_loeschen" | "produkt_kopieren" | "produkt_zusammen":
                self._nur_verwalter(user)
                return await self.stamm_befehl(d, user)
            case str(was) if was.startswith("rezept_"):
                return await self.rezept_befehl(d, user)
            case _:
                raise ValueError("Anfrage abgelehnt")
        return {}

    async def _inventur(self, posten: Any, user: User | Konto) -> dict[str, Any]:
        """Viele gezählte Mengen auf einmal. Lehnt Grocy eine ab, werden die anderen trotzdem gebucht."""
        if not isinstance(posten, list) or not 0 < len(posten) <= 50 or not all(isinstance(p, dict) for p in posten):
            raise ValueError("Anfrage abgelehnt")
        gebucht, fehler = 0, []
        for p in posten:
            try:
                await self.befehl({"aktion": "inventur", "id": p.get("id"), "menge": p.get("menge")}, user)
                gebucht += 1
            except (GrocyFehler, ValueError) as e:
                if str(e) != _GRUND["cannot equal the current stock"]:  # dann stimmt die Menge ja schon
                    fehler.append({"id": p.get("id"), "grund": str(e)})
        return {"gebucht": gebucht, "fehler": fehler}

    async def _aus_datenbank(self, code: str, user: User | Konto) -> dict[str, Any] | None:
        """Ein unbekanntes Produkt aus der Produktdatenbank eintragen, mit Gruppe, Lagerort, Einheit und Strichcode."""
        p = await self._produktdaten.suchen(code)
        if not p:
            return None
        namen = ("products", "product_barcodes", "product_groups", "locations", "quantity_units")
        produkte, codes, gruppen, orte, einheiten = await asyncio.gather(*(self._ruf(user, "objects/" + t) for t in namen))
        da = next((c["product_id"] for c in codes if str(c["barcode"]).lstrip("0") == code.lstrip("0")), None)
        if da:
            return {"id": da, "name": next((x["name"] for x in produkte if x["id"] == da), ""), "neu": False}
        if not orte or not einheiten:
            raise ValueError("Lege zuerst einen Lagerort und eine Einheit an.")

        # Den schlichten Namen bekommt die erste Größe, die nächste steht mit ihrer Menge da
        belegt = {x["name"].casefold(): x for x in produkte}
        name = anzeigename(p)
        if name.casefold() in belegt and p["menge"]:
            name = f"{name}, {p['menge']}"
        alt = belegt.get(name.casefold())
        if alt and not int(alt.get("active", 1)):
            name, alt = f"{name} ({p['ean']})", None
        if alt:
            nr, einheit = alt["id"], alt["qu_id_purchase"]
        else:
            gruppe = next((g["id"] for g in gruppen if g["name"].casefold() == p["gruppe"].casefold()), None)
            if not gruppe and p["gruppe"]:
                gruppe = int((await self._ruf(user, "objects/product_groups", {"name": p["gruppe"]}))["created_object_id"])
            einheit = self._passende_einheit(p, produkte, einheiten)
            werte = {"name": name, "location_id": self._passender_ort(p, gruppe, produkte, orte), "qu_id_stock": einheit, "active": 1}
            werte |= {"default_best_before_days": -1, "description": "\n".join(filter(None, (p["marke"], p["menge"], p["kategorien"])))}
            if gruppe:
                werte["product_group_id"] = gruppe
            nr = (await self.stamm_befehl({"aktion": "stamm_speichern", "tabelle": "products", "werte": werte}, user))["neu"]
        await self._ruf(user, "objects/product_barcodes", {"barcode": code, "product_id": nr, "amount": 1, "qu_id": einheit, "note": p["menge"]})
        return {"id": nr, "name": name, "neu": not alt}

    @staticmethod
    def _passender_ort(p: dict[str, str], gruppe: int | None, produkte: list[dict[str, Any]], orte: list[dict[str, Any]]) -> int:
        """Gefrorenes ins Gefrierfach, Kaltes in den Kühlschrank, alles andere dorthin, wo die Gruppe sonst liegt."""
        if p["lagerung"] == TIEFGEKUEHLT and (kalt := next((o["id"] for o in orte if int(o.get("is_freezer") or 0)), None)):
            return kalt
        if p["lagerung"] == KUEHL and (kalt := next((o["id"] for o in orte if "kühlschrank" in o["name"].casefold()), None)):
            return kalt
        warm = [o["id"] for o in orte if not int(o.get("is_freezer") or 0)] or [o["id"] for o in orte]
        gleiche = [x["location_id"] for x in produkte if gruppe and x.get("product_group_id") == gruppe]
        return _haeufigstes(gleiche, warm) or _haeufigstes([x["location_id"] for x in produkte], warm) or warm[0]

    @staticmethod
    def _passende_einheit(p: dict[str, str], produkte: list[dict[str, Any]], einheiten: list[dict[str, Any]]) -> int:
        nach_name = {e["name"].casefold(): e["id"] for e in einheiten}
        for wort in ("flasche", "packung", "stück") if p["gruppe"] == "Getränke" else ("packung", "stück"):
            if wort in nach_name:
                return nach_name[wort]
        return _haeufigstes([x["qu_id_stock"] for x in produkte], list(nach_name.values())) or einheiten[0]["id"]

    async def _einraeumen(self, zettel: int, user: User | Konto) -> dict[str, Any]:
        """Alles Abgehakte in den Vorrat legen. Jeder Punkt verschwindet erst vom Zettel, wenn er gebucht ist."""
        n = 0
        for e in await self._ruf(user, "objects/shopping_list"):
            if (e.get("shopping_list_id") or 1) != zettel or not int(e.get("done") or 0) or not e.get("product_id") or not _menge(e["amount"]):
                continue
            produkt = await self._ruf(user, f"objects/products/{e['product_id']}")
            daten = {"amount": _menge(e["amount"]), "transaction_type": "purchase", "best_before_date": _frist({}, produkt)}
            await self._ruf(user, f"stock/products/{e['product_id']}/add", daten)
            await self._ruf(user, f"objects/shopping_list/{e['id']}", None, "DELETE")
            n += 1
        return {"eingeraeumt": n}

    @staticmethod
    def _buchung(antwort: Any) -> dict[str, Any]:
        nr = antwort[0].get("transaction_id") if isinstance(antwort, list) and antwort else None
        return {"buchung": nr} if nr else {}
