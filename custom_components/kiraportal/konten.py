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


def zusammen(leute: dict[str, dict[str, Any]], haupt: str, mit: str) -> dict[str, dict[str, Any]]:
    """„mit“ meldet sich ab jetzt als „haupt“ an, der dafür auch alles sehen darf, was „mit“ sehen durfte.

    Bei „mit“ steht, zu wem er gehört und was „haupt“ durch ihn dazubekommen hat. So lässt es sich wieder trennen.
    """
    h, m = leute.get(haupt) or {}, leute.get(mit) or {}
    if haupt == mit:
        raise ValueError("Das ist derselbe Benutzer")
    if h.get("zu") or m.get("zu"):
        raise ValueError("Einer der beiden ist schon zusammengefasst")
    if any(b.get("zu") == mit for b in leute.values()):
        raise ValueError("Mit diesem Benutzer sind schon andere zusammengefasst. Bitte zuerst trennen.")
    geerbt = {k: [x for x in m.get(k, []) if m.get("an") and x not in h.get(k, [])] for k in ("seiten", "geraete")}
    return leute | {haupt: h | {k: [*h.get(k, []), *x] for k, x in geerbt.items()}, mit: m | {"zu": haupt, "geerbt": geerbt}}


def trennen(leute: dict[str, dict[str, Any]], mit: str) -> dict[str, dict[str, Any]]:
    """Beide wieder einzeln. „haupt“ verliert, was nur durch „mit“ dazukam."""
    m = dict(leute.get(mit) or {})
    haupt, geerbt = m.pop("zu", ""), m.pop("geerbt", {})
    if not haupt:
        return leute
    leute = leute | {mit: m}
    if haupt not in leute:
        return leute
    for k, weg in geerbt.items():
        for x in weg:
            # Darf es auch ein anderer, der noch dazugehört, bleibt es und zählt ab jetzt zu ihm
            anderer = next((i for i, b in leute.items() if b.get("zu") == haupt and b.get("an") and x in b.get(k, [])), None)
            if anderer:
                g = leute[anderer].get("geerbt", {})
                leute[anderer] = leute[anderer] | {"geerbt": g | {k: [*g.get(k, []), x]}}
            else:
                leute[haupt] = leute[haupt] | {k: [y for y in leute[haupt].get(k, []) if y != x]}
    return leute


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
