"""Sensor platform for Host SMART Monitor."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfInformation,
    UnitOfTemperature,
    UnitOfTime,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HostSmartConfigEntry
from .coordinator import HostSmartCoordinator
from .entity import HostSmartDiskEntity
from .smart_parser import DiskSmartData


@dataclass(frozen=True, kw_only=True)
class HostSmartSensorDescription(SensorEntityDescription):
    """Describe a Host SMART Monitor sensor."""

    value_fn: Callable[[DiskSmartData], Any]
    exists_fn: Callable[[DiskSmartData], bool] = lambda disk: True


SENSOR_DESCRIPTIONS: tuple[HostSmartSensorDescription, ...] = (
    HostSmartSensorDescription(
        key="wear_remaining",
        translation_key="wear_remaining",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:harddisk",
        value_fn=lambda d: d.wear_remaining_pct,
        exists_fn=lambda d: d.wear_remaining_pct is not None,
    ),
    HostSmartSensorDescription(
        key="temperature",
        translation_key="temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value_fn=lambda d: d.temperature_c,
        exists_fn=lambda d: d.temperature_c is not None,
    ),
    HostSmartSensorDescription(
        key="total_written",
        translation_key="total_written",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.TERABYTES,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
        icon="mdi:database-export-outline",
        value_fn=lambda d: d.total_written_tb,
        exists_fn=lambda d: d.total_written_tb is not None,
    ),
    HostSmartSensorDescription(
        key="total_read",
        translation_key="total_read",
        device_class=SensorDeviceClass.DATA_SIZE,
        native_unit_of_measurement=UnitOfInformation.TERABYTES,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=2,
        icon="mdi:database-import-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.total_read_tb,
        exists_fn=lambda d: d.total_read_tb is not None,
    ),
    HostSmartSensorDescription(
        key="power_on_hours",
        translation_key="power_on_hours",
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.HOURS,
        state_class=SensorStateClass.TOTAL_INCREASING,
        suggested_display_precision=0,
        icon="mdi:clock-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.power_on_hours,
        exists_fn=lambda d: d.power_on_hours is not None,
    ),
    HostSmartSensorDescription(
        key="available_reserved_space",
        translation_key="available_reserved_space",
        native_unit_of_measurement=PERCENTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:shield-check-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.available_reserved_space_pct,
        exists_fn=lambda d: d.available_reserved_space_pct is not None,
    ),
    HostSmartSensorDescription(
        key="power_cycles",
        translation_key="power_cycles",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:power-cycle",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.power_cycles,
        exists_fn=lambda d: d.power_cycles is not None,
    ),
    HostSmartSensorDescription(
        key="unsafe_shutdowns",
        translation_key="unsafe_shutdowns",
        state_class=SensorStateClass.TOTAL_INCREASING,
        icon="mdi:power-plug-off-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.unsafe_shutdowns,
        exists_fn=lambda d: d.unsafe_shutdowns is not None,
    ),
    HostSmartSensorDescription(
        key="reallocated_sectors",
        translation_key="reallocated_sectors",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:alert-circle-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.reallocated_sectors,
        exists_fn=lambda d: d.reallocated_sectors is not None,
    ),
    HostSmartSensorDescription(
        key="pending_sectors",
        translation_key="pending_sectors",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:alert-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.pending_sectors,
        exists_fn=lambda d: d.pending_sectors is not None,
    ),
    HostSmartSensorDescription(
        key="uncorrectable_errors",
        translation_key="uncorrectable_errors",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:alert-octagon-outline",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.uncorrectable_errors,
        exists_fn=lambda d: d.uncorrectable_errors is not None,
    ),
    HostSmartSensorDescription(
        key="crc_errors",
        translation_key="crc_errors",
        state_class=SensorStateClass.MEASUREMENT,
        icon="mdi:cable-data",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.crc_errors,
        exists_fn=lambda d: d.crc_errors is not None,
    ),
    HostSmartSensorDescription(
        key="smart_status",
        translation_key="smart_status",
        device_class=SensorDeviceClass.ENUM,
        options=["healthy", "problem"],
        icon="mdi:heart-pulse",
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda d: d.smart_status,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HostSmartConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Host SMART Monitor sensors."""
    coordinator = entry.runtime_data
    entities: list[HostSmartSensorEntity] = []

    for drive_id, disk in (coordinator.data or {}).items():
        for description in SENSOR_DESCRIPTIONS:
            if description.exists_fn(disk):
                entities.append(HostSmartSensorEntity(coordinator, drive_id, description))

    async_add_entities(entities)


class HostSmartSensorEntity(HostSmartDiskEntity, SensorEntity):
    """Sensor entity representing a single SMART metric for a host disk."""

    entity_description: HostSmartSensorDescription

    def __init__(
        self,
        coordinator: HostSmartCoordinator,
        drive_id: str,
        description: HostSmartSensorDescription,
    ) -> None:
        """Initialize the SMART sensor."""
        super().__init__(coordinator, drive_id, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        """Return the current SMART value."""
        disk = self.disk
        if disk is None:
            return None
        return self.entity_description.value_fn(disk)
