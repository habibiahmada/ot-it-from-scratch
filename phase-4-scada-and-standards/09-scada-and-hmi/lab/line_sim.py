"""Fake PLC for the bottle line with a scripted motor temperature.

Run:   uv run --with pymodbus==3.16.2 python line_sim.py

Register map (protocol addresses, all start at 0), same as lessons 01 and 02:
  coil 0              conveyor run command      (1 = run)
  discrete input 0    bottle sensor             (ON while a bottle is in the beam)
  input register 0    motor temperature x10     (452 = 45.2 C)
  holding register 0  bottle count              (starts at 120)

Every 0.5 s the simulator takes the next step of a scripted temperature curve:
warm up, wobble around 80 C (to show why alarms need a deadband), overheat,
then cool down. The curve repeats forever.
"""

import asyncio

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
COILS, DISCRETE_INPUTS, HOLDING, INPUT = 1, 2, 3, 4

# temperature in tenths of a degree, one value per 0.5 s step
CURVE = (
    [452] * 4                                   # normal
    + list(range(500, 800, 50))                 # warming up: 50.0 .. 75.0
    + [790, 803, 797, 805, 799, 802, 796]       # wobbling around 80.0
    + [815, 832, 851, 864, 870, 868]            # really too hot
    + list(range(820, 440, -60))                # cooling down: 82.0 .. 46.0
    + [452] * 4
)

server: ModbusTcpServer


async def run_line() -> None:
    step = 0
    while True:
        temp = CURVE[step % len(CURVE)]
        await server.context.async_setValues(0, INPUT, 0, [temp])
        count = (await server.context.async_getValues(0, HOLDING, 0, 1))[0]
        await server.context.async_setValues(0, HOLDING, 0, [(count + 1) & 0xFFFF])
        await server.context.async_setValues(0, DISCRETE_INPUTS, 0, [step % 2])
        step += 1
        await asyncio.sleep(0.5)


async def main() -> None:
    global server
    server = ModbusTcpServer(context, address=("127.0.0.1", 5020))
    print(f"Bottle line simulator on port 5020, temperature curve has {len(CURVE)} steps", flush=True)
    asyncio.create_task(run_line())
    await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
