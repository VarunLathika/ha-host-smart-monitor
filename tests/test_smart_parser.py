"""Unit tests for Host SMART Monitor SMART attribute parser."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import sys

# Load smart_parser directly so tests run without requiring full homeassistant package
_PARSER_PATH = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "host_smart_monitor"
    / "smart_parser.py"
)
_SPEC = importlib.util.spec_from_file_location("smart_parser", _PARSER_PATH)
assert _SPEC is not None and _SPEC.loader is not None
smart_parser = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = smart_parser
_SPEC.loader.exec_module(smart_parser)


def test_parse_intel_dc_s3500_ata_drive() -> None:
    """Verify exact parsing against real UDisks2 payload from Intel SSDSC2BB120G4."""
    drive_props = {
        "Vendor": "",
        "Model": "INTEL SSDSC2BB120G4",
        "Revision": "D2010370",
        "Serial": "PHWL00000000120LGN",
        "WWN": "0x55cd2e4000000001",
        "Id": "INTEL-SSDSC2BB120G4-PHWL00000000120LGN",
        "Size": 120034123776,
        "RotationRate": 0,
    }
    ata_props = {
        "SmartSupported": True,
        "SmartEnabled": True,
        "SmartUpdated": 1798164339,
        "SmartFailing": False,
        "SmartPowerOnSeconds": 70714800,
        "SmartTemperature": 308.15,
        "SmartNumAttributesFailing": 0,
        "SmartNumAttributesFailedInThePast": 0,
        "SmartNumBadSectors": 0,
        "SmartSelftestStatus": "success",
    }
    raw_attrs = [
        (0x05, "reallocated-sector-count", 50, 100, 100, 0, 0, 3, {}),
        (0x09, "power-on-hours", 50, 100, 100, 0, 70714800000, 2, {}),
        (0x0C, "power-cycle-count", 50, 100, 100, 0, 87, 1, {}),
        (0xAA, "available-reserved-space", 51, 100, 100, 10, 100, 6, {}),
        (0xAB, "program-fail-count", 50, 100, 100, 0, 0, 1, {}),
        (0xAC, "erase-fail-count", 50, 100, 100, 0, 0, 1, {}),
        (0xBB, "reported-uncorrect", 50, 100, 100, 0, 0, 3, {}),
        (0xC0, "power-off-retract-count", 50, 100, 100, 0, 36, 1, {}),
        (0xC2, "temperature-celsius-2", 34, 100, 100, 0, 308150, 4, {}),
        (0xC5, "current-pending-sector", 50, 100, 100, 0, 0, 3, {}),
        (0xC7, "udma-crc-error-count", 62, 100, 100, 0, 0, 1, {}),
        (0xE1, "load-cycle-count-2", 50, 100, 100, 0, 223814, 1, {}),
        (0xE8, "endurance-remaining", 51, 100, 100, 10, 100, 6, {}),
        (0xE9, "power-on-seconds-2", 50, 98, 98, 0, 0, 0, {}),
        (0xEA, "uncorrectable-ecc-count", 50, 100, 100, 0, 0, 3, {}),
        (0xF1, "total-lbas-written", 50, 100, 100, 0, 7509951, 7, {}),
        (0xF2, "total-lbas-read", 50, 100, 100, 0, 1808181, 7, {}),
    ]

    disk = smart_parser.parse_ata_drive(drive_props, ata_props, raw_attrs)

    assert disk.manufacturer == "Intel"
    assert disk.model == "INTEL SSDSC2BB120G4"
    assert disk.firmware == "D2010370"
    assert disk.size_gb == 120.0
    assert disk.wear_remaining_pct == 98
    assert disk.available_reserved_space_pct == 100
    assert disk.temperature_c == 35.0
    assert disk.power_on_hours == 19643.0
    assert disk.power_cycles == 87
    assert disk.unsafe_shutdowns == 36
    assert disk.total_written_tb == 7.51
    assert disk.total_read_tb == 1.808
    assert disk.reallocated_sectors == 0
    assert disk.pending_sectors == 0
    assert disk.uncorrectable_errors == 0
    assert disk.crc_errors == 0
    assert disk.is_problem is False
    assert disk.smart_status == "healthy"
    assert disk.problem_reasons == []


def test_parse_failing_ata_drive() -> None:
    """Verify problem detection when reallocated sectors and wearout trigger."""
    drive_props = {
        "Vendor": "",
        "Model": "Samsung SSD 870 EVO 500GB",
        "Revision": "SVT02B6Q",
        "Serial": "S621NJ0R123456",
        "WWN": "",
        "Id": "Samsung-SSD-870-EVO-500GB-S621NJ0R123456",
        "Size": 500107862016,
        "RotationRate": 0,
    }
    ata_props = {
        "SmartSupported": True,
        "SmartEnabled": True,
        "SmartUpdated": 1798164339,
        "SmartFailing": False,
        "SmartPowerOnSeconds": 3600000,
        "SmartTemperature": 315.15,
        "SmartNumAttributesFailing": 0,
        "SmartNumAttributesFailedInThePast": 0,
        "SmartNumBadSectors": 2,
        "SmartSelftestStatus": "success",
    }
    raw_attrs = [
        (0x05, "reallocated-sector-count", 50, 99, 99, 10, 2, 3, {}),
        (0xB1, "wear-leveling-count", 50, 8, 8, 0, 920, 1, {}),
        (0xC7, "udma-crc-error-count", 62, 100, 100, 0, 1, 1, {}),
    ]

    disk = smart_parser.parse_ata_drive(drive_props, ata_props, raw_attrs)

    assert disk.manufacturer == "Samsung"
    assert disk.wear_remaining_pct == 8
    assert disk.temperature_c == 42.0
    assert disk.is_problem is True
    assert disk.smart_status == "problem"
    assert len(disk.problem_reasons) >= 3


def test_parse_nvme_drive() -> None:
    """Verify NVMe SMART health parsing."""
    drive_props = {
        "Vendor": "",
        "Model": "WD_BLACK SN850X 1000GB",
        "Revision": "624361WD",
        "Serial": "234512800001",
        "WWN": "",
        "Id": "WD_BLACK-SN850X-1000GB-234512800001",
        "Size": 1000204886016,
        "RotationRate": 0,
    }
    nvme_props = {
        "SmartUpdated": 1798164339,
        "SmartCriticalWarning": [],
        "SmartTemperature": 313.15,
        "SmartPowerOnHours": 4200,
        "SmartSelftestStatus": "success",
    }
    smart_attrs = {
        "avail_spare": 100,
        "spare_thresh": 10,
        "percent_used": 4,
        "data_units_written": 25_000_000,  # 25M * 512,000 = 12.8 TB
        "data_units_read": 10_000_000,     # 10M * 512,000 = 5.12 TB
        "power_on_hours": 4200,
        "power_cycles": 45,
        "unsafe_shutdowns": 3,
        "media_errors": 0,
        "critical_warning": 0,
    }

    disk = smart_parser.parse_nvme_drive(drive_props, nvme_props, smart_attrs)

    assert disk.drive_type == "nvme"
    assert disk.manufacturer == "Western Digital"
    assert disk.wear_remaining_pct == 96
    assert disk.available_reserved_space_pct == 100
    assert disk.temperature_c == 40.0
    assert disk.total_written_tb == 12.8
    assert disk.total_read_tb == 5.12
    assert disk.power_on_hours == 4200.0
    assert disk.is_problem is False
    assert disk.smart_status == "healthy"
