"""Config flow (with DHCP & active LAN discovery), reconfigure, and options flow."""

from __future__ import annotations

import logging
from typing import Any

import voluptuous as vol
from homeassistant.components.network import async_get_adapters
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_HOST, CONF_NAME, CONF_PORT
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers.device_registry import format_mac
from homeassistant.helpers.service_info.dhcp import DhcpServiceInfo

from .const import (
    CONF_ENABLE_WRITE,
    CONF_REAPPLY_SETPOINT,
    CONF_SLAVE,
    DEFAULT_NAME,
    DEFAULT_PORT,
    DEFAULT_SLAVE,
    DISCOVERY_PORTS,
    DOMAIN,
)
from .coordinator import HeizomatConfigEntry
from .discovery import DiscoveredHeizomat, async_scan_hosts, candidate_hosts_from_ips
from .modbus_client import (
    HeizomatConnectionError,
    HeizomatModbusClient,
    HeizomatModbusException,
    async_probe_host,
)

_LOGGER = logging.getLogger(__name__)

CONF_ADVANCED = "advanced"
CONF_SELECTED_DEVICE = "selected_device"


async def _identify_explicit_target(
    host: str, port: int, slave: int
) -> tuple[int, dict[str, int | float | None]]:
    """Probe/identify a TP20 controller on explicit port or auto-detect across 502/2701."""
    if port == 0:
        found = await async_probe_host(host, ports=DISCOVERY_PORTS, slave=slave, timeout=2.5)
        if found is None:
            raise HeizomatConnectionError(
                f"No Heizocontrol TP20 found on {host} (ports {DISCOVERY_PORTS})"
            )
        return found

    client = HeizomatModbusClient(host=host, port=port, slave=slave, timeout=3.0)
    try:
        info = await client.async_identify_tp20()
        return port, info
    finally:
        await client.async_close()


async def _collect_local_ipv4s(hass: HomeAssistant) -> list[str]:
    """Gather local non-Docker/non-loopback IPv4 addresses configured on HA."""
    ips: list[str] = []
    try:
        adapters = await async_get_adapters(hass)
        for adapter in adapters:
            if not adapter.get("enabled"):
                continue
            name = str(adapter.get("name", ""))
            if name.startswith(("lo", "docker", "hassio", "veth")):
                continue
            for ipv4 in adapter.get("ipv4", []):
                addr = ipv4.get("address")
                if addr:
                    ips.append(addr)
    except Exception:
        _LOGGER.debug("Failed reading HA network adapters", exc_info=True)

    return ips


class HeizomatConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Heizomat Heizocontrol TP20 (Modbus)."""

    VERSION = 1

    def __init__(self) -> None:
        self._discovered: dict[str, DiscoveredHeizomat] = {}
        self._dhcp_target: tuple[str, int, dict[str, int | float | None]] | None = None
        self._pending_opts: dict[str, Any] = {
            CONF_SLAVE: DEFAULT_SLAVE,
        }

    def _configured_hosts(self) -> set[str]:
        return {
            str(entry.data.get(CONF_HOST))
            for entry in self._async_current_entries()
            if entry.data.get(CONF_HOST)
        }

    async def async_step_dhcp(
        self, discovery_info: DhcpServiceInfo
    ) -> ConfigFlowResult:
        """Handle passive DHCP discovery of IXRouter3 or Heizocontrol TP20."""
        ip = discovery_info.ip
        if not ip:
            return self.async_abort(reason="not_heizomat")

        if discovery_info.macaddress:
            _LOGGER.debug(
                "Probing DHCP-discovered Heizomat candidate %s (MAC %s)",
                ip,
                format_mac(discovery_info.macaddress),
            )

        # Skip quickly if this IP is already configured
        if ip in self._configured_hosts():
            return self.async_abort(reason="already_configured")

        found = await async_probe_host(ip, ports=DISCOVERY_PORTS, slave=DEFAULT_SLAVE, timeout=1.5)
        if found is None:
            return self.async_abort(reason="not_heizomat")

        port, info = found
        await self.async_set_unique_id(f"{ip}:{port}:{DEFAULT_SLAVE}")
        self._abort_if_unique_id_configured(updates={CONF_HOST: ip, CONF_PORT: port})

        self._dhcp_target = (ip, port, info)
        self.context["title_placeholders"] = {"host": ip, "port": str(port)}
        return await self.async_step_dhcp_confirm()

    async def async_step_dhcp_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Confirm adding a DHCP-discovered Heizocontrol TP20."""
        if self._dhcp_target is None:
            return self.async_abort(reason="unknown")

        ip, port, info = self._dhcp_target
        if user_input is not None:
            return self.async_create_entry(
                title=f"{DEFAULT_NAME} ({ip})",
                data={
                    CONF_HOST: ip,
                    CONF_PORT: port,
                    CONF_SLAVE: DEFAULT_SLAVE,
                },
                options={
                    CONF_ENABLE_WRITE: False,
                    CONF_REAPPLY_SETPOINT: False,
                },
            )

        temp = info.get("boiler_temp")
        return self.async_show_form(
            step_id="dhcp_confirm",
            description_placeholders={
                "host": ip,
                "port": str(port),
                "boiler_temp": f"{temp:.1f}" if isinstance(temp, float) else "--",
            },
        )

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            adv = user_input.get(CONF_ADVANCED) or {}
            host = str(user_input.get(CONF_HOST) or "").strip()
            raw_port = adv.get(CONF_PORT, user_input.get(CONF_PORT, 0))
            port = int(raw_port if raw_port is not None else 0)
            slave = int(adv.get(CONF_SLAVE, user_input.get(CONF_SLAVE, DEFAULT_SLAVE)))

            self._pending_opts = {
                CONF_SLAVE: slave,
            }

            if not host:
                local_ips = await _collect_local_ipv4s(self.hass)
                candidates = candidate_hosts_from_ips(local_ips)
                configured = self._configured_hosts()
                candidates = [ip for ip in candidates if ip not in configured]
                discovered = await async_scan_hosts(candidates, slave=slave)
                if not discovered:
                    errors["base"] = "no_devices_found"
                else:
                    self._discovered = {
                        f"{d.host}:{d.port}": d for d in discovered
                    }
                    return await self.async_step_pick_device()
            else:
                try:
                    matched_port, _info = await _identify_explicit_target(host, port, slave)
                except (HeizomatConnectionError, HeizomatModbusException):
                    errors["base"] = "cannot_connect"
                except Exception:
                    _LOGGER.exception("Unexpected error during Heizomat config flow")
                    errors["base"] = "unknown"
                else:
                    await self.async_set_unique_id(f"{host}:{matched_port}:{slave}")
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(
                        title=f"{DEFAULT_NAME} ({host})",
                        data={
                            CONF_HOST: host,
                            CONF_PORT: matched_port,
                            CONF_SLAVE: slave,
                        },
                        options={
                            CONF_ENABLE_WRITE: bool(user_input.get(CONF_ENABLE_WRITE, False)),
                            CONF_REAPPLY_SETPOINT: False,
                        },
                    )

        defaults = user_input or {}
        adv_defaults = defaults.get(CONF_ADVANCED) or {}
        schema = vol.Schema(
            {
                vol.Optional(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
                vol.Optional(CONF_ADVANCED): section(
                    vol.Schema(
                        {
                            vol.Optional(
                                CONF_PORT, default=adv_defaults.get(CONF_PORT, 0)
                            ): vol.All(vol.Coerce(int), vol.Range(min=0, max=65535)),
                            vol.Optional(
                                CONF_SLAVE, default=adv_defaults.get(CONF_SLAVE, DEFAULT_SLAVE)
                            ): vol.All(vol.Coerce(int), vol.Range(min=1, max=247)),
                        }
                    ),
                    {"collapsed": True},
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_pick_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user choose a Heizocontrol TP20 found via active LAN scan."""
        if user_input is not None:
            key = user_input[CONF_SELECTED_DEVICE]
            device = self._discovered[key]

            await self.async_set_unique_id(f"{device.host}:{device.port}:{device.slave}")
            self._abort_if_unique_id_configured()
            return self.async_create_entry(
                title=f"{DEFAULT_NAME} ({device.host})",
                data={
                    CONF_HOST: device.host,
                    CONF_PORT: device.port,
                    CONF_SLAVE: device.slave,
                },
                options={
                    CONF_ENABLE_WRITE: False,
                    CONF_REAPPLY_SETPOINT: False,
                },
            )

        choices = {}
        for key, dev in self._discovered.items():
            temp = dev.info.get("boiler_temp")
            temp_str = f"{temp:.1f} °C" if isinstance(temp, float) else "-- °C"
            via = "IXRouter3" if dev.via_gateway else "Modbus TCP"
            choices[key] = f"{dev.host}:{dev.port} ({via}, {temp_str})"

        schema = vol.Schema({vol.Required(CONF_SELECTED_DEVICE): vol.In(choices)})
        return self.async_show_form(step_id="pick_device", data_schema=schema)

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
                matched_port, _ = await _identify_explicit_target(host, port, slave)
            except (HeizomatConnectionError, HeizomatModbusException):
                errors["base"] = "cannot_connect"
            except Exception:
                _LOGGER.exception("Unexpected error during Heizomat reconfigure")
                errors["base"] = "unknown"
            else:
                target_id = f"{host}:{matched_port}:{slave}"
                for existing in self._async_current_entries():
                    if existing.entry_id == entry.entry_id:
                        continue
                    existing_target = (
                        f"{existing.data.get(CONF_HOST)}:"
                        f"{existing.data.get(CONF_PORT, DEFAULT_PORT)}:"
                        f"{existing.data.get(CONF_SLAVE, DEFAULT_SLAVE)}"
                    )
                    if existing.unique_id == target_id or existing_target == target_id:
                        return self.async_abort(reason="already_configured")

                display_name = str(entry.data.get(CONF_NAME, DEFAULT_NAME))
                return self.async_update_reload_and_abort(
                    entry,
                    title=f"{display_name} ({host})",
                    data_updates={
                        CONF_HOST: host,
                        CONF_PORT: matched_port,
                        CONF_SLAVE: slave,
                    },
                )

        defaults = user_input or entry.data
        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=defaults.get(CONF_HOST, "")): str,
                vol.Required(CONF_PORT, default=defaults.get(CONF_PORT, DEFAULT_PORT)): vol.All(
                    vol.Coerce(int), vol.Range(min=0, max=65535)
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
    """Handle options flow for volatile setpoint reapply."""

    config_entry: HeizomatConfigEntry

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data={
                    CONF_ENABLE_WRITE: bool(
                        self.config_entry.options.get(CONF_ENABLE_WRITE, False)
                    ),
                    CONF_REAPPLY_SETPOINT: bool(user_input[CONF_REAPPLY_SETPOINT]),
                },
            )

        opts = self.config_entry.options
        schema = vol.Schema(
            {
                vol.Required(
                    CONF_REAPPLY_SETPOINT,
                    default=opts.get(CONF_REAPPLY_SETPOINT, False),
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
