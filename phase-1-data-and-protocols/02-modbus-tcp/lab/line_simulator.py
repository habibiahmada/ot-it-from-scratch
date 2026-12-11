"""A livelier fake PLC for the bottle-filling line.

Run:   uv run --with pymodbus==3.16.2 python line_simulator.py

Register map (protocol addresses, all start at 0):
  coil 0              conveyor run command      (1 = run, the backend may write it)
  discrete input 0    bottle sensor             (ON while a bottle is in the beam)
  input register 0    motor temperature x10     (452 = 45.2 C)
  holding register 0  bottle count              (starts at 120)
  holding register 1-2  total bottles ever made, 32-bit unsigned, high word first
  holding register 3-4  last fill volume in ml, 32-bit float, high word first

While coil 0 is ON a bottle passes every second: the sensor turns ON for
0.3 s, the counters go up and the motor warms up a little. Write coil 0 = OFF
and the line stops and the motor cools down.
"""

import asyncio
import random
import struct

from pymodbus.datastore import (
    ModbusDeviceContext,
    ModbusSequentialDataBlock,
    ModbusServerContext,
)
from pymodbus.server import ModbusTcpServer

# pymodbus quirk: data blocks start at 1 so that protocol address 0 maps to the first value
device = ModbusDeviceContext(
    co=ModbusSequentialDataBlock(1, [1] + [0] * 9),
    di=ModbusSequentialDataBlock(1, [0] * 10),
    ir=ModbusSequentialDataBlock(1, [452] + [0] * 9),
    hr=ModbusSequentialDataBlock(1, [120] + [0] * 9),
)
context = ModbusServerContext(devices=device, single=True)

COILS, DISCRETE_INPUTS, HOLDING, INPUT = 1, 2, 3, 4  # function codes used as area selectors

# pymodbus 3.16 copies the context into its own runtime store when the server is
# created, so values must be read and written through server.context afterwards.
server: ModbusTcpServer  # created in main(), it needs a running event loop


async def get(area: int, addr: int, count: int = 1) -> list[int]:
    return list(await server.context.async_getValues(0, area, addr, count))


async def put(area: int, addr: int, values: list[int]) -> None:
    await server.context.async_setValues(0, area, addr, values)


def words_u32(value: int) -> list[int]:
    return [(value >> 16) & 0xFFFF, value & 0xFFFF]


def words_f32(value: float) -> list[int]:
    hi, lo = struct.unpack(">HH", struct.pack(">f", value))
    return [hi, lo]


async def run_line() -> None:
    total = 1_234_567
    await put(HOLDING, 1, words_u32(total))
    await put(HOLDING, 3, words_f32(330.25))
    temp = 452
    while True:
        running = bool((await get(COILS, 0))[0])
        if running:
            await put(DISCRETE_INPUTS, 0, [1])          # bottle enters the beam
            await asyncio.sleep(0.3)
            await put(DISCRETE_INPUTS, 0, [0])          # bottle leaves the beam
            count = ((await get(HOLDING, 0))[0] + 1) & 0xFFFF
            total += 1
            await put(HOLDING, 0, [count])
            await put(HOLDING, 1, words_u32(total))
            await put(HOLDING, 3, words_f32(round(random.uniform(329.5, 331.0), 2)))
            temp = min(temp + random.choice([0, 1, 1, 2]), 650)
            await asyncio.sleep(0.7)
        else:
            temp = max(temp - 2, 300)
            await asyncio.sleep(1.0)
        await put(INPUT, 0, [temp])


async def main() -> None:
    global server
    server = ModbusTcpServer(context, address=("0.0.0.0", 5020))
    print("Bottle line simulator on port 5020 (coil 0 = run, write 0 to stop)")
    asyncio.create_task(run_line())
    await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
