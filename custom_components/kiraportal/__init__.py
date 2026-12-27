"""KiraPortal: eigene Webseite mit Home-Assistant-Anmeldung, die nur freigegebene Seiten zeigt."""

from __future__ import annotations

from functools import partial
from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP, Platform
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.loader import async_get_integration

from . import verwaltung
from .abgleich import SPEICHER as EINKAUF
from .ablaeufe import SPEICHER as ABLAEUFE
from .const import DOMAIN
from .designs import SPEICHER
from .dyndns import DynDnsView
from .entwuerfe import Entwuerfe
from .senden import Sender
from .server import Portal
from .unterseiten import Unterseiten

_KARTEN = ("symbol.js", "ablaeufe.js", "bestand-mehr.js", "bestand.js", "designer.js", "designs.js")
_PLATTFORMEN = (Platform.TODO,)

type KiraPortalEntry = ConfigEntry[Portal]


async def async_setup_entry(hass: HomeAssistant, entry: KiraPortalEntry) -> bool:
    version = str((await async_get_integration(hass, DOMAIN)).version)
    portal = Portal(hass)
    await portal.laden()
    entry.runtime_data = portal
    portal.sender = Sender(hass)
    portal.sender.anmelden()
    portal.ablaeufe.sender = portal.sender

    daten = hass.data.setdefault(DOMAIN, {})
    if not daten.get("pfad"):  # Pfade und Befehle lassen sich nicht wieder abmelden
        daten["pfad"] = True
        await hass.http.async_register_static_paths([
            StaticPathConfig("/kiraportal_app/panel.js", str(Path(__file__).parent / "panel.js"), False),
            *(StaticPathConfig(f"/kiraportal_app/{k}", str(Path(__file__).parent / "web" / k), False) for k in (*_KARTEN, "zxing.js")),
        ])
        verwaltung.anmelden(hass)
        daten["dyndns"] = DynDnsView(hass)
        hass.http.register_view(daten["dyndns"])
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=DOMAIN,
        webcomponent_name="kiraportal-panel",
        sidebar_title="KiraPortal",
        sidebar_icon="kira:portal",
        module_url=f"/kiraportal_app/panel.js?v={version}",
        require_admin=True,
    )

    # Karten für jedes Dashboard: custom:kiraportal-ablaeufe, -bestand, -designer und -designs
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
    await portal.ablaeufe.starten(portal.vorhang.grosse_szenen)
    await portal.starten()
    entry.async_on_unload(portal.produktdaten.starten(lambda: "grocy" in portal.einst["aktiv"]))
    await hass.config_entries.async_forward_entry_setups(entry, _PLATTFORMEN)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KiraPortalEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, _PLATTFORMEN):
        return False
    frontend.async_remove_panel(hass, DOMAIN)
    await entry.runtime_data.ablaeufe.stoppen()
    await entry.runtime_data.sender.stoppen()
    await entry.runtime_data.stoppen()
    await entry.runtime_data.live_seiten.stoppen()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: KiraPortalEntry) -> None:
    for name in (DOMAIN, DOMAIN + "_live", SPEICHER, ABLAEUFE, EINKAUF):
        await Store(hass, 1, name).async_remove()
    await hass.async_add_executor_job(Unterseiten(hass).alles_loeschen)
    await hass.async_add_executor_job(Entwuerfe(hass).alles_loeschen)
