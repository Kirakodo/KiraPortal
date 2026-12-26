"""KiraPortal: eigene Webseite mit Home-Assistant-Anmeldung, die nur freigegebene Seiten zeigt."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.loader import async_get_integration

from . import verwaltung
from .const import DOMAIN
from .server import Portal

type KiraPortalEntry = ConfigEntry[Portal]


async def async_setup_entry(hass: HomeAssistant, entry: KiraPortalEntry) -> bool:
    version = str((await async_get_integration(hass, DOMAIN)).version)
    portal = Portal(hass)
    await portal.laden()
    entry.runtime_data = portal

    daten = hass.data.setdefault(DOMAIN, {})
    if not daten.get("pfad"):  # Pfade und Befehle lassen sich nicht wieder abmelden
        daten["pfad"] = True
        await hass.http.async_register_static_paths([
            StaticPathConfig("/kiraportal_app/panel.js", str(Path(__file__).parent / "panel.js"), False)
        ])
        verwaltung.anmelden(hass)
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=DOMAIN,
        webcomponent_name="kiraportal-panel",
        sidebar_title="KiraPortal",
        sidebar_icon="mdi:account-lock-open-outline",
        module_url=f"/kiraportal_app/panel.js?v={version}",
        require_admin=True,
    )

    async def stopp(_event: Event) -> None:
        await portal.stoppen()

    entry.async_on_unload(hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, stopp))
    await portal.starten()
    return True


async def async_unload_entry(hass: HomeAssistant, entry: KiraPortalEntry) -> bool:
    frontend.async_remove_panel(hass, DOMAIN)
    await entry.runtime_data.stoppen()
    return True


async def async_remove_entry(hass: HomeAssistant, entry: KiraPortalEntry) -> None:
    await Store(hass, 1, DOMAIN).async_remove()
