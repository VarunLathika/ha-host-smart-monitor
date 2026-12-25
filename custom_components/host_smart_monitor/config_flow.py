"""Config flow for Host SMART Monitor."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback

from .const import (
    CONF_SCAN_INTERVAL,
    CONF_TRIGGER_SMART_UPDATE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TRIGGER_SMART_UPDATE,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
    NAME,
)
from .udisks2_client import UDisks2ConnectionError, async_fetch_disks

_LOGGER = logging.getLogger(__name__)


def _build_options_schema(
    scan_interval: int = DEFAULT_SCAN_INTERVAL,
    trigger_smart_update: bool = DEFAULT_TRIGGER_SMART_UPDATE,
) -> vol.Schema:
    """Build schema for setup and options flows."""
    return vol.Schema(
        {
            vol.Required(CONF_SCAN_INTERVAL, default=scan_interval): vol.All(
                vol.Coerce(int),
                vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL),
            ),
            vol.Required(
                CONF_TRIGGER_SMART_UPDATE,
                default=trigger_smart_update,
            ): bool,
        }
    )


class HostSmartConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Host SMART Monitor."""

    VERSION = 1

    async def async_step_user(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        await self.async_set_unique_id(DOMAIN)
        self._abort_if_unique_id_configured()

        errors: dict[str, str] = {}

        if user_input is not None:
            try:
                disks = await async_fetch_disks(
                    trigger_smart_update=bool(
                        user_input.get(CONF_TRIGGER_SMART_UPDATE, DEFAULT_TRIGGER_SMART_UPDATE)
                    )
                )
            except UDisks2ConnectionError as err:
                _LOGGER.error("Cannot connect to UDisks2 over D-Bus: %s", err)
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected exception while probing host disks")
                errors["base"] = "unknown"
            else:
                if not disks:
                    errors["base"] = "no_drives_found"
                else:
                    return self.async_create_entry(
                        title=NAME,
                        data={},
                        options={
                            CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                            CONF_TRIGGER_SMART_UPDATE: bool(
                                user_input[CONF_TRIGGER_SMART_UPDATE]
                            ),
                        },
                    )

        return self.async_show_form(
            step_id="user",
            data_schema=_build_options_schema(),
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        """Return the options flow handler."""
        return HostSmartOptionsFlow()


class HostSmartOptionsFlow(OptionsFlow):
    """Handle options flow for Host SMART Monitor."""

    async def async_step_init(
        self,
        user_input: dict[str, Any] | None = None,
    ) -> ConfigFlowResult:
        """Manage the integration options."""
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                    CONF_TRIGGER_SMART_UPDATE: bool(
                        user_input[CONF_TRIGGER_SMART_UPDATE]
                    ),
                },
            )

        current_interval = self.config_entry.options.get(
            CONF_SCAN_INTERVAL,
            self.config_entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
        current_trigger = self.config_entry.options.get(
            CONF_TRIGGER_SMART_UPDATE,
            self.config_entry.data.get(
                CONF_TRIGGER_SMART_UPDATE, DEFAULT_TRIGGER_SMART_UPDATE
            ),
        )

        return self.async_show_form(
            step_id="init",
            data_schema=_build_options_schema(
                scan_interval=int(current_interval),
                trigger_smart_update=bool(current_trigger),
            ),
        )
