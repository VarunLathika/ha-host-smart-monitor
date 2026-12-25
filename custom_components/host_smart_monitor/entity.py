"""Base entity for Host SMART Monitor."""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import HostSmartCoordinator
from .smart_parser import DiskSmartData


class HostSmartDiskEntity(CoordinatorEntity[HostSmartCoordinator]):
    """Shared base class for entities belonging to a single physical host disk."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: HostSmartCoordinator,
        drive_id: str,
        key: str,
    ) -> None:
        """Initialize the disk entity."""
        super().__init__(coordinator)
        self._drive_id = drive_id
        self._attr_unique_id = f"{drive_id}_{key}"

    @property
    def disk(self) -> DiskSmartData | None:
        """Return the latest DiskSmartData for this drive."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.get(self._drive_id)

    @property
    def available(self) -> bool:
        """Return True if coordinator succeeded and this drive is still present."""
        return super().available and self.disk is not None

    @property
    def device_info(self) -> DeviceInfo:
        """Return DeviceInfo grouping all entities for this physical drive."""
        disk = self.disk
        if disk is None:
            return DeviceInfo(identifiers={(DOMAIN, self._drive_id)})

        return DeviceInfo(
            identifiers={(DOMAIN, self._drive_id)},
            name=f"Host SSD ({disk.model})" if disk.rotation_rate == 0 else f"Host Disk ({disk.model})",
            manufacturer=disk.manufacturer,
            model=disk.model,
            sw_version=disk.firmware or None,
            serial_number=disk.serial or None,
        )
