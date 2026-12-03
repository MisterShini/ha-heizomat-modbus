"""Config flow, reconfigure flow, and options flow for Heizomat TP20 Modbus."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT, CONF_SCAN_INTERVAL
from homeassistant.core import callback

from .const import (
    CONF_ENABLE_WRITE,
    CONF_REAPPLY_SETPOINT,
    CONF_SLAVE,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DEFAULT_SLAVE,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)
from .modbus_client import (
    HeizomatConnectionError,
    HeizomatModbusClient,
    HeizomatModbusException,
)

_LOGGER = logging.getLogger(__name__)


async def _validate_connection(host: str, port: int, slave: int) -> None:
    """Connect to the Heizocontrol TP20 and read core registers 8..11."""
    client = HeizomatModbusClient(host=host, port=port, slave=slave)
    try:
        await client.async_test_connection()
    finally:
        await client.async_close()


class HeizomatConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Heizomat Heizocontrol TP20 (Modbus)."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = int(user_input[CONF_PORT])
            slave = int(user_input[CONF_SLAVE])
            name = user_input[CONF_NAME].strip() or DEFAULT_NAME
            scan_interval = int(user_input[CONF_SCAN_INTERVAL])
            enable_write = bool(user_input[CONF_ENABLE_WRITE])

            await self.async_set_unique_id(f"{host}:{port}:{slave}")
            self._abort_if_unique_id_configured()

            try:
                await _validate_connection(host, port, slave)
            except (HeizomatConnectionError, HeizomatModbusException):
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during Heizomat config flow")
                errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=f"{name} ({host})",
                    data={
                        CONF_NAME: name,
                        CONF_HOST: host,
                        CONF_PORT: port,
                        CONF_SLAVE: slave,
                    },
                    options={
                        CONF_SCAN_INTERVAL: scan_interval,
                        CONF_ENABLE_WRITE: enable_write,
                        CONF_REAPPLY_SETPOINT: False,
                    },
                )

        defaults = user_input or {}
        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=defaults.get(CONF_NAME, DEFAULT_NAME)): str,
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
                vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
                vol.Required(CONF_SLAVE, default=defaults.get(CONF_SLAVE, DEFAULT_SLAVE)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=247)
                ),
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=defaults.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(
                    vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)
                ),
                vol.Required(
                    CONF_ENABLE_WRITE,
                    default=defaults.get(CONF_ENABLE_WRITE, False),
                ): bool,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()

        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            port = int(user_input[CONF_PORT])
            slave = int(user_input[CONF_SLAVE])

            try:
                await _validate_connection(host, port, slave)
            except (HeizomatConnectionError, HeizomatModbusException):
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during Heizomat reconfigure")
                errors["base"] = "unknown"
            else:
                await self.async_set_unique_id(f"{host}:{port}:{slave}")
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    entry,
                    data_updates={
                        CONF_HOST: host,
                        CONF_PORT: port,
                        CONF_SLAVE: slave,
                    },
                )

        defaults = user_input or entry.data
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
                vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=65535)
                ),
                vol.Required(CONF_SLAVE, default=defaults.get(CONF_SLAVE, DEFAULT_SLAVE)): vol.All(
                    vol.Coerce(int), vol.Range(min=1, max=247)
                ),
            }
        )
        return self.async_show_form(step_id="reconfigure", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> HeizomatOptionsFlow:
        return HeizomatOptionsFlow()


class HeizomatOptionsFlow(OptionsFlow):
    """Handle options flow for polling interval and optional write access."""

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_SCAN_INTERVAL: int(user_input[CONF_SCAN_INTERVAL]),
                    CONF_ENABLE_WRITE: bool(user_input[CONF_ENABLE_WRITE]),
                    CONF_REAPPLY_SETPOINT: bool(user_input[CONF_REAPPLY_SETPOINT]),
                },
            )

        opts = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_SCAN_INTERVAL,
                    default=opts.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL),
                ): vol.All(
                    vol.Coerce(int), vol.Range(min=MIN_SCAN_INTERVAL, max=MAX_SCAN_INTERVAL)
                ),
                vol.Required(
                    CONF_ENABLE_WRITE,
                    default=opts.get(CONF_ENABLE_WRITE, False),
                ): bool,
                vol.Required(
                    CONF_REAPPLY_SETPOINT,
                    default=opts.get(CONF_REAPPLY_SETPOINT, False),
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
