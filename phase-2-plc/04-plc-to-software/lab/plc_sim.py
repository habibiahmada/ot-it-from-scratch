"""A stand-in for OpenPLC: the bottle line program plus OpenPLC's Modbus map.

OpenPLC cannot be installed in this repo's test environment, so this script
behaves like an OpenPLC runtime that runs the bottle-line program from lesson
03. It scans every 50 ms (read inputs -> run logic -> write outputs) and
exposes the variables at the same Modbus addresses OpenPLC would use:

  IEC address  variable        Modbus area / address
  %IX0.0       bottle_sensor   discrete input 0
  %IX0.1       start_button    discrete input 1
  %IX0.2       stop_button     discrete input 2
  %QX0.0       conveyor_run    coil 0
  %QX0.1       box_full        coil 1
  %QX0.2       overtemp_alarm  coil 2
  %IW0         motor_temp_x10  input register 0      (452 = 45.2 C)
  %QW0         bottle_count    holding register 0    (starts at 120)
  %QW1         reject_count    holding register 1
  %QW2         bottles_in_box  holding register 2
  %MW0         boxes_filled    holding register 1024

Run:  uv run --with pymodbus==3.16.2 python plc_sim.py
"""

import asyncio
import logging
import time

from pymodbus.datastore import (
    ModbusDeviceContext,
    ModbusSequentialDataBlock,
    ModbusServerContext,
)
from pymodbus.server import ModbusTcpServer

PORT = 5020          # a real OpenPLC listens on 502
SCAN_S = 0.05        # task interval T#50ms

# Datastore blocks start at 1 because pymodbus adds 1 to the request address.
device = ModbusDeviceContext(
    di=ModbusSequentialDataBlock(1, [False] * 16),
    co=ModbusSequentialDataBlock(1, [False] * 16),
    ir=ModbusSequentialDataBlock(1, [452] + [0] * 15),
    hr=ModbusSequentialDataBlock(1, [0] * 1040),   # covers %QW0.. and %MW0 at 1024
)
context = ModbusServerContext(devices=device, single=True)

FC_COIL, FC_DI, FC_HR, FC_IR = 1, 2, 3, 4   # function codes used as area selectors

# pymodbus 3.16 copies the context into its own runtime store when the server
# is created, so the scan writes through server.context (same as lesson 02).
server: ModbusTcpServer


async def write(fc, addr, values):
    await server.context.async_setValues(0, fc, addr, values)


# PLC memory (what the program keeps between scans)
mem = {
    "run": False, "prev_sensor": False, "count": 120, "rejects": 0,
    "in_box": 0, "boxes": 0, "temp_x10": 452, "alarm": False,
}


def field_inputs(t: float) -> dict:
    """What the wires are doing t seconds after power-up (a scripted operator)."""
    start = 0.5 <= t < 0.8 or 26.0 <= t < 26.3       # START pressed twice
    stop = False
    sensor = (t % 0.4) < 0.15                         # a bottle every 0.4 s
    return {"bottle_sensor": sensor, "start_button": start, "stop_button": stop}


async def scan(t: float) -> None:
    # 1. read inputs into the input image (also shown on the discrete inputs)
    i = field_inputs(t)
    await write(FC_DI, 0, [i["bottle_sensor"], i["start_button"], i["stop_button"]])

    # 2. run logic
    m = mem
    m["run"] = (i["start_button"] or m["run"]) and not i["stop_button"] and not m["alarm"]
    # motor warms up while running, cools when stopped
    m["temp_x10"] += 1 if m["run"] and int(t / SCAN_S) % 4 == 0 else 0
    m["temp_x10"] -= 1 if not m["run"] and int(t / SCAN_S) % 2 == 0 and m["temp_x10"] > 452 else 0
    if m["temp_x10"] >= 520:          # 52.0 C: trip the alarm, conveyor stops
        m["alarm"] = True
    if m["alarm"] and m["temp_x10"] <= 480:
        m["alarm"] = False            # alarm clears, operator must press START again
    rising = i["bottle_sensor"] and not m["prev_sensor"]
    m["prev_sensor"] = i["bottle_sensor"]
    box_full = False
    if rising and m["run"]:
        m["count"] += 1
        if m["count"] % 10 == 0:
            m["rejects"] += 1         # every tenth bottle fails the fill check
        m["in_box"] += 1
        if m["in_box"] >= 24:
            m["in_box"], box_full = 0, True
            m["boxes"] += 1

    # 3. write outputs (and the registers OpenPLC would expose)
    await write(FC_COIL, 0, [m["run"], box_full, m["alarm"]])
    await write(FC_IR, 0, [m["temp_x10"]])
    await write(FC_HR, 0, [m["count"], m["rejects"], m["in_box"]])
    await write(FC_HR, 1024, [m["boxes"]])


async def scan_loop() -> None:
    t0 = time.monotonic()
    while True:
        await scan(time.monotonic() - t0)
        await asyncio.sleep(SCAN_S)


async def main() -> None:
    global server
    logging.getLogger("pymodbus").setLevel(logging.ERROR)
    server = ModbusTcpServer(context, address=("0.0.0.0", PORT))
    print(f"plc_sim: bottle line running, Modbus TCP on port {PORT}", flush=True)
    asyncio.create_task(scan_loop())
    await server.serve_forever()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
