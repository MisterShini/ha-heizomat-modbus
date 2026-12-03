"""Diagnostics support for Heizomat Heizocontrol TP20 (Modbus)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant

from . import HeizomatConfigEntry

TO_REDACT = {CONF_HOST}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: HeizomatConfigEntry
) -> dict[str, Any]:
    """Return diagnostics for a Heizomat TP20 config entry."""
    coordinator = entry.runtime_data
    data = coordinator.data

    return {
        "entry": {
            "entry_id": entry.entry_id,
            "title": entry.title,
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "modbus": {
            "active_blocks": coordinator.client.active_blocks,
            "unsupported_registers": sorted(coordinator.client.unsupported_registers),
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
