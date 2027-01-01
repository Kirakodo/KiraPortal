"""Was am Lichtvorhang von selbst passiert: Events an Festtagen und der Zeitplan.

Beides läuft in Home Assistant. KiraPortal zeigt es an und ändert nur genau diese Helfer und diesen einen Zeitplan.
"""

from __future__ import annotations

import asyncio
from datetime import date
import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
import voluptuous as vol

from . import silvester
from .ablaeufe import Ablaeufe
from .designs import Designs
from .entwuerfe import Entwuerfe

SENSOR = "sensor.lichtvorhang_events"  # Attribut „liste“: jedes Event mit Einstellungen und berechneten Tagen
_HELFER = "lichtvorhang_ev_"  # input_boolean für an/aus, input_text für die Einstellungen
PLAN = "schedule.govee_vorhang_zeitplan"
AUTOMATION = "automation.goovee_lichtvorhang"
_TAGE = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")
_BILDER, _BILDER_MEHR, _LAENGE = 20, 100, 255
_MEHR = ("_2", "_3", "_4")  # weitere input_text für lange Listen, sie setzen die Bilder aus dem ersten fort
_WECHSEL = (0, 5, 10, 15, 30, 60)
_GELOESCHT = "geloescht"  # steht bei gelöschten Festtagen dort, wo eigene Events ihre Tage haben. So bleiben die Einstellungen erhalten
_GEDULD = 2.0  # Sekunden, bis der Sensor eine Änderung übernommen haben sollte
_FELDER = ("id", "name", "icon", "art", "eigen", "an", "immer", "von", "bis", "wechsel", "bilder", "gruss", "beginn", "ende", "tag", "jetzt")

type Woche = list[tuple[str, str] | None]  # je Tag an und aus. „aus“ kann nach Mitternacht liegen


def _uhr(w: Any) -> bool:
    return isinstance(w, str) and bool(re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", w))


def _tag(w: Any) -> str:
    """„2027-02-03“ wird „02-03“."""
    try:
        tag = f"{date.fromisoformat(w):%m-%d}" if w else ""
    except (TypeError, ValueError) as err:
        raise ValueError("Das Datum stimmt nicht.") from err
    if tag == "02-29":
        raise ValueError("Den 29. Februar gibt es nicht jedes Jahr. Nimm bitte den 28. Februar oder den 1. März.")
    return tag


def _packen(vorn: list[str], bilder: list[str], hinten: list[str], lang: bool) -> list[str]:
    """Verteilt die Einstellungen auf die Texte. Bilder, die nicht in den ersten passen, stehen in den weiteren."""
    texte, rest = [], bilder
    for platz in (_LAENGE - len("|".join([*vorn, "", *hinten])), *(_LAENGE for _ in _MEHR if lang)):
        n = len(rest)
        while len(",".join(rest[:n])) > platz:
            n -= 1
        texte.append(",".join(rest[:n]))
        rest = rest[n:]
    if rest:
        raise ValueError("Das sind zu viele Inhalte. Bitte ein paar herausnehmen.")
    return ["|".join([*vorn, texte[0], *hinten]), *texte[1:]]


def gruss(text: Any) -> str:
    """So, wie der Vorhang ihn zeigen kann: Großbuchstaben und Ziffern, je Wort ein Bild."""
    text = str(text or "").upper()
    for a, b in (("Ä", "AE"), ("Ö", "OE"), ("Ü", "UE"), ("ß", "SS")):
        text = text.replace(a, b)
    worte = re.sub(r"[^A-Z0-9 ]", "", text).split()
    if len(worte) > 4 or any(len(w) > 6 for w in worte):
        raise ValueError("Der Gruß darf höchstens 4 Wörter mit je 6 Buchstaben haben.")
    return " ".join(worte)


def abende(plan: dict[str, Any]) -> Woche | None:
    """Wochenplan in Abende. Ein Ende nach Mitternacht steht in Home Assistant als eigener Block am nächsten Tag."""
    je = [[(str(b["from"])[:5], str(b["to"])[:5]) for b in plan.get(t) or []] for t in _TAGE]
    rest, out = [list(b) for b in je], []
    for i, b in enumerate(je):
        ende = next((x for x in b if x[1] == "24:00" and x[0] != "00:00"), None)
        if ende is None:
            out.append(None)
            continue
        naechster = rest[(i + 1) % 7]
        morgen = next((x for x in naechster if x[0] == "00:00" and x[1] != "24:00"), None)
        if morgen:
            naechster.remove(morgen)
        rest[i] = [x for x in rest[i] if x[1] != "24:00"]
        out.append((ende[0], morgen[1] if morgen else "00:00"))
    for i, b in enumerate(rest):
        for x in b:
            if out[i] or x[1] == "24:00":
                return None  # mehr als eine Leuchtzeit am Tag kann diese Ansicht nicht ändern
            out[i] = x
    return out


def bloecke(woche: Any) -> dict[str, list[dict[str, str]]]:
    if not isinstance(woche, list) or len(woche) != 7:
        raise ValueError("Anfrage abgelehnt")
    plan: dict[str, list[dict[str, str]]] = {t: [] for t in _TAGE}
    for i, x in enumerate(woche):
        if x is None:
            continue
        if not isinstance(x, list) or len(x) != 2 or not all(map(_uhr, x)) or x[0] == x[1]:
            raise ValueError("Bitte bei jedem Tag zwei verschiedene Zeiten eintragen.")
        an, aus = x
        if aus > an:
            plan[_TAGE[i]].append({"from": an + ":00", "to": aus + ":00"})
            continue
        plan[_TAGE[i]].append({"from": an + ":00", "to": "24:00:00"})
        if aus != "00:00":
            plan[_TAGE[(i + 1) % 7]].append({"from": "00:00:00", "to": aus + ":00"})
    for b in plan.values():
        b.sort(key=lambda x: x["from"])
        if any(y["from"] < x["to"] for x, y in zip(b, b[1:], strict=False)):
            raise ValueError("Die Zeiten von zwei Tagen überschneiden sich.")
    return plan


class Festtage:
    def __init__(self, hass: HomeAssistant, designs: Designs, entwuerfe: Entwuerfe, ablaeufe: Ablaeufe) -> None:
        self.hass, self.designs, self.entwuerfe, self.ablaeufe = hass, designs, entwuerfe, ablaeufe
        self._sperre = asyncio.Lock()

    # ----- Events
    def _mehr(self, i: str) -> bool:
        return all(self.hass.states.get(f"input_text.{_HELFER}{i}{n}") for n in _MEHR)

    def _merkmal(self, i: str) -> str:
        """Was im Text an der Stelle der Tage steht: bei eigenen Events ihre Tage, sonst höchstens die Marke für gelöscht."""
        z = self.hass.states.get(f"input_text.{_HELFER}{i}")
        teile = z.state.split("|") if z else []
        return teile[6] if len(teile) == 8 else ""

    def _da(self, e: dict[str, Any]) -> bool:
        """Eigene Events ohne Tag sind freie Plätze."""
        return bool(self._merkmal(e["id"])) if e["eigen"] else self._merkmal(e["id"]) != _GELOESCHT

    def _liste(self) -> list[dict[str, Any]]:
        z = self.hass.states.get(SENSOR)
        liste = z.attributes.get("liste") if z else None
        abend = self.hass.states.get(silvester.AUTOMATION)
        programm = silvester.programm() if abend and abend.state == "on" else []
        return [
            {k: e.get(k) for k in _FELDER}
            | {"grenze": _BILDER_MEHR if self._mehr(e["id"]) else _BILDER}
            | ({"programm": programm} if e.get("art") == "ablauf" else {})
            for e in (liste if isinstance(liste, list) else [])
            if isinstance(e, dict)
            and re.fullmatch(r"[a-z0-9_]{1,30}", str(e.get("id")))
            and all(self.hass.states.get(f"{art}.{_HELFER}{e['id']}") for art in ("input_boolean", "input_text"))
        ]

    async def _inhalte(self, e: dict[str, Any]) -> set[str]:
        """Was ein Event zeigen darf: Design „0270“, eigenes Bild „e…“, Ablauf „a…“, große Szene „s…“. Farben „f…“ prüft das Muster."""
        szenen = await self.ablaeufe.szenen()
        return {
            *(await self.designs.liste()),
            *("e" + x["id"] for x in await self.entwuerfe.namen()),
            *("s" + x["id"] for x in szenen if not re.search(r"[,|]", x["id"])),
            # Der Countdown an Silvester darf keinem Ablauf in die Quere kommen
            *("a" + x["id"] for x in self.ablaeufe.namen() if e["art"] != "ablauf"),
        }

    async def _text(self, e: dict[str, Any], d: dict[str, Any]) -> list[str]:
        """Alle Einstellungen in einem Text: ignorieren|von|bis|Wechsel|Bilder|Gruß|MM-TT MM-TT|Name. Was nicht hineinpasst, steht in den weiteren."""
        if not isinstance(d.get("immer"), bool):
            raise ValueError("Anfrage abgelehnt")
        immer, tage, name = d["immer"], "", ""
        if e["art"] == "ablauf":  # Silvester hat feste Zeiten
            d = {**e, "wechsel": d.get("wechsel"), "bilder": d.get("bilder")}
        von, bis = (d.get("von"), d.get("bis")) if _uhr(d.get("von")) and _uhr(d.get("bis")) else (None, None)
        if e["art"] != "ablauf" and immer:

            def lage(t: str) -> int:  # der Tag wechselt um 5 Uhr
                return (int(t[:2]) * 60 + int(t[3:]) - 300) % 1440

            if not von or lage(bis) <= lage(von):
                raise ValueError("„Bis“ muss nach „Von“ liegen und spätestens 04:59 Uhr sein.")
        wechsel, bilder = d.get("wechsel"), d.get("bilder")
        if wechsel not in _WECHSEL or isinstance(wechsel, bool) or not isinstance(bilder, list):
            raise ValueError("Anfrage abgelehnt")
        bekannt = {*e["bilder"], *(await self._inhalte(e))}
        if not all(isinstance(n, str) and (n in bekannt or re.fullmatch(r"f[0-9a-f]{6}", n)) for n in bilder):
            raise ValueError("Einen der Inhalte gibt es nicht mehr.")
        if e["art"] == "ablauf" and any(re.fullmatch(r"a[0-9a-f]{12}", n) for n in bilder):
            raise ValueError("An Silvester geht kein Ablauf, damit der Countdown sicher kommt.")
        if not bilder:
            raise ValueError("Bitte mindestens einen Inhalt auswählen.")
        bilder = list(dict.fromkeys(bilder))
        if len(bilder) > e["grenze"]:
            raise ValueError(f"Höchstens {e['grenze']} Inhalte je Event.")
        if e["eigen"]:
            name = re.sub(r"[|\s]+", " ", str(d.get("name") or "")).strip()[:30]
            if not name:
                raise ValueError("Bitte einen Namen eintragen.")
            if not (beginn := _tag(d.get("beginn"))):
                raise ValueError("Bitte einen Tag eintragen.")
            ende = _tag(d.get("ende")) if (d.get("ende") or "") >= d["beginn"] else beginn
            tage = f"{beginn} {ende}"
        vorn, hinten = [str(int(immer)), von or e["von"], bis or e["bis"], str(wechsel)], [gruss(d.get("gruss")), tage, name]
        return _packen(vorn, bilder, hinten, e["grenze"] > _BILDER)

    # ----- Zeitplan
    def _sammlung(self) -> tuple[Any, dict[str, Any]] | None:
        """Der Speicher der Zeitpläne. Home Assistant gibt ihn nur über den Befehl seiner Oberfläche heraus."""
        befehl = self.hass.data.get("websocket_api", {}).get("schedule/list")
        speicher = getattr(getattr(befehl[0], "__self__", None), "storage_collection", None) if befehl else None
        if speicher is None:
            return None
        eintrag = er.async_get(self.hass).async_get(PLAN)
        i = eintrag.unique_id if eintrag else PLAN.split(".")[1]
        return next(((speicher, x) for x in speicher.async_items() if x.get("id") == i), None)

    def _plan(self) -> dict[str, Any] | None:
        z, auto = self.hass.states.get(PLAN), self.hass.states.get(AUTOMATION)
        if z is None:
            return None
        wechsel = z.attributes.get("next_event")
        s = self._sammlung()
        return {
            "leuchtet": z.state == "on",
            "wechsel": wechsel.isoformat() if hasattr(wechsel, "isoformat") else wechsel,
            "an": auto.state == "on" if auto else None,
            "woche": abende(s[1]) if s else None,
        }

    # ----- Befehle
    def stand(self) -> dict[str, Any]:
        alle = self._liste()
        return {
            "events": [e for e in alle if self._da(e)],
            "geloescht": [{"id": e["id"], "name": e["name"]} for e in alle if not e["eigen"] and not self._da(e)],
            "frei": sum(bool(e["eigen"]) and not self._da(e) for e in alle),  # so viele eigene Events gehen noch
            "plan": self._plan(),
            "ablaeufe": self.ablaeufe.namen(),
        }

    async def _dienst(self, name: str, **daten: Any) -> None:
        try:
            async with asyncio.timeout(15):
                await self.hass.services.async_call(*name.split("."), daten, blocking=True)
        except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
            raise ValueError("Home Assistant hat die Änderung nicht übernommen.") from err

    async def _uebernommen(self, vorher: Any, i: str, bilder: Any = None) -> None:
        for _ in range(int(_GEDULD * 10)):
            if self.hass.states.get(SENSOR) is not vorher and (bilder is None or any(e["id"] == i and e["bilder"] == bilder for e in self._liste())):
                return
            await asyncio.sleep(0.1)

    async def _schreiben(self, i: str, texte: list[str]) -> None:
        # Der erste Text kommt zuletzt, damit Home Assistant nie eine halbe Liste mit neuen Einstellungen sieht
        for n, text in reversed([*zip(("", *_MEHR), texte, strict=False)]):
            await self._dienst("input_text.set_value", entity_id=f"input_text.{_HELFER}{i}{n}", value=text)

    async def _schalten(self, i: str, an: bool) -> None:
        await self._dienst("input_boolean.turn_on" if an else "input_boolean.turn_off", entity_id=f"input_boolean.{_HELFER}{i}")

    async def _anlegen(self, d: dict[str, Any]) -> None:
        if not isinstance(d.get("an"), bool):
            raise ValueError("Anfrage abgelehnt")
        e = next((x for x in self._liste() if x["eigen"] and not self._da(x)), None)
        if e is None:
            raise ValueError("Alle Plätze für eigene Events sind belegt. Lösche zuerst eins, das du nicht mehr brauchst.")
        texte, vorher = await self._text(e, d), self.hass.states.get(SENSOR)
        await self._schalten(e["id"], False)  # erst fertig eintragen, dann einschalten
        await self._schreiben(e["id"], texte)
        if d["an"]:
            await self._schalten(e["id"], True)
        await self._uebernommen(vorher, e["id"], list(dict.fromkeys(d["bilder"])))

    async def _loeschen(self, e: dict[str, Any]) -> None:
        """Ein eigenes Event gibt seinen Platz frei. Ein Festtag verschwindet nur aus der Liste und lässt sich wiederherstellen."""
        vorher = self.hass.states.get(SENSOR)
        await self._schalten(e["id"], False)
        if e["eigen"]:
            for n in ("", *(_MEHR if self._mehr(e["id"]) else ())):  # der erste Text zuerst, sonst fehlen kurz Bilder
                await self._dienst("input_text.set_value", entity_id=f"input_text.{_HELFER}{e['id']}{n}", value="")
        else:
            await self._marke(e, _GELOESCHT)
        await self._uebernommen(vorher, e["id"])

    async def _marke(self, e: dict[str, Any], marke: str) -> None:
        vorn = [str(int(bool(e["immer"]))), e["von"], e["bis"], str(e["wechsel"])]
        await self._schreiben(e["id"], _packen(vorn, e["bilder"], [e["gruss"] or "", marke, ""], self._mehr(e["id"])))

    async def befehl(self, d: Any) -> dict[str, Any]:
        if isinstance(d, dict) and d.get("aktion") == "liste":
            return self.stand()
        async with self._sperre:  # zwei gleichzeitig angelegte Events dürfen nicht denselben Platz bekommen
            return await self._befehl(d)

    async def _befehl(self, d: Any) -> dict[str, Any]:
        aktion = d.get("aktion") if isinstance(d, dict) else None
        if aktion == "anlegen":
            await self._anlegen(d)
        elif aktion == "wiederherstellen":
            e = next((x for x in self._liste() if x["id"] == d.get("id") and not x["eigen"] and not self._da(x)), None)
            if e is None:
                raise ValueError("Dieser Festtag ist schon wieder da.")
            vorher = self.hass.states.get(SENSOR)
            await self._marke(e, "")
            if d.get("an") is True:  # nur beim Rückgängigmachen. Sonst kommt er ausgeschaltet zurück
                await self._schalten(e["id"], True)
            await self._uebernommen(vorher, e["id"])
        elif aktion in ("schalten", "speichern", "loeschen"):
            e = next((x for x in self._liste() if x["id"] == d.get("id") and self._da(x)), None)
            if e is None:
                raise ValueError("Dieses Event gibt es nicht mehr.")
            vorher = self.hass.states.get(SENSOR)
            if aktion == "speichern":
                await self._schreiben(e["id"], await self._text(e, d))
            elif aktion == "loeschen":
                await self._loeschen(e)
                return self.stand()
            elif isinstance(d.get("an"), bool):
                await self._schalten(e["id"], d["an"])
            else:
                raise ValueError("Anfrage abgelehnt")
            await self._uebernommen(vorher, e["id"], list(dict.fromkeys(d["bilder"])) if aktion == "speichern" else None)
        elif aktion == "plan_schalten" and isinstance(d.get("an"), bool) and self.hass.states.get(AUTOMATION):
            await self._dienst("automation.turn_on" if d["an"] else "automation.turn_off", entity_id=AUTOMATION)
        elif aktion == "plan":
            neu, s = bloecke(d.get("woche")), self._sammlung()
            if s is None or abende(s[1]) is None:
                raise ValueError("Dieser Zeitplan lässt sich nur in Home Assistant ändern.")
            speicher, alt = s
            await speicher.async_update_item(alt["id"], {k: alt[k] for k in ("name", "icon") if k in alt} | neu)
        else:
            raise ValueError("Anfrage abgelehnt")
        return self.stand()
