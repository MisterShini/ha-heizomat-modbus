"""Base entity class for Heizomat Heizocontrol TP20 Modbus."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_NAME
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DEFAULT_NAME, DOMAIN
from .coordinator import HeizomatDataUpdateCoordinator


class HeizomatEntity(CoordinatorEntity[HeizomatDataUpdateCoordinator]):
    """Base entity bound to a Heizomat TP20 coordinator."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: HeizomatDataUpdateCoordinator,
        entry: ConfigEntry,
        unique_suffix: str,
    ) -> None:
        super().__init__(coordinator)
        self._entry = entry
        device_id = entry.unique_id or entry.entry_id
        self._attr_unique_id = f"{device_id}_{unique_suffix}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, device_id)},
            name=entry.data.get(CONF_NAME, DEFAULT_NAME),
            manufacturer="Heizomat",
            model="Heizocontrol TP20",
            sw_version="Modbus TCP (TP20)",
        )
