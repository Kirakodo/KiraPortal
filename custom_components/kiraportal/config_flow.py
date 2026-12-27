"""Einrichten ohne Fragen: Alles Weitere steht im Menüpunkt „KiraPortal“."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

DOMAIN = "kiraportal"  # nichts aus dem Rest einbinden: diese Datei bleibt bis zum Neustart im Speicher


class KiraPortalFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="KiraPortal", data={})
