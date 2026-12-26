"""Feste Werte von KiraPortal."""

from __future__ import annotations

from typing import Any

DOMAIN = "kiraportal"
PORT = 8290

# Seiten, die man je Benutzer freigeben kann. Eine neue Seite braucht hier einen Eintrag, in server.py ihre Daten
# und in web/portal.js ihre Anzeige.
SEITEN = {"live": "Live-Karte", "geraete": "Geräte"}

VORGABE: dict[str, Any] = {
    "an": False,
    "port": PORT,
    "zertifikat": "/ssl/fullchain.pem",
    "schluessel": "/ssl/privkey.pem",
    "proxy": "",
    "live": "",
    "domain": "",
    "dyndns_passwort": "",
    "benutzer": {},
}
