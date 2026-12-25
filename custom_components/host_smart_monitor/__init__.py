"""The Host SMART Monitor integration."""

from __future__ import annotations

import logging

from typing import TypeAlias

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import PLATFORMS
from .coordinator import HostSmartCoordinator

_LOGGER = logging.getLogger(__name__)

HostSmartConfigEntry: TypeAlias = ConfigEntry[HostSmartCoordinator]


async def async_setup_entry(hass: HomeAssistant, entry: HostSmartConfigEntry) -> bool:
    """Set up Host SMART Monitor from a config entry."""
    coordinator = HostSmartCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def _async_update_listener(hass: HomeAssistant, entry: HostSmartConfigEntry) -> None:
    """Reload integration when options are updated."""
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: HostSmartConfigEntry) -> bool:
    """Unload a config entry."""
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
