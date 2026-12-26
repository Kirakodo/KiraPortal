"""Benutzer nur für das Portal. In Home Assistant gibt es sie nicht, dort kommen sie nirgends hinein."""

from __future__ import annotations

from dataclasses import dataclass
import secrets
from typing import Any

import bcrypt

# So lange wie bei den Benutzern von Home Assistant, damit die Dauer nicht verrät, was für ein Name es ist
_RUNDEN = 12
MIN_ZEICHEN, MAX_BYTES = 8, 72  # mehr als 72 Bytes prüft bcrypt nicht


@dataclass(frozen=True, slots=True)
class Konto:
    """Sieht für das Portal aus wie ein Benutzer von Home Assistant."""

    id: str
    name: str
    pw: str
    is_active: bool = True
    local_only: bool = False
    system_generated: bool = False


def neue_id() -> str:
    return "pk-" + secrets.token_hex(8)


def aus(konten: dict[str, dict[str, Any]], i: str) -> Konto | None:
    k = konten.get(i)
    return Konto(i, k["name"], k["pw"]) if k else None


def passwort_fehler(passwort: str) -> str:
    if len(passwort) < MIN_ZEICHEN:
        return f"Das Passwort braucht mindestens {MIN_ZEICHEN} Zeichen."
    return "Das Passwort ist zu lang." if len(passwort.encode()) > MAX_BYTES else ""


def verschluesseln(passwort: str) -> str:
    return bcrypt.hashpw(passwort.encode(), bcrypt.gensalt(_RUNDEN)).decode()


def stimmt(passwort: str, pw: str) -> bool:
    roh = passwort.encode()
    return bcrypt.checkpw(roh[:MAX_BYTES], pw.encode()) and len(roh) <= MAX_BYTES
