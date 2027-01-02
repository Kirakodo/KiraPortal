"""Medikamente aus Gesundheit+ ab 3.2.0: Dosis ändern, absetzen, zurücknehmen und der Medikationsplan.

Der Dosisverlauf gilt in Gesundheit+ je Name, und Verwalter dürfen dort alles. Im Portal zählt nur die eigene Person:
Medikamente, die auch jemand anderes nimmt, zeigt es ohne Verlauf und ändert sie nicht.
"""

from __future__ import annotations

import base64
import binascii
from datetime import date
from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry

if TYPE_CHECKING:
    from .gesundheit import Gesundheit

_BEDARF = " (bei Bedarf)"
_ANGABEN = ("wirkstoff", "handelsname", "staerke", "form", "einheit", "hinweis", "grund")
_PHASE = ("id", "ab", "art", "gaben", "tage", "notiz", "umstellen", "fragen")
BEFEHLE = {"med_zurueck", "med_erinnern", "dosis", "dosis_weg", "dosis_antwort", "dosis_rueckgaengig", "plan_angaben"}


def _text(x: Any, laenge: int) -> str:
    if not isinstance(x, str) or len(x) > laenge:
        raise ValueError("Anfrage abgelehnt")
    return x.strip()


def _tag(x: Any) -> str:
    try:
        return date.fromisoformat(x).isoformat()
    except (TypeError, ValueError):
        raise ValueError("Bitte ein Datum wählen.") from None


class Medikamente:
    def __init__(self, g: Gesundheit) -> None:
        self.g = g

    def kann(self, dienst: str = "dosis_rueckgaengig") -> bool:
        return self.g.kann(dienst)

    async def liste(self, e: ConfigEntry, plan: dict[str, Any]) -> list[dict[str, Any]] | None:
        """Eine Zeile je Name: Alte und neue Dosis können in Gesundheit+ zwei Einträge sein."""
        if not self.kann():
            return None
        namen: dict[str, list[dict[str, Any]]] = {}
        for m in plan["medikamente"]:
            felder = {k: m.get(k) for k in ("id", "dosierung", "zeiten", "aktiv", "stand", "naechste")}
            namen.setdefault(m["name"], []).append({**felder, "zurueck": bool(m.get("zuruecknehmbar"))})
        for m in plan["bedarf"]:
            namen.setdefault(m["name"] + _BEDARF, []).append({"id": m["id"], "dosierung": m["dosierung"], "zeiten": [], "aktiv": True})
        verlauf = {m["name"]: m for m in (await self.g.dienst(e, "dosis_verlauf", True))["medis"]}
        # Wirkstoff und Handelsname stehen je Person und Name, also in jedem Eintrag gleich
        stoff = {m["name"] + b: m for b, art in (("", "medikamente"), (_BEDARF, "bedarf")) for m in plan[art]}
        out = []
        for name, eintraege in namen.items():
            v = verlauf.get(name) or {}
            alle = {x["id"] for x in (v.get("jetzt") or {}).get("eintraege", [])}
            eigen = bool(alle) and alle <= {x["id"] for x in eintraege}
            out.append({
                "name": name,
                "titel": name.removesuffix(_BEDARF),
                "bedarf": name.endswith(_BEDARF),
                **{k: stoff[name].get(k) or "" for k in ("zusatz", "wirkstoff", "handelsname")},
                "eintraege": eintraege,
                "aenderbar": eigen,
                "phasen": [{k: p.get(k) for k in _PHASE} for p in v["phasen"]] if eigen else [],
                "gilt": v.get("gilt") if eigen else None,
                "fragen": v.get("fragen") or [] if eigen else [],
                "zurueck": v.get("zurueck") if eigen else None,
            })
        return out

    async def plan(self, e: ConfigEntry, stand: str | None = None) -> dict[str, Any] | None:
        """Der aktuelle Plan oder mit „stand“ der, der an diesem Tag galt (Gesundheit+ ab 3.5.0)."""
        if not self.kann("medikationsplan"):
            return None
        return await self.g.dienst(e, "medikationsplan", True, person=e.entry_id, **self._stand(stand))

    @staticmethod
    def _stand(stand: str | None) -> dict[str, str]:
        return {} if stand is None else {"stand": _tag(stand)}

    async def pdf(self, e: ConfigEntry, stand: str | None = None) -> tuple[bytes, str] | None:
        if not self.kann("medikationsplan"):
            return None
        p = await self.g.dienst(e, "medikationsplan", True, person=e.entry_id, pdf=True, **self._stand(stand))
        try:
            name = f"frueher_{_tag(p['ab'])}_bis_{_tag(p['bis'])}" if p.get("aktuell") is False else _tag(p["stand"][:10])
            return base64.b64decode(p["pdf"], validate=True), f"Medikationsplan_{name}.pdf"
        except (KeyError, ValueError, binascii.Error):
            return None

    async def befehl(self, e: ConfigEntry, plan: dict[str, Any], d: dict[str, Any]) -> None:
        aktion = d["aktion"]
        if not self.kann("medikationsplan" if aktion == "plan_angaben" else "dosis_rueckgaengig"):
            raise ValueError("Dafür braucht Home Assistant Gesundheit+ 3.2.0 oder neuer.")
        if aktion in ("med_zurueck", "med_erinnern"):
            m = next((m for m in plan["medikamente"] if m["id"] == d.get("id")), None)
            if m is None or (aktion == "med_erinnern" and type(d.get("an")) is not bool):
                raise ValueError("Anfrage abgelehnt")
            if aktion == "med_erinnern":
                await self.g.dienst(e, "medikament_speichern", id=m["id"], aktiv=d["an"])
            elif m.get("zuruecknehmbar") and m["status"]:
                await self.g.dienst(e, "undo", entity_id=m["status"])
            else:
                raise ValueError("Das lässt sich nicht mehr zurücknehmen.")
            return
        if aktion == "plan_angaben":
            await self._angaben(e, d)
            return
        med = next((m for m in await self.liste(e, plan) or [] if m["name"] == d.get("name")), None)
        if med is None or not med["aenderbar"]:
            raise ValueError("Dieses Medikament lässt sich hier nicht ändern.")
        ids = {p["id"] for p in med["phasen"]}
        if aktion == "dosis_rueckgaengig":
            await self.g.dienst(e, "dosis_rueckgaengig", name=med["name"])
        elif aktion == "dosis":
            await self._eintragen(e, med, ids, d)
        elif d.get("id") not in ids or (aktion == "dosis_antwort" and type(d.get("ja")) is not bool):
            raise ValueError("Anfrage abgelehnt")
        elif aktion == "dosis_weg":
            await self.g.dienst(e, "dosis_loeschen", id=d["id"])
        else:
            await self.g.dienst(e, "dosis_antworten", id=d["id"], antwort="ja" if d["ja"] else "nein")

    async def _eintragen(self, e: ConfigEntry, med: dict[str, Any], ids: set[str], d: dict[str, Any]) -> None:
        art, um = d.get("art"), d.get("umstellen")
        if art not in ("dosis", "pause", "abgesetzt") or type(um) is not bool or (d.get("id") is not None and d["id"] not in ids):
            raise ValueError("Anfrage abgelehnt")
        daten: dict[str, Any] = {"name": med["name"], "art": art, "ab": _tag(d.get("ab")), "notiz": _text(d.get("notiz", ""), 500), "umstellen": um}
        if d.get("id") is not None:
            daten["id"] = d["id"]
        if art == "dosis":
            gaben = d.get("gaben")
            if not isinstance(gaben, list) or not 0 < len(gaben) <= 24 or not all(isinstance(g, dict) for g in gaben):
                raise ValueError("Bitte eine Dosis eintragen.")
            daten["gaben"] = [{"zeit": _text(g.get("zeit"), 6), "dosis": _text(g.get("dosis"), 60)} for g in gaben]
            if any((g["zeit"] == "Bedarf") != med["bedarf"] for g in daten["gaben"]):
                raise ValueError("Anfrage abgelehnt")
            daten["tage"] = _text(d.get("tage", ""), 100)
        await self.g.dienst(e, "dosis_eintragen", **daten)

    async def _angaben(self, e: ConfigEntry, d: dict[str, Any]) -> None:
        if "geburtsdatum" in d:
            await self.g.dienst(e, "plan_angaben", person=e.entry_id, geburtsdatum=_tag(d["geburtsdatum"]) if d["geburtsdatum"] else "")
            return
        werte = d.get("angaben")
        if not isinstance(werte, dict) or not werte or not set(werte) <= set(_ANGABEN):
            raise ValueError("Anfrage abgelehnt")
        await self.g.dienst(e, "plan_angaben", person=e.entry_id, name=_text(d.get("name"), 100), **{k: _text(w, 200) for k, w in werte.items()})
