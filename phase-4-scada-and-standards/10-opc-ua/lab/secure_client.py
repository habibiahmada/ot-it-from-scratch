"""List the server's endpoints, then connect with Sign and Encrypt.

Run the server first, then:
    uv run --with asyncua==2.2.0 python secure_client.py

The client creates its own self-signed application certificate in ./pki
the first time it runs. Note: this demo server accepts any client
certificate. A real server keeps a trust list, and an administrator must
approve a new client certificate before it can connect.
"""

import asyncio
import socket
from pathlib import Path

from cryptography.x509.oid import ExtendedKeyUsageOID

from asyncua import Client, ua
from asyncua.crypto.cert_gen import setup_self_signed_certificate
from asyncua.crypto.security_policies import SecurityPolicyBasic256Sha256

URL = "opc.tcp://127.0.0.1:4840/bottle-line/"


async def main() -> None:
    # 1. Discovery: ask the server which endpoints it offers (GetEndpoints).
    print("--- endpoints offered by the server ---")
    for ep in await Client(url=URL).connect_and_get_server_endpoints():
        policy = ep.SecurityPolicyUri.split("#")[-1]
        tokens = ", ".join(t.TokenType.name for t in ep.UserIdentityTokens)
        print(f"{ep.SecurityMode.name:<15} {policy:<15} user tokens: {tokens}")

    # 2. Create the client's own certificate (its "ID card").
    host = socket.gethostname()
    app_uri = f"urn:{host}:ot-it-from-scratch:client"
    pki = Path("pki")
    pki.mkdir(exist_ok=True)
    await setup_self_signed_certificate(
        pki / "client-key.pem", pki / "client-cert.der", app_uri, host,
        [ExtendedKeyUsageOID.CLIENT_AUTH], {"organizationName": "ot-it-from-scratch"},
    )

    # 3. Connect with Basic256Sha256 + SignAndEncrypt.
    client = Client(url=URL)
    client.application_uri = app_uri
    await client.set_security(
        SecurityPolicyBasic256Sha256,
        certificate=str(pki / "client-cert.der"),
        private_key=str(pki / "client-key.pem"),
        mode=ua.MessageSecurityMode.SignAndEncrypt,
    )
    async with client:
        idx = await client.get_namespace_index("urn:ot-it-from-scratch:bottle-line")
        count = client.get_node(f"ns={idx};s=Line1.Filler.BottleCount")
        print("\n--- secure session ---")
        print(f"security mode: {client.security_policy.Mode.name}, "
              f"policy: {client.security_policy.URI.split('#')[-1]}")
        print(f"BottleCount = {await count.read_value()}")

        # 4. Try to write. The server marked the node read-only.
        try:
            await count.write_value(ua.Variant(0, ua.VariantType.UInt32))
            print("write accepted (it should not have been)")
        except ua.UaStatusCodeError as err:
            print(f"write refused: {type(err).__name__}")


if __name__ == "__main__":
    asyncio.run(main())
