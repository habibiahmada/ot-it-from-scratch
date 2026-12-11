# 10 · OPC UA

[← Previous: SCADA and HMI](../09-scada-and-hmi/) · [Curriculum](../../README.md) · [Next: OT security →](../11-ot-security/)

Modbus gives you numbered boxes and nothing else: you need a separate document to know that input register 0 is a temperature in tenths of a degree. OPC UA (Open Platform Communications Unified Architecture) is a newer industrial standard in which the server describes its own data: names, types, units, structure, and who may read or write. In this lesson you run an OPC UA server for the bottle line, browse it like a folder tree, subscribe to changes with a deadband, and connect with signed and encrypted messages, from Python and from Node.js.

![Animation: a client browses an OPC UA server step by step: Objects, then Line1, then Filler, then three variables, and the attribute card shows NodeClass, DataType, Value and AccessLevel](images/opcua-browse.gif)

*Browsing the lab server. Each step is one Browse request; the server answers with the node's references. The client did not need a register map to find `MotorTemperature`, its data type or its unit.*

## What you will learn

- [OPC UA in one page](#opc-ua-in-one-page)
- [Address space and nodes](#address-space-and-nodes)
- [Subscriptions](#subscriptions)
- [OPC UA security](#opc-ua-security)
- [node-opcua or asyncua](#node-opcua-or-asyncua)
- [Hands-on lab: a bottle line OPC UA server](#hands-on-lab-a-bottle-line-opc-ua-server)
- [Common mistakes](#common-mistakes)
- [Check your understanding](#check-your-understanding)
- [Further reading](#further-reading)
- [Image credits](#image-credits)

## Before you start

- Lessons 01 and 02 (the bottle line and Modbus). Lesson 09 helps for tags and deadbands.
- Python 3.12 with [uv](https://docs.astral.sh/uv/). The lab uses `asyncua==2.2.0`.
- Optional: Node.js 22 for the node-opcua client (`node-opcua-client` 2.192.0).
- Port 4840 must be free on your machine.

## OPC UA in one page

OPC UA is maintained by the OPC Foundation and published as the IEC 62541 series. The specification is split into numbered parts; you will see references like *Part 4, Services*. All parts are readable for free at [reference.opcfoundation.org](https://reference.opcfoundation.org/).

The ideas you need, and how they relate:

- An **OPC UA server** runs on a PLC, a gateway or a PC. It exposes data as an **address space**: a graph of nodes.
- An **OPC UA client** (a SCADA system, an MES, your backend) connects to an **endpoint**, a URL such as `opc.tcp://127.0.0.1:4840/bottle-line/`. `opc.tcp` is the binary TCP transport. Port 4840 is the port the specification lists for the discovery endpoint (`opc.tcp://localhost:4840/UADiscovery` in Part 6), and it is the usual default; a server may use any port.
- The client first opens a **secure channel** (encryption and signing, or none), then a **session** (who the user is), then calls **services**: Browse, Read, Write, CreateSubscription, Call and more.

| | Modbus TCP | OPC UA |
|---|---|---|
| Data model | Four tables of numbered bits and 16-bit registers | A graph of named, typed nodes |
| Discovery | None; you need the register map | Browse the server |
| Types and units | Agreed on paper | Stored in the server (DataType, properties) |
| Change notification | None; you poll | Subscriptions |
| Security | None in the protocol | Certificates, signing, encryption, user login |
| Default port | 502 | 4840 |

Modbus is not going away: it is simple and everywhere. Many newer PLCs and machines offer an OPC UA server as well, and industry groups publish *companion specifications*: standard OPC UA information models for one kind of machine, so every vendor exposes the same node names.

## Address space and nodes

The **address space** is everything a server exposes, organised as nodes connected by references. It looks like a folder tree when you browse it, but it is really a graph: one node can be reached by more than one path.

### Nodes and node classes

Every node has a **NodeClass**, which says what kind of thing it is. Part 3 of the specification defines eight:

| NodeClass | What it is | Bottle line example |
|---|---|---|
| Object | A thing that groups other nodes | `Line1`, `Filler` |
| Variable | A value that can be read, written or subscribed to | `MotorTemperature` |
| Method | A function the client can call | `ResetCounter()` (not in our lab) |
| ObjectType | A template for Objects | `FillerType` |
| VariableType | A template for Variables | `BaseDataVariableType` |
| ReferenceType | A kind of link between nodes | `HasComponent`, `Organizes` |
| DataType | A data type | `Double`, `UInt32` |
| View | A filtered subset of the address space | (rare in practice) |

A node also has **attributes**. Every node has `NodeId`, `NodeClass`, `BrowseName` and `DisplayName`. A Variable adds `Value`, `DataType`, `AccessLevel` and others. Reading a value in OPC UA means reading the `Value` attribute of a Variable node.

### NodeIds

A **NodeId** is the unique ID of a node inside one server. It has two parts:

- a **namespace index**, `ns=2`, which points into the server's namespace array. Index 0 is always the OPC UA standard namespace. Your own nodes live in a namespace you register with a URI, here `urn:ot-it-from-scratch:bottle-line`;
- an **identifier**, which can be numeric, string, GUID or opaque bytes.

The string form is defined in Part 6:

| Form | Example | Meaning |
|---|---|---|
| Numeric | `i=85` | Node 85 in namespace 0 (the Objects folder). `ns=0;` is left out. |
| Numeric with namespace | `ns=2;i=1001` | Node 1001 in namespace 2 |
| String | `ns=2;s=Line1.Filler.MotorTemperature` | A readable string ID |
| GUID | `g=09087e75-8e5e-499b-954f-f2a9603db28a` | A GUID ID |
| Opaque | `b=M/RbKBsRVkePCePcx24oRA==` | Base64 bytes |
| By URI | `nsu=urn:ot-it-from-scratch:bottle-line;s=Line1` | Namespace given by URI instead of index |

Part 3 warns that a server may assign a different namespace index in a later session. The URI is what stays fixed. That is why the lab client asks for the index first:

```python
idx = await client.get_namespace_index("urn:ot-it-from-scratch:bottle-line")
temp = client.get_node(f"ns={idx};s=Line1.Filler.MotorTemperature")
```

### References

Nodes are linked by **references**, and each reference has a type. Browsing the lab server shows three kinds:

- `Organizes`: the Objects folder organizes `Line1`;
- `HasComponent`: `Line1` has the component `Filler`, and `Filler` has the components `BottleCount`, `MotorTemperature`, `ConveyorRunning`;
- `HasProperty`: `MotorTemperature` has the property `EngineeringUnit`. A property is a small Variable that describes its parent.

This is how the unit travels with the value. In Modbus, "°C, scale 0.1" lives in a PDF. In OPC UA the client can find it by browsing.

### What happens when a client browses

1. The client sends a Browse request for one node, for example `i=85` (Objects).
2. The server returns that node's references: target NodeId, BrowseName, NodeClass and reference type.
3. The client picks a child and browses again, or reads its attributes.

The animation at the top of this lesson shows exactly these steps for the lab server.

### The web developer comparison

Browsing is close to a REST API with discoverable resources (HATEOAS): `GET /` returns links, you follow `Line1`, then `Filler`, and each resource tells you its type. NodeIds are like resource URLs, and namespaces are like base URLs for different APIs on the same host. GraphQL introspection is another fair comparison: you can ask the server what exists before asking for values. The honest difference: OPC UA is a stateful binary protocol over a long-lived connection, not stateless HTTP.

## Subscriptions

Polling means asking "what is the value now?" again and again. A **subscription** inverts that: the client tells the server what it cares about, and the server sends **notifications** only when something changed.

### The three objects involved

- A **session** belongs to one client connection and one user.
- A **subscription** lives inside a session. It has a **publishing interval**: how often the server may send a batch of notifications to the client, for example every 500 ms.
- A **monitored item** lives inside a subscription and watches one attribute of one node, usually a Value. It has its own **sampling interval**: how often the server checks the value, for example every 250 ms. It also has a **queue** for notifications waiting to be published, and an optional **filter**.

Part 4 describes the sampling interval as a best-effort target: the server may sample faster or slower depending on what its data source supports.

### Deadband filters

A **DataChangeFilter** decides which samples produce a notification. Its `deadbandType` is:

- `0` None: every change is reported;
- `1` Absolute: report when `|last reported value - current value| > deadbandValue`;
- `2` Percent: like absolute, but as a percentage of the variable's engineering range.

Deadbands only work on numeric variables.

![Animation: the server samples MotorTemperature each second; samples within 0.5 of the last reported value are filtered out, larger changes are sent to the client](images/subscription-deadband.gif)

*The amber band is the last reported value ± 0.5. Grey samples fall inside it and never leave the server. Blue samples fall outside, become notifications and move the band. These are the values the lab server writes.*

### What happens step by step

Using the lab values (absolute deadband 0.5):

1. The subscription starts; the server sends the current value, 45.2.
2. The value goes to 45.3, 45.2, 45.4, 45.3. Every change is 0.2 or less from 45.2: no notification.
3. 45.9 differs by 0.7: notification. The reference value is now 45.9.
4. 46.6 and 47.5 each differ by more than 0.5: notifications.
5. 47.6 and 47.4 are within 0.5 of 47.5: no notifications.
6. 48.8, 50.1 and the drop to 45.2 are all reported.

Twelve server-side changes produce six notifications plus the initial value. The lab output below shows exactly this.

If nothing changes for a while, the server still sends an empty keep-alive message after a configurable number of publishing intervals, so the client knows the connection is alive.

### Why factories do it this way

A SCADA system may watch 100 000 values. Most of them barely move. Subscriptions with deadbands send only what matters, sampling stays close to the device, and the network carries a fraction of the traffic that polling would need. This is the same deadband idea as the historian and the alarm in lesson 09, applied at the protocol level.

### The web developer comparison

A subscription is close to a WebSocket or Server-Sent Events stream with server-side filtering: you subscribe once and receive pushes. The publishing interval is like batching messages every 500 ms instead of sending each one. Compared with MQTT (lesson 05): MQTT pushes whatever the publisher sends to a topic through a broker; an OPC UA client subscribes directly to the server and tells *it* how to sample and filter. MQTT needs no direct connection between producer and consumer; OPC UA gives you types, browsing and per-item filters.

## OPC UA security

Security is built into OPC UA itself, not added as a separate TLS layer. It has three layers that work together:

1. **Application authentication.** Every OPC UA application, client and server, has an **application instance certificate** (an X.509 certificate, like the ones HTTPS uses). Each side checks the other's certificate against a **trust list**. An unknown client is rejected until an administrator trusts its certificate.
2. **Message security.** The **security mode** decides what happens to each message. Part 4 defines:
   - `None`: no security;
   - `Sign`: messages are signed, so tampering is detected, but anyone on the network can read them;
   - `SignAndEncrypt`: messages are signed and encrypted.

   The **security policy** picks the algorithms, for example `Basic256Sha256` or `Aes256_Sha256_RsaPss`. The older policies `Basic128Rsa15` and `Basic256` were deprecated in OPC UA 1.04 because they rely on SHA-1; asyncua still lists them for old devices, but do not enable them.
3. **User authentication.** In ActivateSession the client sends a **user identity token**: Anonymous, UserName (username and password), X509 (a user certificate) or IssuedToken (for example from an identity provider). The server then applies user rights, for example read-only for operators' dashboards.

### What happens when a client connects

![Animation: sequence diagram between client and server: HEL, ACK, OPN request and response, then CreateSession, ActivateSession and Read as encrypted MSG messages; lock icons appear on both sides after the OPN exchange](images/secure-channel-handshake.gif)

*A simplified SignAndEncrypt connection. After the two OPN messages both sides hold the same symmetric keys, and everything after that travels encrypted.*

1. **HEL / ACK**: the client says hello with the endpoint URL and buffer sizes; the server acknowledges. Nothing secret yet.
2. **OPN, OpenSecureChannel**: the client sends its certificate and a random **nonce** (a number used once). The request is signed with the client's private key and encrypted with the server's public key. The server answers with its own nonce.
3. Both sides derive the same symmetric keys from the two nonces (Part 6 describes the key derivation). Those keys sign and encrypt every following message, which is much faster than public-key encryption.
4. **CreateSession**: the client sends another nonce; the server proves it owns its certificate by signing that nonce, and returns its endpoints so the client can check nothing was downgraded.
5. **ActivateSession**: the client proves it owns its certificate and sends the user identity token.
6. **MSG**: normal service calls such as Read, Browse and Publish.

The secure channel renews its keys before the token lifetime runs out; Part 4 says the client requests a new token after 75 % of the lifetime has passed.

### Endpoints

A server announces one **endpoint** for each combination of security mode and policy it accepts. The lab server offers two:

```text
None_           None            user tokens: Anonymous, Certificate, UserName
SignAndEncrypt  Basic256Sha256  user tokens: Anonymous, Certificate, UserName
```

A client picks one. In a plant, remove the `None` endpoint and anonymous access as soon as your setup works; `None` exists for testing and for trusted, isolated networks.

### Why factories do it this way

OPC UA is meant to cross network boundaries: from a machine to a SCADA server, from the plant to the DMZ (lesson 11), sometimes to the cloud. Building authentication and encryption into the protocol means it does not rely on the network being trusted. Certificates per application also mean that a stolen password is not enough; the attacker also needs a trusted certificate.

### The web developer comparison

It is close to HTTPS with mutual TLS (mTLS): both sides have certificates and both verify them. The OPN exchange plays the role of the TLS handshake, symmetric keys protect the bulk traffic, and ActivateSession is like sending a bearer token or basic auth after the TLS connection is up. The difference: in OPC UA the client certificate is mandatory for Sign and SignAndEncrypt, and servers commonly keep an explicit list of trusted client applications.

## node-opcua or asyncua

You will rarely implement OPC UA yourself; use a mature library.

| | asyncua (Python) | node-opcua (Node.js / TypeScript) |
|---|---|---|
| Package | `asyncua` on PyPI (project opcua-asyncio, FreeOpcUa) | `node-opcua`, or just `node-opcua-client` |
| Version used here | 2.2.0 | 2.192.0 |
| Client and server | Both | Both |
| Style | `async`/`await` | Promises / `async`/`await` |
| Good fit | Scripts, data pipelines, quick servers | TypeScript backends, Next.js-adjacent services |

The API calls used in this lesson, all run while writing it:

**asyncua (client)**

| Task | Call |
|---|---|
| Connect | `async with Client(url=URL) as client:` |
| Namespace index | `await client.get_namespace_index(uri)` |
| Node by id | `client.get_node("ns=2;s=Line1.Filler.BottleCount")` |
| Browse | `await node.get_children()`, `await node.read_browse_name()`, `await node.read_node_class()` |
| Read | `await node.read_value()`, `await node.read_data_value()` |
| Subscribe | `sub = await client.create_subscription(500, handler)` then `await sub.subscribe_data_change(nodes)` |
| Deadband | `await sub.deadband_monitor(node, 0.5)` (absolute; pass `deadbandtype=2` for percent) |
| Security | `await client.set_security(SecurityPolicyBasic256Sha256, certificate=..., private_key=..., mode=ua.MessageSecurityMode.SignAndEncrypt)` |

The handler is any object with a `datachange_notification(self, node, val, data)` method.

**asyncua (server)**

| Task | Call |
|---|---|
| Create | `server = Server(); await server.init(); server.set_endpoint(url)` |
| Namespace | `idx = await server.register_namespace(uri)` |
| Object | `await parent.add_object(ua.NodeId("Line1", idx), ua.QualifiedName("Line1", idx))` |
| Variable | `await parent.add_variable(nodeid, qname, ua.Variant(120, ua.VariantType.UInt32))` |
| Property | `await var.add_property(nodeid, qname, "degC")` |
| Writable | `await var.set_writable()` (the lab deliberately never calls it) |
| Update | `await var.write_value(...)` |

**node-opcua (client)**: `OPCUAClient.create({...})`, `client.connect(url)`, `client.createSession()`, `session.browse(nodeId)`, `session.read({ nodeId, attributeId: AttributeIds.Value })`, `ClientSubscription.create(session, {...})`, `ClientMonitoredItem.create(sub, item, { samplingInterval, queueSize, filter: new DataChangeFilter({...}) }, TimestampsToReturn.Both)` and the `"changed"` event.

## Hands-on lab: a bottle line OPC UA server

The code is in [`lab/`](lab/). Run each command from that folder.

### 1. Start the server

```bash
cd phase-4-scada-and-standards/10-opc-ua/lab
uv run --with asyncua==2.2.0 python server.py
```

The first start creates a self-signed server certificate in `pki/`. Expected output (one line per second):

```text
OPC UA server listening on opc.tcp://127.0.0.1:4840/bottle-line/ (namespace urn:ot-it-from-scratch:bottle-line = ns=2)
[server] t= 1s  BottleCount=121  MotorTemperature=45.3  ConveyorRunning=True
[server] t= 2s  BottleCount=122  MotorTemperature=45.2  ConveyorRunning=True
[server] t= 3s  BottleCount=123  MotorTemperature=45.4  ConveyorRunning=True
[server] t= 4s  BottleCount=124  MotorTemperature=45.3  ConveyorRunning=True
[server] t= 5s  BottleCount=125  MotorTemperature=45.9  ConveyorRunning=True
[server] t= 6s  BottleCount=126  MotorTemperature=46.6  ConveyorRunning=True
[server] t= 7s  BottleCount=127  MotorTemperature=47.5  ConveyorRunning=True
[server] t= 8s  BottleCount=127  MotorTemperature=47.6  ConveyorRunning=False
[server] t= 9s  BottleCount=127  MotorTemperature=47.4  ConveyorRunning=False
[server] t=10s  BottleCount=127  MotorTemperature=48.8  ConveyorRunning=False
[server] t=11s  BottleCount=128  MotorTemperature=50.1  ConveyorRunning=True
[server] t=12s  BottleCount=129  MotorTemperature=45.2  ConveyorRunning=True
```

The conveyor stops for 3 s every 20 s, and the bottle count only grows while it runs.

### 2. Browse, read and subscribe

In a second terminal, within a few seconds of starting the server:

```bash
uv run --with asyncua==2.2.0 python client.py
```

Output from the run while writing this lesson (the first line is a harmless asyncua notice on stderr):

```text
Requested session timeout to be 3600000ms, got 600000ms instead
connected, namespace urn:ot-it-from-scratch:bottle-line has index 2

--- 1. browse from Objects ---
0:Objects                                Object    i=85
  0:Locations                            Object    i=31915
  0:Server                               Object    i=2253
  0:Aliases                              Object    i=23470
  2:Line1                                Object    ns=2;s=Line1
    2:Filler                             Object    ns=2;s=Line1.Filler
      2:BottleCount                      Variable  ns=2;s=Line1.Filler.BottleCount  = 122 (UInt32)
      2:MotorTemperature                 Variable  ns=2;s=Line1.Filler.MotorTemperature  = 45.2 (Double)
        2:EngineeringUnit                Variable  ns=2;s=Line1.Filler.MotorTemperature.EngineeringUnit  = 'degC' (String)
      2:ConveyorRunning                  Variable  ns=2;s=Line1.Filler.ConveyorRunning  = True (Boolean)

--- 2. read once ---
ns=2;s=Line1.Filler.BottleCount          value=122    status=Good source_time=2026-12-11 11:30:11.191623+00:00
ns=2;s=Line1.Filler.MotorTemperature     value=45.2   status=Good source_time=2026-12-11 11:30:11.191642+00:00
ns=2;s=Line1.Filler.ConveyorRunning      value=True   status=Good source_time=2026-12-11 11:30:11.191659+00:00
MotorTemperature unit: degC

--- 3. subscribe for 12 s ---
[client] + 0.0s  BottleCount      -> 122
[client] + 0.0s  ConveyorRunning  -> True
[client] + 0.5s  MotorTemperature -> 45.2
[client] + 0.5s  BottleCount      -> 123
[client] + 1.5s  BottleCount      -> 124
[client] + 2.5s  BottleCount      -> 125
[client] + 2.5s  MotorTemperature -> 45.9
[client] + 3.5s  BottleCount      -> 126
[client] + 3.5s  MotorTemperature -> 46.6
[client] + 4.5s  BottleCount      -> 127
[client] + 4.5s  MotorTemperature -> 47.5
[client] + 5.5s  ConveyorRunning  -> False
[client] + 7.5s  MotorTemperature -> 48.8
[client] + 8.5s  BottleCount      -> 128
[client] + 8.5s  MotorTemperature -> 50.1
[client] + 8.5s  ConveyorRunning  -> True
[client] + 9.5s  BottleCount      -> 129
[client] + 9.5s  MotorTemperature -> 45.2
[client] +10.5s  BottleCount      -> 130
[client] +11.5s  BottleCount      -> 131
```

What to notice:

- The browse found everything, including the unit, without any register map. The client skips the children of standard namespace-0 nodes such as `Server`, which has hundreds of diagnostic nodes.
- `EngineeringUnit` shows NodeClass `Variable`: a property is a Variable linked with `HasProperty`.
- Every read returns a value, a **status code** (`Good`) and a **source timestamp** set by the server. This is the "quality" of lesson 09 built into the protocol.
- Compare the subscription with the server log. 45.3, 45.4, 47.6 and 47.4 never reach the client: the deadband filtered them on the server. `BottleCount` has no filter, so every change arrives, and nothing arrives while the conveyor is stopped.

### 3. Endpoints, encryption and a refused write

```bash
uv run --with asyncua==2.2.0 python secure_client.py
```

```text
Requested session timeout to be 3600000ms, got 600000ms instead
--- endpoints offered by the server ---
None_           None            user tokens: Anonymous, Certificate, UserName
SignAndEncrypt  Basic256Sha256  user tokens: Anonymous, Certificate, UserName

--- secure session ---
security mode: SignAndEncrypt, policy: Basic256Sha256
BottleCount = 132
write refused: BadNotWritable
```

The client created its own certificate in `pki/`, connected with SignAndEncrypt and read a value. The write failed with the status code `BadNotWritable`, because the server never called `set_writable()`: the `AccessLevel` attribute of each variable is `CurrentRead` only. Lesson 11 builds on this "read-only first" idea.

This demo server accepts any client certificate, which a real server must not do. asyncua supports a trust store and a certificate validator (see the `server-with-encryption.py` example in the opcua-asyncio repository) so only approved clients can connect.

### 4. The same client in Node.js

```bash
cd node-client
npm install
node client.mjs
```

Output while writing this lesson (node-opcua prints a timestamped note the first time it creates its default client certificate, stored under `~/.config/node-opcua-default-nodejs/`):

```text
11:18:40.663Z :client_base_impl              :705   Creating default certificate ... please wait
2:BottleCount        ns=2;s=Line1.Filler.BottleCount
2:MotorTemperature   ns=2;s=Line1.Filler.MotorTemperature
2:ConveyorRunning    ns=2;s=Line1.Filler.ConveyorRunning
read MotorTemperature = 45.3 (Good)
+0.0s MotorTemperature -> 45.3
+1.0s MotorTemperature -> 45.9
+2.0s MotorTemperature -> 46.6
+3.0s MotorTemperature -> 47.5
+6.0s MotorTemperature -> 48.8
+7.0s MotorTemperature -> 50.1
+8.0s MotorTemperature -> 45.2
```

Same server, same deadband (`DeadbandType.Absolute`, `deadbandValue: 0.5`), same filtered result. The client uses `MessageSecurityMode.None` to keep the example short; switch to `SignAndEncrypt` with `SecurityPolicy.Basic256Sha256` to match step 3.

### 5. Experiments

- Change the deadband in `client.py` from 0.5 to 2.0. Which temperature notifications are left?
- Add `await temp.set_writable()` in `server.py` and run `secure_client.py` again, writing to `MotorTemperature` instead. Then remove it again: a dashboard should never need write access.
- Remove `ua.SecurityPolicyType.NoSecurity` from the server's policy list and run `client.py`. It fails with `UaError: No matching endpoints: 1, http://opcfoundation.org/UA/SecurityPolicy#None`: the client asked for an endpoint the server no longer offers. That is what you want in production.

## Common mistakes

**`ConnectionRefusedError: [Errno 111] Connect call failed ('127.0.0.1', 4840)`**. The server is not running, or listens on another port. Start `server.py` first and keep it running.

**`OSError: [Errno 98] error while attempting to bind on address ('127.0.0.1', 4840): address already in use`** when starting the server. Another OPC UA server already uses port 4840. Stop it, or change `ENDPOINT` in `server.py` and `URL` in the clients.

**`asyncua.ua.uaerrors._auto.BadNodeIdUnknown: The node id refers to a node that does not exist in the server address space.`** when reading, for example `ns=2;s=Line1.Filler.MotorTemp` instead of `...MotorTemperature`. Usually a wrong namespace index or a typo in the string identifier. Do not hard-code `ns=2`; ask for the index by namespace URI, and copy NodeIds from a browse result.

**`BadNotWritable`** on write. The node's `AccessLevel` does not include write. That is the server protecting itself; ask the owner of the server, do not look for a workaround.

**`BadSecurityChecksFailed`** or **`BadCertificateUntrusted`** on a real server. Your client certificate is not in the server's trust list yet. An administrator must trust it on the server, and you may need to trust the server's certificate on the client.

**Browsing never ends.** Recursively browsing the `Server` node (namespace 0) walks hundreds of diagnostic nodes. Start from your own objects or limit the depth.

## Check your understanding

1. What do `ns=2;s=Line1.Filler.MotorTemperature` and `i=85` mean, and why should a client not hard-code the number 2?

   <details>
   <summary>Answer</summary>

   The first is a string identifier in namespace index 2; the second is the numeric identifier 85 in namespace 0 (the standard Objects folder), where `ns=0` is omitted. The index of a non-standard namespace may change between sessions; the namespace URI is stable, so the client looks up the index from the URI.
   </details>

2. A monitored item has a sampling interval of 250 ms and its subscription has a publishing interval of 1000 ms. What do the two numbers control?

   <details>
   <summary>Answer</summary>

   The server checks the value about every 250 ms and queues notifications that pass the filter. Every 1000 ms it sends the queued notifications to the client in one Publish response.
   </details>

3. With an absolute deadband of 0.5 and a last reported value of 47.5, which of 47.6, 47.9, 48.1 produce a notification?

   <details>
   <summary>Answer</summary>

   Only 48.1 (difference 0.6 > 0.5). 47.6 and 47.9 differ by 0.1 and 0.4.
   </details>

4. A colleague says "we use OPC UA, so it is encrypted". When is that false?

   <details>
   <summary>Answer</summary>

   When the client connects to an endpoint with security mode `None`, or `Sign`. `Sign` protects integrity but not confidentiality. Only `SignAndEncrypt` encrypts, and it is only safe if certificates are actually checked against a trust list.
   </details>

5. How is browsing an OPC UA server similar to and different from calling a REST API?

   <details>
   <summary>Answer</summary>

   Similar: you start at a root and follow links to discover resources and their types, like HATEOAS. Different: OPC UA is a stateful, binary protocol over one long-lived connection with sessions and subscriptions, and the links are typed references in a graph.
   </details>

## Further reading

- [OPC UA online reference](https://reference.opcfoundation.org/): the full specification, free to read.
- [Part 3, 5.2 Base NodeClass](https://reference.opcfoundation.org/Core/Part3/v105/docs/5.2): nodes, NodeIds and node classes.
- [Part 6, 5.1.12 NodeId string encoding](https://reference.opcfoundation.org/Core/Part6/v105/docs/5.1.12): the `ns=`, `i=`, `s=` syntax.
- [Part 4, 5.13.1 MonitoredItem model](https://reference.opcfoundation.org/Core/Part4/v105/docs/5.13.1) and [7.22.2 DataChangeFilter](https://reference.opcfoundation.org/Core/Part4/v105/docs/7.22.2).
- [Part 4, 7.20 MessageSecurityMode](https://reference.opcfoundation.org/Core/Part4/v105/docs/7.20), [5.6.2 OpenSecureChannel](https://reference.opcfoundation.org/Core/Part4/v105/docs/5.6.2) and [Part 6, 6.7.6 Deriving keys](https://reference.opcfoundation.org/Core/Part6/v105/docs/6.7.6).
- [opcua-asyncio on GitHub](https://github.com/FreeOpcUa/opcua-asyncio) and its [documentation](https://opcua-asyncio.readthedocs.io/en/latest/).
- [node-opcua on GitHub](https://github.com/node-opcua/node-opcua) and [node-opcua.github.io](https://node-opcua.github.io/).

## Image credits

All images in this lesson are generated by scripts in [`tools/animations/`](../../tools/animations/): `p4_opcua_browse.py`, `p4_opcua_deadband.py` and `p4_opcua_handshake.py`. No third-party images are used.
