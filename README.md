# Heizomat (Heizocontrol TP20) for Home Assistant

<!-- ha-marketplace:exclude-start -->
[![Validation](https://github.com/MisterShini/ha-heizomat-modbus/actions/workflows/validate.yaml/badge.svg)](https://github.com/MisterShini/ha-heizomat-modbus/actions/workflows/validate.yaml)

**Language:** English | [Deutsch](README.de.md)
<!-- ha-marketplace:exclude-end -->

![Heizomat Icon](custom_components/heizomat_modbus/brand/icon.png)

Local Home Assistant integration for **Heizomat woodchip and biomass boilers** using the **Heizocontrol TP20** controller over Modbus TCP. All telemetry stays on your local network with no cloud dependency and no ongoing fees.

After setup, the integration runs in read-only mode by default. Nothing on your boiler is modified unless you explicitly turn off the write-protection switch.

---

## Features

* **Comprehensive telemetry:** Boiler temperature, active target temperature, boiler output (`%`), operating mode and state, flue gas temperature, return temperatures, residual oxygen (`% O2`), combustion draft (`Pa`), fans, auger feed timings, buffer tank charge level and probes `1-8`, heating circuits `1-3`, domestic hot water (DHW), outside temperatures, and optional solar / particle filter sensors.
* **Plain-text fault & status decoding:** Alarm, fault, door, bunker, sensor, and fan bitfields are decoded into clear messages (for example `Door switch open` or `Fuel bunker empty`) instead of raw numbers.
* **Clean sensor list:** Unconnected temperature probes returning TP20 sentinel values (`399.9 °C`) are hidden automatically on initial setup so they do not pollute your history graphs.
* **Optional boiler target temperature override:** A dedicated safety lock switch lets you enable or lock Modbus writes (`FC 06` on register `00041`, `1-95 °C`, or `0 °C` to hand control back to the boiler's internal program).

---

## Supported Boilers

| Component | Supported | Notes |
| :--- | :--- | :--- |
| **Controller** | Heizomat Heizocontrol TP20 | Official TP20 Modbus specification (`PM-88-020-00044 V02 02/2024`, firmware `HZC-TP20-PLC-HZG-01-2A-02-01-01`). |
| **Direct Ethernet** | Yes (port `502`) | Direct LAN or routed subnet (TP20 factory default IP is `192.168.250.101`). |
| **Heizomat Gateway (IXRouter3)** | Yes (port `2701`) | Detected automatically when port is set to `0` (auto). |
| **Home Assistant** | `2026.3.0` or newer | Tested on Home Assistant Core `2026.12`. |

> **Note for segmented networks (IoT VLANs):** Active LAN auto-discovery only scans local subnets. If your boiler is in a separate VLAN, enter its IP address directly during setup.

---

## Installation

### Home Assistant Marketplace (recommended)

1. Open **Settings > Marketplace** in Home Assistant (or **HACS** on older versions).
2. Search for **Heizomat (Heizocontrol TP20)** and select **Download**.
3. Restart Home Assistant when prompted.

### Custom Repository (fallback)

<!-- ha-marketplace:exclude-start -->
[![Open your Home Assistant instance and open a repository inside the Home Assistant Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=MisterShini&repository=ha-heizomat-modbus&category=integration)
<!-- ha-marketplace:exclude-end -->

If the integration is not yet listed in your Marketplace catalog:

1. Open **Settings > Marketplace** (top-right menu > **Custom repositories**).
2. Add `https://github.com/MisterShini/ha-heizomat-modbus` with category **Integration**.
3. Download **Heizomat (Heizocontrol TP20)** and restart Home Assistant.

### Setup

1. Go to **Settings > Devices & Services > Add integration** and search for **Heizomat (Heizocontrol TP20)**. (If Home Assistant detects the boiler via DHCP on the same subnet, it will appear as a discovered device.)
2. Enter the **IP address** of your boiler and click **Submit**.
   * If the boiler is on the same subnet as Home Assistant, you can leave the IP field empty to scan automatically.
   * Port (`502` direct or `2701` via IXRouter3) and device bus ID (`1`) are detected/set automatically. The default polling interval is `15 seconds` (and can be controlled via Home Assistant's system options or `homeassistant.update_entity`).

<details>
<summary>Advanced settings (rarely needed)</summary>

| Field | Default | Description |
| :--- | :---: | :--- |
| **Network port** | `0` (Auto) | `0` probes both direct Modbus TCP (`502`) and the Heizomat IXRouter3 gateway (`2701`). |
| **Device bus ID (Slave)** | `1` | Internal Modbus unit ID (`1-247`). Keep `1` unless multiple boilers share one converter. |

</details>

---

## Optional Boiler Setpoint Control (Safety Lock)

The device page exposes two control entities:

1. **Switch `Unlock target temperature control`** (default: **OFF**)
   * While **OFF**, the integration is strictly read-only and the target temperature number entity stays locked (`unavailable`) to prevent accidental changes.
   * Turning it **ON** unlocks the target temperature entity immediately without reloading the integration.
2. **Number `Target boiler temperature (0 °C = Auto)`** (`0-95 °C`)
   * **`0 °C`**: Disables the external override so the boiler follows its internal schedule/program again.
   * **`1-95 °C`**: Sets a custom target boiler temperature (clamped by the boiler's configured maximum).

### Boiler Restart Behavior & Priority Rules

* **After a boiler restart or power outage:** The TP20 controller stores external Modbus setpoints in volatile memory and resets register `00041` to `0` on reboot. If you enable **Keep target temperature after a boiler restart** under **Configure** (options), Home Assistant automatically re-applies your last chosen setpoint as long as the unlock switch is **ON**.
* **Hardware priority:** An external `0-10 V` analog control signal or active chimney-sweep mode on the boiler always takes precedence over Home Assistant setpoints.

---

## Entities Overview

* **Boiler & combustion:** Boiler temperature, Active boiler target temperature, Boiler output (`%`), Operating mode, Operating state, Flue gas temperature, Return temperature / Return temperature (mixer), Residual oxygen (`% O2`), Combustion draft (`Pa`), Boiler charging pump (`%`), Fans (`Primary 1/2`, `Secondary 1`, `Exhaust 1/2`), Auger feed run time & pause time (`s`).
* **Buffer, heating circuits & DHW:** Buffer charge level (`%`), Buffer mode & state (`Charging` / `Discharging`), Buffer tank temperatures `1-8`, Outside temperature (current & average), Heating circuit `1-3` flow, Hot water tank (DHW).
* **Solar & particle filter (if connected):** Solar collector, storage, flow, and return temperatures; Particle filter mode, target/actual voltage (`kV`), and current (`mA`).
* **Diagnostics & alarms:** `Fault / Alarm` (`binary_sensor` with `active_messages` list attribute), Boiler door open, Fuel bunker empty, Burner running, Buffer charging, plus *Active errors*, *Active faults*, *Active warnings*, and *Active fan warnings*.

---

## Automation Examples

### 1. Push notification on persistent boiler fault (> 30 minutes)

Avoids alerts while briefly opening the boiler door for cleaning or refilling:

```yaml
alias: "Heizomat: Alert on fault > 30 minutes"
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.heizomat_fault_alarm
    to: "on"
    for: "00:30:00"
  - trigger: numeric_state
    entity_id: sensor.heizomat_boiler_temperature
    below: 50
    for: "00:30:00"
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: "Heizomat Fault (> 30 min)"
      message: >
        Boiler: {{ states('sensor.heizomat_boiler_temperature') }} °C,
        Messages: {{ (state_attr('binary_sensor.heizomat_fault_alarm', 'active_messages') or []) | join(', ') }}.
```

### 2. Alert when the fuel bunker is empty

```yaml
alias: "Heizomat: Bunker empty alert"
mode: single
triggers:
  - trigger: state
    entity_id: binary_sensor.heizomat_fuel_bunker_empty
    to: "on"
    for: "00:05:00"
actions:
  - action: notify.mobile_app_your_phone
    data:
      title: "Heizomat: Refill bunker"
      message: "The fuel bunker has been reporting empty for 5 minutes."
```

---

## Troubleshooting & Removal

* **No boiler found during auto-discovery:** If Home Assistant and the boiler live in separate VLANs/subnets, enter the boiler IP directly and verify firewall rules allow TCP port `502` (or `2701`) from Home Assistant.
* **Some probes are disabled (e.g. buffer 4-8 or circuits 2-3):** Unconnected inputs report `399.9 °C` and are disabled by default during setup. If you add a physical sensor later, simply enable the entity in Home Assistant.
* **Removing the integration:** Go to **Settings > Devices & Services > Heizomat (Heizocontrol TP20)**, open the three-dot menu, and select **Delete**. All entities and the device entry are removed cleanly.

---

<details>
<summary>Technical Appendix (Modbus Details & Tests)</summary>

* **Protocol:** Built-in pure-`asyncio` Modbus TCP client without external `pymodbus` dependency (`FC 03` Read Holding Registers, optional `FC 06` Write Single Register on `00041`).
* **Auto-probing:** Unsupported optional registers (such as `00029` exhaust fan 2 or `00034` on smaller boilers) are detected via Modbus exception `0x02` and skipped on subsequent polls.
* **Device fingerprinting:** During discovery, read-only checks verify `r8-11`, `r40-41`, `r51`, `r211`, and the TP20 gap at `r18` (`EXC 0x02`) so unrelated Modbus devices (such as wallboxes or inverters) are never misidentified.
* **Tests & read-only live verification:**
  ```bash
  python -m unittest discover -s tests -v
  python scripts/verify_live.py --host <HEIZOMAT_IP> --port 502 --slave 1
  ```

</details>
