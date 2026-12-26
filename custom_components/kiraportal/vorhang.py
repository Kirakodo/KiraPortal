"""Der Lichtvorhang: an/aus, Helligkeit und die Szenen-Knöpfe aus seinem Dashboard.

Das Portal nennt nur die Nummer eines Knopfs. Was dahinter steckt, liest der Server aus dem Dashboard, und auch
davon gilt nur, was den Lichtvorhang schaltet.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
import hashlib
import json
import logging
import re
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
import voluptuous as vol

from .designs import Designs
from .entwuerfe import Entwuerfe

_LOGGER = logging.getLogger(__name__)
LICHT = "light.lichtvorhang"
_DASHBOARD = "licht-vorhang"
_SKRIPTE = {"script.lichtvorhang_szene": {"effect"}, "script.lichtvorhang_paar": {"links", "rechts"}, "script.lichtvorhang_farbe": {"rgb_color"}}
_FARBE = "script.lichtvorhang_farbe"
# Szenen der gekoppelten Vorhänge: ein großes Bild über beide. Sie stehen als Liste in einer eigenen Karte
_GROSS = "script.lichtvorhang_gross"
_BILDER = (_GROSS, "script.lichtvorhang_design", "script.lichtvorhang_entwurf")
_KARTE = "custom:lichtvorhang-szenen-card"
_ZULETZT = "input_text.lichtvorhang_grosse_szene"
_LIEBLINGE = "input_text.lichtvorhang_lieblinge"  # Kürzel mit je zwei Zeichen, ohne Trennzeichen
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


def _szenen(karte: dict[str, Any]) -> list[dict[str, str]]:
    """Die großen Szenen einer Karte, nur mit gültigen Angaben."""
    liste = karte.get("szenen") if karte.get("type") == _KARTE else None
    out = []
    for s in liste if isinstance(liste, list) else []:
        if not isinstance(s, dict) or not all(isinstance(s.get(x), str) and s[x] for x in ("k", "id", "name", "e", "a", "b")):
            continue
        if re.fullmatch(r"[0-9a-z]{2}", s["k"]) and all(re.fullmatch(r"#[0-9a-fA-F]{6}", s[x]) for x in ("a", "b")):
            out.append({x: s[x] for x in ("k", "id", "name", "e", "a", "b")})
    return out


class Vorhang:
    def __init__(self, hass: HomeAssistant, designs: Designs, entwuerfe: Entwuerfe) -> None:
        self.hass, self.designs, self.entwuerfe = hass, designs, entwuerfe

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

    def _lieblinge(self) -> list[str] | None:
        """Kürzel der Lieblingsszenen, None ohne den Helfer in Home Assistant."""
        z = self.hass.states.get(_LIEBLINGE)
        if z is None:
            return None
        return re.findall("..", z.state) if re.fullmatch(r"([0-9a-z]{2})*", z.state) else []

    async def _grosse(self) -> list[tuple[str, bool, dict[str, str]]]:
        """Gruppe, ob sie nur Lieblinge zeigt, und Szene."""
        out = []
        for titel, karten in await self._abschnitte():
            out += [(titel, bool(k.get("nur_lieblinge")), s) for k in karten for s in _szenen(k)]
        return out

    async def grosse_szenen(self) -> list[dict[str, Any]]:
        """Jede große Szene einmal, mit Herz."""
        lieb = self._lieblinge() or []
        return list({s["id"]: {**s, "herz": s["k"] in lieb} for _, _, s in await self._grosse()}.values())

    async def szene_starten(self, i: Any) -> None:
        if not isinstance(i, str) or i not in {s["id"] for s in await self.grosse_szenen()}:
            raise ValueError("Diese Szene gibt es nicht mehr.")
        if not await self.schalten({"knopf": self._id(_GROSS, {"szene": i})}):
            raise ValueError("Der Lichtvorhang hat nicht reagiert.")

    async def _grosses_bild(self, grosse: list[tuple[str, bool, dict[str, str]]]) -> dict[str, str] | None:
        """Die große Szene, das Fan-Design oder das eigene Bild, wenn sie nach allem anderen gestartet wurde. Der Vorhang selbst meldet sie nicht."""

        def wann(skript: str) -> float:
            z = self.hass.states.get(skript)
            t = z.attributes.get("last_triggered") if z else None
            return t.timestamp() if isinstance(t, datetime) else 0

        z = self.hass.states.get(_ZULETZT)
        start = max(map(wann, _BILDER))
        if z is None or not start or start < max(map(wann, _SKRIPTE)):
            return None
        art, _, nr = z.state.partition(":")
        if art == "design" and (e := (await self.designs.liste()).get(nr)):
            return {"design": nr, "name": e["name"]}
        if art == "entwurf" and (name := await self.entwuerfe.name(nr)):
            return {"entwurf": nr, "name": name}
        return next((s for _, _, s in grosse if s["id"] == z.state), None)

    async def _abschnitte(self) -> list[tuple[str, list[dict[str, Any]]]]:
        """Titel und Karten je Abschnitt."""
        out = []
        for abschnitt in await self._dashboard():
            karten = [k for k in abschnitt.get("cards") or [] if isinstance(k, dict)]
            titel = str(next((k.get("heading") for k in karten if k.get("type") == "heading"), "") or "Szenen")
            out.append((titel, karten))
        return out

    async def _knoepfe(self) -> list[tuple[str, str, str, dict[str, Any]]]:
        """Gruppe, Name, Dienst und Daten je Knopf."""
        return [(titel, str(k.get("name") or ""), *b) for titel, karten in await self._abschnitte() for k in karten if (b := _befehl(k))]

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
        z, knoepfe, grosse, lieb = self.hass.states.get(LICHT), await self._knoepfe(), await self._grosse(), self._lieblinge()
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
        lieblinge = {gruppe for gruppe, nur, _ in grosse if nur}
        for gruppe, nur, s in grosse:
            gruppen.setdefault(gruppe, [])
            if nur and s["k"] not in (lieb or []):
                continue
            gruppen[gruppe].append({
                "id": self._id(_GROSS, {"szene": s["id"]}),
                "name": s["name"],
                "effekte": [],
                "farbe": None,
                "gross": s,
                "herz": None if lieb is None else s["k"] in lieb,
            })
        hell = z.attributes.get("brightness") if z else None
        return {
            "da": bool(z and z.state in ("on", "off")),
            "an": bool(z and z.state == "on"),
            "hell": max(1, round(hell / 2.55)) if isinstance(hell, int | float) else None,
            "teile": self._teile(namen),
            "designs": len(await self.designs.liste()),
            "gross": await self._grosses_bild(grosse),
            "gruppen": [{"titel": t, "knoepfe": k, "lieblinge": t in lieblinge} for t, k in gruppen.items()],
        }

    async def kurz(self) -> dict[str, Any]:
        d = await self.stand()
        namen = [d["gross"]["name"]] if d["gross"] else dict.fromkeys(t["name"] for t in d["teile"] if t["name"])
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
            alle = [(s, x) for _, _, s, x in await self._knoepfe()] + [(_GROSS, {"szene": s["id"]}) for _, _, s in await self._grosse()]
            dienst, daten = next(((s, x) for s, x in alle if self._id(s, x) == wert), ("", {}))
            # Das Skript beendet vorher einen laufenden Farbverlauf, der die Farbe sonst gleich wieder überschreibt
            if set(daten) == {"entity_id", "rgb_color"} and self.hass.services.has_service(*_FARBE.split(".")):
                dienst, daten = _FARBE, {"rgb_color": daten["rgb_color"]}
        elif art == "herz" and isinstance(wert, dict) and isinstance(wert.get("an"), bool):
            lieb, k = self._lieblinge(), wert.get("k")
            if lieb is not None and any(s["k"] == k for _, _, s in await self._grosse()):
                neu = [x for x in lieb if x != k] + ([k] if wert["an"] else [])
                dienst, daten = "input_text.set_value", {"entity_id": _LIEBLINGE, "value": "".join(neu)}
        if not dienst:
            return None
        try:
            async with asyncio.timeout(75 if dienst in _BILDER else 15):
                await self.hass.services.async_call(*dienst.split(".", 1), daten, blocking=True)
        except (HomeAssistantError, vol.Invalid, TimeoutError) as err:
            _LOGGER.warning("Der Lichtvorhang hat %s nicht ausgeführt: %s", dienst, err)
            return False
        return True
