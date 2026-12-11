# 02 · Modbus TCP

[← Previous: Factory basics](../01-factory-basics/) · [Curriculum](../../README.md) · [Next: PLC fundamentals →](../../phase-2-plc/03-plc-fundamentals/)

Modbus is the oldest and still the most common way for software to talk to a PLC. In this lesson you run a fake PLC on your laptop, read its bottle counter and motor temperature from Go, send raw Modbus bytes by hand to see what a library hides, start and stop the conveyor, keep polling while the PLC disappears, and decode 32-bit numbers that are split over two registers.

![Animation of a Modbus TCP exchange: the Go backend sends a read request to the PLC, the PLC answers with the value 120; then the backend writes 121 and the PLC echoes it back](images/request-response.gif)

*The whole protocol in one loop. Blue packets are requests from your program, green packets are answers from the PLC. Every request gets exactly one answer.*

## What you will learn

- [What Modbus is](#what-modbus-is)
- [The four data areas](#the-four-data-areas)
- [Function codes](#function-codes)
- [The Modbus TCP frame, byte by byte](#the-modbus-tcp-frame-byte-by-byte)
- [Exceptions: how Modbus says no](#exceptions-how-modbus-says-no)
- [Unit ID and port 502](#unit-id-and-port-502)
- [Coils: asking the machine to do something](#coils-asking-the-machine-to-do-something)
- [Polling every second and surviving an outage](#polling-every-second-and-surviving-an-outage)
- [Why you must not count bottles by polling](#why-you-must-not-count-bottles-by-polling)
- [Address 0 or 40001?](#address-0-or-40001)
- [32-bit values and word order](#32-bit-values-and-word-order)
- [Modbus RTU and RS-485](#modbus-rtu-and-rs-485)
- [Hands-on lab](#hands-on-lab)

## Before you start

- A Linux laptop. No Docker and no real PLC needed.
- **Go** (tested with 1.27.4, the version set in `lab/go.mod`; Go 1.21 or newer downloads that toolchain automatically). The client uses [`github.com/simonvetter/modbus`](https://github.com/simonvetter/modbus) v1.6.4.
- **Python 3.10 or newer** with [`uv`](https://docs.astral.sh/uv/) (tested with Python 3.12). The simulator uses [pymodbus](https://github.com/pymodbus-dev/pymodbus) 3.16.2. Plain `pip install pymodbus==3.16.2` works too.
- Read [lesson 01](../01-factory-basics/) first if the words PLC, sensor or actuator are new to you.

## What Modbus is

**Modbus** is a request/response protocol for reading and writing values in an industrial device. It was published by Modicon in 1979 for its own PLCs, became an open standard, and is now supported by almost every PLC, power meter, inverter and temperature controller sold.

There are two roles:

- The **client** (older documents say *master*) asks questions. That is your Go program.
- The **server** (older documents say *slave*) answers. That is the PLC.

The server never speaks first. It sits and waits for requests. If nobody asks, nothing is sent.

**Modbus TCP** is Modbus carried over a normal Ethernet network inside TCP, the same transport HTTP uses. **Modbus RTU** is the older form carried over a serial cable. The data model is the same for both; only the wrapping differs.

**Web developer comparison.** Think of a tiny REST API that has exactly four tables, every column is a number, and there are no names, only row numbers. `GET /holding-registers/0` returns `120`. That is Modbus.

**Why factories still use it.** It is simple enough that a cheap device with a tiny chip can implement it, it has been stable for over 40 years, and every tool in the plant understands it. The price is that it has no names, no types, no security and no way for the device to push data to you. Later lessons cover protocols that fix those gaps (MQTT in lesson 06, OPC UA in lesson 10).

## The four data areas

A Modbus device stores its values in four separate areas. Each area is just a numbered list starting at address 0.

![Grid of the four Modbus data areas: discrete inputs and coils hold one bit, input registers and holding registers hold a 16-bit number; the left column is read-only, the right column is read-write](images/four-data-areas.png)

*Two questions decide the area. Is it ON/OFF (one bit) or a number (16 bits)? And may software change it (right column) or does it only come from the field (left column)?*

| Area | Holds | Who can write it | Our bottle line |
|---|---|---|---|
| **Discrete input** | 1 bit | nobody (it comes from a wire) | address 0: bottle sensor, ON while a bottle is in the beam |
| **Coil** | 1 bit | the client may write | address 0: conveyor run command |
| **Input register** | 16-bit unsigned number, 0–65535 | nobody (it comes from a measurement) | address 0: motor temperature × 10, so `452` = 45.2 °C |
| **Holding register** | 16-bit unsigned number, 0–65535 | the client may write | address 0: bottle count, `120` |

A few terms:

- A **register** is one 16-bit slot. Real numbers with decimals are stored as integers with an agreed scale (×10 here) or split across two registers (see [32-bit values](#32-bit-values-and-word-order)).
- A **coil** is named after the coil of a relay, the electromagnet that switches a contact. Writing a coil was originally how you switched a relay.
- A **register map** is the table in the device manual that says what each address means. Modbus itself carries no names, so without the register map the numbers are meaningless.

**Why the split between read-only and read-write.** Inputs reflect the physical world. It makes no sense for software to "write" that a bottle is in the beam. Coils and holding registers are where the PLC program agrees to accept values from outside: setpoints, commands, recipe numbers.

## Function codes

Every request starts with a **function code**, one byte that says what you want. It plays the role of the HTTP method plus the table name.

| Code | Name | Area | Example on our line |
|---|---|---|---|
| 1 | Read Coils | coils | is the conveyor run command ON? |
| 2 | Read Discrete Inputs | discrete inputs | is a bottle in the beam? |
| 3 | Read Holding Registers | holding registers | what is the bottle count? |
| 4 | Read Input Registers | input registers | what is the motor temperature? |
| 5 | Write Single Coil | coils | start or stop the conveyor |
| 6 | Write Single Register | holding registers | set the count to 121 |
| 15 | Write Multiple Coils | coils | set several commands at once |
| 16 | Write Multiple Registers | holding registers | write a 32-bit value (two registers) |

One read can return up to 125 registers or 2000 coils. Reading a block in one request is much cheaper than many single reads, which matters when the PLC is busy.

## The Modbus TCP frame, byte by byte

When your library sends "read holding register 0", this is what actually goes over the network. It is a 7-byte header called the **MBAP header** (Modbus Application Protocol header) followed by the **PDU** (Protocol Data Unit: function code plus data).

Request for function 3, start address 0, quantity 3:

```
00 01  00 00  00 06  01  03  00 00  00 03
│      │      │      │   │   │      └─ quantity: 3 registers
│      │      │      │   │   └──────── start address: 0
│      │      │      │   └──────────── function code 3: read holding registers
│      │      │      └──────────────── unit ID 1
│      │      └─────────────────────── length: 6 bytes follow (unit ID + PDU)
│      └────────────────────────────── protocol ID: always 0 for Modbus
└───────────────────────────────────── transaction ID: 1, copied into the answer
```

Response:

```
00 01  00 00  00 09  01  03  06  00 78  00 00  00 00
                         │   │   └───── three registers: 0x0078 = 120, 0, 0
                         │   └───────── byte count: 6 data bytes follow
                         └───────────── same function code: success
```

The **transaction ID** works like a request ID in a web app: the client picks a number and the server copies it into the answer, so the client can match answers to requests. All numbers are **big-endian** (most significant byte first): `00 78` means 0x0078 = 120.

You will send these bytes yourself in [lab step 3](#step-3-send-raw-modbus-bytes).

## Exceptions: how Modbus says no

If a request cannot be served, the PLC answers with an **exception response**: the function code plus 128 (the top bit set), followed by one exception code.

Real answer from the lab when reading holding register 500, which does not exist:

```
request   00 04 00 00 00 06 01 03 01 f4 00 01
response  00 04 00 00 00 03 01 83 02
```

`0x83` = 131 = 3 + 128, so "function 3 failed". The exception code `02` means *illegal data address*.

| Exception code | Name | Usual cause |
|---|---|---|
| 1 | Illegal function | the device does not support that function code |
| 2 | Illegal data address | the address is outside the register map |
| 3 | Illegal data value | the value or quantity is not allowed |
| 4 | Server device failure | the device hit an internal error |

**Web developer comparison.** Exception 2 is the Modbus version of HTTP 404, exception 1 of HTTP 405.

## Unit ID and port 502

The **unit ID** is one byte that names which device should answer. On a PLC reached directly over Ethernet it is often ignored or set to 1 (some devices expect 255). It matters when the TCP connection goes to a **gateway**, a box that converts Modbus TCP to Modbus RTU and forwards the request to one of many serial devices behind it. Then the unit ID picks the device (see [RS-485](#modbus-rtu-and-rs-485)).

Modbus TCP uses **TCP port 502** by default. On Linux, ports below 1024 need root, so this lab runs the simulator on port **5020** instead. Real PLCs listen on 502.

## Coils: asking the machine to do something

Writing coil 0 = ON with function 5 is how software asks the conveyor to run. On the wire, function 5 sends `FF 00` for ON and `00 00` for OFF; the Go library does that for you when you call `WriteCoil(0, true)`.

![Animation in two scenarios: the backend writes coil 0 ON; at 45.2 degrees the PLC switches the motor on, at 85 degrees the PLC keeps the motor off and raises an alarm even though the coil is ON](images/coil-command.gif)

*Two runs of the same command. In the first the motor is cool and the PLC starts it. In the second the motor is at 85 °C, so the PLC program keeps the motor off even though coil 0 is ON.*

This is the most important safety idea in the repo: **writing a coil is a request, not a switch.** In a real machine the PLC program combines your coil with its own conditions (temperature, emergency stop, door closed) and decides. Your software never bypasses that logic.

Real output of `go run ./conveyor off`, then the poller showing the line stopped and the motor cooling:

```
asked conveyor run=false, coil 0 now reads false
18:19:08  connected
18:19:08  run=false beam=false temp=46.1C count=132 total=1234579 fill=329.62ml
18:19:09  run=false beam=false temp=45.9C count=132 total=1234579 fill=329.62ml
18:19:10  run=false beam=false temp=45.7C count=132 total=1234579 fill=329.62ml
```

The count stays at 132 because no more bottles pass, and the temperature drops 0.2 °C per second.

**Why factories are careful with writes.** A wrong read shows a wrong number on a dashboard. A wrong write can start a motor while someone has a hand in the machine. In real plants, writes from IT systems are limited to a few agreed addresses, logged, and often disabled entirely.

## Polling every second and surviving an outage

Because the PLC never speaks first, your software must ask again and again. This is called **polling**. A typical dashboard polls once per second.

The lab poller (`lab/poller/main.go`) does three things a production poller must do:

1. Read everything it needs on a fixed rhythm (a Go `time.Ticker`, like `setInterval`).
2. When a read fails, close the connection and mark the PLC as unreachable.
3. Reconnect with **backoff**: wait 1 s, then 2 s, then 4 s, up to 8 s, so a hundred pollers do not hammer a PLC that is rebooting.

![Timeline animation: the backend reads 120, 121, 122 once per second; the PLC stops and the read fails with EOF; amber retries wait 1 s, 2 s, 4 s; the PLC comes back and reads continue from 122](images/polling-outage.gif)

*Read the timeline from left to right. Green labels are successful reads. The red EOF marks the moment the simulator was stopped. Amber marks failed reconnect attempts and how long the poller then waited.*

Real output from the lab, with the simulator stopped at 18:11:31 and started again a few seconds later:

```
18:11:28  connected
18:11:28  run=true  beam=false temp=47.0C count=139 total=1234586 fill=330.30ml
18:11:29  run=true  beam=false temp=47.1C count=140 total=1234587 fill=330.71ml
18:11:30  run=true  beam=false temp=47.2C count=141 total=1234588 fill=330.92ml
18:11:31  read failed: EOF
18:11:32  PLC unreachable (dial tcp [::1]:5020: connect: connection refused), retry in 1s
18:11:33  PLC unreachable (dial tcp [::1]:5020: connect: connection refused), retry in 2s
18:11:35  PLC unreachable (dial tcp [::1]:5020: connect: connection refused), retry in 4s
18:11:39  connected
18:11:39  run=true  beam=true  temp=45.4C count=122 total=1234569 fill=329.65ml
```

Two things to notice:

- **EOF** (end of file) means the other side closed the TCP connection in the middle of a read. **Connection refused** means nothing is listening on that port at all.
- **The count went from 141 back to 122.** The simulator keeps its counter in memory, so a restart resets it. Real PLCs often keep counters in retentive memory that survives a power cut, but not always. Software that stores production totals must notice when a counter goes down and treat it as a reset, not as negative production. Lesson 07 builds that logic.

## Why you must not count bottles by polling

It is tempting to read the bottle sensor (discrete input 0) once per second and count how often it is ON. That does not work.

![Animation of the sensor signal, ON for 0.3 s every second, sampled by two backends once per second: one samples at 0.5 s into each cycle and always sees OFF, the other samples at 0.1 s and always sees ON](images/polling-misses-pulses.gif)

*The same sensor, read by two pollers that started at different moments. One sees 0 bottles out of 6, the other sees the sensor ON every single time. Neither knows the real count.*

This effect is called **aliasing**: when you sample a signal slower than it changes, you see a false pattern. It showed up for real in the lab: in the outage log above every sample after the restart reads `beam=true`, because the poller happened to sample inside the 0.3 s window each time.

The fix is to count where the signal is fast enough to see every pulse: in the PLC, whose scan cycle runs every few milliseconds. Software reads the counter (holding register 0), never the raw sensor.

**Web developer comparison.** It is the difference between polling `GET /is-someone-on-the-page` every minute and reading a page-view counter the server increments on every request.

## Address 0 or 40001?

Device manuals often write addresses like **40001**. That is an old numbering convention, not what goes on the wire. The first digit names the area and the rest counts from 1.

![Table converting manual addresses to protocol addresses: 00001 is coil 0, 10001 is discrete input 0, 30001 and 30005 are input registers 0 and 4, 40001 and 40010 are holding registers 0 and 9](images/legacy-addresses.png)

*Rule of thumb: strip the first digit to choose the area, then subtract 1 from the rest. 40010 → holding register, address 9.*

| Manual says | Area | Address your code sends |
|---|---|---|
| 00001 | coil | 0 |
| 10001 | discrete input | 0 |
| 30001 | input register | 0 |
| 40001 | holding register | 0 |
| 40010 | holding register | 9 |

Some manuals use six digits (400001) and some already count from 0. If the values you read look shifted by one position, this is almost always the reason. Check one known value (a serial number, a firmware version) before trusting the rest.

## 32-bit values and word order

A register holds 0–65535. Our line has made **1,234,567** bottles in total, which does not fit. The PLC stores it as a **32-bit** number split over two registers, holding registers 1 and 2. The fill volume 330.25 ml is a **float32** (a 32-bit floating point number) in holding registers 3 and 4.

The problem: Modbus does not say which register holds the high half. Some devices put the high word first, others the low word first.

![Animation: holding registers 1 and 2 hold 0x0012 and 0xD687; joined high word first they give 1,234,567, joined low word first they give 3,599,171,602](images/word-order.gif)

*Same two registers, two ways to join them. Only one is right, and only the device manual tells you which.*

Real output of `go run ./wordorder` against the simulator, which writes high word first:

```
raw registers 1-4: 18 54931 17316 53084  (hex 0012 D693 43A4 CF5C)
high word first  total=1234579     fill=329.62 ml
low word first   total=3599958034  fill=-3.6954204e+09 ml
```

The wrong order gives a total of 3.6 billion and a negative fill volume, which is easy to spot here. With other values the wrong order can produce numbers that look plausible, which is why you always check against a known value.

In Go the order is one line:

```go
client.SetEncoding(modbus.BIG_ENDIAN, modbus.HIGH_WORD_FIRST) // the library default
total, err := client.ReadUint32(1, modbus.HOLDING_REGISTER)
fill, err := client.ReadFloat32(3, modbus.HOLDING_REGISTER)
```

## Modbus RTU and RS-485

Before Ethernet reached the factory floor, Modbus ran over serial cables, and many devices still do. **Modbus RTU** is the serial form: the same function codes and data areas, but no MBAP header. Each frame starts with the device address (1–247) and ends with a **CRC** (a checksum that catches corrupted bytes).

RTU usually runs on **RS-485**, an electrical standard for one twisted pair of wires (called A and B) that many devices share in a line, one after another.

![Diagram: a Go backend talks Modbus TCP over Ethernet to a gateway; the gateway drives an RS-485 twisted pair connecting a power meter (unit ID 1), an inverter (unit ID 2) and a temperature controller (unit ID 3), with a 120 ohm terminator at each end of the bus](images/rs485-bus.png)

*A typical setup today. Your code still speaks Modbus TCP. The gateway turns each request into Modbus RTU and uses the unit ID to address one device on the serial line.*

Facts worth knowing:

- RS-485 reaches about **1200 m** at low speeds and allows 32 standard devices per segment.
- Each end of the line needs a **120 Ω terminating resistor**, or signals bounce back and corrupt frames.
- Only one device may talk at a time, so the master asks each device in turn. A slow or missing device delays everyone behind it.
- Typical serial settings are 9600 or 19200 baud, 8 data bits, even parity, 1 stop bit (written 9600 8E1). Every device on the line must match.

## Hands-on lab

All code is in [`lab/`](lab/). Every command below was run while writing this lesson and the outputs are real.

| File | What it is |
|---|---|
| [`simulator.py`](lab/simulator.py) | a minimal fake PLC: four areas, ten addresses each, fixed values |
| [`client.go`](lab/client.go) | reads the count and temperature, writes count + 1 |
| [`raw_frame.py`](lab/raw_frame.py) | sends Modbus requests as raw bytes over a socket |
| [`line_simulator.py`](lab/line_simulator.py) | a lively fake PLC: bottles pass every second, the motor warms up |
| [`poller/`](lab/poller/main.go) | polls the line every second, reconnects with backoff |
| [`conveyor/`](lab/conveyor/main.go) | starts or stops the conveyor by writing coil 0 |
| [`wordorder/`](lab/wordorder/main.go) | reads 32-bit values with both word orders |

### Step 1: start the simple simulator

```bash
cd phase-1-data-and-protocols/02-modbus-tcp/lab
uv run --with pymodbus==3.16.2 python simulator.py
```

```
Modbus TCP simulator running on port 5020
```

pymodbus 3.16 also prints a deprecation notice about `ModbusDeviceContext`. It is harmless; the API still works in 3.x and the notice is about version 4.

Leave this terminal open. Open a second terminal for the next steps.

### Step 2: read and write from Go

```bash
cd phase-1-data-and-protocols/02-modbus-tcp/lab
go run client.go
go run client.go
```

```
Product count: 120
Temperature: 45.2 C
Product count increased by 1
Product count: 121
Temperature: 45.2 C
Product count increased by 1
```

The second run reads 121: the first run's write really changed the PLC memory.

The core of [`client.go`](lab/client.go):

```go
count, err := client.ReadRegister(0, modbus.HOLDING_REGISTER)       // function 3
temperature, err := client.ReadRegister(0, modbus.INPUT_REGISTER)   // function 4
fmt.Printf("Temperature: %.1f C\n", float64(temperature)/10)        // 452 -> 45.2
err = client.WriteRegister(0, count+1)                              // function 6
```

### Step 3: send raw Modbus bytes

Restart the simulator first (Ctrl+C, run it again) so the count is back to 120. Then:

```bash
python3 raw_frame.py
```

```
1) Read holding registers (function 3), start 0, quantity 3
request   00 01 00 00 00 06 01 03 00 00 00 03
response  00 01 00 00 00 09 01 03 06 00 78 00 00 00 00
   function 3, 6 data bytes, registers = [120, 0, 0]

2) Read input register (function 4), start 0, quantity 1
request   00 02 00 00 00 06 01 04 00 00 00 01
response  00 02 00 00 00 05 01 04 02 01 c4
   raw value 452 -> 45.2 C

3) Read coils (function 1), start 0, quantity 8
request   00 03 00 00 00 06 01 01 00 00 00 08
response  00 03 00 00 00 04 01 01 01 00
   coil bits 00000000 (rightmost bit is coil 0)

4) Read a holding register that does not exist (address 500)
request   00 04 00 00 00 06 01 03 01 f4 00 01
response  00 04 00 00 00 03 01 83 02
   function 131 = 3 + 128 -> exception, code 2
```

No Modbus library is used: the script builds the MBAP header with `struct.pack(">HHHB", transaction_id, 0, len(pdu) + 1, unit_id)`. Compare each line with the [frame breakdown](#the-modbus-tcp-frame-byte-by-byte).

Stop the simple simulator with Ctrl+C.

### Step 4: run the lively line simulator

```bash
uv run --with pymodbus==3.16.2 python line_simulator.py
```

```
Bottle line simulator on port 5020 (coil 0 = run, write 0 to stop)
```

Its register map:

| Address | Area | Meaning |
|---|---|---|
| 0 | coil | conveyor run command, starts ON |
| 0 | discrete input | bottle sensor, ON for 0.3 s every second while running |
| 0 | input register | motor temperature × 10, warms while running, cools when stopped |
| 0 | holding register | bottle count, starts at 120 |
| 1–2 | holding registers | total bottles ever made, uint32, high word first |
| 3–4 | holding registers | last fill volume in ml, float32, high word first |

### Step 5: poll the line

In the second terminal:

```bash
go run ./poller
```

```
18:19:00  connected
18:19:00  run=true  beam=false temp=46.2C count=129 total=1234576 fill=330.57ml
18:19:01  run=true  beam=false temp=46.3C count=130 total=1234577 fill=330.50ml
18:19:02  run=true  beam=false temp=46.4C count=131 total=1234578 fill=330.25ml
18:19:03  run=true  beam=false temp=46.5C count=132 total=1234579 fill=329.62ml
```

Your times and numbers will differ. Now stop the simulator with Ctrl+C, wait a few seconds, and start it again. The poller prints `read failed: EOF`, then retries with growing waits, then `connected` again with the count back near 120.

### Step 6: stop and start the conveyor

In a third terminal, while the poller runs:

```bash
go run ./conveyor off
```

```
asked conveyor run=false, coil 0 now reads false
```

Watch the poller: `run=false`, the count stops, the temperature falls. Start it again:

```bash
go run ./conveyor on
```

```
asked conveyor run=true, coil 0 now reads true
```

### Step 7: decode 32-bit values

```bash
go run ./wordorder
```

```
raw registers 1-4: 18 54931 17316 53084  (hex 0012 D693 43A4 CF5C)
high word first  total=1234579     fill=329.62 ml
low word first   total=3599958034  fill=-3.6954204e+09 ml
```

## Common mistakes

- **`connect: connection refused`.** Nothing is listening on port 5020. Start the simulator first, and check you used the same port on both sides.
- **`Could not start listen` from the simulator.** Another program already uses port 5020, often a simulator you left running in another terminal. Find it with `ss -ltnp | grep 5020` and stop it.
- **Values shifted by one address.** The manual uses 40001-style or 1-based numbering. Subtract one and compare with a known value.
- **Nonsense large or negative numbers from two registers.** Wrong word order. Try the other `SetEncoding` order and compare with the device display.
- **`illegal data address` from the Go library.** You read past the end of the register map. In the simple simulator only addresses 0–9 exist.
- **Reading values from pymodbus 3.16 in your own simulator code returns stale data.** The server copies the datastore when it is created. Update values through `server.context`, as `line_simulator.py` does.

## Check your understanding

1. The manual of a power meter lists "Voltage L1 — 30013". Which function code and address do you send?

   <details><summary>Answer</summary>Function 4 (read input registers), address 12. The leading 3 means input register; 0013 − 1 = 12.</details>

2. A response arrives with function code `0x86` and exception code `02`. What did the client try, and what went wrong?

   <details><summary>Answer</summary>0x86 = 134 = 6 + 128, so a Write Single Register (function 6) failed. Code 2 means the address does not exist in the device.</details>

3. Your dashboard shows production went from 141 to 122 overnight. Name the likely cause and how your software should handle it.

   <details><summary>Answer</summary>The PLC (or its counter) was reset, for example by a restart. Software must detect a counter that goes down, treat it as a reset, and keep adding from the new value instead of recording negative production.</details>

4. Why is it wrong to count bottles by polling the bottle sensor once per second?

   <details><summary>Answer</summary>The sensor is ON for only 0.3 s. A 1 s poll samples the same point of every cycle, so it either always sees ON or always sees OFF (aliasing). The PLC scans every few milliseconds and counts every pulse; software should read the PLC's counter.</details>

5. You write coil 0 = ON and the conveyor does not move. List two reasons that are not bugs in your code.

   <details><summary>Answer</summary>The PLC program blocks it on purpose, for example the motor is too hot, an emergency stop is pressed, or a guard door is open. Or the machine is in manual or local mode and ignores remote commands. A coil is a request; the PLC decides.</details>

## Further reading

- [Modbus Application Protocol Specification V1.1b3](https://www.modbus.org/file/secure/modbusprotocolspecification.pdf) — the official definition of function codes and exception codes.
- [Modbus Messaging on TCP/IP Implementation Guide V1.0b](https://www.modbus.org/file/secure/messagingimplementationguide.pdf) — the MBAP header and port 502.
- [simonvetter/modbus on GitHub](https://github.com/simonvetter/modbus) — the Go library used here, with examples for every function.
- [pymodbus documentation](https://pymodbus.readthedocs.io/) — the Python library used for the simulators.
- [Modbus (Wikipedia)](https://en.wikipedia.org/wiki/Modbus) — history, RTU and ASCII variants.
- [RS-485 (Wikipedia)](https://en.wikipedia.org/wiki/RS-485) — wiring, termination and distance limits.

## Image credits

All images in this lesson are generated by the scripts in [`tools/animations/`](../../tools/animations/) (`p1_modbus_request_response.py`, `p1_modbus_static.py`, `p1_coil_command.py`, `p1_polling.py`, `p1_polling_alias.py`, `p1_word_order.py`) and are released with this repository.
