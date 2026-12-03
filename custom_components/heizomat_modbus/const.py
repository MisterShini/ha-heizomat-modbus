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
        0: "Motorschutz Fräser",
        4: "Motorschutz Austragung",
        5: "Motorschutz Richtungsänderung",
        6: "Motorschutz Zellenradschleuse",
        7: "Motorschutz Einschub",
        8: "Motorschutz Register",
        9: "Motorschutz Entaschung",
        10: "Motorschutz Entaschung Quer/Steig",
        12: "Zellenradschleuse blockiert",
        13: "Sicherheitsthermostat",
        14: "Wasserdruck prüfen",
        15: "Kessel überhitzt / Fühlerbruch",
    },
    1: {
        0: "Kessel zu kalt / Fühlerkurzschluss",
        1: "Rauchgasgebläse 1: Störung",
        2: "Rauchgasgebläse 1: Timeout RS485",
        3: "Nicht gezündet",
        4: "Flammüberwachung",
        5: "Abgastemperatur nicht gestiegen",
        6: "Asche Fallschacht",
        8: "Störung extern",
        9: "Schütz Einschub hängt",
        10: "Restsauerstoff zu niedrig",
    },
    31: {
        2: "Fallschacht",
        3: "Bunkeröffnung",
        10: "Bunker leer",
    },
    2: {
        0: "Türschalter",
        1: "Fallschacht",
        2: "Bunkeröffnung",
        3: "Zu wenig Unterdruck",
    },
    3: {
        0: "Blockade Zellenradschleuse",
        1: "Verkleidung offen",
        2: "Abgasfühler prüfen",
        3: "Rücklauffühler Mischer prüfen",
        4: "Rücklauffühler prüfen",
        5: "Flammüberwachung",
        8: "Asche Fallschacht",
        10: "Warnung extern",
        11: "Fräser Überlast",
        12: "Kesseltemperatur nicht erreicht",
        13: "Motorschutz Register",
        14: "Motorschutz Entaschung Quer/Steig",
    },
    32: {
        0: "Pufferfühler 1 prüfen",
        1: "Pufferfühler 2 prüfen",
        2: "Pufferfühler 3 prüfen",
        3: "Pufferfühler 4 prüfen",
        4: "Pufferfühler 5 prüfen",
        5: "Pufferfühler 6 prüfen",
        6: "Pufferfühler 7 prüfen",
        7: "Pufferfühler 8 prüfen",
        8: "Fühler Heizkreis 1 prüfen",
        9: "Fühler Heizkreis 2 prüfen",
        10: "Fühler Heizkreis 3 prüfen",
        14: "Außenfühler prüfen",
        15: "Boilerfühler prüfen",
    },
    33: {
        0: "Solar Kollektorfühler prüfen",
        1: "Solar Boilerfühler prüfen",
        3: "Partikelabscheider Trafo defekt",
        4: "Abgastemperatur zu niedrig",
        5: "Brennraumfühler prüfen",
        6: "Solar Vorlauffühler prüfen",
        7: "Solar Rücklauffühler prüfen",
        8: "Kein oder verminderter Zündeinschub durch Fehler",
        9: "Fehler Rückwärtslauf ZRS",
        10: "Lambdaheizung defekt",
        11: "Lambdaheizung ein",
        12: "Keine Verbindung zum Systemmanager",
        13: "Fehlfunktion Ultraschallsensor",
    },
    4: {
        0: "Motorschutz Register (Quittierung)",
        1: "Motorschutz Entaschung (Quittierung)",
        2: "Motorschutz Entaschung Quer/Steig (Quittierung)",
        5: "Partikelabscheider überprüfen",
        6: "Maximale Kesseltemperatur überschritten (Kesselkreispumpe gesperrt)",
    },
    5: {
        0: "FU Primärgebläse: Umrichter Überlast",
        1: "FU Primärgebläse: Motor Überlast",
        2: "FU Primärgebläse: Motorstrom über Grenzwert",
        3: "Primärgebläse: Timeout RS485",
        4: "Primärgebläse: Störung",
        8: "FU Primärgebläse 2: Umrichter Überlast",
        9: "FU Primärgebläse 2: Motor Überlast",
        10: "FU Primärgebläse 2: Motorstrom über Grenzwert",
        11: "Primärgebläse 2: Timeout RS485",
        12: "Primärgebläse 2: Störung",
    },
    6: {
        8: "FU Sekundärgebläse: Umrichter Überlast",
        9: "FU Sekundärgebläse: Motor Überlast",
        10: "FU Sekundärgebläse: Motorstrom über Grenzwert",
        11: "Sekundärgebläse: Timeout RS485",
        12: "Sekundärgebläse: Störung",
    },
    7: {
        8: "FU Rauchgasgebläse: Umrichter Überlast",
        9: "FU Rauchgasgebläse: Motor Überlast",
        10: "FU Rauchgasgebläse: Motorstrom über Grenzwert",
        11: "Rauchgasgebläse: Timeout RS485",
        12: "Rauchgasgebläse: Störung",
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
