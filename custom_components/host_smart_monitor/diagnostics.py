"""Diagnostics support for Host SMART Monitor."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import HostSmartConfigEntry

TO_REDACT = {"serial", "wwn"}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant,
    entry: HostSmartConfigEntry,
) -> dict[str, Any]:
    """Return diagnostics for a config entry."""
    coordinator = entry.runtime_data
    drives: dict[str, Any] = {}

    for drive_id, disk in (coordinator.data or {}).items():
        disk_dict = asdict(disk)
        if disk.smart_updated is not None:
            disk_dict["smart_updated"] = disk.smart_updated.isoformat()
        disk_dict["is_problem"] = disk.is_problem
        disk_dict["smart_status"] = disk.smart_status
        disk_dict["size_gb"] = disk.size_gb
        drives[drive_id] = async_redact_data(disk_dict, TO_REDACT)

    return {
        "options": dict(entry.options),
        "drive_count": len(drives),
        "drives": drives,
    }
