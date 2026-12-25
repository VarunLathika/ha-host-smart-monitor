"""DataUpdateCoordinator for Host SMART Monitor."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    CONF_SCAN_INTERVAL,
    CONF_TRIGGER_SMART_UPDATE,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_TRIGGER_SMART_UPDATE,
    DOMAIN,
)
from .smart_parser import DiskSmartData
from .udisks2_client import UDisks2ConnectionError, async_fetch_disks

_LOGGER = logging.getLogger(__name__)


class HostSmartCoordinator(DataUpdateCoordinator[dict[str, DiskSmartData]]):
    """Coordinator that periodically fetches host disk SMART data via UDisks2."""

    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize the coordinator."""
        scan_interval = entry.options.get(
            CONF_SCAN_INTERVAL,
            entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
        )
        self.trigger_smart_update: bool = entry.options.get(
            CONF_TRIGGER_SMART_UPDATE,
            entry.data.get(CONF_TRIGGER_SMART_UPDATE, DEFAULT_TRIGGER_SMART_UPDATE),
        )

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(seconds=int(scan_interval)),
        )

    async def _async_update_data(self) -> dict[str, DiskSmartData]:
        """Fetch latest SMART data for all host drives."""
        try:
            return await async_fetch_disks(trigger_smart_update=self.trigger_smart_update)
        except UDisks2ConnectionError as err:
            raise UpdateFailed(f"Error reading UDisks2 SMART data: {err}") from err
