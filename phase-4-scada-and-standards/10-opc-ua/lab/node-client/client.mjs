// The same browse / read / subscribe steps as client.py, with node-opcua.
// Run the Python server first, then:
//   npm install
//   node client.mjs
import {
  OPCUAClient, AttributeIds, ClientSubscription, ClientMonitoredItem,
  DataChangeFilter, DataChangeTrigger, DeadbandType, TimestampsToReturn,
  MessageSecurityMode, SecurityPolicy,
} from "node-opcua-client";

const url = "opc.tcp://127.0.0.1:4840/bottle-line/";
const client = OPCUAClient.create({
  endpointMustExist: false,
  securityMode: MessageSecurityMode.None,      // lab only, see the security section
  securityPolicy: SecurityPolicy.None,
});

await client.connect(url);
const session = await client.createSession();  // anonymous user

// Browse: like GET /Line1/Filler on a REST API that lists its children
const browse = await session.browse("ns=2;s=Line1.Filler");
for (const ref of browse.references) {
  console.log(`${ref.browseName.toString().padEnd(20)} ${ref.nodeId.toString()}`);
}

const temp = "ns=2;s=Line1.Filler.MotorTemperature";
const dv = await session.read({ nodeId: temp, attributeId: AttributeIds.Value });
console.log(`read MotorTemperature = ${dv.value.value} (${dv.statusCode.name})`);

const sub = ClientSubscription.create(session, {
  requestedPublishingInterval: 500, requestedMaxKeepAliveCount: 10,
  requestedLifetimeCount: 100, publishingEnabled: true,
});
const item = ClientMonitoredItem.create(
  sub,
  { nodeId: temp, attributeId: AttributeIds.Value },
  {
    samplingInterval: 250, queueSize: 1, discardOldest: true,
    filter: new DataChangeFilter({
      trigger: DataChangeTrigger.StatusValue,
      deadbandType: DeadbandType.Absolute, deadbandValue: 0.5,
    }),
  },
  TimestampsToReturn.Both,
);
const t0 = Date.now();
item.on("changed", (v) =>
  console.log(`+${((Date.now() - t0) / 1000).toFixed(1)}s MotorTemperature -> ${v.value.value}`));

await new Promise((r) => setTimeout(r, 12000));
await sub.terminate();
await session.close();
await client.disconnect();
