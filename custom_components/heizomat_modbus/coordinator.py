"""DataUpdateCoordinator for Heizomat Heizocontrol TP20 Modbus."""

from __future__ import annotations

from datetime import timedelta
import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    DOMAIN,
    MAX_BOILER_SETPOINT,
    MIN_BOILER_SETPOINT,
    REG_WRITE_BOILER_SETPOINT,
)
from .decoder import HeizomatData, decode_snapshot
from .modbus_client import (
    HeizomatConnectionError,
    HeizomatModbusClient,
    HeizomatModbusException,
)

_LOGGER = logging.getLogger(__name__)


class HeizomatDataUpdateCoordinator(DataUpdateCoordinator[HeizomatData]):
    """Coordinator polling all supported TP20 holding registers."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: ConfigEntry,
        client: HeizomatModbusClient,
        *,
        scan_interval: int,
        enable_write: bool,
        reapply_setpoint: bool,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=config_entry,
            name=f"{DOMAIN}_{client.host}_{client.port}",
            update_interval=timedelta(seconds=scan_interval),
        )
        self.client = client
        self.enable_write = enable_write
        self.reapply_setpoint = reapply_setpoint
        self.desired_setpoint: int | None = None

    async def _async_update_data(self) -> HeizomatData:
        try:
            raw, unsupported = await self.client.async_read_all()
        except (HeizomatConnectionError, HeizomatModbusException) as err:
            raise UpdateFailed(f"Error communicating with Heizomat TP20: {err}") from err

        if (
            self.enable_write
            and self.reapply_setpoint
            and self.desired_setpoint is not None
            and 1 <= self.desired_setpoint <= MAX_BOILER_SETPOINT
            and raw.get(REG_WRITE_BOILER_SETPOINT) == 0
        ):
            try:
                await self.client.async_write_single_register(
                    REG_WRITE_BOILER_SETPOINT, self.desired_setpoint
                )
                raw[REG_WRITE_BOILER_SETPOINT] = self.desired_setpoint
                _LOGGER.info(
                    "Re-applied volatile boiler setpoint %s degC to register %s after controller reset",
                    self.desired_setpoint,
                    REG_WRITE_BOILER_SETPOINT,
                )
            except (HeizomatConnectionError, HeizomatModbusException) as err:
                _LOGGER.warning("Failed to re-apply boiler setpoint %s: %s", self.desired_setpoint, err)

        return decode_snapshot(raw, unsupported)

    async def async_set_boiler_setpoint(self, value: int) -> None:
        """Write boiler setpoint override (FC 06 on register 00041)."""
        if not self.enable_write:
            raise HomeAssistantError(
                "Write access is disabled in the Heizomat integration options"
            )
        target = int(round(value))
        if not (MIN_BOILER_SETPOINT <= target <= MAX_BOILER_SETPOINT):
            raise HomeAssistantError(
                f"Boiler setpoint {target} out of valid range "
                f"{MIN_BOILER_SETPOINT}..{MAX_BOILER_SETPOINT} degC"
            )
        try:
            await self.client.async_write_single_register(REG_WRITE_BOILER_SETPOINT, target)
        except (HeizomatConnectionError, HeizomatModbusException) as err:
            raise HomeAssistantError(f"Modbus write failed: {err}") from err

        self.desired_setpoint = None if target == 0 else target
        await self.async_request_refresh()
