"""Pure Python decoder for Heizomat Heizocontrol TP20 Modbus registers."""

from __future__ import annotations

from dataclasses import dataclass

from .const import (
    ACK_WARNING_REGISTERS,
    ACTIVE_BURN_STATES,
    ALL_ALARM_REGISTERS,
    BITFIELD_REGISTERS,
    ERROR_REGISTERS,
    FAN_WARNING_REGISTERS,
    FAULT_REGISTERS,
    TEMP_SENTINEL_DEC1,
    TEMP_SENTINEL_INT,
    WARNING_REGISTERS,
)


def to_signed_16(raw: int) -> int:
    """Convert an unsigned 16-bit Modbus register word to signed int16."""
    return raw - 65536 if raw >= 32768 else raw


def decode_numeric(
    raw: int | None,
    *,
    scale: float = 1.0,
    signed: bool = False,
    temp_sentinel: bool = False,
) -> float | int | None:
    """Decode a TP20 numeric holding register value.

    Unconnected temperature sensors return 399 (int) or 3999 (0.1 scale) and map to None.
    """
    if raw is None:
        return None
    if temp_sentinel:
        if scale == 1.0 and raw == TEMP_SENTINEL_INT:
            return None
        if abs(scale - 0.1) < 1e-6 and raw == TEMP_SENTINEL_DEC1:
            return None

    value = to_signed_16(raw) if signed else raw
    if scale == 1.0:
        return int(value)
    if abs(scale - 0.1) < 1e-6:
        return round(value * 0.1, 1)
    if abs(scale - 0.01) < 1e-6:
        return round(value * 0.01, 2)
    return round(value * scale, 4)


def decode_bitfield(register: int, raw: int) -> list[str]:
    """Decode set bits of a TP20 bitfield register into human-readable German messages."""
    if raw <= 0:
        return []
    bit_map = BITFIELD_REGISTERS.get(register, {})
    messages: list[str] = []
    for bit in range(16):
        if raw & (1 << bit):
            label = bit_map.get(bit)
            if label is None:
                if register == 34:
                    label = f"Rauchgasgebläse 2 Bit {bit}"
                else:
                    label = f"Register {register} Bit {bit}"
            messages.append(label)
    return messages


def _collect_group_messages(raw: dict[int, int], registers: tuple[int, ...]) -> list[str]:
    messages: list[str] = []
    for reg in registers:
        val = raw.get(reg, 0)
        if val > 0:
            messages.extend(decode_bitfield(reg, val))
    return messages


@dataclass(slots=True)
class HeizomatData:
    """Decoded snapshot of all Heizocontrol TP20 Modbus registers."""

    raw: dict[int, int]
    unsupported_registers: frozenset[int]
    errors: list[str]
    faults: list[str]
    warnings: list[str]
    ack_warnings: list[str]
    fan_warnings: list[str]
    all_active_messages: list[str]
    active_alarm_registers: list[str]

    @property
    def has_error(self) -> bool:
        return bool(self.errors)

    @property
    def has_fault(self) -> bool:
        return bool(self.faults) or self.raw.get(9) == 100

    @property
    def has_warning(self) -> bool:
        return bool(self.warnings or self.ack_warnings)

    @property
    def has_fan_warning(self) -> bool:
        return bool(self.fan_warnings)

    @property
    def has_problem(self) -> bool:
        return self.has_error or self.has_fault

    @property
    def door_open(self) -> bool:
        return bool(self.raw.get(2, 0) & 0x0001)

    @property
    def bunker_empty(self) -> bool:
        return bool(self.raw.get(31, 0) & (1 << 10))

    @property
    def burner_active(self) -> bool:
        return self.raw.get(9) in ACTIVE_BURN_STATES

    @property
    def buffer_charging(self) -> bool:
        return self.raw.get(63) == 1

    @property
    def buffer_sensor_count(self) -> int:
        return int(self.raw.get(51, 0))


def decode_snapshot(
    raw: dict[int, int],
    unsupported: set[int] | frozenset[int] = frozenset(),
) -> HeizomatData:
    """Build a structured HeizomatData object from a raw register map."""
    errors = _collect_group_messages(raw, ERROR_REGISTERS)
    faults = _collect_group_messages(raw, FAULT_REGISTERS)
    warnings = _collect_group_messages(raw, WARNING_REGISTERS)
    ack_warnings = _collect_group_messages(raw, ACK_WARNING_REGISTERS)
    fan_warnings = _collect_group_messages(raw, FAN_WARNING_REGISTERS)

    all_messages: list[str] = [*errors, *faults, *ack_warnings, *warnings, *fan_warnings]
    if raw.get(9) == 100 and not faults and not errors:
        all_messages.append("Betriebszustand: Störung (Code 100)")

    active_regs: list[str] = []
    for reg in ALL_ALARM_REGISTERS:
        val = raw.get(reg, 0)
        if val > 0:
            active_regs.append(f"r{reg}={val}")
    if raw.get(9) == 100:
        active_regs.append("r9=100")

    return HeizomatData(
        raw=dict(raw),
        unsupported_registers=frozenset(unsupported),
        errors=errors,
        faults=faults,
        warnings=warnings,
        ack_warnings=ack_warnings,
        fan_warnings=fan_warnings,
        all_active_messages=all_messages,
        active_alarm_registers=active_regs,
    )
