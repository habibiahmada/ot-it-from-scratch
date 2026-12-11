"""Bottle-filling line simulator (Modbus TCP on port 5020).

Run:   uv run --with pymodbus==3.16.2 python simulator.py [port]

Same register map as lesson 02, but the values now move on their own so the
MQTT publisher has something to report:
  coil 0             conveyor run command (starts ON)
  discrete input 0   light sensor, ON for a moment when a bottle passes
  holding register 0 bottle count, starts at 120, +1 per bottle while running
  input register 0   motor temperature x10 (452 = 45.2 °C)
"""

import asyncio
import random
import sys

from pymodbus.datastore import (
    ModbusDeviceContext,
    ModbusSequentialDataBlock,
    ModbusServerContext,
)
from pymodbus.server import ModbusTcpServer

device = ModbusDeviceContext(
    co=ModbusSequentialDataBlock(1, [1] + [0] * 9),    # coil 0 = conveyor ON
    di=ModbusSequentialDataBlock(1, [0] * 10),         # discrete input 0 = sensor
    ir=ModbusSequentialDataBlock(1, [452] + [0] * 9),  # input register 0 = 45.2 °C
    hr=ModbusSequentialDataBlock(1, [120] + [0] * 9),  # holding register 0 = count
)
context = ModbusServerContext(devices=device, single=True)

# pymodbus quirk: blocks start at 1 so protocol address 0 is the first value.
COILS, DISCRETE, HOLDING, INPUT = 1, 2, 3, 4  # function codes used as area ids

# pymodbus 3.16 copies the context into its own runtime store when the server is
# created, so values must be read and written through server.context afterwards
# (the same pattern as lesson 02's line_simulator.py).
server: ModbusTcpServer  # created in main(), it needs a running event loop


async def get(area, addr):
    return (await server.context.async_getValues(0, area, addr, 1))[0]


async def put(area, addr, value):
    await server.context.async_setValues(0, area, addr, [value])


async def run_line():
    """Every 2 s a bottle passes the sensor while the conveyor runs."""
    while True:
        await asyncio.sleep(2)
        running = await get(COILS, 0)
        temp = await get(INPUT, 0)
        if running:
            await put(DISCRETE, 0, 1)
            count = await get(HOLDING, 0)
            await put(HOLDING, 0, (count + 1) & 0xFFFF)
            temp = min(temp + random.choice([0, 1, 2]), 700)
            await asyncio.sleep(0.3)
            await put(DISCRETE, 0, 0)
        else:
            temp = max(temp - 3, 250)  # motor cools down when stopped
        await put(INPUT, 0, temp)


PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5020


async def main():
    global server
    server = ModbusTcpServer(context, address=("0.0.0.0", PORT))
    print(f"Bottle line simulator on port {PORT} (conveyor ON, 1 bottle every 2 s)", flush=True)
    asyncio.create_task(run_line())
    await server.serve_forever()


asyncio.run(main())
