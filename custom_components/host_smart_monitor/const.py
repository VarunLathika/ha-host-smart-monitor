"""Constants for the Host SMART Monitor integration."""

from __future__ import annotations

DOMAIN = "host_smart_monitor"
NAME = "Host SMART Monitor"

CONF_SCAN_INTERVAL = "scan_interval"
CONF_TRIGGER_SMART_UPDATE = "trigger_smart_update"

DEFAULT_SCAN_INTERVAL = 3600  # 1 hour
MIN_SCAN_INTERVAL = 300       # 5 minutes
MAX_SCAN_INTERVAL = 86400     # 24 hours
DEFAULT_TRIGGER_SMART_UPDATE = False

UDISKS2_SERVICE = "org.freedesktop.UDisks2"
UDISKS2_ROOT_PATH = "/org/freedesktop/UDisks2"
UDISKS2_DRIVE_IFACE = "org.freedesktop.UDisks2.Drive"
UDISKS2_ATA_IFACE = "org.freedesktop.UDisks2.Drive.Ata"
UDISKS2_NVME_IFACE = "org.freedesktop.UDisks2.NVMe.Controller"
DBUS_OBJECT_MANAGER_IFACE = "org.freedesktop.DBus.ObjectManager"

DEFAULT_SYSTEM_BUS_SOCKET = "/run/dbus/system_bus_socket"

PLATFORMS: list[str] = ["sensor", "binary_sensor"]
