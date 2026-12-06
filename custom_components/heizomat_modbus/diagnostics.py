"""Diagnostics support for Heizomat Heizocontrol TP20 (Modbus)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST, CONF_PORT
from homeassistant.core import HomeAssistant

from . import HeizomatConfigEntry
from .const import IXROUTER_PORT, TEMP_SENTINEL_DEC1
from .decoder import decode_numeric

TO_REDACT = {CONF_HOST}


def _connected(raw: dict[int, int], reg: int) -> bool:
    return reg in raw and raw[reg] != TEMP_SENTINEL_DEC1


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: HeizomatConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a Heizomat TP20 config entry."""
    coordinator = entry.runtime_data
    data = coordinator.data
    host = entry.data.get(CONF_HOST)
    title = entry.title
    if isinstance(host, str) and host:
        title = title.replace(host, "**REDACTED**")

    return {
        "entry": {
            "entry_id": entry.entry_id,
            "title": title,
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
            "write_enabled": coordinator.write_enabled,
        },
        "modbus": {
            "via_gateway": entry.data.get(CONF_PORT) == IXROUTER_PORT,
            "active_blocks": coordinator.client.active_blocks,
            "unsupported_registers": sorted(coordinator.client.unsupported_registers),
        },
        "detected_modules": {
            "buffer_sensor_count": data.buffer_sensor_count,
            "heating_circuits": [
                idx for idx, reg in enumerate((72, 73, 74), 1) if _connected(data.raw, reg)
            ],
            "dhw_connected": _connected(data.raw, 78),
            "outside_sensor_connected": _connected(data.raw, 70),
            "solar_connected": any(_connected(data.raw, r) for r in (81, 82, 83, 84)),
            "particle_separator_active": (
                decode_numeric(data.raw.get(100), scale=1.0) == 1
                or (data.raw.get(102, 0) > 0)
            ),
        },
        "snapshot": {
            "raw_registers": {str(k): v for k, v in sorted(data.raw.items())},
            "errors": data.errors,
            "faults": data.faults,
            "warnings": data.warnings,
            "ack_warnings": data.ack_warnings,
            "fan_warnings": data.fan_warnings,
            "all_active_messages": data.all_active_messages,
            "active_alarm_registers": data.active_alarm_registers,
        },
    }
