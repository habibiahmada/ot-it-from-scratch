from pymodbus.server import StartTcpServer
from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusDeviceContext,
    ModbusServerContext,
)
# satu "PLC" dengan 4 area data, masing masing 10 alamat
device = ModbusDeviceContext(
    co=ModbusSequentialDataBlock(1, [0] * 10), # coil: perintah ON/OFF
    di=ModbusSequentialDataBlock(1, [0] * 10), # discrete input: sensor 
    ir=ModbusSequentialDataBlock(1, [452] + [0] * 9), # input register: suhu 45,2 °C
    hr=ModbusSequentialDataBlock(1, [120] + [0] * 9), # holding register: jumlah produk
)

context = ModbusServerContext(devices=device, single=True)

print("Simulator Modbus TCP jalan di port 5020")
StartTcpServer(
    context=context,
    address=("0.0.0.0", 5020)
)