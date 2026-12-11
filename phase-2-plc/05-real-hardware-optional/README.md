# 05 · Real hardware (optional)

[← Previous: PLC to software](../04-plc-to-software/) · [Curriculum](../../README.md) · [Next: MQTT and Node-RED →](../../phase-3-data-flow/06-mqtt-and-node-red/)

Everything so far ran in simulators. This optional lesson is about the moment a real LED lights up because your Go code said so. It covers two cheap ways to get there: **Outseal**, a low-cost PLC made in Indonesia that you program in ladder and read over **Modbus RTU**, and an **ESP32** microcontroller with a **relay module**, which can act as a small Modbus TCP device. You can skip this lesson without missing anything the later lessons need. If you do it, the hands-on lab still runs without hardware: it sends real Modbus RTU frames to a pretend serial PLC, so that the day you plug in a board, only one line of your Go code changes.

![An ESP32 development board mounted above a white breadboard](images/esp32-dev-board.jpg)

*An ESP32 development board. The silver can is the ESP32 module with the Wi-Fi radio; the pins along both edges are labelled (D23, D22, GND, VIN and so on). The micro-USB port on the right is used for power and programming.*

## What you will learn

- [Why touch real hardware at all](#why-touch-real-hardware-at-all)
- [Outseal: an Indonesian low-cost PLC](#outseal-an-indonesian-low-cost-plc)
- [Modbus RTU: what changes on a serial line](#modbus-rtu-what-changes-on-a-serial-line)
- [ESP32 with a relay module](#esp32-with-a-relay-module)
- [Hands-on lab](#hands-on-lab)

## Before you start

- Finish [lesson 04](../04-plc-to-software/). You should have a Go poller that reads a Modbus device.
- **Go** 1.27.4 with [`github.com/simonvetter/modbus`](https://github.com/simonvetter/modbus) v1.6.4, and **Python 3.10+** with [`uv`](https://docs.astral.sh/uv/) and pymodbus 3.16.2, as in lessons 02 and 04.
- **Hardware is optional.** Nothing in this lesson was run on real hardware while writing it. Every step that needs a board is marked **not run in this repo** and is based on the official documentation linked in each section. Check prices and availability yourself when you buy; they change.
- **Safety.** Stay with low voltages: 5 V, 12 V or 24 V DC from a plug-in adapter. Do not switch mains (220–230 V) with hobby relay modules on a breadboard, even if the relay's label says it can. A mistake at mains voltage can kill you or start a fire.

## Why touch real hardware at all

A simulator never has a loose wire, a sensor that bounces, a relay that clicks, or a serial port that belongs to another program. Those are exactly the things that slow down a first plant visit. A few hours with a real input that lights up when you press a button builds intuition that no amount of reading does:

- You see the input LED light **before** the program reacts, and understand that the LED is hardware and the program is software.
- You hear a relay click when your backend writes a coil, and understand that a "write" is a physical event.
- You unplug a cable and watch your reconnect logic from lesson 04 do its job against real timeouts.

## Outseal: an Indonesian low-cost PLC

### What it is

**Outseal** is a PLC brand from Indonesia. According to its official site, [outseal.com](https://www.outseal.com/):

- the PLC is based on the **Arduino bootloader**, and its hardware design is **open**: the circuit is published, and you can build one yourself on an Arduino board;
- it is programmed visually in **ladder diagram**, with free software whose interface is in **Indonesian**;
- the software has a **simulation mode** that runs without hardware, and an **online mode** to watch the program live;
- it is programmed over a **USB** cable;
- it supports **Modbus RTU** for communication with an HMI or SCADA system;
- the site says the design follows **IEC 61131-2**, the part of the PLC standard that covers hardware requirements such as I/O voltage levels.

The same site says commercial PLCs can cost 10 to 20 times more. That combination, cheap, ladder-programmed, documented in Indonesian, with Modbus, is what makes it a good first real PLC for this curriculum.

No photo of an Outseal board with a free licence was found on Wikimedia Commons while writing this lesson, so this section uses diagrams only. The official site and its Facebook group have pictures.

### What changes compared with OpenPLC

The ladder ideas from lesson 03 carry over directly: contacts, coils, seal-in, timers, counters. Two things are different:

1. **The programming software is Outseal's own**, not an IEC 61131-3 editor, so the address names and the available blocks are Outseal's. The concepts are the same.
2. **The communication is Modbus RTU on a serial line**, not Modbus TCP on Ethernet. Your Go backend needs a serial connection to the board instead of an IP address.

### Before you buy: check these

Write down the answers before you order, so the backend part of the project does not stall:

- **Does the model you are buying support Modbus RTU?** The official site lists Modbus RTU as a feature, but check it for the exact board.
- **Which port carries Modbus**: the USB port, or a separate RS-485 terminal? This decides whether you need a USB-to-RS-485 adapter.
- **Serial settings**: speed (baud rate), parity, stop bits, and the device ID.
- **The register map**: which Outseal memory addresses appear as which Modbus coils and registers. This was not verified while writing this lesson; take it from Outseal's own documentation and tutorials.

### Connecting your Go backend (not run in this repo)

Once you have those answers, the change in Go is the client configuration. The [simonvetter/modbus](https://github.com/simonvetter/modbus) README shows an RTU configuration like this:

```go
client, err := modbus.NewClient(&modbus.ClientConfiguration{
    URL:      "rtu:///dev/ttyUSB0",     // the serial device on Linux
    Speed:    9600,                     // must match the PLC
    DataBits: 8,
    Parity:   modbus.PARITY_NONE,       // must match the PLC
    StopBits: 2,                        // the library's default when there is no parity
    Timeout:  300 * time.Millisecond,
})
```

The values here are placeholders. Use the settings from your board's documentation. Everything after `client.Open()` (reading registers, decoding, backoff) is the same code as in lesson 04.

On Linux a USB serial adapter usually appears as `/dev/ttyUSB0` or `/dev/ttyACM0`. Your user needs permission to open it; on Debian and Ubuntu that usually means being in the `dialout` group (`sudo usermod -aG dialout $USER`, then log out and in). Only one program can hold the port at a time, so close Outseal's software before running your backend.

## Modbus RTU: what changes on a serial line

### What it is

**Modbus RTU** is the original, serial form of Modbus. The data model is identical to Modbus TCP: the same four areas, the same function codes, the same addresses. What changes is the wrapping:

| | Modbus TCP | Modbus RTU |
|---|---|---|
| Medium | Ethernet, TCP | serial line, usually RS-485 |
| Who is addressed | an IP address (plus a unit ID) | a **device ID** (1–247) on a shared line |
| Error check | TCP's own | a 2-byte **CRC** at the end of every frame |
| Header | 7-byte MBAP header | none: frame starts with the device ID |
| Concurrency | several clients, several requests | one master, one question at a time |

**RS-485** is a two-wire electrical standard for serial communication over long cables (hundreds of metres) with many devices on the same pair of wires. A **CRC** (cyclic redundancy check) is a checksum computed over the bytes of the frame; the receiver computes it again and drops the frame if it does not match.

![Animation: the Go backend sends the request bytes 01 03 00 00 00 01 84 0A along a serial line to an Outseal PLC with device id 1; the PLC answers 01 03 02 00 78 B8 66, and 0x0078 is highlighted as 120 bottles](images/modbus-rtu-serial.gif)

*A real RTU exchange, byte by byte. The request asks device 1 for function 03 (read holding registers), starting at address 0, quantity 1. The reply carries 2 data bytes, `00 78`, which is 120. The last two bytes of each frame are the CRC. These are the exact bytes the hands-on lab produces.*

### What happens, step by step

1. The master (your backend) sends `01 03 00 00 00 01 84 0A`: device 1, function 3, address 0, quantity 1, CRC.
2. Every device on the line receives the bytes. Each one checks the CRC and the device ID. Only device 1 answers; the others stay silent.
3. Device 1 replies `01 03 02 00 78 B8 66`: device 1, function 3, 2 data bytes, value `0x0078` = 120, CRC.
4. Only after the reply (or a timeout) may the master send the next request. The line is half-duplex: one talker at a time.

### Why factories still use it

RS-485 runs over long, cheap twisted-pair cables, tolerates electrical noise well, and lets one master poll dozens of devices (energy meters, drives, temperature controllers) on a single pair of wires. Many small devices, including cheap PLCs like Outseal, only have a serial port. In plants with Ethernet, a **gateway** often converts between Modbus RTU on one side and Modbus TCP on the other.

**Web developer comparison.** RS-485 Modbus is like a single-threaded HTTP/1.0 server shared by up to 247 clients, except reversed: one client asks many servers, strictly one request at a time, and everyone hears every message.

## ESP32 with a relay module

### What it is

The **ESP32** is a low-cost microcontroller from Espressif with built-in Wi-Fi and Bluetooth. A **microcontroller** is a small computer on one chip that runs a single program directly, without an operating system like Linux. ESP32 development boards cost little and are programmed from a laptop over USB, for example with the Arduino IDE or Espressif's ESP-IDF.

A **relay module** is a small board with a relay plus the parts needed to drive it from a microcontroller pin: a transistor, a diode, and usually an LED. The microcontroller's pin carries a tiny current; the relay's contact can switch a separate circuit, such as a 12 V lamp or fan.

![A blue single-channel relay module: a blue relay marked SRD-05VDC-SL-C, a three-screw terminal block on the left, and three pins marked S, + and minus on the right](images/relay-module-1ch.jpg)

*A one-channel relay module. The three pins on the right go to the microcontroller: S is the signal, + and − are the supply for the relay coil. The three screws on the left are the switch side: COM (common), NO (normally open) and NC (normally closed). The relay's name, SRD-05VDC-SL-C, says its coil is for 5 V DC.*

Together, an ESP32, a relay module and a small program make a tiny network device with one output, which your Go backend can switch with a Modbus coil write. It is not a PLC: it has no 24 V industrial I/O, no certification, and no guaranteed scan cycle unless you program one. It is, however, a cheap and honest way to see the full path from a line of Go code to a physical contact closing.

### What happens, step by step

![Animation: the Go backend sends "coil 0 = 1" over Wi-Fi to the ESP32; the ESP32's coil 0 LED lights, GPIO 26 goes to 3.3 V, the relay coil energises, the switch moves from NC to NO and a 12 V lamp lights; then the backend writes coil 0 = 0 and the lamp goes out](images/esp32-relay-modbus.gif)

*Follow the colours from left to right. Blue is the network message, green is the 3.3 V signal and the relay coil, amber is the separate 12 V circuit that the relay switches. The ESP32 never touches the 12 V side.*

1. Your Go backend calls `client.WriteCoil(0, true)`. A Modbus TCP Write Single Coil request (function 5) goes over Wi-Fi to the ESP32's IP address on port 502.
2. A Modbus library on the ESP32 stores TRUE in its coil 0.
3. The ESP32's main loop copies coil 0 to an output pin, GPIO 26 in this example: the pin goes to 3.3 V.
4. The transistor on the relay module switches on, current flows through the relay coil, and the contact moves from NC to NO with an audible click.
5. The 12 V lamp, wired through COM and NO, lights up.
6. Writing `false` reverses every step.

Notice that steps 2–3 are a tiny scan cycle: read the network into memory, copy memory to the output, repeat. The same pattern as a PLC, just without the guarantees.

### A sketch for the ESP32 (not run in this repo)

The [modbus-esp8266](https://github.com/emelianov/modbus-esp8266) library by Alexander Emelianov supports Modbus TCP servers on ESP8266 and ESP32. This sketch is adapted from its `IP-server-Led` example, with the coil at address 0 instead of 100 so it matches the bottle line's coil 0, and a button as discrete input 0. It was **not compiled or run** while writing this lesson because no board was available; the function names (`server`, `addCoil`, `addIsts`, `Coil`, `Ists`, `task`) were checked against the library's `ModbusAPI.h`.

```cpp
#include <WiFi.h>
#include <ModbusIP_ESP8266.h>   // from the modbus-esp8266 library

const int RELAY_PIN  = 26;      // to the relay module's S pin
const int BUTTON_PIN = 27;      // push button to GND

ModbusIP mb;

void setup() {
  Serial.begin(115200);
  WiFi.begin("your_ssid", "your_password");
  while (WiFi.status() != WL_CONNECTED) { delay(500); Serial.print("."); }
  Serial.println(WiFi.localIP());          // the address your Go client connects to

  pinMode(RELAY_PIN, OUTPUT);
  pinMode(BUTTON_PIN, INPUT_PULLUP);

  mb.server();                             // Modbus TCP server, port 502
  mb.addCoil(0);                           // coil 0: conveyor / relay
  mb.addIsts(0);                           // discrete input 0: button
}

void loop() {
  mb.task();                                       // handle Modbus requests
  mb.Ists(0, digitalRead(BUTTON_PIN) == LOW);      // input  -> discrete input 0
  digitalWrite(RELAY_PIN, mb.Coil(0));             // coil 0 -> output pin
  delay(10);
}
```

Replace the Wi-Fi name and password with your own, and do not commit them to Git. With the board running, any Go client from lessons 02 and 04 can talk to it: connect to `tcp://<the IP address the sketch prints>:502`, then call `client.WriteCoil(0, true)` to switch the relay and `client.ReadDiscreteInput(0)` to read the button. The sketch defines no registers, so reading holding register 0 returns a Modbus exception instead of a value.

### Things that catch people out

- **3.3 V logic.** The ESP32 runs at 3.3 V. Never connect a 5 V signal to its pins. Many relay modules are built for 5 V; some switch reliably from a 3.3 V signal and some do not. Check the module, or choose one sold as 3.3 V compatible.
- **Active-low modules.** On some relay modules the relay turns ON when the signal pin is LOW. If your lamp is on when coil 0 is 0, invert the output in the sketch.
- **Separate supplies.** The relay contact side (12 V lamp) must not share wiring with the ESP32 except through the relay. The relay is the isolation.
- **Wi-Fi is not a fieldbus.** Wi-Fi drops packets and reconnects. Your lesson 04 reconnect logic will get real exercise here.

### Why factories do not (usually) do this

Factory PLCs are built and certified for 24 V I/O, electrical noise, temperature, vibration and years of continuous running. A hobby board is not. But ESP32-class devices are common in **IIoT** (industrial internet of things) retrofits: a small sensor box that measures something the old PLC cannot, and sends it over MQTT (lesson 06). Knowing how one works is useful even if you never put one in a cabinet.

## Hands-on lab

You will talk Modbus RTU from Go without any hardware. The trick: [`lab/rtu_device.py`](lab/rtu_device.py) is a pretend serial PLC (device ID 1, holding register 0 = 120) that speaks real RTU frames, but over a TCP socket instead of a serial cable. This is called **RTU over TCP**, and some serial-to-Ethernet converters work exactly like this. The Go client in [`lab/rtu_client/`](lab/rtu_client/) uses the `rtuovertcp://` scheme for the test, and you change it to `rtu:///dev/ttyUSB0` for a real board. Every frame the pretend PLC receives and sends is printed in hex, so you can compare them with the animation above.

### Step 1: start the pretend serial PLC

```bash
cd phase-2-plc/05-real-hardware-optional/lab
uv run --with pymodbus==3.16.2 python rtu_device.py
```

Expected output:

```
RTU device id 1 listening (RTU frames over TCP) on port 5020
```

### Step 2: read and write from Go

In a second terminal:

```bash
cd phase-2-plc/05-real-hardware-optional/lab/rtu_client
go run .
```

Expected output:

```
bottle count (holding register 0): 120
conveyor run (coil 0) after writing ON: true
```

### Step 3: look at the frames

Back in the first terminal, the pretend PLC printed every frame:

```
request 01 03 00 00 00 01 84 0a
reply   01 03 02 00 78 b8 66
request 01 05 00 00 ff 00 8c 3a
reply   01 05 00 00 ff 00 8c 3a
request 01 01 00 00 00 01 fd ca
reply   01 01 01 01 90 48
```

Line by line:

1. **Read holding register 0** (function `03`), and the reply with 2 bytes, `00 78` = 120. The same bytes as the animation.
2. **Write single coil 0 ON** (function `05`). ON is encoded as `FF 00`. The device answers by echoing the request, which is how Modbus confirms a single write.
3. **Read coil 0** (function `01`). The reply has 1 data byte, `01`: bit 0 is set, so coil 0 is ON.

The last two bytes of every line are the CRC. You never compute them yourself; the library does.

This lab was run with the port changed to 5032, because other simulators used 5020 on the same machine at that moment. Apart from the port, the commands and output are exactly as shown.

### Step 4: on real hardware (not run in this repo)

With an Outseal or another RTU device on `/dev/ttyUSB0`, stop `rtu_device.py` and run:

```bash
go run . -url rtu:///dev/ttyUSB0 -speed 9600 -id 1
```

using the speed and device ID from the device's documentation, and register addresses from its register map. If the read times out, check in this order: the device ID, the speed and parity, the A/B wires (swap them if unsure), and whether another program holds the port.

## Common mistakes

- **`permission denied` opening `/dev/ttyUSB0`.** Your user is not allowed to use serial ports. Add yourself to the `dialout` group and log in again.
- **`device or resource busy`.** Another program holds the port, often the vendor's programming software or a serial monitor. Close it.
- **Every RTU read times out.** Wrong device ID, wrong speed or parity, or A and B swapped on RS-485. A real RTU device that receives a frame with the wrong ID, or a broken CRC, stays silent, so all of these look the same: a timeout. (The pymodbus stand-in behaves differently: asked for device ID 2, it answered with an exception, `server device failure`, instead of staying silent.)
- **Two masters on one RS-485 line.** If the HMI and your backend both poll as masters, their frames collide. A line has one master.
- **The relay clicks but the lamp stays off.** The lamp is wired to NC instead of NO, or the 12 V supply is not connected through COM.
- **The relay is ON at power-up.** An active-low module with the pin starting LOW. Set the pin's state in `setup()` before anything else, or use a module with the opposite logic.

## Check your understanding

1. Your backend works with OpenPLC over Modbus TCP. What must change in the code to read an Outseal over Modbus RTU, and what stays the same?

   <details><summary>Answer</summary>Only the client configuration: the URL (`rtu:///dev/ttyUSB0`), serial speed, parity, stop bits, and the device ID. Reading registers, decoding, the status logic and the reconnect logic stay the same, because the Modbus data model is identical.</details>

2. In the request `01 03 00 00 00 01 84 0A`, what do the bytes mean?

   <details><summary>Answer</summary>`01` device ID 1, `03` function Read Holding Registers, `00 00` starting address 0, `00 01` quantity 1, `84 0A` the CRC.</details>

3. Why does a wrong device ID on RS-485 give a timeout and not an error message?

   <details><summary>Answer</summary>All devices hear every frame, and a device only answers frames addressed to its own ID. A frame for an ID that nobody has is simply ignored, so the master hears nothing and its timeout expires.</details>

4. In the ESP32 example, why is the 12 V lamp switched by a relay instead of by the ESP32 pin directly?

   <details><summary>Answer</summary>The ESP32 pin gives 3.3 V and a few milliamps. The relay lets that small signal switch a separate circuit at a higher voltage and current, and keeps the two circuits electrically isolated.</details>

5. Name two ways an ESP32 with a relay differs from an industrial PLC.

   <details><summary>Answer</summary>Any two of: no 24 V industrial I/O; no certification for noise, temperature and vibration; no built-in guaranteed scan cycle; not programmed in IEC 61131-3 languages; usually connected over Wi-Fi, which is less reliable than a wired fieldbus.</details>

## Further reading

- [Outseal official site](https://www.outseal.com/) — products, software download and tutorials, in Indonesian.
- [ESP-IDF Programming Guide for ESP32 (Espressif)](https://docs.espressif.com/projects/esp-idf/en/stable/esp32/) — the official ESP32 documentation.
- [Arduino core for ESP32 (Espressif)](https://docs.espressif.com/projects/arduino-esp32/en/latest/) — programming the ESP32 with the Arduino IDE.
- [modbus-esp8266 on GitHub](https://github.com/emelianov/modbus-esp8266) — the Modbus library used in the sketch, with examples for ESP32.
- [simonvetter/modbus on GitHub](https://github.com/simonvetter/modbus) — the Go client's RTU and RTU-over-TCP options.
- [RS-485 (Wikipedia)](https://en.wikipedia.org/wiki/RS-485) — wiring, termination and distances.
- [Relay (Wikipedia)](https://en.wikipedia.org/wiki/Relay) — how relays work, NO and NC contacts.

## Image credits

| File | Source | Author | Licence |
|---|---|---|---|
| `esp32-dev-board.jpg` | [ESP32 Dev Board.jpg](https://commons.wikimedia.org/wiki/File:ESP32_Dev_Board.jpg) | Edwiyanto | CC BY-SA 4.0 |
| `relay-module-1ch.jpg` | [SRD-05VDC-SL-C 5V one-channel relay module.jpg](https://commons.wikimedia.org/wiki/File:SRD-05VDC-SL-C_5V_one-channel_relay_module.jpg) | Suyash Dwivedi | CC BY-SA 4.0 |

`modbus-rtu-serial.gif` and `esp32-relay-modbus.gif` are generated by `p2_outseal_rtu.py` and `p2_esp32_relay.py` in [`tools/animations/`](../../tools/animations/) and are released with this repository.
