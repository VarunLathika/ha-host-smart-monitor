"""SMART attribute parsing and normalization for ATA and NVMe drives via UDisks2."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

# UDisks2 / libatasmart pretty_unit constants
UNIT_NONE = 0
UNIT_DIMENSIONLESS = 1
UNIT_MSECONDS = 2
UNIT_SECTORS = 3
UNIT_MKELVIN = 4
UNIT_PERCENT = 6
UNIT_MB = 7

# Standard & vendor ATA SMART attribute IDs
ATTR_REALLOCATED_SECTORS = 0x05      # 5
ATTR_POWER_ON_HOURS = 0x09           # 9
ATTR_POWER_CYCLES = 0x0C             # 12
ATTR_AVAILABLE_RESERVED = 0xAA       # 170 (Intel/Micron)
ATTR_PROGRAM_FAIL = 0xAB             # 171
ATTR_ERASE_FAIL = 0xAC               # 172
ATTR_WEAR_LEVELING = 0xB1            # 177 (Samsung)
ATTR_RUNTIME_BAD_BLOCK = 0xB7        # 183
ATTR_END_TO_END_ERROR = 0xB8         # 184
ATTR_REPORTED_UNCORRECT = 0xBB       # 187
ATTR_AIRFLOW_TEMP = 0xBE             # 190
ATTR_UNSAFE_SHUTDOWNS = 0xC0         # 192
ATTR_TEMPERATURE = 0xC2              # 194
ATTR_PENDING_SECTORS = 0xC5          # 197
ATTR_OFFLINE_UNCORRECT = 0xC6        # 198
ATTR_UDMA_CRC_ERROR = 0xC7           # 199
ATTR_PERCENT_LIFETIME_USED = 0xCA    # 202 (Crucial/Micron)
ATTR_HOST_WRITES_32MIB = 0xE1        # 225 (Intel)
ATTR_SSD_LIFE_LEFT = 0xE7            # 231 (Kingston/WD/SandForce)
ATTR_ENDURANCE_REMAINING = 0xE8      # 232 (Intel Available Reserved / generic)
ATTR_MEDIA_WEAROUT = 0xE9            # 233 (Intel/Micron/WD Media Wearout)
ATTR_UNCORRECTABLE_ECC = 0xEA        # 234 (Intel/generic)
ATTR_TOTAL_WRITTEN = 0xF1            # 241
ATTR_TOTAL_READ = 0xF2               # 242


@dataclass
class AtaSmartAttribute:
    """Single ATA SMART attribute row from UDisks2 SmartGetAttributes."""

    attr_id: int
    name: str
    flags: int
    value: int
    worst: int
    threshold: int
    pretty: int
    pretty_unit: int


@dataclass
class DiskSmartData:
    """Normalized health and SMART telemetry for a physical disk."""

    drive_id: str
    drive_type: str  # "ata" or "nvme"
    model: str
    manufacturer: str
    serial: str
    firmware: str
    wwn: str
    size_bytes: int
    rotation_rate: int
    smart_supported: bool
    smart_enabled: bool
    smart_failing: bool
    smart_updated: datetime | None
    selftest_status: str | None
    num_attributes_failing: int
    num_attributes_failed_past: int
    num_bad_sectors: int
    wear_remaining_pct: int | None = None
    available_reserved_space_pct: int | None = None
    temperature_c: float | None = None
    power_on_hours: float | None = None
    power_cycles: int | None = None
    unsafe_shutdowns: int | None = None
    total_written_tb: float | None = None
    total_read_tb: float | None = None
    reallocated_sectors: int | None = None
    pending_sectors: int | None = None
    uncorrectable_errors: int | None = None
    crc_errors: int | None = None
    program_fail_count: int | None = None
    erase_fail_count: int | None = None
    problem_reasons: list[str] = field(default_factory=list)
    raw_attributes: dict[str, Any] = field(default_factory=dict)

    @property
    def is_problem(self) -> bool:
        """Return True if any health failure or critical error counter is active."""
        return len(self.problem_reasons) > 0

    @property
    def smart_status(self) -> str:
        """Return simplified overall health status string."""
        if self.smart_failing or self.is_problem:
            return "problem"
        return "healthy"

    @property
    def size_gb(self) -> float:
        """Return decimal capacity in GB."""
        return round(self.size_bytes / 1_000_000_000, 1)


def _infer_manufacturer(vendor: str, model: str) -> str:
    """Infer drive manufacturer from vendor field or model prefix."""
    cleaned_vendor = (vendor or "").strip()
    if cleaned_vendor:
        return cleaned_vendor

    upper = (model or "").strip().upper()
    known_prefixes = [
        ("INTEL", "Intel"),
        ("SAMSUNG", "Samsung"),
        ("KINGSTON", "Kingston"),
        ("CRUCIAL", "Crucial"),
        ("MICRON", "Micron"),
        ("CT", "Crucial"),
        ("WD", "Western Digital"),
        ("WDC", "Western Digital"),
        ("SANDISK", "SanDisk"),
        ("SEAGATE", "Seagate"),
        ("ST", "Seagate"),
        ("TOSHIBA", "Toshiba"),
        ("KIOXIA", "Kioxia"),
        ("SK HYNIX", "SK hynix"),
        ("HYNIX", "SK hynix"),
        ("SABRENT", "Sabrent"),
        ("CORSAIR", "Corsair"),
        ("LEXAR", "Lexar"),
        ("ADATA", "ADATA"),
        ("TRANSCEND", "Transcend"),
        ("HGST", "HGST"),
    ]
    for prefix, name in known_prefixes:
        if upper.startswith(prefix):
            return name
    return "Generic"


def _kelvin_to_celsius(kelvin: float | int | None) -> float | None:
    """Convert UDisks2 Kelvin temperature to rounded Celsius."""
    if kelvin is None or kelvin <= 0:
        return None
    temp_c = float(kelvin) - 273.15
    if temp_c < -40 or temp_c > 150:
        return None
    return round(temp_c, 1)


def _epoch_to_utc(epoch: int | float | None) -> datetime | None:
    """Convert Unix epoch seconds to timezone-aware UTC datetime."""
    if not epoch or epoch <= 0:
        return None
    return datetime.fromtimestamp(int(epoch), tz=timezone.utc)


def _decode_data_tb(attr: AtaSmartAttribute, *, is_intel: bool) -> float | None:
    """Decode ATA LBA/host write/read attribute into decimal terabytes (TB)."""
    if attr.pretty < 0:
        return None
    if attr.pretty_unit == UNIT_MB:
        # UDisks2 libatasmart already converts to decimal MB (10^6 bytes)
        return round(attr.pretty / 1_000_000, 3)
    if attr.pretty_unit == UNIT_SECTORS:
        # 512-byte sectors -> decimal TB
        return round((attr.pretty * 512) / 1_000_000_000_000, 3)
    if is_intel and attr.attr_id in (ATTR_HOST_WRITES_32MIB, ATTR_TOTAL_WRITTEN, ATTR_TOTAL_READ):
        # Intel DC SSDs count in 32 MiB units when raw/dimensionless
        return round((attr.pretty * 32 * 1024 * 1024) / 1_000_000_000_000, 3)
    return None


def _compute_problem_reasons(disk: DiskSmartData, nvme_critical_warning: int = 0) -> list[str]:
    """Evaluate SMART metrics and return human-readable warning/failure reasons."""
    reasons: list[str] = []
    if disk.smart_failing:
        reasons.append("SMART overall health status is failing")
    if disk.num_attributes_failing > 0:
        reasons.append(f"{disk.num_attributes_failing} SMART attribute(s) currently failing")
    if disk.num_bad_sectors > 0:
        reasons.append(f"{disk.num_bad_sectors} bad sector(s) reported")
    if disk.reallocated_sectors and disk.reallocated_sectors > 0:
        reasons.append(f"{disk.reallocated_sectors} reallocated sector(s)")
    if disk.pending_sectors and disk.pending_sectors > 0:
        reasons.append(f"{disk.pending_sectors} pending sector(s)")
    if disk.uncorrectable_errors and disk.uncorrectable_errors > 0:
        reasons.append(f"{disk.uncorrectable_errors} uncorrectable error(s)")
    if disk.crc_errors and disk.crc_errors > 0:
        reasons.append(f"{disk.crc_errors} UDMA CRC error(s)")
    if disk.program_fail_count and disk.program_fail_count > 0:
        reasons.append(f"{disk.program_fail_count} NAND program failure(s)")
    if disk.erase_fail_count and disk.erase_fail_count > 0:
        reasons.append(f"{disk.erase_fail_count} NAND erase failure(s)")
    if disk.wear_remaining_pct is not None and disk.wear_remaining_pct <= 10:
        reasons.append(f"SSD wear remaining is critically low ({disk.wear_remaining_pct}%)")
    if disk.available_reserved_space_pct is not None and disk.available_reserved_space_pct <= 20:
        reasons.append(f"Available spare space is low ({disk.available_reserved_space_pct}%)")
    if nvme_critical_warning != 0:
        reasons.append(f"NVMe critical warning bitmask: 0x{nvme_critical_warning:02x}")
    return reasons


def parse_ata_drive(
    drive_props: dict[str, Any],
    ata_props: dict[str, Any],
    raw_attr_tuples: list[tuple[Any, ...]],
) -> DiskSmartData:
    """Build DiskSmartData from UDisks2 Drive, Drive.Ata, and SmartGetAttributes."""
    model = str(drive_props.get("Model") or "").strip()
    vendor = str(drive_props.get("Vendor") or "").strip()
    serial = str(drive_props.get("Serial") or "").strip()
    firmware = str(drive_props.get("Revision") or "").strip()
    wwn = str(drive_props.get("WWN") or "").strip()
    drive_id = str(drive_props.get("Id") or f"{model}_{serial}").strip()
    size_bytes = int(drive_props.get("Size") or 0)
    rotation_rate = int(drive_props.get("RotationRate") or 0)

    manufacturer = _infer_manufacturer(vendor, model)
    is_intel = "INTEL" in model.upper()

    attrs: dict[int, AtaSmartAttribute] = {}
    raw_summary: dict[str, Any] = {}
    for row in raw_attr_tuples:
        if len(row) < 8:
            continue
        attr = AtaSmartAttribute(
            attr_id=int(row[0]),
            name=str(row[1]),
            flags=int(row[2]),
            value=int(row[3]),
            worst=int(row[4]),
            threshold=int(row[5]),
            pretty=int(row[6]),
            pretty_unit=int(row[7]),
        )
        attrs[attr.attr_id] = attr
        raw_summary[f"0x{attr.attr_id:02x}"] = {
            "id": attr.attr_id,
            "name": attr.name,
            "value": attr.value,
            "worst": attr.worst,
            "threshold": attr.threshold,
            "pretty": attr.pretty,
            "pretty_unit": attr.pretty_unit,
        }

    # Temperature: prefer UDisks2 SmartTemperature, fallback to 0xC2 / 0xBE
    temp_c = _kelvin_to_celsius(ata_props.get("SmartTemperature"))
    if temp_c is None:
        for attr_id in (ATTR_TEMPERATURE, ATTR_AIRFLOW_TEMP):
            if attr_id in attrs and attrs[attr_id].pretty_unit == UNIT_MKELVIN:
                temp_c = _kelvin_to_celsius(attrs[attr_id].pretty / 1000.0)
                if temp_c is not None:
                    break

    # Power-on hours: prefer UDisks2 SmartPowerOnSeconds
    poh_seconds = ata_props.get("SmartPowerOnSeconds")
    power_on_hours: float | None = None
    if poh_seconds is not None and int(poh_seconds) > 0:
        power_on_hours = round(int(poh_seconds) / 3600.0, 1)
    elif ATTR_POWER_ON_HOURS in attrs:
        poh_attr = attrs[ATTR_POWER_ON_HOURS]
        if poh_attr.pretty_unit == UNIT_MSECONDS:
            power_on_hours = round(poh_attr.pretty / 3_600_000.0, 1)
        elif poh_attr.pretty >= 0:
            power_on_hours = float(poh_attr.pretty)

    # Wear remaining (%) — priority order across SSD vendors
    wear_remaining: int | None = None
    for wear_attr_id in (
        ATTR_MEDIA_WEAROUT,         # 0xE9 (Intel, Micron, WD, Kingston)
        ATTR_WEAR_LEVELING,         # 0xB1 (Samsung)
        ATTR_SSD_LIFE_LEFT,         # 0xE7 (SandForce, Kingston, WD)
        ATTR_PERCENT_LIFETIME_USED, # 0xCA (Crucial/Micron)
    ):
        if wear_attr_id in attrs:
            val = attrs[wear_attr_id].value
            if 0 <= val <= 100:
                wear_remaining = val
                break

    # Available reserved/spare space (%)
    reserved_space: int | None = None
    for spare_attr_id in (ATTR_AVAILABLE_RESERVED, ATTR_ENDURANCE_REMAINING):
        if spare_attr_id in attrs:
            val = attrs[spare_attr_id].value
            if 0 <= val <= 100:
                reserved_space = val
                break

    # Fallback: if no dedicated wear attribute exists but 0xE8 does on an SSD
    if wear_remaining is None and rotation_rate == 0 and ATTR_ENDURANCE_REMAINING in attrs:
        val = attrs[ATTR_ENDURANCE_REMAINING].value
        if 0 <= val <= 100:
            wear_remaining = val

    # Total written / read (TB)
    total_written_tb: float | None = None
    if is_intel and ATTR_HOST_WRITES_32MIB in attrs:
        total_written_tb = _decode_data_tb(attrs[ATTR_HOST_WRITES_32MIB], is_intel=True)
    if total_written_tb is None and ATTR_TOTAL_WRITTEN in attrs:
        total_written_tb = _decode_data_tb(attrs[ATTR_TOTAL_WRITTEN], is_intel=is_intel)

    total_read_tb: float | None = None
    if ATTR_TOTAL_READ in attrs:
        total_read_tb = _decode_data_tb(attrs[ATTR_TOTAL_READ], is_intel=is_intel)

    # Error & lifecycle counters
    reallocated = attrs[ATTR_REALLOCATED_SECTORS].pretty if ATTR_REALLOCATED_SECTORS in attrs else None
    pending = attrs[ATTR_PENDING_SECTORS].pretty if ATTR_PENDING_SECTORS in attrs else None
    crc_errors = attrs[ATTR_UDMA_CRC_ERROR].pretty if ATTR_UDMA_CRC_ERROR in attrs else None
    program_fails = attrs[ATTR_PROGRAM_FAIL].pretty if ATTR_PROGRAM_FAIL in attrs else None
    erase_fails = attrs[ATTR_ERASE_FAIL].pretty if ATTR_ERASE_FAIL in attrs else None
    power_cycles = attrs[ATTR_POWER_CYCLES].pretty if ATTR_POWER_CYCLES in attrs else None
    unsafe_shutdowns = attrs[ATTR_UNSAFE_SHUTDOWNS].pretty if ATTR_UNSAFE_SHUTDOWNS in attrs else None

    uncorrectable_parts = [
        attrs[aid].pretty
        for aid in (ATTR_REPORTED_UNCORRECT, ATTR_OFFLINE_UNCORRECT, ATTR_UNCORRECTABLE_ECC)
        if aid in attrs
    ]
    uncorrectable = sum(uncorrectable_parts) if uncorrectable_parts else None

    bad_sectors_raw = int(ata_props.get("SmartNumBadSectors") or 0)
    num_bad_sectors = max(0, bad_sectors_raw)

    selftest_raw = str(ata_props.get("SmartSelftestStatus") or "").strip()

    disk = DiskSmartData(
        drive_id=drive_id,
        drive_type="ata",
        model=model or drive_id,
        manufacturer=manufacturer,
        serial=serial,
        firmware=firmware,
        wwn=wwn,
        size_bytes=size_bytes,
        rotation_rate=rotation_rate,
        smart_supported=bool(ata_props.get("SmartSupported", False)),
        smart_enabled=bool(ata_props.get("SmartEnabled", False)),
        smart_failing=bool(ata_props.get("SmartFailing", False)),
        smart_updated=_epoch_to_utc(ata_props.get("SmartUpdated")),
        selftest_status=selftest_raw or None,
        num_attributes_failing=max(0, int(ata_props.get("SmartNumAttributesFailing") or 0)),
        num_attributes_failed_past=max(0, int(ata_props.get("SmartNumAttributesFailedInThePast") or 0)),
        num_bad_sectors=num_bad_sectors,
        wear_remaining_pct=wear_remaining,
        available_reserved_space_pct=reserved_space,
        temperature_c=temp_c,
        power_on_hours=power_on_hours,
        power_cycles=power_cycles,
        unsafe_shutdowns=unsafe_shutdowns,
        total_written_tb=total_written_tb,
        total_read_tb=total_read_tb,
        reallocated_sectors=reallocated,
        pending_sectors=pending,
        uncorrectable_errors=uncorrectable,
        crc_errors=crc_errors,
        program_fail_count=program_fails,
        erase_fail_count=erase_fails,
        raw_attributes=raw_summary,
    )
    disk.problem_reasons = _compute_problem_reasons(disk)
    return disk


def parse_nvme_drive(
    drive_props: dict[str, Any],
    nvme_props: dict[str, Any],
    smart_attrs: dict[str, Any],
) -> DiskSmartData:
    """Build DiskSmartData from UDisks2 Drive and NVMe.Controller SMART data."""
    model = str(drive_props.get("Model") or "").strip()
    vendor = str(drive_props.get("Vendor") or "").strip()
    serial = str(drive_props.get("Serial") or "").strip()
    firmware = str(drive_props.get("Revision") or "").strip()
    wwn = str(drive_props.get("WWN") or "").strip()
    drive_id = str(drive_props.get("Id") or f"{model}_{serial}").strip()
    size_bytes = int(drive_props.get("Size") or 0)
    manufacturer = _infer_manufacturer(vendor, model)

    temp_c = _kelvin_to_celsius(nvme_props.get("SmartTemperature"))
    if temp_c is None and "temperature" in smart_attrs:
        temp_c = _kelvin_to_celsius(smart_attrs.get("temperature"))

    percent_used = smart_attrs.get("percent_used")
    wear_remaining: int | None = None
    if percent_used is not None:
        wear_remaining = max(0, min(100, 100 - int(percent_used)))

    avail_spare = smart_attrs.get("avail_spare")
    reserved_space = max(0, min(100, int(avail_spare))) if avail_spare is not None else None

    # NVMe data units are in 1000 * 512 bytes = 512,000 bytes
    du_written = smart_attrs.get("data_units_written")
    total_written_tb = round((int(du_written) * 512_000) / 1_000_000_000_000, 3) if du_written is not None else None

    du_read = smart_attrs.get("data_units_read")
    total_read_tb = round((int(du_read) * 512_000) / 1_000_000_000_000, 3) if du_read is not None else None

    poh_raw = smart_attrs.get("power_on_hours", nvme_props.get("SmartPowerOnHours"))
    power_on_hours = float(poh_raw) if poh_raw is not None else None

    power_cycles = int(smart_attrs["power_cycles"]) if "power_cycles" in smart_attrs else None
    unsafe_shutdowns = int(smart_attrs["unsafe_shutdowns"]) if "unsafe_shutdowns" in smart_attrs else None
    media_errors = int(smart_attrs["media_errors"]) if "media_errors" in smart_attrs else None

    critical_warning = int(smart_attrs.get("critical_warning", 0) or 0)
    crit_list = nvme_props.get("SmartCriticalWarning") or []
    is_failing = critical_warning != 0 or len(crit_list) > 0

    selftest_raw = str(nvme_props.get("SmartSelftestStatus") or "").strip()

    disk = DiskSmartData(
        drive_id=drive_id,
        drive_type="nvme",
        model=model or drive_id,
        manufacturer=manufacturer,
        serial=serial,
        firmware=firmware,
        wwn=wwn,
        size_bytes=size_bytes,
        rotation_rate=0,
        smart_supported=True,
        smart_enabled=True,
        smart_failing=is_failing,
        smart_updated=_epoch_to_utc(nvme_props.get("SmartUpdated")),
        selftest_status=selftest_raw or None,
        num_attributes_failing=1 if is_failing else 0,
        num_attributes_failed_past=0,
        num_bad_sectors=media_errors or 0,
        wear_remaining_pct=wear_remaining,
        available_reserved_space_pct=reserved_space,
        temperature_c=temp_c,
        power_on_hours=power_on_hours,
        power_cycles=power_cycles,
        unsafe_shutdowns=unsafe_shutdowns,
        total_written_tb=total_written_tb,
        total_read_tb=total_read_tb,
        uncorrectable_errors=media_errors,
        raw_attributes={k: v for k, v in smart_attrs.items() if isinstance(v, (int, float, str, bool))},
    )
    disk.problem_reasons = _compute_problem_reasons(disk, nvme_critical_warning=critical_warning)
    return disk
