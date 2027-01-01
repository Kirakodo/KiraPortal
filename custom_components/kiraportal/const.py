"""Feste Werte von KiraPortal."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.exceptions import HomeAssistantError

if TYPE_CHECKING:
    from .server import Portal

type KiraPortalEntry = ConfigEntry[Portal]

DOMAIN = "kiraportal"
PORT = 8290

# Seiten, die man einschalten und je Benutzer freigeben kann. Eine neue Seite braucht hier einen Eintrag, in haus.py
# (oder server.py) ihre Daten und in web/portal.js ihre Anzeige.
SEITEN = {
    "live": "Live-Karte",
    "geraete": "Geräte",
    "grocy": "Bestandsliste",
    "wetter": "Wetter",
    "familie": "Familie",
    "raeume": "Räume",
    "kalender": "Kalender",
    "listen": "Listen",
    "vorhang": "Lichtvorhang",
    "fernbedienung": "Fernbedienungen",
    "gesundheit": "Gesundheit",
    "arbeitszeit": "Arbeitszeit",
}

VORGABE: dict[str, Any] = {
    "an": False,
    "port": PORT,
    "zertifikat": "/ssl/fullchain.pem",
    "schluessel": "/ssl/privkey.pem",
    "proxy": "",
    "live": "",
    "adresse": "",  # Name im Internet, zum Beispiel portal.example.de
    "nachricht": "",  # steht bei allen auf der Startseite
    "aktiv": ["live", "geraete"],
    # Was eine Seite zeigen darf: Seite -> Entitäten, bei den Räumen Bereiche
    "quellen": {},
    # Eigene Webseiten, die als Kachel erscheinen
    "apps": [
        {"id": "app-challengeme", "titel": "ChallengeMe", "url": "https://challengeme.devsven.de", "an": False},
        {"id": "app-regalblick", "titel": "Regalblick", "url": "https://regalblick.devsven.de", "an": False},
    ],
    # Eigene Live-Seiten: id, titel, an, key (geheim, Teil der Webhook-Adresse)
    "live_seiten": [],
    # Eigene Unterseiten: id, titel, bild (Symbol), an, bausteine
    "unterseiten": [],
    "reihenfolge": [],
    "benutzer": {},  # Freigaben je Benutzer, auch für die eigenen
    "ausgeblendet": [],  # Benutzer, die in der Verwaltung nicht in der Liste stehen sollen
    # Benutzer nur für das Portal: id -> name, pw (bcrypt). In Home Assistant gibt es sie nicht
    "konten": {},
    # Wie sich jeder seine Seiten eingerichtet hat: Benutzer -> Seite -> reiter, weg, breite (anordnung.js)
    "ansichten": {},
}


class VorhangFehler(HomeAssistantError):
    """Warum das Senden an den Lichtvorhang nicht ging. Der Text ist für den Benutzer gedacht."""


class GrocyFehler(Exception):
    """Der Text ist für den Besucher gedacht."""
