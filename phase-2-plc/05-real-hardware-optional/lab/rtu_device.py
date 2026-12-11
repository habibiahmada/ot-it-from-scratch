"""A pretend serial PLC (for example an Outseal) that speaks Modbus RTU.

Real RTU travels over a serial cable. To try it without hardware, this script
sends the very same RTU frames (device id, function code, data, CRC) over a
TCP socket instead, which is what "RTU over TCP" means. The Go client only
changes its URL from rtuovertcp://... to rtu:///dev/ttyUSB0 for real hardware.

Device id 1, holding register 0 = bottle count (120), coil 0 = conveyor run.
Every frame in and out is printed in hex.

Run:  uv run --with pymodbus==3.16.2 python rtu_device.py
"""

import asyncio
import logging

from pymodbus import FramerType
from pymodbus.datastore import (
    ModbusDeviceContext,
    ModbusSequentialDataBlock,
    ModbusServerContext,
)
from pymodbus.server import ModbusTcpServer

PORT = 5020

logging.getLogger("pymodbus").setLevel(logging.ERROR)

# blocks start at 1 so that protocol address 0 is the first value (pymodbus quirk)
device = ModbusDeviceContext(
    co=ModbusSequentialDataBlock(1, [False] * 8),
    di=ModbusSequentialDataBlock(1, [False] * 8),
    ir=ModbusSequentialDataBlock(1, [452] + [0] * 7),
    hr=ModbusSequentialDataBlock(1, [120] + [0] * 7),
)
context = ModbusServerContext(devices={1: device}, single=False)   # answers id 1 only


def trace(sending: bool, data: bytes) -> bytes:
    print(("reply   " if sending else "request ") + data.hex(" "), flush=True)
    return data


async def main() -> None:
    server = ModbusTcpServer(context, framer=FramerType.RTU, address=("0.0.0.0", PORT),
                             trace_packet=trace)
    print(f"RTU device id 1 listening (RTU frames over TCP) on port {PORT}", flush=True)
    await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
