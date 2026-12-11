# 04 · PLC to software

[← Previous: PLC fundamentals](../03-plc-fundamentals/) · [Curriculum](../../README.md) · [Next: Real hardware (optional) →](../05-real-hardware-optional/)

This lesson joins the two halves you have built so far: the PLC program from lesson 03 and the Go client from lesson 02. You will learn how OpenPLC exposes every program variable at a fixed Modbus address, write that mapping down as a register map, and build a Go backend that polls the line every second, turns raw bits and registers into a machine status, and keeps working when the PLC disappears and comes back. This is the core of an industrial software job: taking raw numbers out of a PLC and turning them into information someone else can trust.

![Animation: a Go backend polls OpenPLC once per second; the cable is pulled, the dashboard switches from RUNNING to UNKNOWN, the backend retries after waiting 1, 2, 4 and 8 seconds, and reconnects once the cable is back](images/backend-reconnect.gif)

*What a good backend does when the PLC goes away: it stops showing old numbers as if they were live, retries with growing waits, and logs exactly when the link was lost and when it came back.*

## What you will learn

- [The OpenPLC register map](#the-openplc-register-map)
- [A backend that reads machine status](#a-backend-that-reads-machine-status)
- [Handling lost connections](#handling-lost-connections)
- [Hands-on lab](#hands-on-lab)

## Before you start

- Finish [lesson 02](../../phase-1-data-and-protocols/02-modbus-tcp/) (Modbus areas, the Go client) and [lesson 03](../03-plc-fundamentals/) (scan cycle, ladder, timers, counters, OpenPLC).
- **Go** 1.27.4 (the version in `lab/poller/go.mod`) with [`github.com/simonvetter/modbus`](https://github.com/simonvetter/modbus) v1.6.4, the same client library as lesson 02.
- **Python 3.10+** with [`uv`](https://docs.astral.sh/uv/) (tested with Python 3.12). The PLC stand-in uses [pymodbus](https://github.com/pymodbus-dev/pymodbus) 3.16.2, the same version as lesson 02.
- No Docker, no OpenPLC. OpenPLC cannot be installed on the machine used to write this lesson, so the lab uses a Python program that **behaves like** an OpenPLC Runtime running the bottle line program: it scans every 50 ms and serves the same addresses OpenPLC would. If you have OpenPLC installed (see lesson 03), point the Go backend at it instead; nothing else changes.

## The OpenPLC register map

### What it is

Inside a PLC program, variables have names: `bottle_count`, `conveyor`. Modbus has no names, only four areas of numbered addresses. Something has to connect the two. In OpenPLC that link is the **located variable**: a variable declared with `AT` and an IEC address, such as

```iecst
bottle_count AT %QW0 : UINT;
```

An **IEC address** (also called a direct address) has three parts:

- `%I`, `%Q` or `%M`: input, output (the standard uses the letter Q for outputs), or memory.
- `X`, `W`, `D` or `L`: size. X is one bit, W a 16-bit word, D a 32-bit double word, L a 64-bit long word.
- A number. For bits it is `byte.bit`, so `%IX0.0` is bit 0 of input byte 0 and `%IX1.2` is bit 2 of input byte 1. For words it is just an index: `%QW3` is output word 3.

OpenPLC copies every located variable into its Modbus tables at fixed addresses. The **register map** (or **tag map**) is the table that lists, for each variable, its Modbus area and address. A **tag** is simply a named data point, the industrial word for "a variable you can read from outside".

### The default mapping

The OpenPLC Runtime v3 source code (`webserver/core/modbus.cpp`) and the current OpenPLC documentation for the Modbus server agree on these defaults:

| IEC address | What it is | Modbus area | Modbus address | Function codes |
|---|---|---|---|---|
| `%IX0.0` … | digital inputs | discrete inputs | `8 × byte + bit` | 2 |
| `%QX0.0` … | digital outputs | coils | `8 × byte + bit` | 1, 5, 15 |
| `%IW0` … | analog inputs | input registers | `n` | 4 |
| `%QW0` … | analog outputs | holding registers | `n` (0–1023) | 3, 6, 16 |
| `%MW0` … | 16-bit memory | holding registers | `1024 + n` | 3, 6, 16 |
| `%MD0` … | 32-bit memory | holding registers | `2048 + 2n` (two registers each) | 3, 6, 16 |
| `%ML0` … | 64-bit memory | holding registers | `4096 + 4n` (four registers each) | 3, 6, 16 |

![Table of the OpenPLC defaults: IX maps to discrete inputs, QX to coils, IW to input registers, QW to holding registers from 0, MW from 1024, MD from 2048 and ML from 4096, with the bottle line's variable for each](images/openplc-register-map.png)

*Read each row left to right: the address you type in the PLC program, what kind of data it is, and where a Modbus client finds it. Bits use `8 × byte + bit`, so `%IX5.3` is discrete input 43.*

All addresses start at 0, the same protocol addresses your Go client already uses. A few details from the source and the docs that matter in practice:

- **32-bit values are high word first.** For `%MD0`, holding register 2048 holds the upper 16 bits and 2049 the lower 16 bits. That matches the default word order of the Go library, so `client.ReadUint32(2048, modbus.HOLDING_REGISTER)` decodes it correctly.
- **Only located variables are visible.** A plain `VAR run_request : BOOL; END_VAR` has no address and cannot be read over Modbus. If you want to see it, give it one, for example `run_request AT %QX0.4 : BOOL;` or a `%MW` word.
- **Unused `%QW` and `%MW` addresses in v3 read as 0**, not as an error. A typo in an address therefore gives you a believable zero instead of a failure. Keep the map accurate.
- **In the v4 Editor the sizes are configurable.** The Modbus server settings have a "Buffer Mapping" section, and each area is laid out segment after segment (`%QW` first, then `%MW`, `%MD`, `%ML`). With the defaults, `%MW0` lands on 1024 as above. The Editor's Address Mapping Reference is the source of truth if someone changed the sizes.

### The bottle line's register map

This is the document you would hand to the IT team, or receive from a machine builder. It is the single most useful page of documentation for anyone writing software against a machine.

| Tag | IEC address | Modbus area | Address | Type | Unit / meaning |
|---|---|---|---|---|---|
| `bottle_sensor` | `%IX0.0` | discrete input | 0 | BOOL | ON while a bottle is in the beam |
| `start_button` | `%IX0.1` | discrete input | 1 | BOOL | ON while pressed |
| `stop_button` | `%IX0.2` | discrete input | 2 | BOOL | ON while pressed |
| `conveyor_run` | `%QX0.0` | coil | 0 | BOOL | conveyor motor ON |
| `box_full` | `%QX0.1` | coil | 1 | BOOL | ON for one scan when a box of 24 is full |
| `overtemp_alarm` | `%QX0.2` | coil | 2 | BOOL | motor too hot, conveyor stopped |
| `motor_temp_x10` | `%IW0` | input register | 0 | UINT | °C × 10 (452 = 45.2 °C) |
| `bottle_count` | `%QW0` | holding register | 0 | UINT | total bottles, starts at 120 |
| `reject_count` | `%QW1` | holding register | 1 | UINT | bottles that failed the fill check |
| `bottles_in_box` | `%QW2` | holding register | 2 | UINT | 0–23 (a real CTU shows 24 for one scan before it resets) |
| `boxes_filled` | `%MW0` | holding register | 1024 | UINT | boxes completed |

This map belongs to the OpenPLC program in this lesson. It is not the lesson 02 simulator: there, holding registers 1–2 hold the 32-bit lifetime total and 3–4 the fill float. Always use the map of the device you are talking to.

A good register map always says the **unit and scale** (×10, ×100, raw counts), whether the value is **signed**, the **word order** for 32-bit values, and what a value means when it is not obvious (is `box_full` a level or a one-scan pulse?). Without those columns, the numbers are guesswork.

### Why factories do it this way

Every PLC brand has its own address syntax (`%IX0.0` in OpenPLC and CODESYS, `I0.0` in Siemens, `X0` in Mitsubishi, tag names in Rockwell), but Modbus is the same everywhere. The register map is the contract between the PLC programmer and everyone else. The machine builder can change the program freely as long as the map stays the same.

**Web developer comparison.** The register map is the API specification. Writing it is like writing an OpenAPI file before anyone builds a client: field names, types, units, and which fields are read-only. A missing unit in an OpenAPI file causes the same bugs as a missing "×10" in a register map.

## A backend that reads machine status

### What it is

The backend's job is to turn a handful of bits and registers into a small, typed **status** that the rest of the system can use:

```go
type Status struct {
    Time         time.Time
    State        string  // RUNNING, STOPPED or ALARM
    BottleCount  uint16
    Rejects      uint16
    BottlesInBox uint16
    BoxesFilled  uint16
    MotorTempC   float64
}
```

The dashboard, the database and the MQTT publisher in lesson 06 never see coils and registers. They see `State: "RUNNING"` and `MotorTempC: 45.2`.

### What happens on each poll

Once per second the backend:

1. **Reads each area in one request.** Coils 0–2 in one Read Coils (function 1), discrete input 0 (function 2), holding registers 0–2 in one Read Holding Registers (function 3), holding register 1024 (function 3), input register 0 (function 4). Reading a block is much cheaper than one request per value, and the values in one block come from the same moment.
2. **Decodes.** Turns bits into a state, applies the scale (`452 / 10 = 45.2`), and puts everything into `Status` with the backend's timestamp.
3. **Checks what a dashboard cannot.** If the bottle count went down, the PLC restarted or someone reset the counter. That must be logged, not shown as negative production.
4. **Hands the status on.** In this lesson it prints one line. In lesson 06 it publishes to MQTT; in lesson 07 it is stored in a time-series database.

The decoding of the state is a priority order, highest first:

```go
switch {
case coils[2]: // %QX0.2 overtemp_alarm
    s.State = "ALARM"
case coils[0]: // %QX0.0 conveyor_run
    s.State = "RUNNING"
default:
    s.State = "STOPPED"
}
```

ALARM wins over RUNNING because an operator needs to see the alarm first. Real machines often have more states (STARTING, BLOCKED when the next machine is full, STARVED when no bottles arrive), and those states are what lesson 08 uses to calculate availability.

### Why poll counters, not events

The PLC scans every 50 ms; the backend polls every second. About 20 scans happen between two polls. Anything that lasts only one scan, like the `box_full` pulse, is almost always invisible to the backend.

![Animation: PLC scans tick every 50 ms on top; the box_full coil is ON for one scan at 1.35 s; the backend polls at 0, 1, 2 and 3 s; no poll sees box_full ON, but boxes_filled changes from 0 to 1 and the poll at 2 s sees it](images/poll-vs-scan.gif)

*`box_full` (green) is ON for one scan between two polls, so every poll reads 0. `boxes_filled` (amber) is a counter: it goes from 0 to 1 and stays there, so the next poll sees the change. Design the register map so that everything the backend needs is a level or a counter, never a pulse.*

That is why the bottle line has `boxes_filled` as a register, and why the backend computes production as the **difference between two counter readings**, not by counting events. If the backend is down for a minute, the counter still holds the truth when it comes back.

### Why factories do it this way

Modbus is request/response only: a Modbus server cannot push data. Polling is the only option, and one second is a common interval for dashboards and production counts. It is slow compared with the machine, so the PLC does the fast work (counting, timing, interlocks) and the backend reads the results. Never put logic that must react within a scan into the backend.

**Web developer comparison.** It is short polling a REST endpoint, with one important rule: the endpoint must return state ("total orders: 1532"), not events ("an order just happened"), because you will miss events between polls.

### Reading is safe, writing needs care

This lesson's backend only reads. That is deliberate: start every plant integration read-only, and add writes later with the PLC programmer's agreement. When you do write, remember the scan cycle from lesson 03. If the program assigns `conveyor_run` on every scan, a value you write to coil 0 is overwritten by the program within 50 ms and nothing happens. The usual pattern is a **command register**: the program reserves a variable that only the backend writes and only the program reads, for example `remote_start AT %MW10 : UINT` (holding register 1034), and the program decides whether to obey it. In the OpenPLC v3 source, `%MW` words are writable over Modbus with function codes 6 and 16.

## Handling lost connections

### What it is

In a plant, cables get unplugged, switches reboot, and PLCs are restarted for program changes. A backend that crashes or freezes when that happens is worse than no backend. Handling a lost connection means four things:

1. **Detect it quickly**, with a timeout on every request.
2. **Stop pretending.** Mark the data as unknown instead of showing the last values as if they were current.
3. **Retry without hammering**, with a growing wait between attempts (**exponential backoff**).
4. **Leave a trail.** Log when the link went down, when it came back, and how long it was gone.

### What happens, step by step

The lab poller does exactly this:

1. Each request has a 1 s timeout (`Timeout: 1 * time.Second` in the client configuration). A dead PLC never hangs the loop forever.
2. When any read fails, the poller closes the connection, sets `lostAt = now` and prints `CONNECTION LOST` and `status = UNKNOWN`. A real backend would publish the UNKNOWN state so the dashboard greys out its numbers.
3. It tries to reconnect. If that fails, it waits `backoff`, then doubles it: 1 s, 2 s, 4 s, 8 s, and stays at 8 s (the **cap**).
4. When a connection succeeds, it resets the wait to 1 s and logs `RECONNECTED after 15s offline`.
5. The first good read after reconnecting is checked against the last good value. If the bottle count went backwards, the PLC was restarted: the backend logs a warning, and production is counted from the new value.

The heart of it, from `lab/poller/main.go`:

```go
if client == nil {
    c, err := connect(*url)
    if err != nil {
        log.Printf("connect failed: %v (retry in %s)", err, backoff)
        time.Sleep(backoff)
        backoff = min(backoff*2, maxBackoff)
        continue
    }
    client, backoff = c, minBackoff
    // ... log RECONNECTED with time.Since(lostAt)
}

s, err := readStatus(client)
if err != nil {
    client.Close()
    client = nil
    if lostAt.IsZero() {
        lostAt = time.Now()
        log.Printf("CONNECTION LOST: %v", err)
    }
    continue
}
```

### Why backoff, and why a cap

Without backoff, a backend polling 50 machines would fire 50 connection attempts per second at a switch that just rebooted, and every retry fills the logs. Doubling the wait reduces the load quickly. The cap keeps the backend from waiting so long that it notices a recovered PLC only minutes later. In the GIF above, the cable comes back at 14 s but the backend only reconnects at 20 s because it is in its 8 s wait: that is the price of the cap, and 8 s is a reasonable trade-off for a dashboard.

When many clients restart at the same moment, they all retry at the same moments too. Adding a small random **jitter** to each wait spreads them out. The lab leaves jitter out so that the output is easy to read; the AWS article in Further reading explains how to add it.

### Why "UNKNOWN" matters

Showing the last good value with no warning is the most dangerous failure mode. An operator who sees "RUNNING, 45.2 °C" on a dashboard trusts it. If the link died ten minutes ago, the motor could be at 80 °C. Every value your backend hands on should carry either a fresh timestamp or an explicit "not available" state. OPC UA (lesson 10) builds this into the protocol as a quality flag on every value; with Modbus you have to do it yourself.

### Why factories need this

Plants run for years. A backend that needs a person to restart it after every network glitch will be switched off by the second week. The outage log is valuable on its own: "PLC 3 lost connection 14 times this month, always around 06:00" points straight at a switch that is rebooted by a scheduled job.

**Web developer comparison.** This is the same pattern as reconnecting a WebSocket or a database pool after a failover, with the same rules: timeouts on every call, exponential backoff with a cap, and "stale" indicators in the UI.

## Hands-on lab

You will run a stand-in for OpenPLC that executes the bottle line program and exposes the register map above, poll it from Go, then kill it and bring it back.

The files:

- [`lab/plc_sim.py`](lab/plc_sim.py): the PLC stand-in. A scripted operator presses START at 0.5 s, a bottle passes every 0.4 s, every tenth bottle is a reject, the motor warms up while running and trips the over-temperature alarm at 52.0 °C, which stops the conveyor; the alarm clears at 48.0 °C. It scans every 50 ms (read inputs, run logic, write outputs) and serves the [register map](#the-bottle-lines-register-map) on port 5020. A real OpenPLC would listen on 502.
- [`lab/poller/main.go`](lab/poller/main.go): the backend.

### Step 1: start the PLC stand-in

```bash
cd phase-2-plc/04-plc-to-software/lab
uv run --with pymodbus==3.16.2 python plc_sim.py
```

Expected output:

```
ModbusDeviceContext, ModbusSequentialDataBlock, ModbusSparseDataBlock are deprecated and will be removed in v4.
Please convert to SimData/SimDevice.
Please read https://pymodbus.readthedocs.io/en/dev/source/upgrade_40.html#convert-to-simdata-simdevice
ModbusServerContext is deprecated and will be removed in v4.
Please convert to SimData/SimDevice.
Please read https://pymodbus.readthedocs.io/en/dev/source/upgrade_40.html#convert-to-simdata-simdevice
plc_sim: bottle line running, Modbus TCP on port 5020
```

The deprecation warnings come from pymodbus 3.16 and are harmless; lesson 02 uses the same API. Leave this terminal open.

### Step 2: start the backend

In a second terminal:

```bash
cd phase-2-plc/04-plc-to-software/lab/poller
go run .
```

To use a real OpenPLC instead, pass its address: `go run . -url tcp://192.168.1.50:502`.

### Step 3: break it and fix it

After about 15 seconds, stop the simulator. Ctrl+C works; the run below killed the process with `SIGKILL`, which is closer to a pulled cable or a crashed PLC. Wait about 15 seconds, then start the simulator again with the same command as in step 1. Watch the backend.

This is the real output from writing the lesson. The run used port 5031 instead of 5020 because other simulators were running on the same machine at the time; the port is the only difference, and it is shown as 5020 here. Your times and numbers will differ.

```
18:46:54 connected to tcp://localhost:5020
18:46:54 RUNNING count=125 rejects=0 box=5/24 boxes=0 temp=46.2 C
18:46:55 RUNNING count=127 rejects=0 box=7/24 boxes=0 temp=46.7 C
18:46:56 RUNNING count=130 rejects=1 box=10/24 boxes=0 temp=47.2 C
18:46:57 RUNNING count=132 rejects=1 box=12/24 boxes=0 temp=47.7 C
18:46:58 RUNNING count=135 rejects=1 box=15/24 boxes=0 temp=48.2 C
18:46:59 RUNNING count=137 rejects=1 box=17/24 boxes=0 temp=48.7 C
18:47:00 RUNNING count=140 rejects=2 box=20/24 boxes=0 temp=49.2 C
18:47:01 RUNNING count=142 rejects=2 box=22/24 boxes=0 temp=49.7 C
18:47:02 RUNNING count=145 rejects=2 box=1/24 boxes=1 temp=50.3 C
18:47:03 RUNNING count=148 rejects=2 box=4/24 boxes=1 temp=50.8 C
18:47:04 RUNNING count=150 rejects=3 box=6/24 boxes=1 temp=51.3 C
18:47:05 RUNNING count=152 rejects=3 box=8/24 boxes=1 temp=51.7 C
18:47:06 ALARM   count=154 rejects=3 box=10/24 boxes=1 temp=51.5 C
18:47:07 ALARM   count=154 rejects=3 box=10/24 boxes=1 temp=50.5 C
18:47:08 CONNECTION LOST: read coils: EOF
18:47:08 status = UNKNOWN (last good values are no longer shown as live)
18:47:08 connect failed: dial tcp [::1]:5020: connect: connection refused (retry in 1s)
18:47:09 connect failed: dial tcp [::1]:5020: connect: connection refused (retry in 2s)
18:47:11 connect failed: dial tcp [::1]:5020: connect: connection refused (retry in 4s)
18:47:15 connect failed: dial tcp [::1]:5020: connect: connection refused (retry in 8s)
18:47:23 RECONNECTED after 15s offline
18:47:23 WARNING: bottle count went backwards 154 -> 121 (PLC restarted or counter reset)
18:47:23 RUNNING count=121 rejects=0 box=1/24 boxes=0 temp=45.4 C
18:47:24 RUNNING count=123 rejects=0 box=3/24 boxes=0 temp=45.9 C
18:47:25 RUNNING count=126 rejects=0 box=6/24 boxes=0 temp=46.4 C
18:47:26 RUNNING count=128 rejects=0 box=8/24 boxes=0 temp=46.9 C
18:47:27 RUNNING count=131 rejects=1 box=11/24 boxes=0 temp=47.4 C
```

### Step 4: read the output

- **Box rolls over at 18:47:02.** `box` went from 22/24 to 1/24 and `boxes` from 0 to 1. The one-scan `box_full` pulse happened in between and was never printed, but the counter `boxes_filled` (holding register 1024, `%MW0`) caught it. This is the [poll-vs-scan](#why-poll-counters-not-events) lesson in real output.
- **ALARM at 18:47:06.** The PLC tripped at 52.0 °C between two polls. By the time of the poll the conveyor had stopped and the motor had already cooled to 51.5 °C. The backend did not need to know the trip point: the PLC decided, the backend reported.
- **Lost at 18:47:08.** The first failed read gives `EOF`: the TCP connection was closed under the client. Every reconnect after that gives `connection refused`: nothing listens on the port.
- **Backoff.** The gaps between attempts are 1, 2, 4 and 8 seconds.
- **Reconnected at 18:47:23 after 15 s.** And immediately the warning: the count went from 154 to 121, because the restarted PLC started from 120 again. A production report must not record −33 bottles here.

The address in the error is `[::1]`, the IPv6 form of localhost. Go tries both IPv6 and IPv4 for `localhost` and reports the first error. The simulator listens on IPv4 `0.0.0.0`; it works because Go falls back to `127.0.0.1`.

### Step 5: try it yourself

1. Change `pollEvery` to 100 ms and look for a poll that catches `box_full`. Add it to the printed line (`coils[1]`). How often do you see it?
2. Make the backoff cap 30 s, stop the simulator for 40 s, and see how long the backend takes to notice it is back.
3. Read `%MW0` as a 32-bit value with `client.ReadUint32(1024, modbus.HOLDING_REGISTER)`. Why is the result wrong? (It combines `%MW0` and `%MW1` into one number. A 32-bit value belongs in `%MD`, at 2048.)

## Common mistakes

- **`connect: connection refused`.** Nothing listens on that port: the simulator or OpenPLC is not running, OpenPLC's Modbus server is not enabled, or you used 5020 against a real OpenPLC on 502.
- **A timeout with a real PLC but `connection refused` locally.** A remote PLC that is switched off or unplugged does not answer at all, so the request or the connection attempt runs into its timeout (`request timed out` on a read). A local port with no listener refuses at once. Both mean "unreachable"; handle them the same way.
- **Reading `%MW0` at holding register 0.** You get `%QW0` instead, often a believable number. `%MW` starts at 1024.
- **Off by eight on bits.** `%IX1.0` is discrete input 8, not 1. Use `8 × byte + bit`.
- **Writing a coil and nothing happens.** The program assigns that output every scan and overwrites your value. Use a command register that only the backend writes.
- **The backend shows a frozen value after a network blip.** It kept the last good `Status` and kept showing it. Mark data UNKNOWN when a read fails.
- **Negative production after a PLC restart.** Detect a counter that goes down and treat it as a reset.
- **`Could not start listen` or `address already in use` from the simulator.** Another simulator already uses port 5020, often one from lesson 02. Stop it, or find it with `ss -ltnp | grep 5020`.

## Check your understanding

1. A PLC program declares `fill_valve AT %QX2.5 : BOOL;` and `level_mm AT %MW7 : UINT;`. Which Modbus area and address do you read for each?

   <details><summary>Answer</summary>`%QX2.5` is a coil at 8 × 2 + 5 = 21 (function 1). `%MW7` is a holding register at 1024 + 7 = 1031 (function 3).</details>

2. The backend polls every second. The PLC sets `reject` ON for one scan whenever a bottle fails the check. Why does counting `reject` pulses in the backend give the wrong number, and what should the PLC expose instead?

   <details><summary>Answer</summary>The pulse lasts one scan (50 ms). Most of them fall between two polls and are never seen. The PLC should expose a reject counter (like `%QW1` here) and the backend should take the difference between two readings.</details>

3. The PLC goes offline for 10 minutes. List what a good backend should do during and after the outage.

   <details><summary>Answer</summary>Time out requests instead of hanging; mark status UNKNOWN instead of showing the last values; retry with exponential backoff and a cap (plus jitter with many devices); log when the link was lost and restored and for how long; on reconnect, check counters for resets before computing production.</details>

4. Your backend writes 1 to coil 0 (`%QX0.0`, `conveyor_run`) to start the line. The write succeeds, but the coil reads 0 again a moment later. Explain.

   <details><summary>Answer</summary>The program assigns `conveyor_run` on every scan from its own logic (the seal-in rung). Your write lands in the PLC's memory, and the next scan overwrites it. Use a command register that the program reads, such as a `%MW` word, and let the program decide to start.</details>

5. Why does the bottle line's register map list "×10" for the motor temperature, and what goes wrong if the column is missing?

   <details><summary>Answer</summary>The register holds an integer, 452, meaning 45.2 °C. Without the scale, someone will display 452 °C or divide by 100 and display 4.52 °C. Nothing fails; the numbers are just wrong.</details>

## Further reading

- [OpenPLC Modbus addressing](https://edge.autonomylogic.com/docs/openplc-editor/communication/modbus/addressing/) — the official table of IEC areas, Modbus areas and limits.
- [OpenPLC Modbus server](https://edge.autonomylogic.com/docs/openplc-editor/communication/modbus/server/) — enabling the server, port 502, buffer mapping defaults.
- [OpenPLC v3 `modbus.cpp`](https://github.com/thiagoralves/OpenPLC_v3/blob/master/webserver/core/modbus.cpp) — the Runtime v3 source that implements the mapping; short and readable.
- [simonvetter/modbus](https://github.com/simonvetter/modbus) — the Go client: timeouts, word order, 32-bit reads.
- [pymodbus documentation](https://pymodbus.readthedocs.io/) — the Python library behind the PLC stand-in.
- [Timeouts, retries and backoff with jitter (Amazon Builders' Library)](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) — why backoff and jitter work, from people who run large fleets.

## Image credits

All images in this lesson are generated by the scripts `p2_backend_reconnect.py`, `p2_register_map.py` and `p2_poll_vs_scan.py` in [`tools/animations/`](../../tools/animations/) and are released with this repository.
