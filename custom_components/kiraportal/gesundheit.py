"""Gesundheit+ im Portal: Tabletten, Medikamente bei Bedarf, Messwerte und Schmerz-Tagebuch.

Jeder sieht und ändert nur die Person, die in Gesundheit+ mit dem eigenen Benutzer verknüpft ist, auch als Verwalter.
Gelesen und geschrieben wird nur über die Dienste von Gesundheit+. Neue Messwertarten erscheinen dadurch von selbst.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
import logging
import re
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.core import Context, HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
import voluptuous as vol

from .medikamente import BEFEHLE, Medikamente

_LOGGER = logging.getLogger(__name__)
_DOMAIN = "gesundheit_plus"
_TAGE = 365  # so weit reichen die Messwerte
_WOCHE = 7  # Tage im Rückblick
_REGION = re.compile(r"^[a-z]{2,20}(-[lr])?$")
# Einheit und Grenzen wie in Gesundheit+. Gebraucht werden sie, solange ein Blutwert dort noch nicht erfasst wird
_BLUT: dict[str, tuple[str, float, float, float]] = {
    "blood_glucose": ("mg/dL", 10, 600, 1),
    "ketone": ("mmol/L", 0, 10, 0.1),
    "uric_acid": ("mg/dL", 1, 30, 0.1),
    "cholesterol": ("mg/dL", 50, 600, 1),
    "hemoglobin": ("g/dL", 1, 30, 0.1),
    "hematocrit": ("%", 5, 80, 1),
}
# Gesundheit+ speichert Blutzucker immer in mg/dL. Wer seinen Sensor auf mmol/L stellt, sieht vorne und tippt auch hier mmol/L.
# Umgerechnet wird wie in Home Assistant: 18,0156 mg/dL sind 1 mmol/L
_ZUCKER = {"mg/dL": (1.0, 10, 600, 1), "mmol/L": (1 / 18.0156, 0.6, 33.3, 0.1)}
_OFFEN = {"due", "snoozed", "bereit"}
_TEXTE = {
    "no_dose_due": "Dafür ist gerade keine Einnahme fällig.",
    "nothing_to_snooze": "Dafür gibt es keine offene Erinnerung.",
    "value_out_of_range": "Dieser Wert ist nicht möglich. Bitte prüfen.",
    "value_required": "Bitte alle Werte eintragen.",
    "systolic_not_above_diastolic": "Der obere Wert muss höher sein als der untere.",
    "no_measurement": "Es gibt keinen Messwert mehr.",
    "messgeraet_nicht_da": "Das Messgerät ist nicht in Reichweite. Schalte es ein und versuche es nochmal.",
    "nothing_to_undo": "Das lässt sich nicht mehr zurücknehmen.",
    "no_intake": "Diese Einnahme gibt es nicht mehr.",
}


class GesundheitFehler(Exception):
    """Der Text ist für den Besucher gedacht."""


def _zeit(s: Any) -> datetime | None:
    return dt_util.parse_datetime(s) if isinstance(s, str) else None


def _zahl(s: Any) -> float | None:
    try:
        x = float(s)
    except (TypeError, ValueError):
        return None
    return x if abs(x) < 1e6 else None  # auch nan und unendlich fallen heraus


class Gesundheit:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.medikamente = Medikamente(self)

    def kann(self, dienst: str) -> bool:
        return self.hass.services.has_service(_DOMAIN, dienst)

    def _person(self, ids: set[str]) -> ConfigEntry | None:
        return next(
            (e for e in self.hass.config_entries.async_entries(_DOMAIN) if e.state is ConfigEntryState.LOADED and e.data.get("user_id") in ids), None
        )

    async def dienst(self, e: ConfigEntry, dienst: str, antwort: bool = False, /, domain: str = _DOMAIN, **daten: Any) -> dict[str, Any]:
        """Im Namen der Person: Gesundheit+ prüft damit selbst noch einmal, wer etwas darf."""
        try:
            r = await self.hass.services.async_call(
                domain, dienst, daten, blocking=True, context=Context(user_id=e.data["user_id"]), return_response=antwort
            )
        except HomeAssistantError as err:
            text = _TEXTE.get(err.translation_key or "") or ("" if err.translation_key else str(err))
            raise GesundheitFehler(text or "Das hat nicht geklappt.") from err
        except (vol.Invalid, TimeoutError) as err:
            _LOGGER.warning("Gesundheit+ hat %s abgelehnt: %s", dienst, type(err).__name__)  # keine Werte ins Protokoll
            raise GesundheitFehler("Das hat nicht geklappt.") from err
        return dict(r or {})

    async def _plan(self, e: ConfigEntry) -> dict[str, Any]:
        alle = (await self.dienst(e, "einstellungen", True))["personen"]
        if (p := next((p for p in alle if p["id"] == e.entry_id), None)) is None:
            raise GesundheitFehler("Gesundheit+ lädt gerade. Bitte gleich nochmal versuchen.")
        return p

    # ----- Tabletten
    async def _dosen(self, e: ConfigEntry, plan: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """Alle Einnahmen von heute (und noch offene von gestern), dazu der Rückblick je Tag."""
        jetzt, heute = dt_util.utcnow(), dt_util.start_of_local_day()
        ab = heute - timedelta(days=_WOCHE - 1)
        leute = (await self.dienst(e, "get_history", True, config_entry_id=e.entry_id, start=ab.isoformat()))["people"]
        verlauf = {(d["medication_id"], _zeit(d["scheduled"])): d for p in leute for d in p["doses"] if _zeit(d["scheduled"])}
        medis = {m["id"]: m for m in plan["medikamente"]}
        out = []

        def dazu(m: dict[str, Any], wann: datetime, status: str, d: dict[str, Any]) -> None:
            out.append({
                "id": f"{m['id']}@{wann.isoformat()}",
                "name": m["name"],
                "zusatz": m.get("zusatz") or "",
                "dosierung": m.get("dosierung") or "",
                "wann": dt_util.as_local(wann).isoformat(),
                "status": status,
                "genommen": d.get("resolved_at") if status == "taken" else None,
                "bis": d.get("snoozed_until") if status == "snoozed" else None,
            })

        for (i, wann), d in verlauf.items():
            if d["status"] != "scheduled" and d["status"] != "paused" and (wann >= heute or d["status"] in _OFFEN):
                dazu(medis.get(i) or {"id": i, "name": d["medication_name"]}, wann, d["status"], d)
        for m in medis.values():
            if not m["aktiv"] or heute.weekday() not in m["wochentage"]:
                continue
            for z in m["zeiten"]:
                std, minute = map(int, z.split(":")[:2])
                wann = dt_util.as_utc(heute.replace(hour=std, minute=minute))
                d = verlauf.get((m["id"], wann))
                if (d is None or d["status"] == "scheduled") and jetzt < wann + timedelta(minutes=m["verpasst_nach"]):
                    dazu(m, wann, "bereit" if jetzt >= wann - timedelta(minutes=m["frueher"]) else "spaeter", {})
        tage = []
        for n in range(_WOCHE):
            tag = (ab + timedelta(days=n)).date()
            je = [d["status"] for (_, wann), d in verlauf.items() if wann and dt_util.as_local(wann).date() == tag]
            tage.append({"tag": tag.isoformat(), "genommen": je.count("taken"), "verpasst": je.count("missed"), "ausgelassen": je.count("skipped")})
        # Zurücknehmen geht nur für die letzte Bestätigung eines Medikaments
        for i in (m["id"] for m in medis.values() if m.get("zuruecknehmbar")):
            fertig = [(d["resolved_at"], wann) for (j, wann), d in verlauf.items() if j == i and d["status"] in ("taken", "skipped") and d.get("resolved_at")]
            letzte = f"{i}@{max(fertig)[1].isoformat()}" if fertig else ""
            for x in out:
                x["zurueck"] = x.get("zurueck", False) or x["id"] == letzte
        return sorted(out, key=lambda x: (dt_util.as_utc(datetime.fromisoformat(x["wann"])), x["name"].lower())), tage

    # ----- Bei Bedarf
    async def _bedarf(self, e: ConfigEntry, plan: dict[str, Any]) -> list[dict[str, Any]]:
        if not plan["bedarf"]:
            return []
        leute = (await self.dienst(e, "get_intakes", True, config_entry_id=e.entry_id, start=dt_util.start_of_local_day().isoformat()))["people"]
        heute: dict[str, list[dict[str, str]]] = {}
        for i in (i for p in leute for i in p["intakes"]):
            heute.setdefault(i["medication_id"], []).append({"id": i["id"], "wann": i["taken_at"]})
        felder = ("id", "name", "dosierung", "max_tage", "max_tag", "tage_monat", "monat", "letzte")
        return [{**{k: m[k] for k in felder}, "zusatz": m.get("zusatz") or "", "heute": heute.get(m["id"], [])} for m in plan["bedarf"]]

    # ----- Messwerte
    def _wert(self, unique_id: str, art: str = "sensor") -> Any:
        i = er.async_get(self.hass).async_get_entity_id(art, _DOMAIN, unique_id)
        z = self.hass.states.get(i) if i else None
        return z if z and z.state not in ("unknown", "unavailable") else None

    def _zucker(self, e: ConfigEntry) -> str:
        """Einheit, in der diese Person ihren Blutzucker sehen will."""
        z = self._wert(f"{e.entry_id}_blood_glucose_last")
        return "mmol/L" if z and z.attributes.get("unit_of_measurement") == "mmol/L" else "mg/dL"

    def _felder(self, e: ConfigEntry, key: str) -> list[dict[str, Any]]:
        """Eingabefelder einer Messwertart, zum Beispiel oberer und unterer Blutdruckwert."""
        ids = {s.subentry_id for s in e.subentries.values() if s.data.get("metric") == key}
        vorn, hinten, out = e.entry_id + "_", "_input", []
        for x in er.async_entries_for_config_entry(er.async_get(self.hass), e.entry_id):
            if x.domain != "number" or x.config_subentry_id not in ids or not x.unique_id.startswith(vorn) or not x.unique_id.endswith(hinten):
                continue
            z = self.hass.states.get(x.entity_id)
            a = z.attributes if z else {}
            out.append({
                "key": x.unique_id[len(vorn) : -len(hinten)],
                "name": x.name or x.original_name or "",
                "einheit": a.get("unit_of_measurement") or x.unit_of_measurement or "",
                "min": a.get("min"),
                "max": a.get("max"),
                "schritt": a.get("step"),
            })
            if out[-1]["key"] == "blood_glucose":
                einheit = self._zucker(e)
                out[-1] |= {"einheit": einheit, **dict(zip(("min", "max", "schritt"), _ZUCKER[einheit][1:], strict=True))}
        return out

    def _neu(self, m: dict[str, Any]) -> bool:
        return not m["erfassen"] and m["key"] in _BLUT and self.kann("messwert_speichern")

    @staticmethod
    def _blutfeld(m: dict[str, Any]) -> dict[str, Any]:
        einheit, von, bis, schritt = _BLUT[m["key"]]
        return {"key": m["key"], "name": m["name"], "einheit": einheit, "min": von, "max": bis, "schritt": schritt}

    async def _messwerte(self, e: ConfigEntry, plan: dict[str, Any]) -> list[dict[str, Any]]:
        # Blutwerte stehen auch da, wenn es noch keine gibt: Der erste eingetragene Wert schaltet sie in Gesundheit+ ein
        neu = {m["key"] for m in plan["messwerte"] if self._neu(m)}
        arten = [m for m in plan["messwerte"] if m["erfassen"] or m["key"] in neu]
        if not arten:
            return []
        ab = dt_util.start_of_local_day() - timedelta(days=_TAGE)
        leute = (await self.dienst(e, "get_measurements", True, config_entry_id=e.entry_id, start=ab.isoformat()))["people"]
        reihen: dict[str, list[list[Any]]] = {}
        zucker = _ZUCKER[self._zucker(e)][0]
        for m in (m for p in leute for m in p["measurements"]):
            if (wann := _zeit(m["measured_at"])) and (w := _zahl(m["value"])) is not None:
                w *= zucker if m["metric"] == "blood_glucose" else 1
                reihen.setdefault(m["metric"], []).append([int(wann.timestamp()), round(w, 4), *([m["context"]] if m.get("context") else [])])
        out = []
        for m in arten:
            eingabe = [self._blutfeld(m)] if m["key"] in neu else self._felder(e, m["key"])
            felder = [{**f, "werte": [] if m["key"] in neu else reihen.get(f["key"], [])[-1500:]} for f in eingabe]
            if felder:
                stufe = self._wert(f"{e.entry_id}_{'bmi' if m['key'] == 'weight' else m['key']}_category")
                bmi = self._wert(f"{e.entry_id}_bmi") if m["key"] == "weight" else None
                out.append({
                    "key": m["key"],
                    "name": m["name"],
                    "felder": felder,
                    "stufe": stufe.state if stufe else "",
                    "bmi": _zahl(bmi.state) if bmi else None,
                    "blut": m["key"] in _BLUT,
                })
        return out

    # ----- Blutmessgerät
    def _geraete(self, e: ConfigEntry) -> list[ConfigEntry]:
        alle = self.hass.config_entries.async_entries(_DOMAIN)
        return [g for g in alle if g.data.get("art") == "messgeraet" and g.options.get("person") == e.entry_id]

    def _geraet_teil(self, g: ConfigEntry, art: str, ende: str) -> str | None:
        alle = er.async_entries_for_config_entry(er.async_get(self.hass), g.entry_id)
        return next((x.entity_id for x in alle if x.domain == art and x.unique_id.endswith("_" + ende)), None)

    async def _blut(self, e: ConfigEntry) -> dict[str, Any] | None:
        """Messungen des Blutmessgeräts, auch die ohne Wertung (Kontrolle, falsche Uhr)."""
        if not (geraete := self._geraete(e)) or not self.kann("blutwerte"):
            return None
        einheit, liste = self._zucker(e), []
        for w in (await self.dienst(e, "blutwerte", True, person=e.entry_id, anzahl=100))["blutwerte"]:
            zucker = w["art"] == "blood_glucose"
            liste.append({
                "id": w["id"],
                "wann": w["zeit"],
                "art": w["art"],
                "wert": None if w["wert"] is None else round(w["wert"] * (_ZUCKER[einheit][0] if zucker else 1), 4),
                "einheit": einheit if zucker else w["einheit"] or "",
                "roh": w["rohwert"],
                "mahlzeit": w["mahlzeit"] or "",
                "kontrolle": w["kontrolle"],
                "uhr_falsch": w["uhr_falsch"],
            })
        out = []
        for g in geraete:
            stand = {k: self.hass.states.get(self._geraet_teil(g, "sensor", k) or "sensor.") for k in ("status", "gelesen")}
            werte = {k: z.state if z and z.state not in ("unknown", "unavailable") else "" for k, z in stand.items()}
            out.append({"id": g.entry_id, **werte})
        return {"messungen": liste, "geraete": out}

    async def _blut_befehl(self, e: ConfigEntry, d: dict[str, Any]) -> None:
        if d["aktion"] == "blut_lesen":
            g = next((g for g in self._geraete(e) if g.entry_id == d.get("geraet")), None)
            if g is None:
                raise ValueError("Anfrage abgelehnt")
            if (knopf := self._geraet_teil(g, "button", "lesen")) is None:
                raise GesundheitFehler("Das Messgerät lädt gerade noch.")
            await self.dienst(e, "press", domain="button", entity_id=knopf)
            return
        # Der Dienst zum Löschen fragt nicht, wem die Messung gehört
        eigene = await self._blut(e)
        if eigene is None or not any(m["id"] == d.get("id") for m in eigene["messungen"]):
            raise ValueError("Diese Messung gibt es nicht mehr.")
        await self.dienst(e, "blutwert_loeschen", id=d["id"])

    async def _schmerz(self, e: ConfigEntry) -> dict[str, Any] | None:
        try:
            return await self.dienst(e, "schmerz_eintraege", True, person=e.entry_id, tage=30)
        except GesundheitFehler:  # für diese Person nicht eingeschaltet
            return None

    # ----- Portal
    async def stand(self, ids: set[str]) -> dict[str, Any]:
        if (e := self._person(ids)) is None:
            text = "Mit deinem Login ist in Gesundheit+ keine Person verknüpft."
            return {"fehler": text if self.hass.config_entries.async_entries(_DOMAIN) else "Gesundheit+ ist in Home Assistant nicht eingerichtet."}
        plan = await self._plan(e)
        dosen, tage = await self._dosen(e, plan)
        return {
            "dosen": dosen,
            "tage": tage,
            "bedarf": await self._bedarf(e, plan),
            **await self._medikamente(e, plan),
            "messwerte": await self._messwerte(e, plan),
            "blut": await self._blut(e),
            "schmerz": await self._schmerz(e),
        }

    async def _medikamente(self, e: ConfigEntry, plan: dict[str, Any]) -> dict[str, Any]:
        try:
            return {"medikamente": await self.medikamente.liste(e, plan), "plan": await self.medikamente.plan(e)}
        except GesundheitFehler:  # der Rest der Seite soll trotzdem gehen
            return {"medikamente": None, "plan": None}

    async def pdf(self, ids: set[str], stand: str | None = None) -> tuple[bytes, str] | None:
        return await self.medikamente.pdf(e, stand) if (e := self._person(ids)) else None

    async def frueherer_plan(self, ids: set[str], stand: str) -> dict[str, Any] | None:
        return await self.medikamente.plan(e, stand) if (e := self._person(ids)) else None

    async def kurz(self, ids: set[str]) -> dict[str, Any]:
        if (e := self._person(ids)) is None:
            return {}
        try:
            dosen, _ = await self._dosen(e, await self._plan(e))
        except GesundheitFehler:
            return {}
        je = [d["status"] for d in dosen]
        return {"offen": sum(s in ("due", "snoozed") for s in je), "spaeter": sum(s in ("bereit", "spaeter") for s in je), "alle": len(je)}

    async def befehl(self, d: Any, ids: set[str]) -> dict[str, Any]:
        """ValueError heißt: So einen Befehl gibt es nicht."""
        if not isinstance(d, dict):
            raise ValueError("Anfrage abgelehnt")
        if (e := self._person(ids)) is None:
            raise GesundheitFehler("Mit deinem Login ist in Gesundheit+ keine Person verknüpft.")
        plan, aktion = await self._plan(e), d.get("aktion")
        if aktion in ("genommen", "spaeter", "auslassen"):
            await self._dosis(e, plan, aktion, d.get("dosen"))
        elif aktion in ("bedarf", "bedarf_weg"):
            if not any(m["id"] == d.get("id") for m in plan["bedarf"]):
                raise ValueError("Anfrage abgelehnt")
            i = er.async_get(self.hass).async_get_entity_id("sensor", _DOMAIN, f"{d['id']}_intakes_today")
            if i is None:
                raise GesundheitFehler("Dieses Medikament lädt gerade noch.")
            if aktion == "bedarf":
                await self.dienst(e, "log_intake", entity_id=i)
            elif isinstance(d.get("einnahme"), str) and d["einnahme"]:
                await self.dienst(e, "delete_intake", entity_id=i, intake_id=d["einnahme"])
            else:
                raise ValueError("Anfrage abgelehnt")
        elif aktion in ("messen", "messung_weg"):
            await self._messung(e, plan, d)
        elif aktion in BEFEHLE:
            await self.medikamente.befehl(e, plan, d)
        elif aktion in ("blut_weg", "blut_lesen"):
            await self._blut_befehl(e, d)
        elif aktion == "schmerz":
            await self._schmerz_eintragen(e, d)
        else:
            raise ValueError("Anfrage abgelehnt")
        return await self.stand(ids)

    async def _dosis(self, e: ConfigEntry, plan: dict[str, Any], aktion: str, ids: Any) -> None:
        if not isinstance(ids, list) or not 0 < len(ids) <= 50 or (aktion != "genommen" and len(ids) != 1):
            raise ValueError("Anfrage abgelehnt")
        dosen = {x["id"]: x for x in (await self._dosen(e, plan))[0]}
        status = {m["id"]: m["status"] for m in plan["medikamente"]}
        for i in dict.fromkeys(map(str, ids)):
            dosis, med = dosen.get(i), i.split("@", 1)[0]
            if dosis is None or not status.get(med):
                raise ValueError("Diese Einnahme gibt es nicht mehr.")
            if aktion == "genommen":
                if dosis["status"] in _OFFEN:  # genau diese Einnahme, mit der Uhrzeit von jetzt
                    await self.dienst(e, "mark_taken", entity_id=status[med], scheduled=dosis["wann"], taken_at=dt_util.now().isoformat())
                elif dosis["status"] == "missed":  # nachtragen zur geplanten Zeit
                    await self.dienst(e, "mark_taken", entity_id=status[med], scheduled=dosis["wann"])
                elif dosis["status"] != "taken":
                    raise ValueError("Dafür ist es noch zu früh.")
            elif dosis["status"] not in (_OFFEN if aktion == "auslassen" else {"due", "snoozed"}):
                raise ValueError("Diese Einnahme ist nicht mehr offen.")
            else:
                await self.dienst(e, "skip" if aktion == "auslassen" else "snooze", entity_id=status[med])

    async def _messung(self, e: ConfigEntry, plan: dict[str, Any], d: dict[str, Any]) -> None:
        key = d.get("key")
        m = next((m for m in plan["messwerte"] if m["key"] == key and (m["erfassen"] or self._neu(m))), None)
        if m is None or (not m["erfassen"] and d["aktion"] == "messung_weg"):
            raise ValueError("Anfrage abgelehnt")
        if d["aktion"] == "messung_weg":
            await self.dienst(e, "delete_measurement", config_entry_id=e.entry_id, metric=key)
            return
        felder, roh = [f["key"] for f in self._felder(e, str(key))] if m["erfassen"] else [key], d.get("werte")
        if not isinstance(roh, dict) or not roh or not set(roh) <= set(felder):
            raise ValueError("Anfrage abgelehnt")
        werte = {k: w for k, v in roh.items() if not isinstance(v, bool) and (w := _zahl(v)) is not None}
        if len(werte) != len(roh):
            raise ValueError("Bitte eine Zahl eintragen.")
        if not m["erfassen"]:
            _, von, bis, _ = _BLUT[m["key"]]
            if not von <= werte[key] <= bis:
                raise ValueError(_TEXTE["value_out_of_range"])
            await self.dienst(e, "messwert_speichern", person=e.entry_id, key=key, erfassen=True)
        elif "blood_glucose" in werte:
            werte["blood_glucose"] = round(werte["blood_glucose"] / _ZUCKER[self._zucker(e)][0], 1)
        await self.dienst(e, "add_measurement", config_entry_id=e.entry_id, metric=key, **({"value": werte[felder[0]]} if len(felder) == 1 else werte))

    async def _schmerz_eintragen(self, e: ConfigEntry, d: dict[str, Any]) -> None:
        werte, notiz = d.get("werte"), d.get("notiz", "")
        if not isinstance(werte, dict) or len(werte) > 40 or not isinstance(notiz, str) or len(notiz) > 1000:
            raise ValueError("Anfrage abgelehnt")
        if not all(_REGION.match(k) and type(v) is int and 0 <= v <= 10 for k, v in werte.items()):
            raise ValueError("Anfrage abgelehnt")
        try:
            tag = date.fromisoformat(d.get("datum", ""))
        except (TypeError, ValueError):
            raise ValueError("Anfrage abgelehnt") from None
        if not 0 <= (dt_util.now().date() - tag).days < 30:
            raise ValueError("Dieser Tag lässt sich hier nicht ändern.")
        await self.dienst(e, "schmerz_eintragen", person=e.entry_id, werte=werte, notiz=notiz, datum=tag.isoformat())
