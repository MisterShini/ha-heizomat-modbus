"""Async unit tests for HeizomatModbusClient, TP20 fingerprinting, and discovery."""

from __future__ import annotations

import asyncio
import struct
import unittest

from tests._loader import load_component_submodules

const, _, modbus_client, discovery = load_component_submodules()


class MockTP20Server:
    """In-memory asyncio Modbus TCP server mimicking TP20 behavior (including Exc 02 gaps)."""

    def __init__(self, initial_registers: dict[int, int] | None = None) -> None:
        self.registers: dict[int, int] = dict(initial_registers or {})
        self.server: asyncio.AbstractServer | None = None
        self.port: int = 0
        self.drop_next_request = False
        self.writes: list[tuple[int, int]] = []

    async def start(self) -> int:
        self.server = await asyncio.start_server(self._handle_client, "127.0.0.1", 0)
        sock = self.server.sockets[0]
        self.port = sock.getsockname()[1]
        return self.port

    async def stop(self) -> None:
        if self.server is not None:
            self.server.close()
            await self.server.wait_closed()

    async def _handle_client(
        self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter
    ) -> None:
        try:
            while True:
                try:
                    hdr = await reader.readexactly(7)
                except asyncio.IncompleteReadError:
                    break
                tid, _proto, length, unit = struct.unpack(">HHHB", hdr)
                pdu = await reader.readexactly(length - 1)
                if self.drop_next_request:
                    self.drop_next_request = False
                    writer.close()
                    await writer.wait_closed()
                    return

                fc = pdu[0]
                if fc == 0x03:
                    start, count = struct.unpack(">HH", pdu[1:5])
                    missing = any((start + i) not in self.registers for i in range(count))
                    if missing:
                        resp_pdu = struct.pack(">BB", fc | 0x80, 0x02)
                    else:
                        vals = [self.registers[start + i] for i in range(count)]
                        resp_pdu = struct.pack(f">BB{count}H", fc, count * 2, *vals)
                elif fc == 0x06:
                    addr, val = struct.unpack(">HH", pdu[1:5])
                    if addr not in self.registers:
                        resp_pdu = struct.pack(">BB", fc | 0x80, 0x02)
                    else:
                        self.registers[addr] = val
                        self.writes.append((addr, val))
                        resp_pdu = struct.pack(">BHH", fc, addr, val)
                else:
                    resp_pdu = struct.pack(">BB", fc | 0x80, 0x01)

                mbap = struct.pack(">HHHB", tid, 0, len(resp_pdu) + 1, unit)
                writer.write(mbap + resp_pdu)
                await writer.drain()
        finally:
            writer.close()


def _sample_tp20_registers(*, omit: set[int] = frozenset()) -> dict[int, int]:
    regs: dict[int, int] = {}
    for start, count in const.READ_BLOCKS:
        for addr in range(start, start + count):
            if addr not in omit:
                regs[addr] = 0
    regs.update(
        {
            8: 2,
            9: 30,
            10: 100,
            11: 73,
            211: 739,
            212: 1449,
            213: 3999,
            214: 555,
            215: 116,
            222: 268,
            40: 75,
            41: 0,
            51: 3,
            252: 715,
            253: 504,
            254: 473,
            265: 471,
            70: 25,
            71: 25,
            72: 622,
            78: 723,
        }
    )
    return regs


class TestModbusClient(unittest.IsolatedAsyncioTestCase):
    async def test_probe_skips_unsupported_and_caches_blocks(self) -> None:
        server = MockTP20Server(_sample_tp20_registers(omit={29, 34}))
        port = await server.start()
        client = modbus_client.HeizomatModbusClient("127.0.0.1", port=port, slave=1, timeout=2.0)
        try:
            raw, unsupported = await client.async_read_all()
            self.assertEqual(unsupported, frozenset({29, 34}))
            self.assertNotIn(29, raw)
            self.assertNotIn(34, raw)
            self.assertEqual(raw[211], 739)
            self.assertEqual(raw[265], 471)
            server.registers[211] = 742
            raw2, _ = await client.async_read_all()
            self.assertEqual(raw2[211], 742)
        finally:
            await client.async_close()
            await server.stop()

    async def test_reconnect_and_fc06_write(self) -> None:
        server = MockTP20Server(_sample_tp20_registers(omit={29, 34}))
        port = await server.start()
        client = modbus_client.HeizomatModbusClient("127.0.0.1", port=port, slave=1, timeout=2.0)
        try:
            conn = await client.async_test_connection()
            self.assertEqual(conn[8], 2)
            self.assertEqual(conn[9], 30)

            server.drop_next_request = True
            vals = await client.async_read_holding_registers(211, 2)
            self.assertEqual(vals, [739, 1449])

            written = await client.async_write_single_register(41, 80)
            self.assertEqual(written, 80)
            written_off = await client.async_write_single_register(41, 0)
            self.assertEqual(written_off, 0)
            self.assertEqual(server.writes, [(41, 80), (41, 0)])

            with self.assertRaises(ValueError):
                await client.async_write_single_register(41, 70000)
        finally:
            await client.async_close()
            await server.stop()

    async def test_identify_tp20_and_reject_foreign_modbus(self) -> None:
        tp20_server = MockTP20Server(_sample_tp20_registers(omit={29, 34}))
        tp20_port = await tp20_server.start()

        # Simulate a non-TP20 Modbus server (like a wallbox returning 0s on all registers including r18/r40)
        foreign_regs = {addr: 0 for addr in range(300)}
        foreign_server = MockTP20Server(foreign_regs)
        foreign_port = await foreign_server.start()

        try:
            found = await modbus_client.async_probe_host(
                "127.0.0.1", ports=(foreign_port, tp20_port), slave=1, timeout=1.5
            )
            self.assertIsNotNone(found)
            assert found is not None
            matched_port, info = found
            self.assertEqual(matched_port, tp20_port)
            self.assertEqual(info["boiler_temp"], 73.9)
            self.assertEqual(info["setpoint"], 75)
            self.assertEqual(info["buffer_sensors"], 3)

            # Scanning both ports must only return TP20, not the foreign server
            discovered = await discovery.async_scan_hosts(
                ["127.0.0.1"], ports=(foreign_port, tp20_port), slave=1
            )
            self.assertEqual(len(discovered), 1)
            self.assertEqual(discovered[0].port, tp20_port)
        finally:
            await tp20_server.stop()
            await foreign_server.stop()

    def test_candidate_hosts_generation(self) -> None:
        candidates = discovery.candidate_hosts_from_ips(["192.168.0.42", "127.0.0.1", "invalid"])
        self.assertIn("192.168.0.1", candidates)
        self.assertNotIn("192.168.0.42", candidates)
        self.assertIn(const.DEFAULT_TP20_IP, candidates)


if __name__ == "__main__":
    unittest.main()
