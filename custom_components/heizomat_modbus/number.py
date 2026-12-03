"""Optional number platform for Heizomat TP20 Modbus setpoint override (FC 06)."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HeizomatConfigEntry
from .const import (
    CONF_ENABLE_WRITE,
    MAX_BOILER_SETPOINT,
    MIN_BOILER_SETPOINT,
    REG_WRITE_BOILER_SETPOINT,
)
from .entity import HeizomatEntity

BOILER_SETPOINT_DESCRIPTION = NumberEntityDescription(
    key="boiler_setpoint_override",
    translation_key="boiler_setpoint_override",
    device_class=NumberDeviceClass.TEMPERATURE,
    native_unit_of_measurement=UnitOfTemperature.CELSIUS,
    native_min_value=float(MIN_BOILER_SETPOINT),
    native_max_value=float(MAX_BOILER_SETPOINT),
    native_step=1.0,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeizomatConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up optional writeable boiler setpoint entity if enabled in options."""
    if not entry.options.get(CONF_ENABLE_WRITE, False):
        return
    coordinator = entry.runtime_data
    if REG_WRITE_BOILER_SETPOINT in coordinator.data.unsupported_registers:
        return
    async_add_entities([HeizomatBoilerSetpointNumber(coordinator, entry)])


class HeizomatBoilerSetpointNumber(HeizomatEntity, NumberEntity):
    """Volatile boiler target temperature override via Modbus FC 06 (register 00041)."""

    entity_description = BOILER_SETPOINT_DESCRIPTION
    _attr_mode = NumberMode.BOX

    def __init__(self, coordinator, entry: HeizomatConfigEntry) -> None:
        super().__init__(coordinator, entry, BOILER_SETPOINT_DESCRIPTION.key)

    @property
    def native_value(self) -> float | None:
        if self.coordinator.data is None:
            return None
        raw_val = self.coordinator.data.raw.get(REG_WRITE_BOILER_SETPOINT)
        return float(raw_val) if raw_val is not None else None

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_set_boiler_setpoint(int(round(value)))
