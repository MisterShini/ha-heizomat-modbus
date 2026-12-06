"""Pure asyncio Modbus TCP client for Heizomat Heizocontrol TP20."""

from __future__ import annotations

import asyncio
import logging
import struct
from collections.abc import Iterable

from .const import (
    DEFAULT_PORT,
    DEFAULT_SLAVE,
    DEFAULT_TIMEOUT,
    DISCOVERY_PORTS,
    OPERATING_MODE_MAP,
    OPERATING_STATE_MAP,
    READ_BLOCKS,
    TEMP_SENTINEL_DEC1,
    TEMP_SENTINEL_INT,
)

_LOGGER = logging.getLogger(__name__)

_FC_READ_HOLDING = 0x03
_FC_WRITE_SINGLE = 0x06
_EXC_ILLEGAL_DATA_ADDRESS = 0x02


class HeizomatConnectionError(Exception):
    """Raised when the TCP connection or Modbus framing fails."""


class HeizomatModbusException(Exception):
    """Raised when the Modbus server returns a Modbus exception response."""

    def __init__(self, function_code: int, exception_code: int) -> None:
        self.function_code = function_code
        self.exception_code = exception_code
        super().__init__(
            f"Modbus exception for FC {function_code:#04x}: code {exception_code:#04x}"
        )


def coalesce_addresses(addresses: Iterable[int], max_block_size: int = 32) -> list[tuple[int, int]]:
    """Group sorted register addresses into contiguous (start, count) blocks."""
    sorted_addrs = sorted(set(addresses))
    if not sorted_addrs:
        return []

    blocks: list[tuple[int, int]] = []
    start = sorted_addrs[0]
    count = 1
    for addr in sorted_addrs[1:]:
        if addr == start + count and count < max_block_size:
            count += 1
        else:
            blocks.append((start, count))
            start = addr
            count = 1
    blocks.append((start, count))
    return blocks


class HeizomatModbusClient:
    """Async Modbus TCP client tailored for Heizocontrol TP20."""

    def __init__(
        self,
        host: str,
        port: int = DEFAULT_PORT,
        slave: int = DEFAULT_SLAVE,
        timeout: float = DEFAULT_TIMEOUT,
    ) -> None:
        self.host = host
        self.port = port
        self.slave = slave
        self.timeout = timeout

        self._reader: asyncio.StreamReader | None = None
        self._writer: asyncio.StreamWriter | None = None
        self._lock = asyncio.Lock()
        self._tid = 0
        self._active_blocks: list[tuple[int, int]] | None = None
        self._unsupported_registers: set[int] = set()

    @property
    def active_blocks(self) -> list[tuple[int, int]]:
        """Return currently active holding register read blocks."""
        return list(self._active_blocks or [])

    @property
    def unsupported_registers(self) -> frozenset[int]:
        """Return registers rejected by the boiler with Illegal Data Address."""
        return frozenset(self._unsupported_registers)

    def reset_probe_cache(self) -> None:
        """Clear discovered blocks so the next poll re-probes register support."""
        self._active_blocks = None
        self._unsupported_registers.clear()

    async def async_close(self) -> None:
        """Close any open TCP socket."""
        writer = self._writer
        self._reader = None
        self._writer = None
        if writer is not None:
            try:
                writer.close()
                await asyncio.wait_for(writer.wait_closed(), timeout=1.0)
            except (TimeoutError, OSError):
                pass

    async def _ensure_connected(self) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
        """Open TCP connection if needed."""
        if self._reader is not None and self._writer is not None and not self._writer.is_closing():
            return self._reader, self._writer

        try:
            self._reader, self._writer = await asyncio.wait_for(
                asyncio.open_connection(self.host, self.port),
                timeout=self.timeout,
            )
        except (TimeoutError, OSError) as err:
            await self.async_close()
            raise HeizomatConnectionError(
                f"Cannot connect to {self.host}:{self.port}: {err}"
            ) from err
        return self._reader, self._writer

    def _next_tid(self) -> int:
        self._tid = (self._tid % 65535) + 1
        return self._tid

    async def _execute_pdu(self, pdu: bytes) -> bytes:
        """Send a Modbus TCP ADU and return the response PDU, with 1 reconnect retry."""
        async with self._lock:
            last_err: Exception | None = None
            for attempt in range(2):
                reader, writer = await self._ensure_connected()
                tid = self._next_tid()
                mbap = struct.pack(">HHHB", tid, 0, len(pdu) + 1, self.slave)
                try:
                    writer.write(mbap + pdu)
                    await asyncio.wait_for(writer.drain(), timeout=self.timeout)
                    hdr = await asyncio.wait_for(reader.readexactly(7), timeout=self.timeout)
                    resp_tid, resp_proto, resp_len, _resp_unit = struct.unpack(">HHHB", hdr)
                    if resp_proto != 0 or resp_len < 2:
                        raise HeizomatConnectionError(
                            f"Invalid MBAP header from {self.host}:{self.port}"
                        )
                    resp_pdu = await asyncio.wait_for(
                        reader.readexactly(resp_len - 1),
                        timeout=self.timeout,
                    )
                    if resp_tid != tid:
                        raise HeizomatConnectionError(
                            f"Transaction ID mismatch: expected {tid}, got {resp_tid}"
                        )
                except (TimeoutError, OSError, asyncio.IncompleteReadError) as err:
                    last_err = err
                    await self.async_close()
                    if attempt == 0:
                        _LOGGER.debug(
                            "Modbus TCP connection reset on %s:%s (%s), retrying once",
                            self.host,
                            self.port,
                            err,
                        )
                        continue
                    raise HeizomatConnectionError(
                        f"Modbus TCP I/O error with {self.host}:{self.port}: {err}"
                    ) from err

                resp_fc = resp_pdu[0]
                if resp_fc & 0x80:
                    if len(resp_pdu) < 2:
                        raise HeizomatConnectionError("Malformed Modbus exception PDU")
                    raise HeizomatModbusException(resp_fc & 0x7F, resp_pdu[1])
                return resp_pdu

            raise HeizomatConnectionError(
                f"Failed Modbus TCP exchange with {self.host}:{self.port}: {last_err}"
            )

    async def async_read_holding_registers(self, address: int, count: int) -> list[int]:
        """Execute FC 03 Read Holding Registers."""
        if not (1 <= count <= 125):
            raise ValueError(f"Invalid register count {count}; expected 1..125")
        pdu = struct.pack(">BHH", _FC_READ_HOLDING, address, count)
        resp_pdu = await self._execute_pdu(pdu)
        if resp_pdu[0] != _FC_READ_HOLDING or len(resp_pdu) < 2:
            raise HeizomatConnectionError("Unexpected FC 03 response PDU")
        byte_count = resp_pdu[1]
        expected_bytes = count * 2
        if byte_count != expected_bytes or len(resp_pdu) != 2 + expected_bytes:
            raise HeizomatConnectionError(
                f"Unexpected byte count {byte_count}, expected {expected_bytes}"
            )
        return list(struct.unpack(f">{count}H", resp_pdu[2:]))

    async def async_write_single_register(self, address: int, value: int) -> int:
        """Execute FC 06 Write Single Register."""
        if not (0 <= value <= 0xFFFF):
            raise ValueError(f"Register value {value} out of uint16 range")
        pdu = struct.pack(">BHH", _FC_WRITE_SINGLE, address, value)
        resp_pdu = await self._execute_pdu(pdu)
        if resp_pdu[0] != _FC_WRITE_SINGLE or len(resp_pdu) != 5:
            raise HeizomatConnectionError("Unexpected FC 06 response PDU")
        echo_addr, echo_val = struct.unpack(">HH", resp_pdu[1:5])
        if echo_addr != address or echo_val != value:
            raise HeizomatConnectionError(
                f"FC 06 echo mismatch: got ({echo_addr}, {echo_val}) expected ({address}, {value})"
            )
        return echo_val

    async def async_test_connection(self) -> dict[int, int]:
        """Verify live connectivity by reading core status registers 8..11."""
        vals = await self.async_read_holding_registers(8, 4)
        return {8 + idx: val for idx, val in enumerate(vals)}

    async def async_identify_tp20(self) -> dict[str, int | float | None]:
        """Verify that the target is a Heizomat Heizocontrol TP20 controller.

        Performs read-only checks on official TP20 registers and sparse address layout
        to reject unrelated Modbus TCP devices (e.g., wallboxes, inverters).
        """
        r8_11 = await self.async_read_holding_registers(8, 4)
        mode, state, power, r11_raw = r8_11
        if mode not in OPERATING_MODE_MAP or state not in OPERATING_STATE_MAP:
            raise HeizomatConnectionError(
                f"Device at {self.host}:{self.port} returned unknown TP20 mode={mode}/state={state}"
            )
        if not (0 <= power <= 100):
            raise HeizomatConnectionError(
                f"Device at {self.host}:{self.port} returned invalid boiler power={power}"
            )
        r11_signed = r11_raw - 65536 if r11_raw >= 32768 else r11_raw
        if r11_raw != TEMP_SENTINEL_INT and not (-20 <= r11_signed <= 130):
            raise HeizomatConnectionError(
                f"Device at {self.host}:{self.port} returned implausible r11={r11_signed}"
            )

        r40_41 = await self.async_read_holding_registers(40, 2)
        setpoint, modbus_setpoint = r40_41
        if not (1 <= setpoint <= 95) or not (0 <= modbus_setpoint <= 95):
            raise HeizomatConnectionError(
                f"Device at {self.host}:{self.port} failed setpoint range check ({r40_41})"
            )

        r51 = (await self.async_read_holding_registers(51, 1))[0]
        if not (0 <= r51 <= 8):
            raise HeizomatConnectionError(
                f"Device at {self.host}:{self.port} returned invalid buffer sensor count={r51}"
            )

        r211_raw = (await self.async_read_holding_registers(211, 1))[0]
        boiler_temp: float | None = None
        if r211_raw != TEMP_SENTINEL_DEC1:
            r211_signed = r211_raw - 65536 if r211_raw >= 32768 else r211_raw
            boiler_temp = round(r211_signed * 0.1, 1)
            if r11_raw != TEMP_SENTINEL_INT and abs(boiler_temp - r11_signed) > 2.5:
                raise HeizomatConnectionError(
                    f"Device at {self.host}:{self.port} r211={boiler_temp} "
                    f"disagrees with r11={r11_signed}"
                )

        # TP20 leaves register 18 unmapped and must reject it with Illegal Data Address (0x02)
        try:
            await self.async_read_holding_registers(18, 1)
        except HeizomatModbusException as err:
            if err.exception_code != _EXC_ILLEGAL_DATA_ADDRESS:
                raise HeizomatConnectionError(
                    f"Device at {self.host}:{self.port} returned unexpected "
                    f"gap exception {err.exception_code}"
                ) from err
        else:
            raise HeizomatConnectionError(
                f"Device at {self.host}:{self.port} does not match TP20 sparse register layout"
            )

        return {
            "boiler_temp": boiler_temp,
            "setpoint": setpoint,
            "operating_mode": mode,
            "operating_state": state,
            "buffer_sensors": r51,
        }

    async def async_probe_and_read_all(self) -> tuple[dict[int, int], frozenset[int]]:
        """Discover supported registers across READ_BLOCKS and return initial values."""
        raw: dict[int, int] = {}
        supported: list[int] = []
        unsupported: set[int] = set()

        for start, count in READ_BLOCKS:
            try:
                vals = await self.async_read_holding_registers(start, count)
            except HeizomatModbusException as err:
                if err.exception_code != _EXC_ILLEGAL_DATA_ADDRESS:
                    raise
                for addr in range(start, start + count):
                    try:
                        single_val = await self.async_read_holding_registers(addr, 1)
                    except HeizomatModbusException as single_err:
                        if single_err.exception_code == _EXC_ILLEGAL_DATA_ADDRESS:
                            unsupported.add(addr)
                            continue
                        raise
                    raw[addr] = single_val[0]
                    supported.append(addr)
            else:
                for offset, val in enumerate(vals):
                    addr = start + offset
                    raw[addr] = val
                    supported.append(addr)

        self._unsupported_registers = unsupported
        self._active_blocks = coalesce_addresses(supported)
        if unsupported:
            _LOGGER.debug(
                "Heizomat TP20 %s:%s skipped unsupported optional registers: %s",
                self.host,
                self.port,
                sorted(unsupported),
            )
        return raw, frozenset(unsupported)

    async def async_read_all(self) -> tuple[dict[int, int], frozenset[int]]:
        """Poll all supported TP20 registers using the cached contiguous block plan."""
        if self._active_blocks is None:
            return await self.async_probe_and_read_all()

        raw: dict[int, int] = {}
        try:
            for start, count in self._active_blocks:
                vals = await self.async_read_holding_registers(start, count)
                for offset, val in enumerate(vals):
                    raw[start + offset] = val
        except HeizomatModbusException as err:
            if err.exception_code == _EXC_ILLEGAL_DATA_ADDRESS:
                _LOGGER.debug("Register layout changed, re-probing %s:%s", self.host, self.port)
                self.reset_probe_cache()
                return await self.async_probe_and_read_all()
            raise

        return raw, frozenset(self._unsupported_registers)


async def async_probe_host(
    host: str,
    ports: tuple[int, ...] = DISCOVERY_PORTS,
    slave: int = DEFAULT_SLAVE,
    timeout: float = 1.5,
) -> tuple[int, dict[str, int | float | None]] | None:
    """Probe a single host across candidate TP20 Modbus ports and return (port, info) on match."""
    for port in ports:
        client = HeizomatModbusClient(host=host, port=port, slave=slave, timeout=timeout)
        try:
            info = await client.async_identify_tp20()
            return port, info
        except (HeizomatConnectionError, HeizomatModbusException):
            continue
        finally:
            await client.async_close()
    return None
