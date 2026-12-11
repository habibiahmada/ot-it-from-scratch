from pymodbus.server import StartTcpServer
from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusDeviceContext,
    ModbusServerContext,
)
# one "PLC" with 4 data areas, 10 addresses each
device = ModbusDeviceContext(
    co=ModbusSequentialDataBlock(1, [0] * 10), # coil: ON/OFF command
    di=ModbusSequentialDataBlock(1, [0] * 10), # discrete input: sensor
    ir=ModbusSequentialDataBlock(1, [452] + [0] * 9), # input register: temperature 45.2 °C
    hr=ModbusSequentialDataBlock(1, [120] + [0] * 9), # holding register: product count
)

context = ModbusServerContext(devices=device, single=True)

print("Modbus TCP simulator running on port 5020")
StartTcpServer(
    context=context,
    address=("0.0.0.0", 5020)
)