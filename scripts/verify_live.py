"""Read-only live verification script against a real Heizocontrol TP20 controller."""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tests._loader import load_component_submodules  # noqa: E402

const, decoder, modbus_client, _discovery = load_component_submodules()


async def async_main(host: str, port: int, slave: int) -> int:
    client = modbus_client.HeizomatModbusClient(host=host, port=port, slave=slave, timeout=5.0)
    try:
        ident = await client.async_identify_tp20()
        print(f"Fingerprint OK on {host}:{port} -> {ident}")
        raw, unsupported = await client.async_read_all()
        data = decoder.decode_snapshot(raw, unsupported)

        mode_key = const.OPERATING_MODE_MAP.get(raw.get(8, -1), const.UNKNOWN_ENUM_STATE)
        state_key = const.OPERATING_STATE_MAP.get(raw.get(9, -1), const.UNKNOWN_ENUM_STATE)
        buf_mode = const.BUFFER_MODE_MAP.get(raw.get(61, -1), const.UNKNOWN_ENUM_STATE)
        buf_state = const.BUFFER_STATE_MAP.get(raw.get(63, -1), const.UNKNOWN_ENUM_STATE)

        print(f"Target: {host}:{port} (slave={slave}) [READ-ONLY]")
        print(f"Supported registers: {len(raw)}, Unsupported (skipped): {sorted(unsupported)}")
        print(f"Active read blocks: {client.active_blocks}")
        print(f"Operating mode:  {mode_key} (r8={raw.get(8)})")
        print(f"Operating state: {state_key} (r9={raw.get(9)}, burner_active={data.burner_active})")
        print(
            f"Boiler temp:     {decoder.decode_numeric(raw.get(211), scale=0.1, signed=True, temp_sentinel=True)} degC "
            f"(setpoint={raw.get(40)} degC, power={raw.get(10)} %, pump={raw.get(50)} %)"
        )
        print(
            f"Combustion:      flue={decoder.decode_numeric(raw.get(212), scale=0.1, signed=True, temp_sentinel=True)} degC, "
            f"O2={decoder.decode_numeric(raw.get(215), scale=0.1)} %, "
            f"draft={decoder.decode_numeric(raw.get(222), scale=0.1, signed=True)} Pa, "
            f"return_mix={decoder.decode_numeric(raw.get(214), scale=0.1, signed=True, temp_sentinel=True)} degC"
        )
        print(
            f"Fans & Feed:     P1={raw.get(16)}% S1={raw.get(19)}% RGG1={raw.get(21)}% | "
            f"feed={decoder.decode_numeric(raw.get(223), scale=0.1)}s / "
            f"pause={decoder.decode_numeric(raw.get(224), scale=0.1)}s"
        )
        print(
            f"Buffer:          {decoder.decode_numeric(raw.get(265), scale=0.1)} % "
            f"({buf_mode}/{buf_state}, sensors={data.buffer_sensor_count}) | "
            f"T1={decoder.decode_numeric(raw.get(252), scale=0.1, signed=True, temp_sentinel=True)} "
            f"T2={decoder.decode_numeric(raw.get(253), scale=0.1, signed=True, temp_sentinel=True)} "
            f"T3={decoder.decode_numeric(raw.get(254), scale=0.1, signed=True, temp_sentinel=True)} degC"
        )
        print(
            f"Circuits:        outside={decoder.decode_numeric(raw.get(70), scale=0.1, signed=True, temp_sentinel=True)} "
            f"(avg={decoder.decode_numeric(raw.get(71), scale=0.1, signed=True, temp_sentinel=True)}) degC, "
            f"HK1={decoder.decode_numeric(raw.get(72), scale=0.1, signed=True, temp_sentinel=True)} degC, "
            f"DHW={decoder.decode_numeric(raw.get(78), scale=0.1, signed=True, temp_sentinel=True)} degC"
        )
        print(f"Problem active:  {data.has_problem} | Messages: {data.all_active_messages or ['Keine']}")
        return 0
    finally:
        await client.async_close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify Heizomat TP20 Modbus integration (read-only)")
    parser.add_argument("--host", default="192.168.250.101", help="Boiler IP/host")
    parser.add_argument("--port", type=int, default=502, help="Modbus TCP port")
    parser.add_argument("--slave", type=int, default=1, help="Modbus unit/slave ID")
    args = parser.parse_args()
    return asyncio.run(async_main(args.host, args.port, args.slave))


if __name__ == "__main__":
    raise SystemExit(main())
