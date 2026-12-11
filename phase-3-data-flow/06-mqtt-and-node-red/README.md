# 06 · MQTT and Node-RED

[← Previous: Real hardware (optional)](../../phase-2-plc/05-real-hardware-optional/) · [Curriculum](../../README.md) · [Next: Time series and reliability →](../07-time-series-and-reliability/)

Until now your backend asked the bottle line for its values over and over (polling). In this lesson the data starts to travel the other way: a small gateway program reads the line once and *publishes* every change to an MQTT broker, and any number of programs (a dashboard, a database writer, an alarm flow in Node-RED) receive it without ever talking to the PLC. By the end you will have a broker, a Go publisher, two Go subscribers with wildcards and a Node-RED alarm flow running together on your laptop.

![The gateway publishes one message; the broker sends copies to every subscriber whose filter matches](images/pubsub-broker.gif)

*The gateway publishes each value once. The broker compares the topic with every subscriber's filter and sends a copy only where it matches: `bottle_count` does not reach the alarm flow, `motor_temp` reaches all three.*

## What you will learn

- [Publish and subscribe](#publish-and-subscribe)
- [Topics and wildcards](#topics-and-wildcards)
- [QoS and retained messages](#qos-and-retained-messages)
- [The Mosquitto broker](#the-mosquitto-broker)
- [Node-RED flows](#node-red-flows)
- [Sparkplug B](#sparkplug-b)
- [Hands-on lab](#hands-on-lab)
- [Common mistakes](#common-mistakes)
- [Check your understanding](#check-your-understanding)
- [Further reading](#further-reading)
- [Image credits](#image-credits)

## Before you start

You need the bottle line from the earlier lessons in your head:

| Data | Modbus address | Meaning |
|---|---|---|
| Discrete input 0 | light sensor | ON for a moment when a bottle passes |
| Coil 0 | conveyor run command | 1 = the conveyor runs |
| Holding register 0 | bottle count | starts at 120 |
| Input register 0 | motor temperature × 10 | 452 means 45.2 °C |

Tools used in this lesson (versions are the ones the lab was run with):

| Tool | Version | Used for |
|---|---|---|
| Go | 1.27.4 | publisher, subscribers, embedded broker |
| `github.com/eclipse/paho.mqtt.golang` | v1.5.2 | MQTT client library (MQTT 3.1.1) |
| `github.com/mochi-mqtt/server/v2` | v2.7.9 | a small MQTT broker written in Go, so you do not have to install Mosquitto |
| `github.com/simonvetter/modbus` | v1.6.4 | the same Modbus client as lesson 02 |
| Python + uv | 3.12 | the Modbus simulator |
| pymodbus | 3.16.2 | simulator library, same version as phase 1 |
| Node.js | 22.23.3 | runs Node-RED |
| Node-RED | 5.0.10 | visual flow editor (requires Node.js 22.9 or newer) |

No Docker is needed. Mosquitto itself is described with its official install steps, but the lab uses the Go broker instead so it runs on any laptop.

## Publish and subscribe

### What it is

**MQTT** (Message Queuing Telemetry Transport) is a small messaging protocol that runs over TCP. It has three roles:

- a **publisher** sends a message to a named **topic**, for example `plant1/line1/filler/motor_temp`;
- a **subscriber** tells the server which topics it wants;
- the **broker** is the server in the middle. It receives every message and forwards a copy to each subscriber whose subscription matches.

The publisher never learns who receives its message, and the subscriber never learns who sent it. Both only know the broker's address. This pattern is called **publish/subscribe**, or pub/sub.

In a plant the publisher is usually a **gateway** (also called an **edge device**): a small computer next to the machines that reads PLCs over Modbus or another fieldbus and forwards the values to the network. The subscribers are the software you write: dashboards, database writers, alarm services, reports.

### What happens step by step

1. Every client opens one TCP connection to the broker (default port 1883) and sends a `CONNECT` packet with a **client ID**, a name that must be unique on that broker.
2. A subscriber sends `SUBSCRIBE` with one or more **topic filters**, for example `plant1/+/filler/#`. The broker answers `SUBACK`.
3. The gateway sends `PUBLISH` with a topic name and a **payload** (the bytes of the message; MQTT does not care what is inside).
4. The broker compares the topic with every stored filter. For each match it sends its own `PUBLISH` to that subscriber.
5. Both connections stay open. If nothing is sent for a while, the client sends a small `PINGREQ` and the broker answers `PINGRESP`, so both sides know the link is alive. This interval is the **keep alive**; paho's default is 30 seconds. If the broker hears nothing for 1.5 times the keep alive, it must close the connection (MQTT 3.1.1, section 3.1.2.10).

### On the bottle line

In lesson 02 your Go program polled the simulator every second and printed the values. Now the gateway (`lab/publisher`) still polls Modbus, but only once, and publishes **only when a value changes**. This is called **report by exception**. The bottle count changes every 2 seconds and the temperature a little less often, so most seconds nothing is sent at all:

```text
PUB qos=1 plant1/line1/filler/bottle_count {"value":127,"ts":"2026-12-11T11:35:27Z"}
PUB qos=1 plant1/line1/filler/bottle_count {"value":128,"ts":"2026-12-11T11:35:30Z"}
PUB qos=0 plant1/line1/filler/motor_temp {"value":46,"ts":"2026-12-11T11:35:30Z"}
```

The dashboard, the database writer and the alarm flow subscribe. If a fourth program needs the data next month, it subscribes too; the gateway and the PLC do not change.

### Why factories do it this way

- **One reader per PLC.** Many PLCs answer only a few Modbus connections at the same time, and every extra poller adds load on a device whose real job is to run the machine. With a gateway, the PLC is read once no matter how many programs need the data.
- **Less traffic.** Polling sends a request and a response every interval even when nothing changed. Report by exception sends nothing when nothing changed. With hundreds of machines on a slow or radio link this difference is large.
- **Loose coupling.** Adding a consumer is a configuration change on the consumer side only.
- **Outbound connections.** Both the gateway and the consumers open connections *to* the broker. The plant network does not need to accept incoming connections from the office network, which security teams like (more on this in the OT security lesson).

### Compared with what you know

- **Redis pub/sub** is the closest relative: `PUBLISH channel msg` and `SUBSCRIBE channel` with a server in the middle, and `PSUBSCRIBE` for patterns. Differences: MQTT has delivery guarantees (QoS), stored last values (retained messages) and a "last will" for dead clients; Redis pub/sub has none of these and drops messages for disconnected clients.
- **WebSockets** give you one long-lived connection, like MQTT. But a WebSocket is just a pipe; there are no topics or broker logic unless you build them. Many brokers, including Mosquitto, can accept MQTT *over* WebSockets so a browser can subscribe directly.
- **Node's `EventEmitter`** is pub/sub inside one process. MQTT is the same idea across a network, with the broker playing the role of the emitter.
- **A REST API** is request/response: the client must ask. MQTT pushes the change to you the moment it happens.

## Topics and wildcards

### What it is

A **topic** is a UTF-8 string split into **levels** by `/`, like a file path: `plant1/line1/filler/motor_temp`. Topics are not created in advance; a topic exists the moment someone publishes to it.

When subscribing you give a **topic filter**, which may contain two wildcards (MQTT 3.1.1, section 4.7):

| Wildcard | Meaning | Rule |
|---|---|---|
| `+` | exactly one level | must fill a whole level: `plant1/+/filler` is valid, `plant1/li+/filler` is not |
| `#` | this level and every level below it | must be the last character: `plant1/#` is valid, `plant1/#/motor_temp` is not |

Four more rules from the specification that catch people:

- Topics are **case sensitive**: `Plant1` and `plant1` are different topics.
- A leading or trailing `/` creates a **different** topic: `/plant1/line1` has an empty first level.
- `#` also matches the parent level: `plant1/line1/#` receives messages published to `plant1/line1` itself.
- Topics starting with `$` (for example `$SYS/...`, which many brokers use for their own statistics) are not matched by a filter that starts with `+` or `#`.

### What happens step by step

When a message arrives, the broker walks the topic level by level against each filter:

1. Split both strings on `/`.
2. Compare level by level. A literal level must be equal; `+` accepts any single level; `#` accepts everything that is left.
3. If the filter runs out exactly when the topic does (or ends with `#`), it is a match.

![Each filter is tested against seven bottle-line topics; matching topics light up green](images/wildcard-matching.gif)

*The animation runs six filters over the same seven topics. Watch `plant1/line1/+/motor_temp` pick up the capper as well as the filler, and the last filter turn red because `#` is not in the last position.*

### On the bottle line

The lab publishes under `site/line/machine/metric`:

```text
plant1/line1/filler/running
plant1/line1/filler/bottle_count
plant1/line1/filler/motor_temp
plant1/line1/filler/status
plant1/line1/filler/alarm        (published by the Node-RED flow)
```

Useful filters for different consumers:

| Consumer | Filter | Receives |
|---|---|---|
| Line 1 dashboard | `plant1/line1/#` | everything on line 1 |
| Historian (database writer) | `plant1/+/filler/#` | every filler on every line |
| Motor temperature alarm | `+/+/+/motor_temp` | every motor temperature in every plant |
| Debug one value | `plant1/line1/filler/motor_temp` | just that topic |

### Why factories do it this way

The topic tree becomes the map of the plant. If you design it once, from the big unit down to the single value (site, area, line, machine, data point), every new machine fits into the same shape, and subscribers written today keep working for machines added later. Many plants model the levels on the ISA-95 equipment hierarchy (enterprise, site, area, line, cell). The idea of one shared, well-structured topic tree that every system publishes into is often called a **Unified Namespace**; it is a design pattern, not a standard, so details differ between companies.

Practical advice:

- Keep levels lower case and without spaces.
- Put the thing that varies most (the metric) last, so `#` and `+` work naturally.
- Do not put values or timestamps into the topic (`.../motor_temp/45.6` creates a new topic for every reading).

### Compared with what you know

Topic filters behave like URL route patterns in Express or Next.js: `+` is like `/:line/` (one segment), `#` is like a catch-all `/*` at the end. Redis `PSUBSCRIBE` uses glob patterns (`plant1.*`) instead, where `*` can match across separators; MQTT wildcards never match half a level.

## QoS and retained messages

### QoS: what it is

**QoS** (quality of service) is how hard MQTT tries to deliver one message across **one hop**: from publisher to broker, or from broker to subscriber. There are three levels (MQTT 3.1.1, section 4.3):

| QoS | Name | Packets | What can happen |
|---|---|---|---|
| 0 | at most once | `PUBLISH` | arrives once or not at all |
| 1 | at least once | `PUBLISH` → `PUBACK` | always arrives, may arrive twice |
| 2 | exactly once | `PUBLISH` → `PUBREC` → `PUBREL` → `PUBCOMP` | arrives exactly once, costs two round trips |

QoS 1 and 2 messages carry a **packet identifier** (a number such as 7) so both sides can match the acknowledgement to the message. When a message is sent again, its **DUP** flag is set to 1.

### QoS: what happens step by step

![QoS 0 loses a message, QoS 1 delivers a duplicate after a lost PUBACK, QoS 2 survives a lost PUBREC without a duplicate](images/qos-levels.gif)

*Read the right-hand panel: it shows what subscribers actually received in each scene.*

- **QoS 0.** The sender writes `PUBLISH` to the socket and forgets it. If the connection drops at that moment, the message is gone and nobody knows.
- **QoS 1.** The sender keeps the message until `PUBACK` arrives. If the connection drops first, the sender reconnects and sends the message again with `DUP=1`. The broker may already have delivered the first copy, so subscribers can see the same message twice.
- **QoS 2.** The receiver stores the packet identifier when the first `PUBLISH` arrives and answers `PUBREC` ("I have it"). If that `PUBREC` is lost and the `PUBLISH` comes again, the receiver recognises the identifier and does not deliver a second copy. The sender then sends `PUBREL` ("you can release it") and the receiver closes with `PUBCOMP`.

In MQTT 3.1.1 a client and server resend unacknowledged messages only after a reconnect, not on a timer within one connection. For the resend to happen at all the session must survive the reconnect (the client connects with "clean session" off), and the unacknowledged messages must still be in memory or on disk. The paho Go client keeps them in memory by default, so they are lost if the gateway process itself restarts.

Two more rules matter in practice:

- QoS is **per hop**. The effective QoS between broker and subscriber is the minimum of the QoS the message was published with and the QoS the subscriber asked for (section 3.8.4). In the lab, the gateway publishes `bottle_count` with QoS 1, and a subscriber that asked for QoS 0 receives it with QoS 0.
- QoS is about the MQTT link, not your database. QoS 1 to the broker does not mean the value reached PostgreSQL; that is lesson 07.

### Retained messages: what it is

Normally the broker forwards a message and then forgets it. If the publisher sets the **retain flag**, the broker also stores it as the **retained message** for that topic, replacing the previous one. When a client later subscribes to a matching filter, the broker immediately sends the stored message, with the retain flag set to 1. When a retained message is forwarded to a client that was already subscribed, the flag is 0 (section 3.3.1.3). Publishing an empty payload with the retain flag deletes the retained message.

The **Last Will and Testament** (usually just "the will") is a message a client hands to the broker in its `CONNECT` packet. If the connection ends without a proper `DISCONNECT` (power cut, crash, cable pulled, keep alive timeout), the broker publishes the will for it.

![A late dashboard gets the stored status and count at once; when the gateway dies the broker publishes its will 'offline'](images/retained-and-last-will.gif)

*Watch the retained store under the broker. The dashboard that starts late still sees `online` and `124`, and the will replaces `online` with `offline`.*

### On the bottle line

The lab publisher uses:

- QoS 1 and retain for `running`, `bottle_count` and `status`: these are states; a dashboard that opens at 13:05 must show the current count immediately, not wait for the next bottle;
- QoS 0, still retained, for `motor_temp`: a reading every second or so, a lost one is replaced by the next, and retaining it lets a new dashboard show the last temperature at once;
- a will on `plant1/line1/filler/status` with payload `{"value":"offline"}`, QoS 1, retained, and an explicit retained `online` right after connecting.

In the lab output you will see a subscriber started late receive four messages with `retained=true` before any new data arrives, and every subscriber receive `offline` when the publisher is killed.

### Why factories do it this way

An operator screen that shows "unknown" until the next change is useless at 3 a.m. Retained states make every new screen correct from the first second. The will makes "the gateway is dead" a message like any other, so you can alarm on it instead of discovering it from a gap in a chart the next morning. QoS is chosen per value: counters and states with QoS 1, fast analog values with QoS 0 to save bandwidth.

### Compared with what you know

- QoS 1 is the same contract as most job queues and webhooks: "at least once, make your handler idempotent". If a duplicate `bottle_count` of 124 arrives twice, writing "count is 124 at 11:35:30" twice with an upsert is harmless; doing `count = count + 1` twice is not.
- A retained message is like a cache entry `SET plant1/line1/filler/status online` that the broker hands to every new subscriber, similar to how a React Query cache shows the last known data before the next fetch.
- The will is like a heartbeat timeout in a WebSocket server that broadcasts "user went offline", except the broker does it for you.

## The Mosquitto broker

### What it is

**Eclipse Mosquitto** is an open source MQTT broker written in C. It supports MQTT 5.0, 3.1.1 and 3.1, is small enough to run on a Raspberry Pi, and is often the first broker people install. Other common brokers are HiveMQ, EMQX and VerneMQ; the Go broker used in this lab (mochi-mqtt) is another small one.

![A Raspberry Pi 4 in a black heatsink case sitting on a network switch](images/raspberry-pi-gateway.jpg)

*A Raspberry Pi 4 on a network switch. A board like this is a common home for Mosquitto and Node-RED in small installations; the yellow cable is its Ethernet link. Industrial versions of the same idea come in DIN-rail housings that clip into a control cabinet.*

### What happens when it runs

- Without a configuration file, Mosquitto 2.0 and newer listen on port 1883 on the **loopback interface only**: only programs on the same computer can connect (mosquitto(8) manual). This changed in version 2.0; older tutorials that connect from another machine without a config file no longer work.
- To accept connections from the network you add a `listener` line and decide about authentication. `allow_anonymous` defaults to `false` once a listener is configured (mosquitto.conf(5)).
- By default retained messages and persistent sessions live in memory. `persistence true` makes Mosquitto save them to disk so they survive a restart.
- `max_queued_messages` (default 1000) limits how many QoS 1 and 2 messages are queued for one offline client.

### Install steps (not run in this repo)

Docker is not used in this repository, and the lab uses the Go broker instead. These are the official ways to get Mosquitto if you want the real thing:

```bash
# Ubuntu: Mosquitto is in the normal repositories
sudo apt install mosquitto mosquitto-clients

# any Linux with snap
sudo snap install mosquitto
```

A minimal configuration for a lab network (not run in this repo):

```conf
# /etc/mosquitto/conf.d/lab.conf
listener 1883
# lab only; use password_file or certificates on a real network
allow_anonymous true
persistence true
```

The command line clients are handy for poking at any broker, including the Go broker from the lab (not run in this repo, because Mosquitto is not installed here):

```bash
mosquitto_sub -h localhost -t 'plant1/#' -v            # -v prints the topic before each payload
mosquitto_pub -h localhost -t plant1/line1/filler/status -m '{"value":"online"}' -r -q 1
mosquitto_pub -h localhost -t plant1/line1/filler/status -n -r   # -n -r: delete the retained message
```

### Why factories use a broker like this

The broker is the one service every other service depends on, so plants want it boring: small, well known, easy to run on a gateway or a VM, and able to keep retained state over a restart. Bigger sites run a clustered commercial broker for high availability, but the topics, QoS and retained rules are the same.

### Compared with what you know

Running Mosquitto is like running Redis: one daemon, one port (1883 vs 6379), a config file, optional persistence. Port 8883 is registered for MQTT over TLS, the same way 443 is for HTTPS.

## Node-RED flows

### What it is

**Node-RED** is a visual programming tool that runs on Node.js. You open an editor in the browser (default `http://localhost:1880`), drag **nodes** onto a canvas and connect them with **wires**. A message object, `msg`, travels along the wires; most data sits in `msg.payload`, and MQTT nodes put the topic in `msg.topic`.

![The Node-RED editor showing two flows: an inject node wired to a read node and a debug node, and a value wired through a function node to several outputs](images/node-red-editor.jpg)

*A real Node-RED editor (a home automation setup, labels in German). Each rounded box is a node; the orange one with the ƒ symbol is a function node with the rule `>=2500`; the green boxes on the right are debug nodes. "connected" under a node is its live connection status.*

### What happens when it runs

1. Node-RED loads a **flow file** (JSON) that lists the nodes, their settings and their wires.
2. Input nodes (for example `mqtt in`) start and wait for data.
3. When a message arrives, the node creates a `msg` and passes it to every node wired to its output.
4. A `function` node runs your JavaScript with `msg` as input. Returning `msg` passes it on; returning `null` stops it.
5. Output nodes (`mqtt out`, database nodes, `debug`) do their side effect.
6. Clicking **Deploy** in the editor swaps the running flow without restarting Node-RED.

The lab flow, defined in [`lab/nodered/flows.json`](lab/nodered/flows.json), turns the gateway's temperature into an alarm topic:

![Diagram of the lab flow: mqtt in, a function node 'over 46.0 °C?', mqtt out, and two debug nodes](images/node-red-lab-flow.png)

*Every temperature goes to the "temp in" debug node. Only readings of 46.0 °C or more pass the function and are published to `plant1/line1/filler/alarm`.*

The function node's code:

```javascript
// msg.payload is the JSON the Go gateway published, e.g. {"value":45.6,"ts":"..."}
const limit = 46.0;
if (msg.payload.value < limit) {
    return null; // below the limit: stop here, send nothing
}
const line = msg.topic.split('/')[1];
msg.topic = `plant1/${line}/filler/alarm`;
msg.payload = { alarm: 'motor_hot', value: msg.payload.value, limit: limit, ts: msg.payload.ts };
return msg;
```

The `mqtt in` node has "output" set to parsed JSON (`"datatype": "json"`), which is why `msg.payload.value` is a number and not a string.

### On the bottle line

The gateway knows nothing about alarms, and the alarm flow knows nothing about Modbus. When the maintenance team asks for a second limit, or an e-mail instead of an MQTT message, someone changes the flow in the browser and clicks Deploy. Nobody rebuilds or redeploys the Go gateway.

### Why factories do it this way

Node-RED is popular on gateways because small integration jobs (read Modbus, reshape a value, publish it, write it to a database) become a picture that a controls engineer can read and change without a software release. It ships with MQTT, HTTP, TCP and file nodes; community packages add Modbus, OPC UA, S7 and database nodes. The cost: logic hidden in many small function nodes is hard to test and review, and the flow file is JSON that is awkward to diff in Git. A common split is Node-RED for glue and prototypes, and a real service (like the Go gateway) for anything that must be tested and versioned carefully.

### Compared with what you know

A flow is a tiny Express app where middleware is drawn instead of written: `mqtt in` is the route, the function node is a handler that can call `next()` (return `msg`) or stop (return `null`), `mqtt out` is the response. If you have used Zapier or n8n, Node-RED is the same idea running on your own machine.

## Sparkplug B

### What it is

MQTT only defines how bytes travel. It says nothing about what the topics look like or what is inside the payload. Two vendors can both "support MQTT" and still not understand each other. **Sparkplug** is an Eclipse Foundation specification (version 3.0.0 is current) that fixes three things on top of MQTT:

1. A fixed **topic namespace**: `namespace/group_id/message_type/edge_node_id/[device_id]`. For Sparkplug B the namespace is always `spBv1.0`.
2. A fixed **payload format**: Google **Protocol Buffers** (protobuf), a compact binary encoding, with typed metrics, timestamps and a sequence number.
3. A **session story**: how an edge node announces itself, reports data and is declared dead.

Terms: an **edge node** is the gateway that talks MQTT (our Go publisher); a **device** is a machine behind it (the filler); a **host application** is the SCADA or historian that consumes the data.

![Sparkplug topic broken into namespace, group_id, message_type, edge_node_id and device_id, and a session from CONNECT to NDEATH](images/sparkplug-topic.png)

*Top: what each level of `spBv1.0/bottling/DDATA/gateway-01/filler` means. Bottom: one edge node session from connect to death.*

### What happens step by step

The message types defined in the specification are `NBIRTH`, `NDEATH`, `DBIRTH`, `DDEATH`, `NDATA`, `DDATA`, `NCMD`, `DCMD` and `STATE` (N = node, D = device, CMD = command sent to the node or device).

1. **Connect.** The edge node connects and registers an `NDEATH` message as its MQTT will. The `NDEATH` payload carries a number called `bdSeq` (birth/death sequence).
2. **Birth.** Its first message is `NBIRTH` on `spBv1.0/bottling/NBIRTH/gateway-01`. It must list every metric the node will ever report, each with name, data type and current value, and the same `bdSeq`. Then a `DBIRTH` for each device, for example `spBv1.0/bottling/DBIRTH/gateway-01/filler` with `bottle_count`, `motor_temp` and `running`.
3. **Data.** After that only changes are sent: `DDATA` with just the metrics that changed (report by exception again). Every message carries a sequence number `seq` from 0 to 255 that wraps around, so a consumer can notice a missing message.
4. **Death.** If the gateway's connection dies, the broker publishes the `NDEATH` will. The host application marks every metric of that node as **stale**: the last value is still shown, but flagged as not current.

Some details from the specification (Sparkplug 3.0.0, sections 4.1 and 6): `NBIRTH`, `DBIRTH`, `NDATA` and `DDATA` are published with QoS 0 and retain false; the `NDEATH` will uses QoS 1 and is not retained; a host application announces itself on `spBv1.0/STATE/<host_id>` with QoS 1 and retain true.

### On the bottle line

The lab uses plain JSON topics, which is fine for learning. A Sparkplug version of the same gateway would publish:

```text
spBv1.0/bottling/NBIRTH/gateway-01             (once, after connecting)
spBv1.0/bottling/DBIRTH/gateway-01/filler      (bottle_count, motor_temp, running with types)
spBv1.0/bottling/DDATA/gateway-01/filler       (bottle_count=128 when it changes)
spBv1.0/bottling/NDEATH/gateway-01             (from the broker, when the gateway dies)
```

You would not hand-write the protobuf encoding; the [Eclipse Tahu](https://github.com/eclipse-tahu/tahu) project provides Sparkplug libraries for several languages. This lesson does not run a Sparkplug client, so only the topic structure and rules above (checked against the 3.0.0 specification PDF) are given.

### Why factories do it this way

Sparkplug turns "MQTT plus our own conventions" into something a SCADA package can consume without custom code: plug in a gateway, and the SCADA discovers every metric from the birth messages. Several SCADA and historian products (Inductive Automation's Ignition is a well known one) can act as Sparkplug host applications. The price is a binary payload you cannot read with `mosquitto_sub`, and a stricter session model.

### Compared with what you know

Sparkplug is to MQTT what JSON:API or OpenAPI is to HTTP: the transport stays the same, but everyone agrees on the shape of URLs and bodies. The birth message plays the role of a schema or an OpenAPI document sent at connect time; the sequence number is like a WebSocket message counter that lets you detect gaps.

## Hands-on lab

You will run five programs side by side: the Modbus simulator (the "PLC"), the MQTT broker, Node-RED, the gateway (publisher) and subscribers. All code is in [`lab/`](lab/).

```text
lab/
  simulator.py        the bottle line on Modbus TCP port 5020 (values change on their own)
  broker/main.go      MQTT broker on port 1883 (mochi-mqtt)
  publisher/main.go   gateway: Modbus -> MQTT, report by exception, retained, will
  subscriber/main.go  prints every message for a topic filter
  nodered/            Node-RED project with flows.json (the alarm flow)
```

> **A note on the output below.** While this lesson was written, other services on the same machine were using the default ports, so the lab ran with `-plc tcp://localhost:5040`, `-broker tcp://localhost:1884`, `-addr :1884` and Node-RED on port 8140. Those numbers appear in a few output lines. Everything else is the real output, unedited.

### 1. Get the Go dependencies

```bash
cd phase-3-data-flow/06-mqtt-and-node-red/lab
go mod download
go build ./... && echo build ok
```

Expected output:

```text
build ok
```

### 2. Start the simulator (terminal 1)

```bash
uv run --with pymodbus==3.16.2 python simulator.py
```

```text
Bottle line simulator on port 5020 (conveyor ON, 1 bottle every 2 s)
```

The simulator starts with the conveyor running, adds one bottle every 2 seconds and lets the motor warm up slowly.

pymodbus 3.16 prints a deprecation notice about `ModbusDeviceContext` when it starts. It is harmless: the simulator changes values through `server.context`, the same pattern as lesson 02.

### 3. Start the broker (terminal 2)

```bash
go run ./broker
```

```text
time=2026-12-11T18:35:11.967+07:00 level=INFO msg="added hook" hook=allow-all-auth
time=2026-12-11T18:35:11.967+07:00 level=INFO msg="attached listener" id=tcp1883 protocol=tcp address=[::]:1884
time=2026-12-11T18:35:11.967+07:00 level=INFO msg="mochi mqtt starting" version=2.7.9
time=2026-12-11T18:35:11.967+07:00 level=INFO msg="mochi mqtt server started"
```

`allow-all-auth` means every client is accepted without a password. That is fine on a laptop and never acceptable on a plant network.

### 4. Start Node-RED with the alarm flow (terminal 3)

```bash
cd nodered
npm install          # installs node-red 5.0.10 into nodered/node_modules
npm start            # runs: node-red --userDir . --port 1880 flows.json
```

The important lines of the output:

```text
11 Dec 18:35:16 - [info] Node-RED version: v5.0.10
11 Dec 18:35:16 - [info] Node.js  version: v22.23.3
11 Dec 18:35:16 - [info] Started flows
11 Dec 18:35:16 - [info] [mqtt-broker:lab broker] Connected to broker: node-red@mqtt://localhost:1884
```

Open `http://localhost:1880` in a browser to see the flow. Node-RED also prints a warning that the credentials file is encrypted with a generated key; the lab flow has no credentials, so you can ignore it.

### 5. Start two subscribers (terminals 4 and 5)

```bash
go run ./subscriber -topic 'plant1/+/filler/#' -id dash1
go run ./subscriber -topic 'plant1/line1/+/motor_temp' -qos 0 -id temp
```

Quote the filter in the shell, so the shell never tries to interpret `#` or `+` (see Common mistakes).

### 6. Start the gateway (terminal 6)

```bash
go run ./publisher
```

```text
PUB qos=1 plant1/line1/filler/status {"value":"online","ts":"2026-12-11T11:35:24Z"}
PUB qos=1 plant1/line1/filler/running {"value":true,"ts":"2026-12-11T11:35:25Z"}
PUB qos=1 plant1/line1/filler/bottle_count {"value":126,"ts":"2026-12-11T11:35:25Z"}
PUB qos=0 plant1/line1/filler/motor_temp {"value":45.8,"ts":"2026-12-11T11:35:25Z"}
PUB qos=1 plant1/line1/filler/bottle_count {"value":127,"ts":"2026-12-11T11:35:27Z"}
PUB qos=1 plant1/line1/filler/bottle_count {"value":128,"ts":"2026-12-11T11:35:30Z"}
PUB qos=0 plant1/line1/filler/motor_temp {"value":46,"ts":"2026-12-11T11:35:30Z"}
PUB qos=1 plant1/line1/filler/bottle_count {"value":129,"ts":"2026-12-11T11:35:32Z"}
PUB qos=0 plant1/line1/filler/motor_temp {"value":46.2,"ts":"2026-12-11T11:35:32Z"}
PUB qos=1 plant1/line1/filler/bottle_count {"value":130,"ts":"2026-12-11T11:35:34Z"}
PUB qos=1 plant1/line1/filler/bottle_count {"value":131,"ts":"2026-12-11T11:35:37Z"}
PUB qos=0 plant1/line1/filler/motor_temp {"value":46.4,"ts":"2026-12-11T11:35:37Z"}
```

The count starts at 126, not 120, because the simulator had already been running for about 12 seconds. Notice the gaps: at 11:35:26, :28, :29 and so on, nothing changed, so nothing was sent.

Subscriber `dash1` (`plant1/+/filler/#`) sees everything, including the alarms that Node-RED publishes once the temperature reaches 46.0 °C:

```text
subscribed to plant1/+/filler/#
plant1/line1/filler/status         qos=1 retained=false {"value":"online","ts":"2026-12-11T11:35:24Z"}
plant1/line1/filler/running        qos=1 retained=false {"value":true,"ts":"2026-12-11T11:35:25Z"}
plant1/line1/filler/bottle_count   qos=1 retained=false {"value":126,"ts":"2026-12-11T11:35:25Z"}
plant1/line1/filler/motor_temp     qos=0 retained=false {"value":45.8,"ts":"2026-12-11T11:35:25Z"}
plant1/line1/filler/bottle_count   qos=1 retained=false {"value":127,"ts":"2026-12-11T11:35:27Z"}
plant1/line1/filler/bottle_count   qos=1 retained=false {"value":128,"ts":"2026-12-11T11:35:30Z"}
plant1/line1/filler/motor_temp     qos=0 retained=false {"value":46,"ts":"2026-12-11T11:35:30Z"}
plant1/line1/filler/alarm          qos=1 retained=false {"alarm":"motor_hot","value":46,"limit":46,"ts":"2026-12-11T11:35:30Z"}
plant1/line1/filler/bottle_count   qos=1 retained=false {"value":129,"ts":"2026-12-11T11:35:32Z"}
plant1/line1/filler/motor_temp     qos=0 retained=false {"value":46.2,"ts":"2026-12-11T11:35:32Z"}
plant1/line1/filler/alarm          qos=1 retained=false {"alarm":"motor_hot","value":46.2,"limit":46,"ts":"2026-12-11T11:35:32Z"}
plant1/line1/filler/bottle_count   qos=1 retained=false {"value":130,"ts":"2026-12-11T11:35:34Z"}
plant1/line1/filler/bottle_count   qos=1 retained=false {"value":131,"ts":"2026-12-11T11:35:37Z"}
plant1/line1/filler/motor_temp     qos=0 retained=false {"value":46.4,"ts":"2026-12-11T11:35:37Z"}
plant1/line1/filler/alarm          qos=1 retained=false {"alarm":"motor_hot","value":46.4,"limit":46,"ts":"2026-12-11T11:35:37Z"}
```

Subscriber `temp` (`plant1/line1/+/motor_temp`) receives only temperatures:

```text
subscribed to plant1/line1/+/motor_temp
plant1/line1/filler/motor_temp     qos=0 retained=false {"value":45.8,"ts":"2026-12-11T11:35:25Z"}
plant1/line1/filler/motor_temp     qos=0 retained=false {"value":46,"ts":"2026-12-11T11:35:30Z"}
plant1/line1/filler/motor_temp     qos=0 retained=false {"value":46.2,"ts":"2026-12-11T11:35:32Z"}
plant1/line1/filler/motor_temp     qos=0 retained=false {"value":46.4,"ts":"2026-12-11T11:35:37Z"}
```

And Node-RED's debug nodes print to its terminal. The 45.8 °C reading passes "temp in" but not the function; from 46 °C on, "alarm out" fires:

```text
11 Dec 18:35:25 - [info] [debug:temp in]
{ value: 45.8, ts: '2026-12-11T11:35:25Z' }
11 Dec 18:35:30 - [info] [debug:temp in]
{ value: 46, ts: '2026-12-11T11:35:30Z' }
11 Dec 18:35:30 - [info] [debug:alarm out]
{
  alarm: 'motor_hot',
  value: 46,
  limit: 46,
  ts: '2026-12-11T11:35:30Z'
}
```

Note `46` instead of `46.0`: JSON numbers have no trailing zeros. If a display needs one decimal, format it at the display.

### 7. Start a late subscriber (terminal 7)

About 12 seconds after the gateway started:

```bash
go run ./subscriber -topic 'plant1/line1/filler/#' -id late
```

```text
subscribed to plant1/line1/filler/#
plant1/line1/filler/status         qos=1 retained=true  {"value":"online","ts":"2026-12-11T11:35:24Z"}
plant1/line1/filler/running        qos=1 retained=true  {"value":true,"ts":"2026-12-11T11:35:25Z"}
plant1/line1/filler/bottle_count   qos=1 retained=true  {"value":130,"ts":"2026-12-11T11:35:34Z"}
plant1/line1/filler/motor_temp     qos=0 retained=true  {"value":46.2,"ts":"2026-12-11T11:35:32Z"}
plant1/line1/filler/bottle_count   qos=1 retained=false {"value":131,"ts":"2026-12-11T11:35:37Z"}
plant1/line1/filler/motor_temp     qos=0 retained=false {"value":46.4,"ts":"2026-12-11T11:35:37Z"}
plant1/line1/filler/alarm          qos=1 retained=false {"alarm":"motor_hot","value":46.4,"limit":46,"ts":"2026-12-11T11:35:37Z"}
```

The first four lines arrive instantly with `retained=true`: the last stored value of each retained topic. The order of retained messages is up to the broker. After that, live messages arrive with `retained=false`. The alarm topic was never published with retain, so a late subscriber does not see old alarms.

### 8. Kill the gateway and watch the will

Stop the publisher without letting it say goodbye. The publisher has no shutdown handler, so pressing Ctrl+C in its terminal ends the process without an MQTT `DISCONNECT`, like a power cut. (While writing this lesson the compiled binary was stopped with `kill -9`.) Every subscriber of the status topic then receives:

```text
plant1/line1/filler/status         qos=1 retained=false {"value":"offline"}
```

The broker published the will. Because the will was registered with retain, `offline` is now also the stored status: a dashboard opened tomorrow morning still sees that the gateway is down.

### 9. Try it yourself

- Subscribe with `-topic 'plant1/#/motor_temp'` and read the error (see Common mistakes).
- Change the limit in the function node in the Node-RED editor to 47.0, click Deploy, and watch the alarms stop without restarting anything.
- Stop and restart the broker. The retained messages are gone, because the lab broker keeps them only in memory (Mosquitto has the same default unless `persistence true` is set).

## Common mistakes

**Connecting before the broker runs.**

```text
2026/12/11 18:08:33 network Error : dial tcp [::1]:1883: connect: connection refused
```

Nothing is listening on port 1883. Start the broker first, or check the `-broker` address. With Mosquitto 2.x this also happens when you connect from another machine to a broker running without a config file, because it only listens on loopback.

**`#` in the middle of a filter.**

```text
2026/12/11 18:08:34 invalid Topic; multi-level wildcard must be last level
```

The paho client checks the filter before sending it. `#` must be the last level: use `plant1/+/+/motor_temp` or `+/+/+/motor_temp` instead of `plant1/#/motor_temp`.

**Half-level wildcards and trailing slashes.** `plant1/li+/x` and `plant1/line1/filler/motor_temp/` were both accepted by the lab broker and printed `subscribed to ...`, and then nothing ever arrived. `+` only works as a whole level, and the trailing `/` creates a different topic with an empty last level. MQTT gives no error for a filter that matches nothing, so check spelling and slashes first when "nothing arrives".

**An unquoted wildcard in the shell.** In plain bash and zsh, `-topic plant1/#` happens to work, but in zsh with the `extendedglob` option on, `#` is a pattern character and the command fails before Go even starts:

```text
zsh:1: bad pattern: plant1/#
```

A `#` at the start of a word (`-topic #`) is a comment in bash. Always quote filters: `-topic 'plant1/#'`.

**Two clients with the same client ID.** The broker disconnects the older connection when a new one connects with the same ID, and if both reconnect automatically they kick each other out in a loop. Give every program its own `-id`.

**A stale retained value after a rename.** If you rename `motor_temp` to `motor_temp_c`, the old topic keeps its retained message forever and new dashboards still show it. Delete it by publishing an empty retained message (`mosquitto_pub -t <topic> -n -r`).

**Expecting QoS 1 to mean "in the database".** QoS covers one MQTT hop. The subscriber that writes to PostgreSQL can still fail after it received the message; lesson 07 deals with that.

## Check your understanding

1. The gateway publishes `plant1/line2/capper/motor_temp`. Which of these filters receive it: `plant1/+/filler/#`, `+/+/+/motor_temp`, `plant1/line2/#`, `plant1/#/motor_temp`?

<details><summary>Answer</summary>

`+/+/+/motor_temp` (three single levels then `motor_temp`) and `plant1/line2/#` (everything under line 2). Not `plant1/+/filler/#`, because the third level is `capper`, not `filler`. `plant1/#/motor_temp` is not a valid filter at all, because `#` must be last.

</details>

2. Why does the lab publish `motor_temp` with QoS 0 but `bottle_count` with QoS 1?

<details><summary>Answer</summary>

A temperature is a sample that is replaced by the next reading a second or two later, so losing one costs almost nothing and QoS 0 saves acknowledgements. The bottle count is a state that dashboards and reports rely on; a lost update would leave a stale number on screen until the next bottle. QoS 1 makes sure it arrives, and because it is an absolute value (not "+1"), a duplicate is harmless.

</details>

3. A dashboard is opened at 03:00 while the line is stopped and nothing is being published. What does it show for `status` and `bottle_count`, and why?

<details><summary>Answer</summary>

The last retained values, delivered immediately on subscribe with the retain flag set: for example `status = online` and the last count. Without retain it would show nothing until the next change, which may be hours away.

</details>

4. The gateway loses power. Who publishes `offline`, and when?

<details><summary>Answer</summary>

The broker publishes the gateway's will. It does so when it notices the connection is gone: immediately if the TCP connection is reset, or at the latest after 1.5 times the keep alive interval without any packet from the gateway.

</details>

5. In Sparkplug B, why must the `NBIRTH` list every metric, while `DDATA` carries only changes?

<details><summary>Answer</summary>

The birth message is the full current state and the "schema": names, types and current values. A host application that connects or reconnects can rebuild its picture from it. After that, sending only changes (report by exception) saves bandwidth, and the sequence numbers tell the host if it missed one, in which case it can ask for a rebirth.

</details>

## Further reading

- [MQTT Version 3.1.1 specification (OASIS)](https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html): sections 3.3.1.3 (retain), 4.3 (QoS) and 4.7 (topics and wildcards).
- [MQTT Version 5.0 specification (OASIS)](https://docs.oasis-open.org/mqtt/mqtt/v5.0/os/mqtt-v5.0-os.html)
- [MQTT.org](https://mqtt.org/)
- [Eclipse Mosquitto](https://mosquitto.org/), [download page](https://mosquitto.org/download/), [mosquitto.conf manual](https://mosquitto.org/man/mosquitto-conf-5.html), [mosquitto_sub manual](https://mosquitto.org/man/mosquitto_sub-1.html)
- [Eclipse Paho MQTT Go client](https://github.com/eclipse/paho.mqtt.golang)
- [mochi-mqtt server](https://github.com/mochi-mqtt/server)
- [Node-RED: running locally](https://nodered.org/docs/getting-started/local), [your first flow](https://nodered.org/docs/tutorials/first-flow), [writing functions](https://nodered.org/docs/user-guide/writing-functions)
- [Eclipse Sparkplug](https://sparkplug.eclipse.org/) and the [Sparkplug 3.0.0 specification (PDF)](https://sparkplug.eclipse.org/specification/version/3.0/documents/sparkplug-specification-3.0.0.pdf)
- [MQTT Essentials (HiveMQ)](https://www.hivemq.com/mqtt/), including [topics best practices](https://www.hivemq.com/blog/mqtt-essentials-part-5-mqtt-topics-best-practices/) and [QoS levels](https://www.hivemq.com/blog/mqtt-essentials-part-6-mqtt-quality-of-service-levels/)
- [pymodbus documentation](https://pymodbus.readthedocs.io/)

## Image credits

Animations and diagrams without a row below are generated by scripts in [`tools/animations/`](../../tools/animations/) (`p3_pubsub.py`, `p3_wildcards.py`, `p3_qos.py`, `p3_retained.py`, `p3_nodered_flow.py`, `p3_sparkplug.py`).

| File | Source | Author | Licence |
|---|---|---|---|
| `raspberry-pi-gateway.jpg` | [Raspberry Pi 4 on a network switch.jpg](https://commons.wikimedia.org/wiki/File:Raspberry_Pi_4_on_a_network_switch.jpg) | RAIL P (RAIL.PHOTOGRAPHY) | CC0 |
| `node-red-editor.jpg` | [IoBroker Node-RED Flow 2026 (de).jpg](https://commons.wikimedia.org/wiki/File:IoBroker_Node-RED_Flow_2026_%28de%29.jpg) | Bluefox27 | CC BY-SA 4.0 |
