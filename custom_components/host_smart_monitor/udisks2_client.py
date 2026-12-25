"""Async UDisks2 D-Bus client for reading host disk SMART telemetry."""

from __future__ import annotations

import logging
import os
from typing import Any

from dbus_fast import BusType, Message, MessageType, Variant
from dbus_fast.aio import MessageBus

from .const import (
    DBUS_OBJECT_MANAGER_IFACE,
    DEFAULT_SYSTEM_BUS_SOCKET,
    UDISKS2_ATA_IFACE,
    UDISKS2_DRIVE_IFACE,
    UDISKS2_NVME_IFACE,
    UDISKS2_ROOT_PATH,
    UDISKS2_SERVICE,
)
from .smart_parser import DiskSmartData, parse_ata_drive, parse_nvme_drive

_LOGGER = logging.getLogger(__name__)


class UDisks2ConnectionError(Exception):
    """Raised when connecting to or querying UDisks2 over D-Bus fails."""


def _unwrap_variant(value: Any) -> Any:
    """Recursively unwrap dbus-fast Variant objects into plain Python values."""
    if isinstance(value, Variant):
        return _unwrap_variant(value.value)
    if isinstance(value, dict):
        return {k: _unwrap_variant(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_unwrap_variant(v) for v in value]
    return value


async def _connect_system_bus() -> MessageBus:
    """Connect to the host system D-Bus socket."""
    bus_address = os.environ.get("DBUS_SYSTEM_BUS_ADDRESS")
    if not bus_address and os.path.exists(DEFAULT_SYSTEM_BUS_SOCKET):
        bus_address = f"unix:path={DEFAULT_SYSTEM_BUS_SOCKET}"

    if bus_address:
        bus = MessageBus(bus_address=bus_address)
    else:
        bus = MessageBus(bus_type=BusType.SYSTEM)

    await bus.connect()
    return bus


async def _dbus_call(
    bus: MessageBus,
    path: str,
    interface: str,
    member: str,
    signature: str = "",
    body: list[Any] | None = None,
) -> list[Any]:
    """Execute a D-Bus method call and raise UDisks2ConnectionError on failure."""
    reply = await bus.call(
        Message(
            destination=UDISKS2_SERVICE,
            path=path,
            interface=interface,
            member=member,
            signature=signature,
            body=body or [],
        )
    )
    if reply is None:
        raise UDisks2ConnectionError(f"No D-Bus reply for {interface}.{member} on {path}")
    if reply.message_type == MessageType.ERROR:
        err_msg = reply.body[0] if reply.body else reply.error_name
        raise UDisks2ConnectionError(f"D-Bus error calling {interface}.{member}: {err_msg}")
    return reply.body


async def async_fetch_disks(trigger_smart_update: bool = False) -> dict[str, DiskSmartData]:
    """Discover all SMART-capable physical drives via UDisks2 and read SMART data."""
    try:
        bus = await _connect_system_bus()
    except Exception as err:
        raise UDisks2ConnectionError(f"Failed to connect to system D-Bus: {err}") from err

    disks: dict[str, DiskSmartData] = {}
    try:
        body = await _dbus_call(
            bus,
            UDISKS2_ROOT_PATH,
            DBUS_OBJECT_MANAGER_IFACE,
            "GetManagedObjects",
        )
        managed_objects: dict[str, dict[str, dict[str, Any]]] = _unwrap_variant(body[0]) if body else {}

        for obj_path, ifaces in managed_objects.items():
            if not obj_path.startswith("/org/freedesktop/UDisks2/drives/"):
                continue

            drive_props = ifaces.get(UDISKS2_DRIVE_IFACE)
            if not drive_props:
                continue

            # Skip optical / empty removable drives
            if drive_props.get("Optical", False):
                continue

            # ATA / SATA drives
            ata_props = ifaces.get(UDISKS2_ATA_IFACE)
            if ata_props and ata_props.get("SmartSupported") and ata_props.get("SmartEnabled"):
                if trigger_smart_update:
                    try:
                        await _dbus_call(
                            bus,
                            obj_path,
                            UDISKS2_ATA_IFACE,
                            "SmartUpdate",
                            signature="a{sv}",
                            body=[{"nowakeup": Variant("b", True)}],
                        )
                    except UDisks2ConnectionError as err:
                        _LOGGER.debug("SmartUpdate skipped for %s: %s", obj_path, err)

                raw_attrs: list[tuple[Any, ...]] = []
                try:
                    attr_body = await _dbus_call(
                        bus,
                        obj_path,
                        UDISKS2_ATA_IFACE,
                        "SmartGetAttributes",
                        signature="a{sv}",
                        body=[{}],
                    )
                    if attr_body and isinstance(attr_body[0], list):
                        raw_attrs = [tuple(_unwrap_variant(row)) for row in attr_body[0]]
                except UDisks2ConnectionError as err:
                    _LOGGER.warning("SmartGetAttributes failed for %s: %s", obj_path, err)

                disk = parse_ata_drive(drive_props, ata_props, raw_attrs)
                disks[disk.drive_id] = disk
                continue

            # NVMe drives
            nvme_props = ifaces.get(UDISKS2_NVME_IFACE)
            if nvme_props:
                if trigger_smart_update:
                    try:
                        await _dbus_call(
                            bus,
                            obj_path,
                            UDISKS2_NVME_IFACE,
                            "SmartUpdate",
                            signature="a{sv}",
                            body=[{}],
                        )
                    except UDisks2ConnectionError as err:
                        _LOGGER.debug("NVMe SmartUpdate skipped for %s: %s", obj_path, err)

                nvme_attrs: dict[str, Any] = {}
                try:
                    attr_body = await _dbus_call(
                        bus,
                        obj_path,
                        UDISKS2_NVME_IFACE,
                        "SmartGetAttributes",
                        signature="a{sv}",
                        body=[{}],
                    )
                    if attr_body and isinstance(attr_body[0], dict):
                        nvme_attrs = _unwrap_variant(attr_body[0])
                except UDisks2ConnectionError as err:
                    _LOGGER.warning("NVMe SmartGetAttributes failed for %s: %s", obj_path, err)

                disk = parse_nvme_drive(drive_props, nvme_props, nvme_attrs)
                disks[disk.drive_id] = disk

    except UDisks2ConnectionError:
        raise
    except Exception as err:
        raise UDisks2ConnectionError(f"Unexpected error querying UDisks2: {err}") from err
    finally:
        bus.disconnect()

    return disks
