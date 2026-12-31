"""Fan-Designs für den Lichtvorhang. Sie liegen nur lokal in Home Assistant, KiraPortal zeigt sie an und startet sie."""

from __future__ import annotations

import asyncio
import base64
import json
import logging
from pathlib import Path
import re
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util
import voluptuous as vol

from . import silvester
from .const import DOMAIN, VorhangFehler

if TYPE_CHECKING:
    from .entwuerfe import Entwuerfe
    from .vorhang import Vorhang

_LOGGER = logging.getLogger(__name__)
ORDNER = ("govee", "designs")
SKRIPT = "lichtvorhang_design"  # bekommt nur die Nummer
SPEICHER = DOMAIN + "_vorhang"
_NR = re.compile(r"[0-9]{4,6}")
_BILD_MAX = 200_000  # Bytes
_AUF_EINMAL = 60
_ART = re.compile(r"(?!herz$)[a-z0-9-]{1,30}")  # „herz“ sind die Lieblinge
_ARTEN_MAX = 40
_ARTEN = {
    "weihnachten": "Weihnachten",
    "winter": "Winter",
    "halloween": "Halloween",
    "silvester": "Silvester",
    "ostern": "Ostern",
    "valentin": "Valentinstag",
    "geburtstag": "Geburtstag",
    "feste": "Weitere Feste",
    "natur": "Natur",
    "tiere": "Tiere",
    "film-spiele": "Film & Spiele",
    "flaggen-sport": "Flaggen & Sport",
    "kunst": "Kunst",
    "staedte": "Städte & Sehenswürdigkeiten",
    "fahrzeuge": "Fahrzeuge",
    "essen": "Essen & Trinken",
    "formen-muster": "Formen & Muster",
    "sonstiges": "Sonstiges",
}


class Designs:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._ordner = Path(hass.config.path(*ORDNER))
        self._stand: tuple[int, ...] | None = None
        self._arten = _ARTEN
        self._liste: dict[str, dict[str, Any]] = {}
        self._store: Store[dict[str, Any]] = Store(hass, 1, SPEICHER)
        self._lieb: list[str] | None = None

    def dazu(self, vorhang: Vorhang, entwuerfe: Entwuerfe) -> None:
        """Die Suche findet auch die großen Szenen und die eigenen Entwürfe."""
        self._vorhang, self._entwuerfe = vorhang, entwuerfe

    def _arten_lesen(self) -> dict[str, str]:
        """Weitere Gruppen aus arten.json, {"kennung": "Titel"}. „Sonstiges“ bleibt hinten."""
        try:
            roh = json.loads((self._ordner / "arten.json").read_text("utf-8"))
        except FileNotFoundError:
            return _ARTEN
        if not isinstance(roh, dict):
            raise ValueError("arten.json ist keine Zuordnung")
        gut = {k: t.strip()[:40] for k, t in roh.items() if _ART.fullmatch(k) and isinstance(t, str) and t.strip()}
        neu = _ARTEN | dict(list(gut.items())[:_ARTEN_MAX])
        return {k: t for k, t in neu.items() if k != "sonstiges"} | {"sonstiges": neu["sonstiges"]}

    def _einlesen(self) -> None:
        """Das Verzeichnis nur neu lesen, wenn es sich geändert hat."""
        datei = self._ordner / "index.json"
        try:
            s = datei.stat()
            gruppen = self._ordner / "arten.json"
            a = gruppen.stat() if gruppen.exists() else None
            if (stand := (s.st_mtime_ns, s.st_size, *((a.st_mtime_ns, a.st_size) if a else ()))) == self._stand:
                return
            roh = json.loads(datei.read_text("utf-8"))
            arten = self._arten_lesen()
        except FileNotFoundError:
            self._stand, self._liste = None, {}
            return
        except (OSError, ValueError) as err:  # wird vielleicht gerade geschrieben
            _LOGGER.debug("Fan-Designs gerade nicht lesbar: %s", err)
            return
        neu = {}
        for e in roh if isinstance(roh, list) else []:
            if not isinstance(e, dict) or not isinstance(nr := e.get("nr"), str) or not _NR.fullmatch(nr):
                continue
            art = e.get("kategorie")
            titel = str(e.get("titel") or "")[:80]
            anzahl = e.get("anzahl_bilder")
            neu[nr] = {
                "nr": nr,
                "name": str(e.get("name") or titel or nr)[:80],
                "titel": titel,
                "art": art if isinstance(art, str) and art in arten else "sonstiges",
                "suchworte": str(e.get("suchworte") or "")[:1500],
                "anzahl": anzahl if isinstance(anzahl, int) else 1,
            }
        self._stand, self._liste, self._arten = stand, neu, arten

    async def liste(self) -> dict[str, dict[str, Any]]:
        await self.hass.async_add_executor_job(self._einlesen)
        return self._liste

    def gruppe(self, e: dict[str, Any]) -> str:
        return self._arten.get(e["art"], "")

    async def lieblinge(self) -> list[str]:
        if self._lieb is None:
            d = await self._store.async_load() or {}
            self._lieb = [x for x in d.get("designs", []) if isinstance(x, str)]
        return self._lieb

    def _bilder(self, nrn: list[str]) -> dict[str, str]:
        out = {}
        for nr in nrn:
            datei = self._ordner / f"{nr}.png"
            try:
                if datei.stat().st_size <= _BILD_MAX and (roh := datei.read_bytes()).startswith(b"\x89PNG"):
                    out[nr] = base64.b64encode(roh).decode()
            except OSError:
                continue
        return out

    def _film(self, nr: str) -> dict[str, Any]:
        """Alle Bilder einer Animation. Bewegte Ebenen rechnet nur der Vorhang selbst, davon gibt es ein Standbild."""
        try:
            d = json.loads((self._ordner / f"{nr}.json").read_text("utf-8"))
            b = d["bilder"]
            if d.get("modus", 1) == 1 and all(x["png"] for x in b):
                return {"bilder": [{"ms": min(5000, max(100, x["dauer"])), "png": x["png"]} for x in b], "bewegt": False}
            bewegt = True
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            bewegt = False
        return {"bilder": [{"ms": 5000, "png": x} for x in self._bilder([nr]).values()], "bewegt": bewegt}

    async def _ansehen(self, n: Any) -> dict[str, Any]:
        """Vorschau auf einen Inhalt eines Events: „0270“ Design, „e…“ eigenes Bild, „p…“ Teil des Countdowns."""
        if not isinstance(n, str):
            raise ValueError("Anfrage abgelehnt")
        if n in await self.liste():
            return await self.hass.async_add_executor_job(self._film, n)
        if n[:1] == "e" and await self._entwuerfe.name(n[1:]):
            return {"bilder": (await self._entwuerfe.befehl({"aktion": "lesen", "id": n[1:]}, "", "", False))["entwurf"]["bilder"], "bewegt": False}
        if film := await self.hass.async_add_executor_job(silvester.vorschau, n, silvester.jahr(dt_util.now().date())):
            return {"bilder": silvester.als_bilder(film), "bewegt": False}
        raise ValueError("Dieses Bild gibt es nicht mehr.")

    async def bereit(self) -> bool:
        return self.hass.services.has_service("script", SKRIPT)

    async def befehl(self, d: Any) -> dict[str, Any]:
        if not isinstance(d, dict):
            raise ValueError("Anfrage abgelehnt")
        aktion, nr, liste, lieb = d.get("aktion"), d.get("nr"), await self.liste(), await self.lieblinge()
        if aktion == "bilder":
            nrn, eigene = d.get("nrn"), d.get("entwuerfe", [])
            if any(not isinstance(w, list) or len(w) > _AUF_EINMAL or not all(isinstance(x, str) for x in w) for w in (nrn, eigene)):
                raise ValueError("Anfrage abgelehnt")
            out = {"bilder": await self.hass.async_add_executor_job(self._bilder, [x for x in nrn if x in liste])}
            return out | {"entwuerfe": await self._entwuerfe.vorschauen(eigene)} if eigene else out
        if aktion == "film":
            return await self._ansehen(d.get("n"))
        if aktion == "starten" and "szene" in d:
            await self._vorhang.szene_starten(d["szene"])
            return {"ok": True}
        if aktion == "starten" and "entwurf" in d:
            await self._entwuerfe.starten(d["entwurf"])
            return {"ok": True}
        if aktion in ("starten", "herz"):
            if not isinstance(nr, str) or nr not in liste:
                raise ValueError("Dieses Design gibt es nicht mehr.")
            if aktion == "starten":
                await self._starten(nr)
                return {"ok": True}
            if not isinstance(an := d.get("an"), bool):
                raise ValueError("Anfrage abgelehnt")
            self._lieb = [x for x in lieb if x != nr] + ([nr] if an else [])
            await self._store.async_save({"designs": self._lieb})
            return {"ok": True}
        if aktion != "liste":
            raise ValueError("Anfrage abgelehnt")
        da = {e["art"] for e in liste.values()}
        return {
            "senden": await self.bereit(),
            "arten": [{"id": k, "titel": t} for k, t in self._arten.items() if k in da],
            "szenen": [{k: s[k] for k in ("id", "name", "e", "a", "b")} for s in await self._vorhang.grosse_szenen()],
            "entwuerfe": await self._entwuerfe.namen(),
            "designs": [e | {"herz": e["nr"] in lieb} for e in liste.values()],
        }

    async def _starten(self, nr: str) -> None:
        if not await self.bereit():
            raise ValueError("Das Senden an den Vorhang ist noch nicht eingerichtet.")
        try:
            async with asyncio.timeout(75):
                await self.hass.services.async_call("script", SKRIPT, {"nr": nr}, blocking=True)
        except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
            _LOGGER.warning("Das Design %s kam nicht am Vorhang an: %s", nr, err)
            raise ValueError(str(err) if isinstance(err, VorhangFehler) else "Der Lichtvorhang hat nicht reagiert.") from err
