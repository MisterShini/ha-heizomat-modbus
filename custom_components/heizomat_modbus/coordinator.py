"""DataUpdateCoordinator for Heizomat Heizocontrol TP20 Modbus."""

from __future__ import annotations

import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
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

type HeizomatConfigEntry = ConfigEntry[HeizomatDataUpdateCoordinator]


class HeizomatDataUpdateCoordinator(DataUpdateCoordinator[HeizomatData]):
    """Coordinator polling all supported TP20 holding registers."""

    config_entry: HeizomatConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        config_entry: HeizomatConfigEntry,
        client: HeizomatModbusClient,
        *,
        scan_interval: int,
        write_enabled: bool,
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
        self.write_enabled = write_enabled
        self.reapply_setpoint = reapply_setpoint
        self.desired_setpoint: int | None = None
        self._unavailable_logged = False

    def set_write_enabled(self, enabled: bool) -> None:
        """Enable or lock Modbus FC 06 writes live without reloading the integration."""
        self.write_enabled = bool(enabled)
        self.async_update_listeners()

    async def _async_update_data(self) -> HeizomatData:
        try:
            raw, unsupported = await self.client.async_read_all()
        except (HeizomatConnectionError, HeizomatModbusException) as err:
            if not self._unavailable_logged:
                _LOGGER.warning(
                    "Heizomat boiler at %s:%s is unavailable: %s",
                    self.client.host,
                    self.client.port,
                    err,
                )
                self._unavailable_logged = True
            raise UpdateFailed(
                translation_domain=DOMAIN,
                translation_key="communication_error",
                translation_placeholders={"error": str(err)},
            ) from err

        if self._unavailable_logged:
            _LOGGER.info(
                "Heizomat boiler at %s:%s is back online",
                self.client.host,
                self.client.port,
            )
            self._unavailable_logged = False

        if (
            self.write_enabled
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
                _LOGGER.debug(
                    "Re-applied volatile boiler setpoint %s degC to register %s after reset",
                    self.desired_setpoint,
                    REG_WRITE_BOILER_SETPOINT,
                )
            except (HeizomatConnectionError, HeizomatModbusException) as err:
                _LOGGER.debug(
                    "Deferred re-applying boiler setpoint %s: %s",
                    self.desired_setpoint,
                    err,
                )

        return decode_snapshot(raw, unsupported)

    async def async_set_boiler_setpoint(self, value: int) -> None:
        """Write boiler setpoint override (FC 06 on register 00041)."""
        if not self.write_enabled:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_locked",
            )
        target = int(round(value))
        if not (MIN_BOILER_SETPOINT <= target <= MAX_BOILER_SETPOINT):
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="setpoint_out_of_range",
                translation_placeholders={
                    "value": str(target),
                    "min": str(MIN_BOILER_SETPOINT),
                    "max": str(MAX_BOILER_SETPOINT),
                },
            )
        try:
            await self.client.async_write_single_register(REG_WRITE_BOILER_SETPOINT, target)
        except (HeizomatConnectionError, HeizomatModbusException) as err:
            raise HomeAssistantError(
                translation_domain=DOMAIN,
                translation_key="write_failed",
                translation_placeholders={"error": str(err)},
            ) from err

        self.desired_setpoint = None if target == 0 else target
        await self.async_request_refresh()
