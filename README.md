# Host SMART Monitor

A lightweight, zero-SSH Home Assistant custom integration that monitors the SMART health of local physical drives (**SATA/ATA** and **NVMe**) directly through the host's **UDisks2** service over D-Bus (`/run/dbus/system_bus_socket`).

Built specifically for **Home Assistant OS (HAOS)** and Supervised Linux hosts where built-in `disk_life_time` sensors do not report SATA SSD SMART wearout, temperature, or TBW.

## Features

- **Zero SSH & zero privileged add-ons**: Reads SMART telemetry natively via `org.freedesktop.UDisks2` over D-Bus using `dbus-fast` (already bundled with Home Assistant Core).
- **Automatic drive discovery**: Creates a native Home Assistant **Device** per physical drive (manufacturer, model, serial number, firmware version).
- **Supports SATA/ATA & NVMe drives**: Decodes multi-vendor SSD wearout indicators (Intel, Samsung, Crucial/Micron, Kingston, WD/SanDisk, NVMe health logs) and standard SMART counters.
- **UI Config Flow & Options Flow**: Configure polling interval (5 min to 24 hr) directly in the Home Assistant UI—no YAML required.
- **Built-in Diagnostics**: Download redacted SMART attribute dumps straight from the integration page.

## Entities Created per Drive

| Entity | Type | Description |
| :--- | :--- | :--- |
| **Wear remaining** | `sensor` (`%`) | SSD media wearout / life remaining (`0xE9` / `0xB1` / `0xE7` / `0xCA` / NVMe `100 - percent_used`) |
| **Temperature** | `sensor` (`°C`) | Drive temperature |
| **Total written** | `sensor` (`TB`) | Lifetime host writes (compatible with Utility Meter for daily GB/day tracking) |
| **Total read** | `sensor` (`TB`, diagnostic) | Lifetime host reads |
| **Power-on hours** | `sensor` (`h`, diagnostic) | Total drive power-on hours |
| **Available reserved space** | `sensor` (`%`, diagnostic) | Spare NAND blocks remaining |
| **Power cycles** | `sensor` (diagnostic) | Total drive power cycles |
| **Unsafe shutdowns** | `sensor` (diagnostic) | Unexpected / unsafe power-off count |
| **Reallocated / Pending / Uncorrectable / CRC errors** | `sensor` (diagnostic) | Critical media and bus error counters |
| **SMART status** | `sensor` (`healthy` / `problem`) | Overall drive status |
| **Health problem** | `binary_sensor` (`problem`) | Turns `on` if SMART fails, any error counter is `> 0`, wear `<= 10%`, or spare space `<= 20%`, with `problem_reasons` in attributes |

## Installation

### Via HACS (Custom Repository)
1. Open **HACS → Integrations → ⋮ → Custom repositories**.
2. Add this repository URL with category **Integration**.
3. Install **Host SMART Monitor** and restart Home Assistant.
4. Go to **Settings → Devices & Services → Add Integration** and search for **Host SMART Monitor**.

### Manual Installation
1. Copy `custom_components/host_smart_monitor` into your Home Assistant `/config/custom_components/` directory.
2. Restart Home Assistant.
3. Add **Host SMART Monitor** from **Settings → Devices & Services → Add Integration**.

## Configuration Options

Both options can be set during initial setup or changed later under **Settings → Devices & Services → Host SMART Monitor → Configure**:

- **Polling interval (seconds)** *(default: `3600` / 1 hour; range: `300`–`86400`)*: How often Home Assistant reads SMART telemetry from UDisks2.
- **Actively trigger UDisks2 SMART refresh on each poll** *(default: `Off`)*: Controls whether the integration calls `UDisks2.SmartUpdate()` before reading `SmartGetAttributes()`.

### When to Enable or Disable Active SMART Refresh

On Home Assistant OS and standard Linux systems, the host `udisksd` daemon **already refreshes SMART attributes automatically in the background** (typically every ~10 minutes), so reading cached attributes is usually fresh enough without issuing extra commands to the drive.

| Storage Type / Setup | Recommended Setting | Why |
| :--- | :--- | :--- |
| **Internal SATA SSD / NVMe on HAOS** *(default boot/data disk)* | **Disabled (Default)** — or **Enabled** for live temp/TBW | UDisks2 already refreshes SMART automatically every ~10 minutes. Enable only if you want guaranteed up-to-the-second temperature or write counters on every poll (no spin-up penalty on SSDs). |
| **Secondary Spinning SATA HDD** | **Disabled (Default)** | Issuing `SmartUpdate` can prevent idle HDDs from staying spun down, increasing noise, heat, and mechanical wear. |
| **USB-SATA Enclosures / External USB Drives** | **Disabled (Default)** | Many USB-to-SATA bridge chips ignore the `nowakeup` flag and wake sleeping drives or log transient I/O errors when actively queried. |
| **Supervised / Custom Linux with strict Polkit** | **Disabled (Default)** | `SmartGetAttributes` is a read-only D-Bus call, whereas `SmartUpdate` requires active D-Bus/Polkit authorization and may be denied to containerized callers (failures are safely ignored, but keeping it off avoids unnecessary calls). |
| **Short-interval thermal / write-rate troubleshooting** *(SSD/NVMe)* | **Enabled** | Useful when polling every 5–10 minutes to catch rapid temperature spikes or high write rates in real time. |

## Example Failure Alert Automation

```yaml
alias: Alert on HA SSD Health Problem
trigger:
  - trigger: state
    entity_id: binary_sensor.host_ssd_intel_ssdsc2bb120g4_health_problem
    to: "on"
action:
  - action: notify.notify
    data:
      title: "Home Assistant SSD Health Alert"
      message: >-
        Drive reported a SMART problem:
        {{ state_attr('binary_sensor.host_ssd_intel_ssdsc2bb120g4_health_problem', 'problem_reasons') | join(', ') }}
```

## License

MIT License — see [LICENSE](LICENSE).
