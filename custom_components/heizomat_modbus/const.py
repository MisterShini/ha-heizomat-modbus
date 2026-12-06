"""Constants for the Heizomat Heizocontrol TP20 Modbus integration."""

from __future__ import annotations

DOMAIN = "heizomat_modbus"

DEFAULT_NAME = "Heizomat"
DEFAULT_PORT = 502
IXROUTER_PORT = 2701
DISCOVERY_PORTS: tuple[int, ...] = (DEFAULT_PORT, IXROUTER_PORT)
DEFAULT_TP20_IP = "192.168.250.101"
DEFAULT_SLAVE = 1
DEFAULT_SCAN_INTERVAL = 15
MIN_SCAN_INTERVAL = 2
MAX_SCAN_INTERVAL = 300
DEFAULT_TIMEOUT = 5.0

CONF_SLAVE = "slave"
CONF_ENABLE_WRITE = "enable_write"
CONF_REAPPLY_SETPOINT = "reapply_setpoint"

# Unconnected temperature probe sentinel values reported by TP20
TEMP_SENTINEL_INT = 399
TEMP_SENTINEL_DEC1 = 3999

# Write register (FC 06): volatile boiler setpoint override in degC (0 = disabled, 1..95 = target)
REG_WRITE_BOILER_SETPOINT = 41
MIN_BOILER_SETPOINT = 0
MAX_BOILER_SETPOINT = 95

# Contiguous read blocks matching official TP20 holding registers (without gaps that raise Exc 02)
READ_BLOCKS: tuple[tuple[int, int], ...] = (
    (0, 18),   # 0..17: Fehler/Warnungen/Status/Betriebsart/Leistung/Kessel/Abgas/RL/O2/P1/P2
    (19, 1),   # 19: Sekundaergeblaese 1
    (21, 4),   # 21..24: RGG 1, Unterdruck, Einschub Takt, Einschub Pause
    (29, 1),   # 29: Rauchgasgeblaese 2 (optional)
    (31, 3),   # 31..33: Fehler 3, Warnungen 2, Warnungen 3
    (34, 1),   # 34: Geblaese Warnungen RGG 2 (optional)
    (40, 2),   # 40..41: Kesselsolltemperatur, Modbus Sollwertvorgabe
    (50, 10),  # 50..59: Kesselkreispumpe, Anzahl Pufferfuehler, Puffer 1..8 (int)
    (61, 1),   # 61: Puffer Betriebsart
    (63, 1),   # 63: Puffer Betriebszustand
    (65, 1),   # 65: Puffer Ladezustand (int)
    (70, 5),   # 70..74: Aussentemp, Mittlere AT, Vorlauf HK 1..3 (0.1)
    (78, 1),   # 78: Boilertemperatur (0.1)
    (81, 4),   # 81..84: Solar Kollektor, Speicher, Ruecklauf, Vorlauf (0.1)
    (100, 4),  # 100..103: Partikelabscheider Betriebsart, Soll-kV, Ist-kV, Ist-mA
    (211, 5),  # 211..215: Kessel, Abgas, RL, RL Mischer, Restsauerstoff (0.1)
    (222, 3),  # 222..224: Unterdruck, Einschub Takt, Einschub Pause (0.1)
    (252, 8),  # 252..259: Puffertemperatur 1..8 (0.1)
    (265, 1),  # 265: Puffer Ladezustand (0.1)
)

ERROR_REGISTERS: tuple[int, ...] = (0, 1, 31)
FAULT_REGISTERS: tuple[int, ...] = (2,)
WARNING_REGISTERS: tuple[int, ...] = (3, 32, 33)
ACK_WARNING_REGISTERS: tuple[int, ...] = (4,)
FAN_WARNING_REGISTERS: tuple[int, ...] = (5, 6, 7, 34)
ALL_ALARM_REGISTERS: tuple[int, ...] = (0, 1, 31, 2, 3, 32, 33, 4, 5, 6, 7, 34)

# Bitfield register mappings per TP20 manual (PM-88-020-00044 V02 02/2024)
BITFIELD_REGISTERS: dict[int, dict[int, str]] = {
    0: {
        0: "Motor protection: agitator / cutter",
        4: "Motor protection: fuel discharge",
        5: "Motor protection: reverse rotation",
        6: "Motor protection: rotary valve",
        7: "Motor protection: feed auger",
        8: "Motor protection: grate / heat exchanger",
        9: "Motor protection: ash removal",
        10: "Motor protection: cross/vertical ash auger",
        12: "Rotary valve blocked",
        13: "Safety thermostat tripped",
        14: "Check water pressure",
        15: "Boiler overheated / sensor open circuit",
    },
    1: {
        0: "Boiler too cold / sensor short circuit",
        1: "Exhaust fan 1 fault",
        2: "Exhaust fan 1 RS485 timeout",
        3: "Ignition failed",
        4: "Flame monitoring fault",
        5: "Flue gas temperature did not rise",
        6: "Ash drop chute fault",
        8: "External fault",
        9: "Feed auger contactor stuck",
        10: "Residual oxygen too low",
    },
    31: {
        2: "Drop chute fault",
        3: "Bunker opening fault",
        10: "Fuel bunker empty",
    },
    2: {
        0: "Door switch open",
        1: "Drop chute fault",
        2: "Bunker opening fault",
        3: "Insufficient combustion draft",
    },
    3: {
        0: "Rotary valve blocked",
        1: "Boiler cladding open",
        2: "Check flue gas sensor",
        3: "Check return mixer sensor",
        4: "Check return sensor",
        5: "Flame monitoring warning",
        8: "Ash drop chute warning",
        10: "External warning",
        11: "Agitator / cutter overload",
        12: "Boiler target temperature not reached",
        13: "Motor protection: grate / heat exchanger",
        14: "Motor protection: cross/vertical ash auger",
    },
    32: {
        0: "Check buffer sensor 1",
        1: "Check buffer sensor 2",
        2: "Check buffer sensor 3",
        3: "Check buffer sensor 4",
        4: "Check buffer sensor 5",
        5: "Check buffer sensor 6",
        6: "Check buffer sensor 7",
        7: "Check buffer sensor 8",
        8: "Check heating circuit 1 sensor",
        9: "Check heating circuit 2 sensor",
        10: "Check heating circuit 3 sensor",
        14: "Check outside sensor",
        15: "Check DHW boiler sensor",
    },
    33: {
        0: "Check solar collector sensor",
        1: "Check solar tank sensor",
        3: "Particle filter transformer fault",
        4: "Flue gas temperature too low",
        5: "Check combustion chamber sensor",
        6: "Check solar flow sensor",
        7: "Check solar return sensor",
        8: "No or reduced ignition feed due to fault",
        9: "Rotary valve reverse rotation fault",
        10: "Lambda probe heater fault",
        11: "Lambda probe heater active",
        12: "No connection to system manager",
        13: "Ultrasonic sensor malfunction",
    },
    4: {
        0: "Motor protection: grate / heat exchanger (ack required)",
        1: "Motor protection: ash removal (ack required)",
        2: "Motor protection: cross/vertical ash auger (ack required)",
        5: "Check particle filter",
        6: "Max boiler temperature exceeded (boiler pump locked)",
    },
    5: {
        0: "VFD primary fan: inverter overload",
        1: "VFD primary fan: motor overload",
        2: "VFD primary fan: motor current above limit",
        3: "Primary fan: RS485 timeout",
        4: "Primary fan: fault",
        8: "VFD primary fan 2: inverter overload",
        9: "VFD primary fan 2: motor overload",
        10: "VFD primary fan 2: motor current above limit",
        11: "Primary fan 2: RS485 timeout",
        12: "Primary fan 2: fault",
    },
    6: {
        8: "VFD secondary fan: inverter overload",
        9: "VFD secondary fan: motor overload",
        10: "VFD secondary fan: motor current above limit",
        11: "Secondary fan: RS485 timeout",
        12: "Secondary fan: fault",
    },
    7: {
        8: "VFD exhaust fan: inverter overload",
        9: "VFD exhaust fan: motor overload",
        10: "VFD exhaust fan: motor current above limit",
        11: "Exhaust fan: RS485 timeout",
        12: "Exhaust fan: fault",
    },
    34: {},
}

# Enum value mappings (stable keys for SensorDeviceClass.ENUM + translations)
OPERATING_MODE_MAP: dict[int, str] = {
    0: "maintenance",
    1: "continuous",
    2: "ignition",
    3: "dhw",
    4: "maintenance_rgg",
}

OPERATING_STATE_MAP: dict[int, str] = {
    0: "maintenance",
    1: "start",
    2: "end_start",
    10: "manual_ignition",
    12: "start_ignition",
    13: "fill_burner",
    14: "ignition_feed",
    15: "preheat",
    16: "igniting",
    17: "ignited",
    18: "ignition_failed",
    20: "ember_bed",
    30: "load_operation",
    38: "partial_load",
    39: "full_load",
    40: "hold_flame",
    41: "hold_flame_draft",
    42: "hold_flame_feed",
    43: "fan_afterrun",
    44: "fan_afterrun_flue",
    50: "pause_ignition",
    60: "pause_dhw",
    100: "fault",
    101: "maintenance_rgg",
}

ACTIVE_BURN_STATES: frozenset[int] = frozenset(
    {1, 2, 10, 12, 13, 14, 15, 16, 17, 20, 30, 38, 39, 40, 41, 42, 43, 44}
)

BUFFER_MODE_MAP: dict[int, str] = {
    0: "off",
    1: "auto",
    3: "frost_protection",
}

BUFFER_STATE_MAP: dict[int, str] = {
    0: "discharging",
    1: "charging",
}

PARTICLE_MODE_MAP: dict[int, str] = {
    0: "off",
    1: "on",
}

UNKNOWN_ENUM_STATE = "unknown_state"
