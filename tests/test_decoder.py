"""Unit tests for TP20 Modbus register decoding and bitfield mapping."""

from __future__ import annotations

import unittest

from tests._loader import load_component_submodules

const, decoder, _, _ = load_component_submodules()


class TestDecoder(unittest.TestCase):
    def test_signed_and_scaling(self) -> None:
        self.assertEqual(decoder.to_signed_16(65411), -125)
        self.assertEqual(decoder.decode_numeric(65411, scale=0.1, signed=True), -12.5)
        self.assertEqual(decoder.decode_numeric(65521, scale=0.1, signed=True), -1.5)
        self.assertEqual(
            decoder.decode_numeric(739, scale=0.1, signed=True, temp_sentinel=True), 73.9
        )
        self.assertEqual(decoder.decode_numeric(134, scale=0.01), 1.34)
        self.assertEqual(decoder.decode_numeric(83, scale=1.0), 83)

    def test_unconnected_temperature_sentinels(self) -> None:
        self.assertIsNone(decoder.decode_numeric(399, scale=1.0, signed=True, temp_sentinel=True))
        self.assertIsNone(decoder.decode_numeric(3999, scale=0.1, signed=True, temp_sentinel=True))
        # Draft/O2/power without temp_sentinel must keep numeric value
        self.assertEqual(
            decoder.decode_numeric(399, scale=1.0, signed=False, temp_sentinel=False), 399
        )

    def test_bitfield_decoding_all_registers(self) -> None:
        # Door switch in register 2 bit 0 (live observed on door open)
        self.assertEqual(decoder.decode_bitfield(2, 1), ["Türschalter"])
        # Error 1: bit 0 + bit 13
        self.assertEqual(
            decoder.decode_bitfield(0, (1 << 0) | (1 << 13)),
            ["Motorschutz Fräser", "Sicherheitsthermostat"],
        )
        # Error 2: bit 3 (Nicht gezuendet) + bit 10 (Restsauerstoff zu niedrig)
        self.assertEqual(
            decoder.decode_bitfield(1, (1 << 3) | (1 << 10)),
            ["Nicht gezündet", "Restsauerstoff zu niedrig"],
        )
        # Error 3: bit 10 (Bunker leer)
        self.assertEqual(decoder.decode_bitfield(31, 1 << 10), ["Bunker leer"])
        # Warnungen 2: bit 0 + bit 14 + bit 15
        self.assertEqual(
            decoder.decode_bitfield(32, (1 << 0) | (1 << 14) | (1 << 15)),
            ["Pufferfühler 1 prüfen", "Außenfühler prüfen", "Boilerfühler prüfen"],
        )
        # Warnungen 3: bit 11 (Lambdaheizung ein)
        self.assertEqual(decoder.decode_bitfield(33, 1 << 11), ["Lambdaheizung ein"])
        # Geblaese RGG 2 unknown/reserved register 34 fallback
        self.assertEqual(decoder.decode_bitfield(34, 1 << 2), ["Rauchgasgebläse 2 Bit 2"])
        # Undocumented bit fallback
        self.assertEqual(decoder.decode_bitfield(0, 1 << 1), ["Register 0 Bit 1"])

    def test_snapshot_flags(self) -> None:
        raw = {
            0: 0,
            1: 0,
            2: 1,  # Türschalter
            3: 0,
            4: 0,
            5: 0,
            6: 0,
            7: 0,
            8: 2,  # Zündbetrieb
            9: 100,  # Störung
            31: 1 << 10,  # Bunker leer
            32: 0,
            33: 1 << 4,  # Abgastemperatur zu niedrig
            51: 3,
            63: 1,
        }
        snap = decoder.decode_snapshot(raw, unsupported={29, 34})
        self.assertTrue(snap.has_problem)
        self.assertTrue(snap.has_error)
        self.assertTrue(snap.has_fault)
        self.assertTrue(snap.has_warning)
        self.assertFalse(snap.has_fan_warning)
        self.assertTrue(snap.door_open)
        self.assertTrue(snap.bunker_empty)
        self.assertFalse(snap.burner_active)
        self.assertTrue(snap.buffer_charging)
        self.assertEqual(snap.buffer_sensor_count, 3)
        self.assertIn("Türschalter", snap.faults)
        self.assertIn("Bunker leer", snap.errors)
        self.assertIn("r2=1", snap.active_alarm_registers)
        self.assertIn("r31=1024", snap.active_alarm_registers)
        self.assertIn("r9=100", snap.active_alarm_registers)

    def test_enum_maps_completeness(self) -> None:
        self.assertEqual(const.OPERATING_MODE_MAP[2], "ignition")
        self.assertEqual(const.OPERATING_STATE_MAP[30], "load_operation")
        self.assertEqual(const.OPERATING_STATE_MAP[100], "fault")
        self.assertEqual(const.BUFFER_STATE_MAP[1], "charging")
        self.assertIn(44, const.ACTIVE_BURN_STATES)
        self.assertNotIn(50, const.ACTIVE_BURN_STATES)
        self.assertNotIn(100, const.ACTIVE_BURN_STATES)


if __name__ == "__main__":
    unittest.main()
