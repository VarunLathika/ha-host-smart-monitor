"""Binary sensor platform for Host SMART Monitor."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HostSmartConfigEntry
from .coordinator import HostSmartCoordinator
from .entity import HostSmartDiskEntity

PROBLEM_DESCRIPTION = BinarySensorEntityDescription(
    key="health_problem",
    translation_key="health_problem",
    device_class=BinarySensorDeviceClass.PROBLEM,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HostSmartConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Host SMART Monitor binary sensors."""
    coordinator = entry.runtime_data
    entities = [
        HostSmartProblemBinarySensor(coordinator, drive_id)
        for drive_id in (coordinator.data or {})
    ]
    async_add_entities(entities)


class HostSmartProblemBinarySensor(HostSmartDiskEntity, BinarySensorEntity):
    """Binary sensor indicating whether a physical drive has any SMART health problem."""

    entity_description = PROBLEM_DESCRIPTION

    def __init__(self, coordinator: HostSmartCoordinator, drive_id: str) -> None:
        """Initialize the drive health problem binary sensor."""
        super().__init__(coordinator, drive_id, PROBLEM_DESCRIPTION.key)

    @property
    def is_on(self) -> bool | None:
        """Return True if the drive reports any health problem."""
        disk = self.disk
        if disk is None:
            return None
        return disk.is_problem

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Expose detailed diagnostic context for automations and dashboards."""
        disk = self.disk
        if disk is None:
            return {}
        return {
            "drive_type": disk.drive_type,
            "capacity_gb": disk.size_gb,
            "smart_failing": disk.smart_failing,
            "selftest_status": disk.selftest_status,
            "attributes_failing": disk.num_attributes_failing,
            "attributes_failed_past": disk.num_attributes_failed_past,
            "bad_sectors": disk.num_bad_sectors,
            "smart_updated": disk.smart_updated.isoformat() if disk.smart_updated else None,
            "problem_reasons": disk.problem_reasons,
        }
