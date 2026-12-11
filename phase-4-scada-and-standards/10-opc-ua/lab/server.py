"""An OPC UA server that exposes the bottle-filling line.

Run:   uv run --with asyncua==2.2.0 python server.py

Address space (under the standard Objects folder):
  Line1                      Object
    Filler                   Object
      BottleCount            Variable, UInt32, starts at 120
      MotorTemperature       Variable, Double, degrees Celsius
        EngineeringUnit      Property, String "degC"
      ConveyorRunning        Variable, Boolean

Endpoints: opc.tcp://127.0.0.1:4840/bottle-line/
  - SecurityPolicy None, mode None             (for quick experiments only)
  - Basic256Sha256, mode SignAndEncrypt        (certificates are created in ./pki)

Every variable is read-only for clients. The values change once per second.
"""

import asyncio
import logging
import socket
from pathlib import Path

from cryptography.x509.oid import ExtendedKeyUsageOID

from asyncua import Server, ua
from asyncua.crypto.cert_gen import setup_self_signed_certificate

NS_URI = "urn:ot-it-from-scratch:bottle-line"
ENDPOINT = "opc.tcp://127.0.0.1:4840/bottle-line/"

# Motor temperature for each second: small wobbles, then a real rise.
TEMPS = [45.2, 45.3, 45.2, 45.4, 45.3, 45.9, 46.6, 47.5, 47.6, 47.4, 48.8, 50.1]


async def main() -> None:
    logging.basicConfig(level=logging.WARNING)
    server = Server()
    await server.init()
    server.set_endpoint(ENDPOINT)
    server.set_server_name("Bottle line demo server")

    # Security: offer an insecure endpoint for the first lab steps and a
    # signed + encrypted one. A real plant would remove NoSecurity.
    host = socket.gethostname()
    app_uri = f"urn:{host}:ot-it-from-scratch:server"
    await server.set_application_uri(app_uri)
    server.set_security_policy([
        ua.SecurityPolicyType.NoSecurity,
        ua.SecurityPolicyType.Basic256Sha256_SignAndEncrypt,
    ])
    pki = Path("pki")
    pki.mkdir(exist_ok=True)
    await setup_self_signed_certificate(
        pki / "server-key.pem", pki / "server-cert.der", app_uri, host,
        [ExtendedKeyUsageOID.CLIENT_AUTH, ExtendedKeyUsageOID.SERVER_AUTH],
        {"organizationName": "ot-it-from-scratch"},
    )
    await server.load_certificate(str(pki / "server-cert.der"))
    await server.load_private_key(str(pki / "server-key.pem"))

    # Our own namespace. The server gives it an index (2 here); NodeIds
    # like ns=2;s=Line1.Filler.BottleCount use that index.
    idx = await server.register_namespace(NS_URI)

    line = await server.nodes.objects.add_object(ua.NodeId("Line1", idx), ua.QualifiedName("Line1", idx))
    filler = await line.add_object(ua.NodeId("Line1.Filler", idx), ua.QualifiedName("Filler", idx))
    count = await filler.add_variable(
        ua.NodeId("Line1.Filler.BottleCount", idx), ua.QualifiedName("BottleCount", idx),
        ua.Variant(120, ua.VariantType.UInt32))
    temp = await filler.add_variable(
        ua.NodeId("Line1.Filler.MotorTemperature", idx), ua.QualifiedName("MotorTemperature", idx),
        ua.Variant(TEMPS[0], ua.VariantType.Double))
    await temp.add_property(
        ua.NodeId("Line1.Filler.MotorTemperature.EngineeringUnit", idx),
        ua.QualifiedName("EngineeringUnit", idx), "degC")
    running = await filler.add_variable(
        ua.NodeId("Line1.Filler.ConveyorRunning", idx), ua.QualifiedName("ConveyorRunning", idx),
        ua.Variant(True, ua.VariantType.Boolean))
    # Note: no set_writable() calls. Clients can read and subscribe, not write.

    print(f"OPC UA server listening on {ENDPOINT} (namespace {NS_URI} = ns={idx})", flush=True)
    async with server:
        second, bottles = 0, 120
        while True:
            await asyncio.sleep(1)
            second += 1
            t = TEMPS[second % len(TEMPS)]
            r = not (8 <= second % 20 < 11)          # the conveyor stops for 3 s every 20 s
            if r:
                bottles += 1                         # one bottle per second while running
            await count.write_value(ua.Variant(bottles, ua.VariantType.UInt32))
            await temp.write_value(ua.Variant(t, ua.VariantType.Double))
            await running.write_value(ua.Variant(r, ua.VariantType.Boolean))
            print(f"[server] t={second:2d}s  BottleCount={bottles}  MotorTemperature={t}  ConveyorRunning={r}",
                  flush=True)


if __name__ == "__main__":
    asyncio.run(main())
