"""The Heizomat Heizocontrol TP20 (Modbus) integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST, CONF_PORT, CONF_SCAN_INTERVAL, Platform
from homeassistant.core import HomeAssistant

from .const import (
    CONF_ENABLE_WRITE,
    CONF_REAPPLY_SETPOINT,
    CONF_SLAVE,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLAVE,
)
from .coordinator import HeizomatDataUpdateCoordinator
from .modbus_client import HeizomatModbusClient

type HeizomatConfigEntry = ConfigEntry[HeizomatDataUpdateCoordinator]

BASE_PLATFORMS: list[Platform] = [Platform.SENSOR, Platform.BINARY_SENSOR]


def _platforms_for_entry(entry: HeizomatConfigEntry) -> list[Platform]:
    platforms = list(BASE_PLATFORMS)
    if entry.options.get(CONF_ENABLE_WRITE, False):
        platforms.append(Platform.NUMBER)
    return platforms


async def _async_update_listener(hass: HomeAssistant, entry: HeizomatConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_entry(hass: HomeAssistant, entry: HeizomatConfigEntry) -> bool:
    """Set up Heizomat Heizocontrol TP20 from a config entry."""
    host = entry.data[CONF_HOST]
    port = int(entry.data.get(CONF_PORT, DEFAULT_PORT))
    slave = int(entry.data.get(CONF_SLAVE, DEFAULT_SLAVE))
    scan_interval = int(entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL))
    enable_write = bool(entry.options.get(CONF_ENABLE_WRITE, False))
    reapply_setpoint = bool(entry.options.get(CONF_REAPPLY_SETPOINT, False))

    client = HeizomatModbusClient(host=host, port=port, slave=slave)
    coordinator = HeizomatDataUpdateCoordinator(
        hass,
        entry,
        client,
        scan_interval=scan_interval,
        enable_write=enable_write,
        reapply_setpoint=reapply_setpoint,
    )

    try:
        await coordinator.async_config_entry_first_refresh()
    except Exception:
        await client.async_close()
        raise

    entry.runtime_data = coordinator
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))

    await hass.config_entries.async_forward_entry_setups(entry, _platforms_for_entry(entry))
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HeizomatConfigEntry) -> bool:
    """Unload a Heizomat config entry."""
    platforms = _platforms_for_entry(entry)
    unload_ok = await hass.config_entries.async_unload_platforms(entry, platforms)
    coordinator = getattr(entry, "runtime_data", None)
    if coordinator is not None:
        await coordinator.client.async_close()
    return unload_ok
