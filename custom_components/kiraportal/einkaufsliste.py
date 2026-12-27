"""Die Einkaufsliste aus Grocy als Aufgabenliste in Home Assistant, für Dashboards, Sprachassistenten und Jarvis.

Gespeichert wird nur in Grocy. So gibt es keine zweite Liste, die abweichen könnte.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta
import logging
import re
from typing import Any

from homeassistant.components.todo import TodoItem, TodoItemStatus, TodoListEntity, TodoListEntityFeature
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity, DataUpdateCoordinator, UpdateFailed

from .abgleich import Abgleich
from .bestand import Bestand, _menge
from .const import DOMAIN, GrocyFehler, KiraPortalEntry
from .google_listen import GoogleListen
from .konten import Konto

_LOGGER = logging.getLogger(__name__)
_TAKT = timedelta(seconds=10)  # fragt nur, ob sich in Grocy etwas geändert hat
_ZETTEL = 1  # die erste Einkaufsliste in Grocy. Weitere zeigt nur die Bestandsliste
# Kein Mensch, sondern die Liste selbst. In Grocy zählt ohnehin der Benutzer aus „grocy_ingress_user“
_WER = Konto("einkaufsliste", "Einkaufsliste", "")
_VORN = re.compile(r"(\d{1,5}(?:[.,]\d{1,3})?)\s*(?:[x×]\s*)?(\D.*)", re.I)  # „2 Milch“, „2x Milch“
_HINTEN = re.compile(r"(.+?)\s*\((\d{1,5}(?:[.,]\d{1,3})?)(?:\s[^()]*)?\)")  # „Milch (2 Packungen)“


def _norm(text: Any) -> str:
    return " ".join(str(text or "").split()).casefold()


def _titel(e: dict[str, Any], produkte: dict[int, dict[str, Any]], einheiten: dict[int, dict[str, Any]]) -> str:
    p = produkte.get(e.get("product_id") or 0)
    if not p:
        return " ".join(str(e.get("note") or "").split()) or "Ohne Namen"
    menge = _menge(e.get("amount"))
    if menge in (0, 1):
        return p["name"]
    q = einheiten.get(p["qu_id_stock"], {})
    return f"{p['name']} ({f'{menge:g}'.replace('.', ',')} {q.get('name_plural') or q.get('name') or ''}".rstrip() + ")"


def _zerlegen(text: str, produkte: dict[int, dict[str, Any]]) -> tuple[int | None, float | None]:
    """Produkt und Menge zu einem Text. Ohne passendes Produkt bleibt der Text eine freie Notiz."""
    namen = {_norm(p["name"]): i for i, p in produkte.items() if int(p.get("active", 1))}
    if i := namen.get(_norm(text)):
        return i, None
    for muster, name, zahl in ((_HINTEN, 1, 2), (_VORN, 2, 1)):
        if (m := muster.fullmatch(text)) and (i := namen.get(_norm(m[name]))) and (menge := _menge(m[zahl].replace(",", "."))) > 0:
            return i, menge
    return None, None


class Einkauf(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    def __init__(self, hass: HomeAssistant, entry: KiraPortalEntry, bestand: Bestand) -> None:
        kurz = Debouncer(hass, _LOGGER, cooldown=1, immediate=False)
        super().__init__(hass, _LOGGER, config_entry=entry, name="Einkaufsliste", update_interval=_TAKT, request_refresh_debouncer=kurz)
        self._bestand = bestand

        @callback
        def geaendert() -> None:
            entry.async_create_background_task(hass, self.async_request_refresh(), "kiraportal Einkaufsliste")

        bestand.geaendert = geaendert  # Änderungen aus Portal und Bestandsliste gleich übernehmen
        entry.async_on_unload(lambda: setattr(bestand, "geaendert", None))
        self._zeit: Any = None
        self.produkte: dict[int, dict[str, Any]] = {}
        self.einheiten: dict[int, dict[str, Any]] = {}
        self.tor = asyncio.Lock()  # zwei gleichzeitige Einträge sollen nicht beide „fehlt noch“ sehen

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        try:
            zeit = await self._bestand._ruf(_WER, "system/db-changed-time")
            if self.data is not None and zeit and zeit == self._zeit:
                return self.data
            produkte, einheiten, liste = await asyncio.gather(
                *(self._bestand._ruf(_WER, "objects/" + t) for t in ("products", "quantity_units", "shopping_list"))
            )
        except GrocyFehler as err:
            raise UpdateFailed(str(err)) from err
        self.produkte = {p["id"]: p for p in produkte}
        self.einheiten = {e["id"]: e for e in einheiten}
        self._zeit = zeit
        return {str(e["id"]): e for e in liste if int(e.get("shopping_list_id") or _ZETTEL) == _ZETTEL}

    async def frisch(self) -> None:
        """Vor und nach jeder Änderung den echten Stand holen."""
        self._zeit = None
        await self.async_refresh()
        if not self.last_update_success:
            raise HomeAssistantError(f"Die Einkaufsliste ist gerade nicht erreichbar. {self.last_exception or ''}".strip())

    async def senden(self, weg: str, daten: dict[str, Any] | None, art: str = "") -> None:
        try:
            await self._bestand._ruf(_WER, weg, daten, art)
        except GrocyFehler as err:
            raise HomeAssistantError(str(err)) from err


async def einrichten(hass: HomeAssistant, entry: KiraPortalEntry, async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    portal = entry.runtime_data
    if "grocy" not in portal.einst["aktiv"]:
        return
    einkauf = Einkauf(hass, entry, portal.bestand)
    await einkauf.async_refresh()  # läuft Grocy noch nicht, ist die Liste eben erst später da
    liste = Einkaufsliste(einkauf)
    async_add_entities([liste])
    abgleich = Abgleich(hass, liste)
    await abgleich.starten(entry)
    GoogleListen(hass, abgleich).starten(entry)


class Einkaufsliste(CoordinatorEntity[Einkauf], TodoListEntity):
    _attr_name = "Einkaufsliste"
    _attr_icon = "mdi:cart-outline"
    _attr_unique_id = f"{DOMAIN}_einkaufsliste"
    _attr_supported_features = TodoListEntityFeature.CREATE_TODO_ITEM | TodoListEntityFeature.UPDATE_TODO_ITEM | TodoListEntityFeature.DELETE_TODO_ITEM

    @property
    def todo_items(self) -> list[TodoItem] | None:
        k = self.coordinator
        if k.data is None:
            return None
        return [
            TodoItem(
                uid=uid,
                summary=_titel(e, k.produkte, k.einheiten),
                status=TodoItemStatus.COMPLETED if int(e.get("done") or 0) else TodoItemStatus.NEEDS_ACTION,
            )
            for uid, e in k.data.items()
        ]

    def gleiche(self, text: str) -> list[str]:
        """Einträge, die dasselbe meinen: dasselbe Produkt oder dieselbe Notiz. Offene zuerst."""
        k = self.coordinator
        text = " ".join(text.split())[:200]
        produkt, _ = _zerlegen(text, k.produkte)
        treffer = [
            uid
            for uid, e in (k.data or {}).items()
            if (e.get("product_id") == produkt if produkt else not e.get("product_id") and _norm(e.get("note")) == _norm(text))
        ]
        return sorted(treffer, key=lambda uid: int(k.data[uid].get("done") or 0))

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Eintragen. Steht es schon da, entsteht kein zweiter Eintrag, ein abgehakter wird wieder offen."""
        k = self.coordinator
        text = " ".join((item.summary or "").split())[:200]
        if not text:
            raise HomeAssistantError("Bitte etwas eintragen.")
        async with k.tor:
            await k.frisch()
            produkt, menge = _zerlegen(text, k.produkte)
            if gleiche := self.gleiche(text):
                uid = gleiche[0]
                alt = k.data[uid]
                neu: dict[str, Any] = {}
                if int(alt.get("done") or 0):
                    neu = {"done": 0, **({"amount": menge or 1} if produkt else {})}
                elif menge and menge != _menge(alt.get("amount")):
                    neu = {"amount": menge}
                if neu:
                    await k.senden(f"objects/shopping_list/{uid}", neu, "PUT")
            elif produkt:
                await k.senden("objects/shopping_list", {"product_id": produkt, "amount": menge or 1, "shopping_list_id": _ZETTEL})
            else:
                await k.senden("objects/shopping_list", {"note": text, "amount": 1, "shopping_list_id": _ZETTEL})
            await k.frisch()

    async def async_update_todo_item(self, item: TodoItem) -> None:
        k = self.coordinator
        async with k.tor:
            await k.frisch()
            if not (alt := k.data.get(item.uid or "")):
                raise HomeAssistantError("Dieser Eintrag steht nicht mehr auf der Einkaufsliste.")
            neu: dict[str, Any] = {}
            if item.status is not None and (fertig := int(item.status == TodoItemStatus.COMPLETED)) != int(alt.get("done") or 0):
                neu["done"] = fertig
            text = " ".join((item.summary or "").split())[:200]
            if text and text != _titel(alt, k.produkte, k.einheiten):
                produkt, menge = _zerlegen(text, k.produkte)
                if produkt:
                    neu |= {"product_id": produkt, "amount": menge or 1}
                    if not alt.get("product_id"):
                        neu["note"] = None  # die Notiz war der alte Name
                else:
                    neu |= {"product_id": None, "note": text, "amount": 1}
            if neu:
                await k.senden(f"objects/shopping_list/{item.uid}", neu, "PUT")
                await k.frisch()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        k = self.coordinator
        async with k.tor:
            await k.frisch()
            try:
                for uid in uids:
                    if uid in k.data:
                        await k.senden(f"objects/shopping_list/{uid}", None, "DELETE")
            finally:
                await k.frisch()
