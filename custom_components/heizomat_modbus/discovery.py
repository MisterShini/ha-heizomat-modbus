"""Pure asyncio active LAN / subnet discovery for Heizomat Heizocontrol TP20."""

from __future__ import annotations

import asyncio
from collections.abc import Iterable
from dataclasses import dataclass
import ipaddress

from .const import DEFAULT_SLAVE, DEFAULT_TP20_IP, DISCOVERY_PORTS, IXROUTER_PORT
from .modbus_client import (
    HeizomatConnectionError,
    HeizomatModbusClient,
    HeizomatModbusException,
)


@dataclass(slots=True, frozen=True)
class DiscoveredHeizomat:
    """Represents a discovered Heizomat Heizocontrol TP20 endpoint."""

    host: str
    port: int
    slave: int
    via_gateway: bool
    info: dict[str, int | float | None]


def candidate_hosts_from_ips(local_ips: Iterable[str]) -> list[str]:
    """Build deduplicated candidate /24 host IPs from local interface addresses plus default TP20 IP."""
    seen: set[str] = set()
    ordered: list[str] = []

    def _add(ip_str: str) -> None:
        if ip_str not in seen:
            seen.add(ip_str)
            ordered.append(ip_str)

    for raw_ip in local_ips:
        try:
            addr = ipaddress.ip_address(raw_ip)
        except ValueError:
            continue
        if addr.version != 4 or addr.is_loopback or addr.is_link_local or not addr.is_private:
            continue
        network = ipaddress.ip_network(f"{addr}/24", strict=False)
        for host_addr in network.hosts():
            if host_addr == addr:
                continue
            _add(str(host_addr))

    _add(DEFAULT_TP20_IP)
    return ordered


async def _tcp_port_open(host: str, port: int, timeout: float) -> bool:
    """Fast TCP SYN pre-check so unresponsive hosts don't stall Modbus identification."""
    try:
        _reader, writer = await asyncio.wait_for(
            asyncio.open_connection(host, port),
            timeout=timeout,
        )
    except (OSError, asyncio.TimeoutError):
        return False
    writer.close()
    try:
        await asyncio.wait_for(writer.wait_closed(), timeout=0.5)
    except (OSError, asyncio.TimeoutError):
        pass
    return True


async def async_scan_hosts(
    hosts: Iterable[str],
    *,
    ports: tuple[int, ...] = DISCOVERY_PORTS,
    slave: int = DEFAULT_SLAVE,
    connect_timeout: float = 0.6,
    identify_timeout: float = 1.5,
    concurrency: int = 48,
) -> list[DiscoveredHeizomat]:
    """Scan candidate hosts concurrently and return verified Heizocontrol TP20 instances."""
    sem = asyncio.Semaphore(concurrency)
    host_list = list(dict.fromkeys(hosts))

    async def _check_host(host: str) -> DiscoveredHeizomat | None:
        open_ports: list[int] = []
        async with sem:
            for port in ports:
                if await _tcp_port_open(host, port, connect_timeout):
                    open_ports.append(port)

        for port in open_ports:
            client = HeizomatModbusClient(
                host=host, port=port, slave=slave, timeout=identify_timeout
            )
            try:
                info = await client.async_identify_tp20()
            except (HeizomatConnectionError, HeizomatModbusException):
                continue
            finally:
                await client.async_close()
            return DiscoveredHeizomat(
                host=host,
                port=port,
                slave=slave,
                via_gateway=(port == IXROUTER_PORT),
                info=info,
            )
        return None

    results = await asyncio.gather(*(_check_host(h) for h in host_list))
    return [item for item in results if item is not None]
