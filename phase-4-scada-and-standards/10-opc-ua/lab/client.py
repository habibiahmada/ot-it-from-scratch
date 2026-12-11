"""Browse, read and subscribe to the bottle-line OPC UA server.

Run the server first, then:
    uv run --with asyncua==2.2.0 python client.py

Step 1 browses the address space from the Objects folder, like listing folders.
Step 2 reads three values once.
Step 3 creates one subscription (publishing interval 500 ms) with three
monitored items. MotorTemperature uses an absolute deadband of 0.5, so the
server only reports it when it moved more than 0.5 degrees.
"""

import asyncio
import time

from asyncua import Client, Node, ua

URL = "opc.tcp://127.0.0.1:4840/bottle-line/"
NS_URI = "urn:ot-it-from-scratch:bottle-line"


async def browse(node: Node, depth: int = 0) -> None:
    name = (await node.read_browse_name()).to_string()
    cls = await node.read_node_class()
    line = f"{'  ' * depth}{name:<{40 - 2 * depth}} {cls.name:<9} {node.nodeid.to_string()}"
    if cls == ua.NodeClass.Variable:
        dv = await node.read_data_value()
        line += f"  = {dv.Value.Value!r} ({dv.Value.VariantType.name})"
    print(line)
    if depth > 0 and node.nodeid.NamespaceIndex == 0:
        return                          # standard nodes (Server, Aliases...): hundreds of children, skip
    for child in await node.get_children():
        await browse(child, depth + 1)


class Printer:
    """asyncua calls this for every notification the server publishes."""

    def __init__(self, t0: float):
        self.t0 = t0

    def datachange_notification(self, node: Node, val, data) -> None:
        name = node.nodeid.Identifier.split(".")[-1]
        print(f"[client] +{time.monotonic() - self.t0:4.1f}s  {name:<16} -> {val}")


async def main() -> None:
    async with Client(url=URL) as client:
        idx = await client.get_namespace_index(NS_URI)
        print(f"connected, namespace {NS_URI} has index {idx}\n")

        print("--- 1. browse from Objects ---")
        await browse(client.nodes.objects)

        print("\n--- 2. read once ---")
        count = client.get_node(f"ns={idx};s=Line1.Filler.BottleCount")
        temp = client.get_node(f"ns={idx};s=Line1.Filler.MotorTemperature")
        running = client.get_node(f"ns={idx};s=Line1.Filler.ConveyorRunning")
        for n in (count, temp, running):
            dv = await n.read_data_value()
            print(f"{n.nodeid.to_string():<40} value={dv.Value.Value!r:<6} "
                  f"status={dv.StatusCode.name} source_time={dv.SourceTimestamp}")
        unit = await temp.get_child(f"{idx}:EngineeringUnit")
        print(f"MotorTemperature unit: {await unit.read_value()}")

        print("\n--- 3. subscribe for 12 s ---")
        t0 = time.monotonic()
        sub = await client.create_subscription(500, Printer(t0))
        await sub.subscribe_data_change([count, running])
        await sub.deadband_monitor(temp, 0.5)      # absolute deadband: report only moves > 0.5
        await asyncio.sleep(12)
        await sub.delete()


if __name__ == "__main__":
    asyncio.run(main())
