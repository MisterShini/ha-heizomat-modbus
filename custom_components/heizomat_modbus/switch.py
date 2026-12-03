"""Switch platform to toggle write access to Heizomat boiler setpoint (register 00041)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import HeizomatConfigEntry
from .const import REG_WRITE_BOILER_SETPOINT
from .entity import HeizomatEntity

PARALLEL_UPDATES = 0

WRITE_ENABLE_DESCRIPTION = SwitchEntityDescription(
    key="boiler_setpoint_write_enable",
    translation_key="boiler_setpoint_write_enable",
    entity_category=EntityCategory.CONFIG,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HeizomatConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Heizomat write-enable switch entity."""
    coordinator = entry.runtime_data
    if REG_WRITE_BOILER_SETPOINT in coordinator.data.unsupported_registers:
        return
    async_add_entities([HeizomatWriteEnableSwitch(coordinator, entry)])


class HeizomatWriteEnableSwitch(HeizomatEntity, SwitchEntity, RestoreEntity):
    """Switch enabling or locking Modbus FC 06 writes to boiler setpoint (register 00041)."""

    entity_description = WRITE_ENABLE_DESCRIPTION

    def __init__(self, coordinator, entry: HeizomatConfigEntry) -> None:
        super().__init__(coordinator, entry, WRITE_ENABLE_DESCRIPTION.key)

    async def async_added_to_hass(self) -> None:
        """Restore persisted lock/unlock state across Home Assistant restarts."""
        await super().async_added_to_hass()
        last_state = await self.async_get_last_state()
        if last_state is not None:
            self.coordinator.set_write_enabled(last_state.state == "on")

    @property
    def is_on(self) -> bool:
        return self.coordinator.write_enabled

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if self.is_on:
            return {
                "mode": "unlocked",
                "hint": "0 °C = Automatik der Heizung, 1-95 °C = eigene Zieltemperatur",
            }
        return {
            "mode": "read_only",
            "hint": "Schreibschutz aktiv. Es werden keine Werte an die Heizung gesendet.",
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Unlock boiler setpoint number entity for Modbus FC 06 writes."""
        self.coordinator.set_write_enabled(True)
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Lock boiler setpoint number entity (read-only mode, sends no Modbus commands)."""
        self.coordinator.set_write_enabled(False)
        self.async_write_ha_state()
