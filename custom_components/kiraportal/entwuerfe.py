"""Eigene Bilder und Animationen für den Lichtvorhang. Je Entwurf eine Datei, die auch das Skript zum Senden liest."""

from __future__ import annotations

import asyncio
import base64
import binascii
import json
import logging
from pathlib import Path
import re
import secrets
import shutil
import time
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import voluptuous as vol

from .const import VorhangFehler
from .govee_ble import MAX_BILDER

_LOGGER = logging.getLogger(__name__)
ORDNER = "kiraportal_entwuerfe"
SKRIPT = "lichtvorhang_entwurf"  # bekommt nur die Nummer des Entwurfs
BREIT, HOCH = 40, 26
BILDER, MS_KURZ, MS_LANG = MAX_BILDER, 100, 5000
_HOECHSTENS = 200
_ERSTE = [f"51fe57e200{n:02}" for n in range(1, 14)]  # bis 0.42.0 stand nur das Jahr in der Marke, geliefert waren diese
_ID = re.compile(r"[0-9a-f]{12}")


def _rgb(s: Any) -> str:
    """Genau ein Bild: Zeilen von oben nach unten, je Pixel Rot, Grün, Blau."""
    if not isinstance(s, str) or len(s) != BREIT * HOCH * 4:
        raise vol.Invalid("Bild hat die falsche Größe")
    try:
        base64.b64decode(s, validate=True)
    except binascii.Error as err:
        raise vol.Invalid("Bild ist beschädigt") from err
    return s


_ENTWURF = vol.Schema({
    vol.Optional("id", default=""): vol.Any("", vol.All(str, vol.Match(r"^[0-9a-f]{12}\Z"))),
    vol.Required("name"): vol.All(str, vol.Strip, vol.Length(min=1, max=40)),
    vol.Required("bilder"): vol.All(
        [{vol.Required("ms"): vol.All(int, vol.Range(min=MS_KURZ, max=MS_LANG)), vol.Required("rgb"): _rgb}], vol.Length(min=1, max=BILDER)
    ),
})


class Entwuerfe:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self._ordner = Path(hass.config.path(ORDNER))
        self._liste: dict[str, dict[str, Any]] | None = None
        self._sperre = asyncio.Lock()
        self._zwischen: dict[str, str] = {}  # Bilder eines laufenden Ablaufs, stehen nicht in der Liste

    @staticmethod
    def _eintrag(e: dict[str, Any]) -> dict[str, Any]:
        return {**{k: e[k] for k in ("id", "name", "von", "von_name", "zeit")}, "anzahl": len(e["bilder"]), "vorschau": e["bilder"][0]["rgb"]}

    def _einlesen(self) -> dict[str, dict[str, Any]]:
        out = {}
        for datei in self._ordner.glob("*.json") if self._ordner.is_dir() else []:
            try:
                e = json.loads(datei.read_text("utf-8"))
                if _ID.fullmatch(datei.stem) and e["id"] == datei.stem and not e.get("zwischen"):
                    out[datei.stem] = self._eintrag(e)
            except (OSError, ValueError, KeyError, TypeError, IndexError):
                _LOGGER.warning("Der Entwurf %s ist nicht lesbar", datei.name)
        return out

    def _ablegen(self, e: dict[str, Any]) -> None:
        self._ordner.mkdir(exist_ok=True)
        halb = self._ordner / f"{e['id']}.{secrets.token_hex(4)}.neu"  # ein abgebrochener Vorgang schreibt im Hintergrund noch zu Ende
        halb.write_text(json.dumps(e, ensure_ascii=False), "utf-8")
        halb.replace(self._ordner / f"{e['id']}.json")

    def _lesen(self, i: str) -> dict[str, Any]:
        return json.loads((self._ordner / f"{i}.json").read_text("utf-8"))

    def alles_loeschen(self) -> None:
        shutil.rmtree(self._ordner, ignore_errors=True)

    def _mitliefern(self, jahr: int, bilder: dict[str, tuple[str, list[dict[str, Any]]]]) -> bool:
        marke = self._ordner / "silvester.txt"  # Jahr und gelieferte Kennungen: jedes Bild nur einmal je Jahr, damit Gelöschtes weg bleibt
        alt = marke.read_text("utf-8").split() if marke.exists() else []
        gehabt = set(alt[1:] or _ERSTE) if alt[:1] == [str(jahr)] else set()
        if gehabt >= bilder.keys():
            return False
        for i, (name, b) in bilder.items():
            datei = self._ordner / f"{i}.json"
            if i not in gehabt and (not datei.exists() or "jahr" in self._lesen(i)):  # selbst geänderte bleiben
                self._ablegen({"id": i, "name": name, "von": "", "von_name": "KiraPortal", "zeit": 0, "jahr": jahr, "bilder": b})
        marke.write_text(" ".join([str(jahr), *sorted(gehabt | bilder.keys())]), "utf-8")
        return True

    async def mitliefern(self, jahr: int, bilder: dict[str, tuple[str, list[dict[str, Any]]]]) -> None:
        """Fertige Bilder für Silvester, Neujahr und Geburtstage zu den eigenen legen, jedes Jahr mit der neuen Jahreszahl."""
        async with self._sperre:
            try:
                if await self.hass.async_add_executor_job(self._mitliefern, jahr, bilder):
                    self._liste = None
            except (OSError, ValueError) as err:
                _LOGGER.warning("Die Bilder für Silvester ließen sich nicht ablegen: %s", err)

    async def name(self, i: str) -> str | None:
        """Name eines Entwurfs, None wenn es ihn nicht gibt."""
        async with self._sperre:
            if self._liste is None:
                self._liste = await self.hass.async_add_executor_job(self._einlesen)
            return self._liste[i]["name"] if i in self._liste else self._zwischen.get(i)

    async def namen(self) -> list[dict[str, str]]:
        """Alle Entwürfe zur Auswahl, die neuesten zuerst."""
        await self.name("")
        return [{"id": e["id"], "name": e["name"]} for e in sorted((self._liste or {}).values(), key=lambda e: -e["zeit"])]

    async def vorschauen(self, ids: list[str]) -> dict[str, str]:
        """Das erste Bild je Entwurf."""
        await self.name("")
        return {i: self._liste[i]["vorschau"] for i in ids if self._liste and i in self._liste}

    async def starten(self, i: Any) -> None:
        if not isinstance(i, str) or i in self._zwischen or not await self.name(i):
            raise ValueError("Diesen Entwurf gibt es nicht mehr.")
        await self._zeigen(i)

    async def zwischen(self, name: str, bilder: list[dict[str, Any]]) -> str:
        """Ein Bild für einen Ablauf ablegen. Es gibt nur zwei davon, abwechselnd, damit nie eines überschrieben wird, das gerade gesendet wird."""
        i = "ab1a0f000001" if "ab1a0f000001" not in list(self._zwischen)[-1:] else "ab1a0f000002"
        self._zwischen.pop(i, None)
        e = {"id": i, "name": name, "von": "", "von_name": "", "zeit": int(time.time()), "zwischen": True, "bilder": bilder}
        self._zwischen[i] = name  # schon vor dem Schreiben: Bricht es ab, nimmt der nächste das andere Bild
        await self.hass.async_add_executor_job(self._ablegen, e)
        return i

    async def befehl(self, d: Any, wer: str, name: str, alles: bool) -> dict[str, Any]:
        """Ein Befehl des Designers. Ändern und löschen darf jeder nur seine eigenen Entwürfe, wer alles darf, jeden."""
        if not isinstance(d, dict):
            raise ValueError("Anfrage abgelehnt")
        aktion, i = d.get("aktion"), d.get("id")
        async with self._sperre:
            if self._liste is None:
                self._liste = await self.hass.async_add_executor_job(self._einlesen)
            liste, out = self._liste, {}
            if aktion == "speichern":
                try:
                    e = _ENTWURF(d.get("entwurf"))
                except vol.Invalid as err:
                    raise ValueError("Der Entwurf ist ungültig.") from err
                alt = liste.get(e["id"])
                if alt and not (alles or alt["von"] == wer):
                    alt = None  # fremde Entwürfe bleiben, wie sie sind: es wird eine Kopie
                if not alt and len(liste) >= _HOECHSTENS:
                    raise ValueError(f"Es gibt schon {_HOECHSTENS} Entwürfe. Bitte erst einen löschen.")
                neu = {
                    "id": alt["id"] if alt else secrets.token_hex(6),
                    "name": e["name"],
                    "von": alt["von"] if alt else wer,
                    "von_name": alt["von_name"] if alt else name,
                    "zeit": int(time.time()),
                    "bilder": e["bilder"],
                }
                await self.hass.async_add_executor_job(self._ablegen, neu)
                liste[neu["id"]] = self._eintrag(neu)
                out["id"] = neu["id"]
            elif aktion in ("lesen", "loeschen", "zeigen"):
                if not isinstance(i, str) or (i not in liste and not (aktion == "lesen" and i in self._zwischen)):
                    raise ValueError("Diesen Entwurf gibt es nicht mehr.")
                if aktion == "lesen":
                    e = await self.hass.async_add_executor_job(self._lesen, i)
                    return {"entwurf": {k: e[k] for k in ("id", "name", "bilder")}}
                if aktion == "loeschen":
                    if not (alles or liste[i]["von"] == wer):
                        raise ValueError("Löschen kann nur, wer den Entwurf gemacht hat.")
                    await self.hass.async_add_executor_job(lambda: (self._ordner / f"{i}.json").unlink(missing_ok=True))
                    del liste[i]
            elif aktion != "liste":
                raise ValueError("Anfrage abgelehnt")
        if aktion == "zeigen":
            await self._zeigen(i)
        return out | {
            "senden": self.hass.services.has_service("script", SKRIPT),
            "grenzen": {"bilder": BILDER, "kurz": MS_KURZ, "lang": MS_LANG},
            "entwuerfe": [
                {k: e[k] for k in ("id", "name", "anzahl", "vorschau")} | {"mein": alles or e["von"] == wer, "von": e["von_name"]}
                for e in sorted(liste.values(), key=lambda e: -e["zeit"])
            ],
        }

    async def _zeigen(self, i: str) -> None:
        if not self.hass.services.has_service("script", SKRIPT):
            raise ValueError("Das Senden an den Vorhang ist noch nicht eingerichtet.")
        try:
            async with asyncio.timeout(75):
                await self.hass.services.async_call("script", SKRIPT, {"entwurf": i}, blocking=True)
        except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
            _LOGGER.warning("Der Entwurf %s kam nicht am Vorhang an: %s", i, err)
            raise ValueError(str(err) if isinstance(err, VorhangFehler) else "Der Lichtvorhang hat nicht reagiert.") from err
