"""A read-only Modbus TCP proxy: reads pass through, writes are refused.

Run (with a Modbus server on 127.0.0.1:5020, e.g. ../../09-scada-and-hmi/lab/line_sim.py):
    python3 readonly_proxy.py

Clients connect to port 5021 instead of 5020. The proxy reads each request,
looks at the function code and:
  - forwards function codes 1-4 (read coils, discrete inputs, holding
    registers, input registers) to the real server and returns the answer;
  - answers everything else itself with exception code 01 ILLEGAL FUNCTION,
    so a write never reaches the PLC.
No libraries needed: a Modbus TCP frame is a 7-byte MBAP header + the PDU.
"""

import asyncio
import struct

LISTEN = ("127.0.0.1", 5021)
UPSTREAM = ("127.0.0.1", 5020)
ALLOWED = {1: "read coils", 2: "read discrete inputs", 3: "read holding registers",
           4: "read input registers"}
ILLEGAL_FUNCTION = 0x01


async def read_frame(reader: asyncio.StreamReader) -> bytes:
    header = await reader.readexactly(7)                 # transaction, protocol, length, unit
    length = struct.unpack(">H", header[4:6])[0]
    return header + await reader.readexactly(length - 1)  # length counts unit id + PDU


async def handle(client_r: asyncio.StreamReader, client_w: asyncio.StreamWriter) -> None:
    peer = client_w.get_extra_info("peername")
    up_r, up_w = await asyncio.open_connection(*UPSTREAM)
    try:
        while True:
            frame = await read_frame(client_r)
            tid, unit, fc = struct.unpack(">H", frame[0:2])[0], frame[6], frame[7]
            if fc in ALLOWED:
                print(f"ALLOW  {peer[0]} tid={tid} fc={fc} ({ALLOWED[fc]})", flush=True)
                up_w.write(frame)
                await up_w.drain()
                client_w.write(await read_frame(up_r))
            else:
                print(f"BLOCK  {peer[0]} tid={tid} fc={fc} (write or unknown) -> exception 01", flush=True)
                # MBAP: same transaction id, protocol 0, length 3 (unit + fc + code)
                client_w.write(struct.pack(">HHHBBB", tid, 0, 3, unit, fc | 0x80, ILLEGAL_FUNCTION))
            await client_w.drain()
    except asyncio.IncompleteReadError:
        pass                                             # client closed the connection
    finally:
        up_w.close()
        client_w.close()


async def main() -> None:
    server = await asyncio.start_server(handle, *LISTEN)
    print(f"read-only proxy on {LISTEN[0]}:{LISTEN[1]} -> {UPSTREAM[0]}:{UPSTREAM[1]}", flush=True)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
