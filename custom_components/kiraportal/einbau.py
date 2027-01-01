"""Was beim Einschalten der Integration passiert. Wird bei einer neuen Version mit allem anderen neu geladen, siehe __init__.py."""

from __future__ import annotations

from functools import partial
import re
from typing import Any

from aiohttp import web
from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import HomeAssistantView
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from . import einkaufsliste as einkaufsliste, geburtstag, neujahr, silvester, verwaltung
from .abgleich import SPEICHER as EINKAUF
from .ablaeufe import SPEICHER as ABLAEUFE
from .const import DOMAIN, KiraPortalEntry
from .designs import SPEICHER
from .dyndns import DynDns
from .entwuerfe import SKRIPT as ENTWURF, Entwuerfe
from .festtage import SENSOR as FESTTAGE
from .senden import Sender
from .server import Portal
from .unterseiten import Unterseiten

_KARTEN = ("symbol.js", "anordnung.js", "ablaeufe.js", "arbeitszeit.js", "bestand-mehr.js", "bestand.js", "designer.js", "designs.js", "events.js")
DATEIEN = {"panel.js": "panel.js", **{k: f"web/{k}" for k in (*_KARTEN, "zxing.js")}}  # unter /kiraportal_app/


class _Stundenzettel(HomeAssistantView):
    """PDF und CSV für die Karte in Home Assistant. Adressen lassen sich nicht abmelden, deshalb gibt es sie einmal und sie reicht weiter."""

    url = "/api/kiraportal/arbeitszeit/zeiten.{art:pdf|csv}"
    name = "api:kiraportal:arbeitszeit"

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass

    async def get(self, r: web.Request, art: str) -> web.Response:
        user = r["hass_user"]
        if not (eintraege := self._hass.config_entries.async_loaded_entries(DOMAIN)):
            return web.Response(status=503)
        p = eintraege[0].runtime_data
        if not p.darf(user, "arbeitszeit"):
            return web.Response(status=403)
        return p.stundenzettel(r, p.meine_ids(user), user.name or "")


def _hinweis_weg(hass: HomeAssistant, version: str) -> None:
    """HACS (seit der Umbenennung „marketplace“) bittet nach jedem Update um einen Neustart. Läuft die Version oder eine neuere schon, stimmt das nicht."""
    def zahlen(s: str) -> list[int]:
        return [int(x) for x in re.findall(r"\d+", s)]

    for (gebiet, i), h in list(ir.async_get(hass).issues.items()):
        meins = gebiet in ("hacs", "marketplace") and h.issue_domain == DOMAIN and i.startswith("restart_required")
        if meins and zahlen(i.rpartition("_")[2]) <= zahlen(version):
            ir.async_delete_issue(hass, gebiet, i)


async def einrichten(hass: HomeAssistant, entry: KiraPortalEntry, daten: dict[str, Any]) -> None:
    version = daten["version"]
    portal = Portal(hass)
    portal.version = version
    await portal.laden()
    entry.runtime_data = portal
    portal.sender = Sender(hass)
    portal.sender.anmelden()
    portal.ablaeufe.sender = portal.sender

    verwaltung.anmelden(hass)  # ersetzt die Befehle der vorigen Version
    if "stundenzettel" not in daten:
        daten["stundenzettel"] = True
        hass.http.register_view(_Stundenzettel(hass))
    dyndns = DynDns(hass)
    if "dyndns" in daten:
        dyndns.stand = daten["dyndns"].stand
    daten["dyndns"] = dyndns
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=DOMAIN,
        webcomponent_name="kiraportal-panel",
        sidebar_title="KiraPortal",
        sidebar_icon="kira:portal",
        module_url=f"/kiraportal_app/panel.js?v={version}",
        require_admin=True,
    )

    @callback
    def hinweis(_event: Event) -> None:
        _hinweis_weg(hass, version)

    _hinweis_weg(hass, version)
    entry.async_on_unload(hass.bus.async_listen(ir.EVENT_REPAIRS_ISSUE_REGISTRY_UPDATED, hinweis))

    # Karten für jedes Dashboard: custom:kiraportal-ablaeufe, -arbeitszeit, -bestand, -designer, -designs und -events
    for datei in _KARTEN:
        karte = f"/kiraportal_app/{datei}?v={version}"
        frontend.add_extra_js_url(hass, karte)
        entry.async_on_unload(partial(frontend.remove_extra_js_url, hass, karte))

    async def stopp(_event: Event) -> None:
        portal.produktdaten.anhalten()
        await portal.ablaeufe.stoppen()
        await portal.sender.stoppen()
        await portal.stoppen()
        await portal.live_seiten.stoppen()

    await portal.unterseiten.aufraeumen(portal.einst["unterseiten"])
    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stopp))
    if hass.states.get(FESTTAGE) or hass.services.has_service("script", ENTWURF):
        neu = silvester.jahr(dt_util.now().date())
        bilder = await hass.async_add_executor_job(lambda: silvester.bilder(neu) | neujahr.bilder(neu) | geburtstag.bilder())
        await portal.entwuerfe.mitliefern(neu, {i: (name, silvester.als_bilder(film)) for i, (name, film) in bilder.items()})
    await portal.ablaeufe.starten(portal.vorhang.grosse_szenen)
    await portal.starten()
    entry.async_on_unload(portal.arbeitszeit.termine.starten())
    entry.async_on_unload(portal.produktdaten.starten(lambda: "grocy" in portal.einst["aktiv"]))


def beschaeftigt(entry: KiraPortalEntry) -> str:
    """Wobei ein Wechsel der Version gerade stören würde. Leer, wenn nichts dagegen spricht."""
    p = entry.runtime_data
    if p.ablaeufe.laeuft():
        return "der Ablauf am Lichtvorhang zu Ende ist"
    if p.sender.sendet:
        return "das Bild am Lichtvorhang ist"
    return "die Produktliste eingespielt ist" if p.produktdaten.laedt else ""


async def abbauen(hass: HomeAssistant, entry: KiraPortalEntry) -> None:
    frontend.async_remove_panel(hass, DOMAIN)
    await entry.runtime_data.ablaeufe.stoppen()
    await entry.runtime_data.sender.stoppen()
    await entry.runtime_data.stoppen()
    await entry.runtime_data.live_seiten.stoppen()
    await entry.runtime_data.sichern()


async def entfernen(hass: HomeAssistant) -> None:
    for name in (DOMAIN, DOMAIN + "_live", SPEICHER, ABLAEUFE, EINKAUF):
        await Store(hass, 1, name).async_remove()
    await hass.async_add_executor_job(Unterseiten(hass).alles_loeschen)
    await hass.async_add_executor_job(Entwuerfe(hass).alles_loeschen)
