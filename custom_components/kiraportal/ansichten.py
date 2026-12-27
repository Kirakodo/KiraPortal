"""Wie sich jeder seine Seiten eingerichtet hat: Reiter, Reihenfolge, Ausgeblendetes und Breite. Gezeichnet wird das in web/anordnung.js."""

from __future__ import annotations

from typing import Any

import voluptuous as vol

_ID = vol.All(str, vol.Length(min=1, max=120))
_BEREICHE = 200
_ANSICHT = vol.Schema({
    vol.Required("reiter"): vol.All([{
        vol.Required("id"): vol.All(str, vol.Match(r"^[a-z0-9-]{1,40}\Z")),
        vol.Required("titel"): vol.All(str, vol.Strip, vol.Length(min=1, max=30)),
        vol.Required("bereiche"): vol.All([_ID], vol.Length(max=_BEREICHE)),
    }], vol.Length(max=12)),
    vol.Required("weg"): vol.All([_ID], vol.Length(max=_BEREICHE)),
    vol.Required("breite"): vol.All({_ID: vol.In(("halb", "ganz"))}, vol.Length(max=_BEREICHE)),
})  # fmt: skip


def setzen(alle: dict[str, Any], user: str, seite: str, ansicht: Any) -> dict[str, Any]:
    """Alle Ansichten mit der neuen. None stellt die Seite zurück."""
    meine = {s: a for s, a in alle.get(user, {}).items() if s != seite}
    if ansicht is not None:
        try:
            meine[seite] = _ANSICHT(ansicht)
        except vol.Invalid as err:
            raise ValueError("Diese Anordnung geht nicht.") from err
    neu = {u: a for u, a in alle.items() if u != user}
    return neu | {user: meine} if meine else neu
