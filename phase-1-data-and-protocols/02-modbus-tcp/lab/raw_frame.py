"""Send Modbus TCP requests by hand and print every byte.

No Modbus library here on purpose: this shows exactly what a library like
simonvetter/modbus puts on the wire for you.

Run the simulator first, then:   python3 raw_frame.py
"""

import socket
import struct


def frame(transaction_id: int, unit_id: int, pdu: bytes) -> bytes:
    # MBAP header: transaction id, protocol id (always 0), length (unit id + PDU), unit id
    return struct.pack(">HHHB", transaction_id, 0, len(pdu) + 1, unit_id) + pdu


def show(label: str, data: bytes) -> None:
    print(f"{label:9} {data.hex(' ')}")


def ask(sock: socket.socket, transaction_id: int, pdu: bytes) -> bytes:
    request = frame(transaction_id, 1, pdu)
    show("request", request)
    sock.sendall(request)
    header = sock.recv(7)                      # MBAP header is always 7 bytes
    _, _, length, _ = struct.unpack(">HHHB", header)
    body = sock.recv(length - 1)               # the rest: function code + data
    show("response", header + body)
    return body


with socket.create_connection(("localhost", 5020), timeout=2) as s:
    print("1) Read holding registers (function 3), start 0, quantity 3")
    body = ask(s, 1, struct.pack(">BHH", 3, 0, 3))
    fc, byte_count = body[0], body[1]
    values = struct.unpack(f">{byte_count // 2}H", body[2:])
    print(f"   function {fc}, {byte_count} data bytes, registers = {list(values)}\n")

    print("2) Read input register (function 4), start 0, quantity 1")
    body = ask(s, 2, struct.pack(">BHH", 4, 0, 1))
    temp = struct.unpack(">H", body[2:4])[0]
    print(f"   raw value {temp} -> {temp / 10:.1f} C\n")

    print("3) Read coils (function 1), start 0, quantity 8")
    body = ask(s, 3, struct.pack(">BHH", 1, 0, 8))
    print(f"   coil bits {body[2]:08b} (rightmost bit is coil 0)\n")

    print("4) Read a holding register that does not exist (address 500)")
    body = ask(s, 4, struct.pack(">BHH", 3, 500, 1))
    print(f"   function {body[0]} = 3 + 128 -> exception, code {body[1]}")
