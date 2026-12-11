"""Try reads and writes through the read-only proxy, then check the PLC.

Run (simulator on 5020 and readonly_proxy.py on 5021 already running):
    uv run --with pymodbus==3.16.2 python try_proxy.py
"""

import asyncio

from pymodbus.client import AsyncModbusTcpClient


def show(label: str, rr) -> None:
    if rr.isError():
        print(f"{label:<38} REFUSED  function code 0x{rr.function_code:02X}, exception code {rr.exception_code:02d}")
    else:
        value = rr.bits[0] if hasattr(rr, "bits") and rr.bits else rr.registers[0]
        print(f"{label:<38} OK       value {value}")


async def main() -> None:
    proxy = AsyncModbusTcpClient("127.0.0.1", port=5021)
    await proxy.connect()
    print("--- through the proxy (port 5021) ---")
    show("read holding register 0 (count)", await proxy.read_holding_registers(0, count=1))
    show("read input register 0 (temp x10)", await proxy.read_input_registers(0, count=1))
    show("read coil 0 (conveyor run)", await proxy.read_coils(0, count=1))
    show("write coil 0 = OFF (stop conveyor)", await proxy.write_coil(0, False))
    show("write holding register 0 = 0 (reset)", await proxy.write_register(0, 0))
    proxy.close()

    direct = AsyncModbusTcpClient("127.0.0.1", port=5020)
    await direct.connect()
    print("--- straight from the simulator (port 5020) ---")
    show("read coil 0 (conveyor run)", await direct.read_coils(0, count=1))
    show("read holding register 0 (count)", await direct.read_holding_registers(0, count=1))
    direct.close()


if __name__ == "__main__":
    asyncio.run(main())
