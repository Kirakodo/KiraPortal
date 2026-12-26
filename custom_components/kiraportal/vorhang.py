"""Der Lichtvorhang: an/aus, Helligkeit und die Szenen-Knöpfe aus seinem Dashboard.

Das Portal nennt nur die Nummer eines Knopfs. Was dahinter steckt, liest der Server aus dem Dashboard, und auch
davon gilt nur, was den Lichtvorhang schaltet.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import voluptuous as vol

_LOGGER = logging.getLogger(__name__)
LICHT = "light.lichtvorhang"
_DASHBOARD = "licht-vorhang"
_SKRIPTE = {"script.lichtvorhang_szene": {"effect"}, "script.lichtvorhang_paar": {"links", "rechts"}, "script.lichtvorhang_farbe": {"rgb_color"}}
_FARBE = "script.lichtvorhang_farbe"
# Für Szenen, die im Dashboard nur mit dem Namen des Herstellers stehen
_DEUTSCH = {
    "Fireplace": "Kaminfeuer",
    "Starry Night": "Sternenhimmel",
    "Forest Fireflies": "Glühwürmchen",
    "Moonlight": "Mondschein",
    "Sunset": "Sonnenuntergang",
    "Rainbow Swirl": "Regenbogen",
    "Waterfall": "Wasserfall",
    "Music: Spectrum": "Musik",
}


def _rgb(w: Any) -> list[int] | None:
    return [int(x) for x in w] if isinstance(w, list | tuple) and len(w) == 3 and all(isinstance(x, int | float) and 0 <= x <= 255 for x in w) else None


def _befehl(karte: Any) -> tuple[str, dict[str, Any]] | None:
    """Dienst und Daten eines Knopfs, wenn er eine Szene oder Farbe auf dem Vorhang startet."""
    tippen = karte.get("tap_action") if isinstance(karte, dict) and karte.get("type") == "button" else None
    if not isinstance(tippen, dict):
        return None
    dienst = tippen.get("perform_action") or tippen.get("service")
    daten = tippen.get("data") or tippen.get("service_data") or {}
    if not isinstance(daten, dict) or not daten:
        return None
    if dienst == "light.turn_on":
        ziel = (tippen.get("target") or {}).get("entity_id")
        if ziel not in (LICHT, [LICHT]) or not set(daten) <= {"rgb_color", "effect"}:
            return None
        daten = {**daten, "entity_id": LICHT}
    elif dienst not in _SKRIPTE or set(daten) != _SKRIPTE[dienst]:
        return None
    if "rgb_color" in daten and _rgb(daten["rgb_color"]) is None:
        return None
    return (dienst, daten) if all(isinstance(daten[k], str) for k in ("effect", "links", "rechts") if k in daten) else None


class Vorhang:
    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass

    async def _dashboard(self) -> list[dict[str, Any]]:
        """Alle Abschnitte des Dashboards. Ohne Dashboard bleiben An/Aus und Helligkeit."""
        from homeassistant.components.lovelace.const import LOVELACE_DATA  # noqa: PLC0415

        daten = self.hass.data.get(LOVELACE_DATA)
        brett = daten.dashboards.get(_DASHBOARD) if daten else None
        if brett is None:
            return []
        try:
            d = await brett.async_load(False)
        except HomeAssistantError:
            return []
        return [a for v in d.get("views") or [] for a in v.get("sections") or [] if isinstance(a, dict)]

    async def _knoepfe(self) -> list[tuple[str, str, str, dict[str, Any]]]:
        """Gruppe, Name, Dienst und Daten je Knopf."""
        out = []
        for abschnitt in await self._dashboard():
            karten = [k for k in abschnitt.get("cards") or [] if isinstance(k, dict)]
            titel = str(next((k.get("heading") for k in karten if k.get("type") == "heading"), "") or "Szenen")
            out += [(titel, str(k.get("name") or ""), *b) for k in karten if (b := _befehl(k))]
        return out

    @staticmethod
    def _id(dienst: str, daten: dict[str, Any]) -> str:
        return hashlib.sha256(json.dumps([dienst, daten], sort_keys=True).encode()).hexdigest()[:12]

    @staticmethod
    def _namen(knoepfe: list[tuple[str, str, str, dict[str, Any]]]) -> dict[str, str]:
        return _DEUTSCH | {d["effect"]: n for _, n, _, d in knoepfe if "effect" in d and n and n != d["effect"]}

    def _teile(self, namen: dict[str, str]) -> list[dict[str, Any]]:
        """Was jede Hälfte gerade zeigt, so wie Home Assistant es kennt."""
        z = self.hass.states.get(LICHT)
        ids = z.attributes.get("entity_id") if z else None
        out = []
        for i in ids if isinstance(ids, list | tuple) and ids else [LICHT]:
            t = self.hass.states.get(i)
            effekt = t.attributes.get("effect") if t else None
            effekt = effekt if isinstance(effekt, str) and effekt.lower() not in ("", "none", "off") else ""
            out.append({
                "da": bool(t and t.state in ("on", "off")),
                "an": bool(t and t.state == "on"),
                "effekt": effekt,
                "name": namen.get(effekt, effekt),
                "farbe": _rgb(t.attributes.get("rgb_color")) if t else None,
            })
        return out

    async def stand(self) -> dict[str, Any]:
        z, knoepfe = self.hass.states.get(LICHT), await self._knoepfe()
        namen = self._namen(knoepfe)
        gruppen: dict[str, list[dict[str, Any]]] = {}
        for gruppe, name, dienst, daten in knoepfe:
            effekte = [daten[k] for k in ("effect", "links", "rechts") if k in daten]
            gruppen.setdefault(gruppe, []).append({
                "id": self._id(dienst, daten),
                "name": name if name and name not in effekte else " & ".join(namen.get(e, e) for e in effekte) or "Farbe",
                "effekte": effekte,
                "farbe": _rgb(daten.get("rgb_color")),
            })
        hell = z.attributes.get("brightness") if z else None
        return {
            "da": bool(z and z.state in ("on", "off")),
            "an": bool(z and z.state == "on"),
            "hell": max(1, round(hell / 2.55)) if isinstance(hell, int | float) else None,
            "teile": self._teile(namen),
            "gruppen": [{"titel": t, "knoepfe": k} for t, k in gruppen.items()],
        }

    async def kurz(self) -> dict[str, Any]:
        d = await self.stand()
        namen = dict.fromkeys(t["name"] for t in d["teile"] if t["name"])
        return {"da": d["da"], "an": d["an"], "szene": " & ".join(namen)}

    async def schalten(self, d: Any) -> bool | None:
        """None heißt: so einen Befehl gibt es nicht. False: Home Assistant konnte ihn nicht ausführen."""
        if not isinstance(d, dict) or len(d) != 1:
            return None
        (art, wert), dienst, daten = next(iter(d.items())), "", {}
        if art == "an" and isinstance(wert, bool):
            dienst, daten = "light.turn_on" if wert else "light.turn_off", {"entity_id": LICHT}
        elif art == "hell" and type(wert) is int and 1 <= wert <= 100:
            dienst, daten = "light.turn_on", {"entity_id": LICHT, "brightness_pct": wert}
        elif art == "knopf" and isinstance(wert, str):
            dienst, daten = next(((s, x) for _, _, s, x in await self._knoepfe() if self._id(s, x) == wert), ("", {}))
            # Das Skript beendet vorher einen laufenden Farbverlauf, der die Farbe sonst gleich wieder überschreibt
            if set(daten) == {"entity_id", "rgb_color"} and self.hass.services.has_service(*_FARBE.split(".")):
                dienst, daten = _FARBE, {"rgb_color": daten["rgb_color"]}
        if not dienst:
            return None
        try:
            async with asyncio.timeout(15):
                await self.hass.services.async_call(*dienst.split(".", 1), daten, blocking=True)
        except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
            _LOGGER.warning("Der Lichtvorhang hat %s nicht ausgeführt: %s", dienst, err)
            return False
        return True
