# 03 · PLC fundamentals

[← Previous: Modbus TCP](../../phase-1-data-and-protocols/02-modbus-tcp/) · [Curriculum](../../README.md) · [Next: PLC to software →](../04-plc-to-software/)

In lesson 02 you read a bottle counter out of a fake PLC. This lesson opens the PLC up and looks at the program that produces that counter. After it you can read a simple ladder program, explain why a PLC sometimes misses a very short signal, turn a raw analog number into degrees, and write the bottle line's start/stop, warning-horn and box-counting logic yourself. You will also run a small scan-cycle simulator in Python that behaves the way a real PLC does.

![A Panasonic FP-XH compact PLC mounted in a control cabinet, with numbered wires going into its input and output terminals and small green status LEDs on the front](images/plc-panasonic-fp-xh.jpg)

*A compact PLC in a real cabinet. The wires along the top are labelled X000, X002 and so on: those are inputs. The wires along the bottom go to outputs. The small green LEDs in the black window show, one LED per terminal, which inputs and outputs are ON right now.*

## What you will learn

- [Digital inputs and outputs](#digital-inputs-and-outputs)
- [Analog inputs and scaling](#analog-inputs-and-scaling)
- [The scan cycle](#the-scan-cycle)
- [Ladder logic](#ladder-logic)
- [Timers](#timers)
- [Counters](#counters)
- [The IEC 61131-3 languages](#the-iec-61131-3-languages)
- [OpenPLC Editor and Runtime](#openplc-editor-and-runtime)
- [Hands-on lab](#hands-on-lab)

## Before you start

- Finish [lesson 02](../../phase-1-data-and-protocols/02-modbus-tcp/). You should know what a coil, a discrete input, a holding register and an input register are.
- **Python 3.10 or newer** (tested with 3.12). The lab uses only the standard library, no packages.
- No PLC and no Docker. OpenPLC installation is described at the end of the lesson with the official steps, but it was **not run in this repo**; everything else runs on a plain Linux laptop.

A quick reminder of the running example. The bottle line has a light sensor that sees each bottle (discrete input 0), a conveyor motor that the PLC switches on and off (coil 0), a bottle counter (holding register 0, starting at 120) and a motor temperature (input register 0, stored as 452 meaning 45.2 °C). This lesson shows where each of those values comes from inside the PLC.

## Digital inputs and outputs

### What they are

A **PLC** (programmable logic controller) is a rugged computer that reads signals from the machine, runs a small program, and switches things on and off. It talks to the machine through **I/O** (inputs and outputs): screw terminals where wires from the field are connected. "The field" is everything outside the cabinet: sensors, buttons, motors, valves.

A **digital input** (DI) is a terminal that only cares whether a voltage is present or not. Present means ON (1, TRUE), absent means OFF (0, FALSE). Push buttons, limit switches and the bottle line's light sensor are digital inputs. In most factories the signal is 24 V DC: the sensor connects 24 V to the input terminal when it sees something.

A **digital output** (DO, DQ in Siemens documents, Y in Mitsubishi and Panasonic documents) is a terminal the PLC can switch on and off. It drives a lamp, a buzzer, a valve coil, or the coil of a **contactor** (a heavy-duty relay that switches a motor). The PLC almost never powers a motor directly; it switches a small current that switches a bigger one.

![A Mitsubishi FX2N-8EYR expansion module with a POWER LED and eight output LEDs labelled OUT 0 to 7](images/plc-output-module-fx2n-8eyr.jpg)

*An eight-point output module. Look at the grid labelled OUT 0–7: each LED lights when the PLC switches that output ON. When you debug a machine, these LEDs are the first thing you check: if the LED is on but the motor is not running, the problem is in the wiring or the motor, not in the program.*

Outputs come in two common types:

- **Relay outputs** contain a tiny relay per output. A relay is a switch that is closed by an electromagnet. It can switch AC or DC and is forgiving, but it is slow (milliseconds) and wears out after many operations.
- **Transistor outputs** switch DC electronically. They are fast and do not wear out, but they only work with DC loads.

![The inside of a Siemens LOGO! 8 small PLC: a processor board, a display, and an output board with four white relays and black screw terminals](images/siemens-logo8-plc.jpg)

*A small Siemens LOGO! 8 controller taken apart. The board on the right carries four white relays, one per output. When the program turns output Q1 ON, current flows through the first relay's coil and its contact closes, connecting the terminal to the load.*

### What happens when a bottle passes

1. A bottle breaks the light beam. The sensor switches its output and 24 V appears on input terminal 0.
2. Inside the PLC an **optocoupler** (a LED and a light sensor in one chip, used to keep field voltages away from the processor) passes the signal to the processor and the input LED for terminal 0 lights up.
3. At the start of the next program cycle the processor copies the state of every input into memory. The program now sees `bottle_sensor = TRUE`.
4. The program decides what to do, for example add 1 to the counter.
5. If the program sets an output, the processor switches that output terminal and its LED lights.

### The bottle line's I/O list

A machine's **I/O list** is a table of every terminal and what is connected to it. It is the first document an automation engineer writes. For our line, with the addresses OpenPLC uses (explained in the [OpenPLC section](#openplc-editor-and-runtime)):

| Terminal | Address | Connected to | Type |
|---|---|---|---|
| input 0 | `%IX0.0` | bottle light sensor | digital input |
| input 1 | `%IX0.1` | START push button (green) | digital input |
| input 2 | `%IX0.2` | STOP push button (red) | digital input |
| output 0 | `%QX0.0` | conveyor motor contactor | digital output |
| output 1 | `%QX0.1` | "box full" lamp | digital output |
| output 3 | `%QX0.3` | warning horn | digital output |
| analog input 0 | `%IW0` | motor temperature | analog input |

### Why factories do it this way

Discrete 24 V signals are simple, cheap and easy to troubleshoot with a multimeter and the LEDs. Every sensor maker supports them. A technician who has never seen your program can still stand in front of the cabinet, press START, and watch input 1 light up.

### The link to Modbus

When software reads a PLC over Modbus, digital inputs usually appear as **discrete inputs** (read-only bits) and digital outputs as **coils** (bits you can read and, if the program allows, write). That is exactly what lesson 02 used: the bottle sensor was discrete input 0, the conveyor was coil 0. Now you know these are real terminals with real wires.

**Web developer comparison.** Think of the inputs as a read-only request object and the outputs as a response object. The program reads the request and fills in the response. The difference is that a PLC does this for all terminals at once, hundreds of times per second, forever.

## Analog inputs and scaling

### What it is

Not every signal is ON or OFF. The bottle line's motor temperature can be any value, say 45.2 °C. Sensors like this send an **analog signal**: a current or voltage that changes smoothly with the measured value.

The most common analog signal in factories is **4–20 mA**: the sensor lets a current between 4 and 20 milliamps flow through the wire. The device that turns the physical measurement into this current is called a **transmitter**. A transmitter is **ranged** to a span of the measured value, for example 0–100 °C. Then 4 mA means 0 °C, 20 mA means 100 °C, and everything in between is a straight line. Another common signal is 0–10 V.

![A Siemens pressure transmitter with a turquoise cover and an LCD showing 0,005 bar; a metal plate below reads 0 BIS 10 bar](images/pressure-transmitter-siemens.jpg)

*A pressure transmitter. The plate says "0 BIS 10 bar" (German for 0 to 10 bar): that is its range. It shows the pressure on its own display and at the same time sends it to the PLC as a current, 4 mA for 0 bar and 20 mA for 10 bar.*

![A blue Rosemount temperature transmitter head screwed onto a long stainless-steel probe](images/temperature-transmitter-thermowell.jpg)

*A temperature transmitter. The long steel tube goes into the pipe or tank; the sensor sits at its tip. The blue head contains the electronics that turn the temperature into a 4–20 mA signal.*

### What happens, step by step

Follow the motor temperature from the motor to holding the number 452:

1. The motor is at 45.2 °C. The transmitter is ranged 0–100 °C.
2. It sends `4 + 16 × 45.2 / 100 = 11.23 mA` down the wire.
3. The PLC's **analog input card** measures the current and converts it to a whole number, called the **raw value** or **counts**. The range of counts depends on the manufacturer. On Siemens S7-1200 and S7-1500 analog inputs set to 4–20 mA, 4 mA reads as 0 and 20 mA reads as 27648. So 11.23 mA reads as about 12497.
4. The program **scales** the raw value back to a real unit: `°C = raw × 100 / 27648 = 45.2`.
5. Because Modbus registers hold whole numbers, the PLC stores it multiplied by ten: 452. Your Go client in lesson 02 divided by ten to get 45.2 again.

![Animation: the temperature at the motor changes; the boxes show the current in mA, the raw count from 0 to 27648, the scaled value in degrees and the register value times ten; a point moves along the straight line from 4 mA to 20 mA; at the end the wire breaks, the current is 0 mA and the raw value becomes 32767](images/analog-scaling.gif)

*Watch the four numbers move together. They are the same temperature in four different units. At the end the wire breaks: the current drops to 0 mA, which is impossible for a working 4–20 mA sensor, so the program can raise a "sensor fault" instead of showing a wrong temperature.*

The scaling formula in general form, the one every PLC library implements in some way:

```
value = low + (raw - raw_min) × (high - low) / (raw_max - raw_min)
```

For our sensor: `low = 0`, `high = 100`, `raw_min = 0`, `raw_max = 27648`.

Some modules do the scaling for you. A Siemens SM 1231 RTD or thermocouple module, set to measure temperature, reports the value directly in tenths of a degree: 25.3 °C arrives as 253. That is the same "× 10" convention our bottle line uses, which is why the temperature register of the simulator holds 452 rather than a raw count.

### Why 4 mA and not 0 mA?

The 4 mA at the bottom of the range is called a **live zero**. If the measured value is at its minimum, there is still 4 mA flowing. So 0 mA cannot be a measurement: it means the wire is broken or the transmitter has no power. A 0–10 V signal cannot tell "0 °C" from "cable cut".

Many transmitters also follow **NAMUR NE 43**, a recommendation from the German process industry: a working transmitter stays between 3.8 and 20.5 mA, and it signals its own failure by driving the current below 3.6 mA or above 21 mA. A PLC program can check these limits.

What the Siemens S7-1200 reports outside the normal range, from its manual:

| Current on a 4–20 mA input | Raw value | Meaning |
|---|---|---|
| 4 mA | 0 | bottom of the range |
| 20 mA | 27648 | top of the range |
| 20 mA to 22.81 mA | 27649 to 32511 | overshoot, still a number |
| above 22.81 mA | 32767 | overflow |
| 1.185 mA to 4 mA | -4864 to -1 | undershoot, below the live zero |
| below 1.185 mA | 32767 | wire break |

Other brands use other raw ranges (0–4095, 0–32000, 0–65535 and so on). Always look up the card's manual before you write the formula.

### Why factories do it this way

A current is the same at every point of a loop, so a long cable with some resistance does not change the reading the way it would change a voltage. Two wires carry both the power for the transmitter and the signal. And the live zero gives free wire-break detection. These three properties are why 4–20 mA is still the default signal for process measurements.

**Web developer comparison.** The raw count is like a value stored in cents: `1999` in the database means 19.99 in the UI. You always need to know the unit and the scale before you display it. Getting it wrong does not crash anything; it just shows wrong numbers, which is worse.

## The scan cycle

### What it is

A PLC program does not wait for events the way a Node.js server does. It runs in a loop that never stops. One pass through the loop is called a **scan** (or scan cycle), and each scan has three steps:

1. **Read inputs.** Copy the state of every input terminal into a memory area called the **input image**.
2. **Run logic.** Execute the program from top to bottom. The program reads only the input image, never the live terminals, and writes its results into the **output image**.
3. **Write outputs.** Copy the output image to the output terminals.

Then it starts again. Many PLCs run the loop as fast as they can (a few milliseconds per scan); others, including OpenPLC, run it at a fixed interval called the **task interval** or **cycle time**. The blank program that ships with the OpenPLC v3 Runtime uses `INTERVAL := T#50ms`, so 20 scans per second.

![Animation of the scan cycle: three boxes, Read inputs, Run logic and Write outputs, light up in turn; below, a timeline with a blue dot every 50 ms; a long sensor pulse is caught by the 150 ms scan and the count goes from 120 to 121; a short 20 ms pulse between the 250 and 300 ms scans is marked missed](images/scan-cycle.gif)

*Each blue dot is one scan. The input image (the LED in the panel) only changes when a scan reads the inputs. The first pulse lasts long enough to be caught. The second one starts and ends between two scans, so the program never sees it.*

### What happens, step by step

Take one scan at t = 150 ms while a bottle is in the beam:

1. Read inputs: the input image now says `bottle_sensor = TRUE`. Until the next scan, nothing that happens on the wire will change this.
2. Run logic: the counting rung sees `bottle_sensor` is TRUE and was FALSE in the previous scan. It adds 1 to `bottle_count`: 120 becomes 121.
3. Write outputs: nothing changed for the outputs in this scan.
4. The PLC waits until t = 200 ms and starts the next scan.

### Two consequences you will meet as a software developer

**Short signals can be missed.** A pulse shorter than one scan can appear and disappear between two reads. The lab below shows a 20 ms glitch on the bottle sensor that the program never counts. In a real machine, fast signals (encoder pulses, very fast parts) go to special **high-speed counter** inputs that count in hardware, independent of the scan.

**Your writes take effect on a later scan.** When your backend writes a coil over Modbus, the value lands in the PLC's memory. The program only acts on it the next time it runs, and the output terminal only changes at the end of that scan. And if the program itself writes that same output every scan, your value is simply overwritten. Lesson 04 comes back to this.

### Why factories do it this way

Reading all inputs at once gives the program a consistent snapshot: one input cannot change halfway through the program and confuse two rungs that look at it. The fixed loop also makes timing predictable. A machine builder can say "the PLC reacts to a stop button within two scans" and prove it, which matters for machines that can hurt people.

**Web developer comparison.** It looks like this:

```js
setInterval(() => {
  const inputs = readAllInputs()      // 1. snapshot
  const outputs = runProgram(inputs)  // 2. pure-ish function of the snapshot
  writeAllOutputs(outputs)            // 3. apply
}, 50)
```

It is closer to a game loop or React rendering (state in, view out, every frame) than to an event-driven web server.

## Ladder logic

### What it is

**Ladder logic** (LD, Ladder Diagram) is the most widely used PLC programming language. It looks like the electrical drawings of relay control panels, which is what PLCs replaced in the late 1960s:

- Two vertical lines on the left and right are the **power rails**. Think of the left rail as "power" and the right one as "ground".
- Horizontal lines between them are **rungs**, like the rungs of a ladder.
- On each rung, **contacts** on the left are conditions and a **coil** on the right is the result.

The symbols you need first:

| Symbol | Name | Passes "power" when |
|---|---|---|
| `─┤ ├─` | normally open (NO) contact | the variable is TRUE |
| `─┤/├─` | normally closed (NC) contact | the variable is FALSE |
| `─( )─` | coil | (output) the coil variable becomes TRUE when power reaches it, FALSE otherwise |

Contacts in series mean AND. Contacts in parallel (a branch) mean OR.

![Screenshot of a ladder editor: rungs with contacts named DIN1, DIN3 and DIN6, a coil named RELAY7, and function blocks; the bottom panel says the compilation succeeded](images/ladder-editor-screen.png)

*A ladder program in a real editor (Slicetex Ladder Designer, Spanish interface). Look at the rung labelled N002: contacts DIN3 and DIN6 sit on parallel branches and both lead to the coil RELAY7. That rung means `RELAY7 := DIN3 OR DIN6`. Larger blocks with inputs on the left and outputs on the right are function blocks, such as timers.*

### The start/stop seal-in rung

The conveyor needs a START button and a STOP button. Both are **momentary**: they are only pressed while your finger is on them. The motor must keep running after you release START. The standard rung for this is called a **seal-in** (or latch, or self-holding) circuit:

```
   L+                                                      0V
   │     START        STOP                   CONVEYOR      │
   ├─────┤ ├────┬─────┤/├──────────────────────( )─────────┤
   │            │                                          │
   │  CONVEYOR  │                                          │
   ├─────┤ ├────┘                                          │
   │                                                       │
```

Read it left to right: `CONVEYOR := (START OR CONVEYOR) AND NOT STOP`.

![Animation of the seal-in rung: START closes and power flows to the CONVEYOR coil; the coil's own contact on the branch below closes; START is released but power still flows through the branch; STOP opens and the coil drops out](images/ladder-seal-in.gif)

*Green lines and moving dots show where "power" flows. Watch the branch below: once the coil is ON, its own contact keeps the rung powered after START is released. That is the seal. STOP breaks the rung, the coil turns OFF, and on the next scan the seal contact opens too.*

### What happens, step by step

1. Idle: START is open, the CONVEYOR contact on the branch is open (the conveyor is off). No path from left to right. Coil OFF.
2. The operator presses START. The top path is complete through START and the closed STOP contact. Coil ON. The motor starts.
3. On the next scan the CONVEYOR contact on the branch is closed, because the coil is now ON.
4. The operator releases START. The top contact opens, but power still reaches the coil through the branch. The motor keeps running.
5. The operator presses STOP. The NC contact opens, the coil turns OFF, and on the next scan the branch contact opens too. Releasing STOP does not restart the motor.

### Why factories do it this way

Ladder was designed so that the electricians who maintained relay panels could maintain PLCs without becoming programmers. Today it is still the language a maintenance technician opens at 3 a.m. when the line stops: the editor shows live power flow on the rungs, exactly like the animation, so they can see which contact is blocking the motor.

The seal-in has a safety property too. After a power cut the coil is OFF and nothing holds it in, so the machine does not restart by itself when the power returns. Someone has to press START.

In real machines the STOP button is usually wired with a normally closed contact, so the input is ON when the button is *not* pressed and a broken wire looks like a pressed STOP. The program then uses a normally open contact on that input. In this lesson the STOP input is TRUE while pressed, which keeps the logic easier to follow.

## Timers

### What it is

A **timer** is a function block that measures how long a condition has been true or false. IEC 61131-3 defines three standard timers. Two of them cover most needs:

- **TON** (timer on-delay): the output turns ON only after the input has been ON for a preset time.
- **TOF** (timer off-delay): the output turns ON at once with the input, but stays ON for a preset time after the input turns OFF.

The third, **TP** (pulse), gives a fixed-length pulse. A timer has two inputs and two outputs:

| Pin | Type | Meaning |
|---|---|---|
| `IN` | BOOL | the condition being timed |
| `PT` | TIME | preset time, for example `T#3s` |
| `Q` | BOOL | the timer's output |
| `ET` | TIME | elapsed time so far |

The exact rules for TON, as given in the standard library documentation: if `IN` is FALSE, `Q` is FALSE and `ET` is 0. When `IN` becomes TRUE, `ET` counts up until it equals `PT` and then stays there. `Q` is TRUE when `IN` is TRUE and `ET` equals `PT`. TOF mirrors this: while `IN` is TRUE, `Q` is TRUE and `ET` is 0; when `IN` becomes FALSE, `ET` counts up, and `Q` becomes FALSE when `ET` reaches `PT`.

![Animation of a timing diagram with PT = 3 s: the same IN signal drives a TON and a TOF; for TON, a short 1.5 s pulse does nothing and a long pulse turns Q on 3 s after IN; for TOF, Q turns on with IN and stays on until 3 s after IN turns off](images/ton-tof-timing.gif)

*Same input, two timers. The amber line is ET climbing towards 3 s. TON ignores the first, short pulse completely: ET resets as soon as IN drops. TOF bridges the gap between the two pulses and only turns off 3 s after the last one.*

### Two timers on the bottle line

**TON: warning horn before the conveyor starts.** A moving conveyor can catch a hand. Many machines sound a horn for a few seconds before they move. With a TON the logic is:

```
run_request := (start OR run_request) AND NOT stop     (seal-in, as before)
warn_timer(IN := run_request, PT := T#3s)
conveyor := warn_timer.Q                               (moves after 3 s)
horn     := run_request AND NOT warn_timer.Q           (sounds during those 3 s)
```

Step by step: START is pressed, `run_request` seals in, the timer starts. For 3 s `Q` is FALSE, so the horn sounds and the conveyor stands still. At 3 s `Q` turns TRUE: the horn stops and the conveyor starts. STOP drops `run_request`, which resets the timer and stops the conveyor at once.

**TOF: let the belt run empty.** Suppose the conveyor should keep running for 3 s after the last bottle passes, so the last bottle reaches the next machine. Feed the "bottle seen" signal into a TOF and drive the conveyor with its `Q`.

### Why factories do it this way

Timers are how a PLC handles anything that should happen "after a while": filtering a bouncing switch, waiting for a valve to open, alarming only when a temperature stays too high for 10 s instead of on a single spike. Because the timer is evaluated every scan, its resolution is one scan: with a 50 ms task, a 3 s timer can finish up to about 50 ms late. That is fine for horns and conveyors, and it is why precise timing uses hardware.

**Web developer comparison.** A TON is a debounce: like a search box that only fires the request when the user has stopped typing for 300 ms, except the condition must stay TRUE rather than stay quiet. A TOF is like keeping a "user is typing…" indicator visible for a few seconds after the last keystroke.

## Counters

### What it is

A **counter** is a function block that counts events. The up counter **CTU** has these pins:

| Pin | Type | Meaning |
|---|---|---|
| `CU` | BOOL | count up: each rising edge adds 1 |
| `R` | BOOL | reset: sets the count back to 0 |
| `PV` | INT | preset value, the target |
| `Q` | BOOL | TRUE when the count is greater than or equal to `PV` |
| `CV` | INT | current value, the count |

A **rising edge** is the moment a signal goes from FALSE to TRUE. Counting edges, not levels, is the whole point: a bottle that stays in the beam for 10 scans must still count as one bottle. In OpenPLC's standard library the CTU stops counting at `PV`; it does not keep going past the target.

IEC 61131-3 also defines **CTD** (count down) and **CTUD** (up and down).

### The bottle line: 24 bottles per box

The filled bottles go into boxes of 24. A CTU counts them:

```
box_counter(CU := bottle_sensor AND conveyor, R := box_full, PV := 24)
box_full := box_counter.Q
```

![Animation: bottles move along a conveyor under a light sensor; each one makes the CTU block's CV go up by one and fills one slot of a 24-slot box; the total bottle count in holding register 0 goes from 121 to 144; at 24 the box full lamp lights, then CV resets to 0](images/counter-box-of-24.gif)

*Two numbers go up with every bottle: CV, the bottles in the current box, and holding register 0, the total for the shift. At CV = 24, Q turns ON (the box is full). Q is wired back to R, so on the next scan CV returns to 0 while the total keeps counting.*

### What happens, step by step

1. Each bottle breaks the beam. For one scan, `bottle_sensor` goes FALSE → TRUE. The counter sees a rising edge on `CU` and adds 1 to `CV`.
2. While the bottle stays in the beam, `CU` stays TRUE. No new edge, no new count.
3. When `CV` reaches 24, `Q` turns TRUE. The `box_full` output lights a lamp, or tells a robot to close the box.
4. On the next scan, `R` reads `box_full`, which is TRUE, so `CV` goes back to 0 and `Q` goes FALSE.

Notice the trick in step 4: `box_full` is used as an input on the same rung before it is written. Within one scan, the program reads the value from the previous scan. That is how the reset happens one scan after the box is full.

### Why this matters for your backend

The counter is the bridge between PLC logic and production data. The total count that your dashboard shows is a counter in the PLC, exposed as a holding register. Your backend should read that counter, never try to count bottles itself by polling the sensor. The PLC sees every scan; your backend sees one sample per second. Lesson 02 showed the aliasing problem, and [lesson 04](../04-plc-to-software/) shows the same idea with a one-scan pulse.

**Web developer comparison.** A CTU with a reset is like `INCR` on a Redis key plus a check `if value >= 24 then DEL`. The PLC version runs inside the device that sees the events, so no event is lost to the network.

## The IEC 61131-3 languages

### What it is

**IEC 61131-3** is the international standard for PLC programming languages. It defines the languages, the data types (`BOOL`, `INT`, `REAL`, `TIME`…), the standard function blocks (the TON and CTU above) and how programs are organised into tasks. Most PLC brands follow it, at least in part, so what you learn on one brand carries over.

The current edition is IEC 61131-3:2025 (fourth edition, published in 2025). Its abstract lists these languages:

- **LD, Ladder Diagram**: contacts and coils, as above.
- **FBD, Function Block Diagram**: boxes (AND, OR, timers, PID controllers) connected by wires. Popular in process plants.
- **ST, Structured Text**: a text language that looks like Pascal. The one that will feel most familiar to you.
- **SFC, Sequential Function Chart**: steps and transitions for processes that go through stages. It is used to organise a program, with the actions inside each step written in one of the other languages.

A fifth language, **IL (Instruction List)**, looked like assembly. It was marked deprecated in the third edition (2013) and is not among the languages in the 2025 edition. You may still meet it in old programs.

![The same start/stop logic drawn four ways: as a ladder rung, as an OR block feeding an AND block with an inverted stop input, as one line of Structured Text, and as a chain of steps Idle, Horn and Run](images/iec-61131-3-languages.png)

*One piece of logic, four notations. LD and FBD are graphical, ST is text, SFC describes the order of steps rather than a formula.*

### The bottle line in Structured Text

This is the whole lesson's logic as an OpenPLC Structured Text program. **Not run in this repo** (it needs OpenPLC); the Python lab below runs the same logic.

```iecst
PROGRAM bottle_line
  VAR
    bottle_sensor AT %IX0.0 : BOOL;
    start_button  AT %IX0.1 : BOOL;
    stop_button   AT %IX0.2 : BOOL;
    conveyor      AT %QX0.0 : BOOL;
    box_full      AT %QX0.1 : BOOL;
    horn          AT %QX0.3 : BOOL;
    bottle_count  AT %QW0   : UINT;
  END_VAR
  VAR
    run_request : BOOL;
    warn_timer  : TON;
    box_counter : CTU;
    bottle_edge : R_TRIG;
  END_VAR

  (* seal-in *)
  run_request := (start_button OR run_request) AND NOT stop_button;

  (* 3 s warning horn, then the conveyor runs *)
  warn_timer(IN := run_request, PT := T#3s);
  conveyor := warn_timer.Q;
  horn := run_request AND NOT warn_timer.Q;

  (* 24 bottles per box *)
  box_counter(CU := bottle_sensor AND conveyor, R := box_full, PV := 24);
  box_full := box_counter.Q;

  (* total bottles, exposed to Modbus as holding register 0 *)
  bottle_edge(CLK := bottle_sensor AND conveyor);
  IF bottle_edge.Q THEN
    bottle_count := bottle_count + 1;
  END_IF;
END_PROGRAM
```

The `AT %IX0.0` part ties a variable to a fixed I/O address. Those addresses are what Modbus clients see, as lesson 04 shows. `R_TRIG` is the standard rising-edge detector: its `Q` is TRUE for exactly one scan when `CLK` goes from FALSE to TRUE.

### Why several languages?

Different people maintain different parts of a plant. Electricians read ladder. Process engineers think in FBD blocks. Programmers prefer ST for maths, string handling and loops. SFC makes a batch process with 12 stages readable. A single project can mix them: an SFC for the sequence, ladder for interlocks, ST for calculations.

**Web developer comparison.** It is like a project that has SQL for queries, a visual workflow tool for business rules, and TypeScript for the rest. Each is the clearest notation for its job.

## OpenPLC Editor and Runtime

### What it is

**OpenPLC** is an open-source PLC. It has two parts:

- The **Editor** is a desktop application where you write the program in any IEC 61131-3 language and assign variables to I/O addresses.
- The **Runtime** runs the program like a real PLC: it executes the scan cycle, reads and drives I/O, and offers a **Modbus TCP server** so other software can read and write its variables.

The Runtime can run on a normal Linux PC or a Raspberry Pi, with real I/O boards or with no I/O at all for practice. That last part is what makes it useful here: your laptop becomes a PLC that your Go backend can talk to.

![Diagram: the OpenPLC Editor on your laptop uploads the program to the OpenPLC Runtime, which runs the scan cycle, talks to sensors and motors, and serves Modbus TCP on port 502 to the Go backend and to an HMI](images/openplc-editor-runtime.png)

*Your backend never talks to the Editor. The Editor is for writing the program; the Runtime runs it and answers Modbus requests, exactly like the pymodbus simulator from lesson 02, except the values are produced by a real PLC program.*

### Versions: v3 and v4

Two generations exist, and tutorials online mix them up:

- **OpenPLC Runtime v3** ([`thiagoralves/OpenPLC_v3`](https://github.com/thiagoralves/OpenPLC_v3)) has a web interface on port 8080 where you upload a program, start and stop the PLC, and enable the Modbus server. Its README now says the project has reached end of life and has been replaced by Runtime v4. Most older tutorials and videos use v3.
- **OpenPLC Runtime v4** ([`Autonomy-Logic/openplc-runtime`](https://github.com/Autonomy-Logic/openplc-runtime)) is headless: it has no web page. It listens on port 8443 for the **OpenPLC Editor v4** desktop app, which uploads, starts and stops the program. The Modbus TCP server is configured in the Editor; its default port is 502.

Both versions map variables to Modbus addresses the same way by default, so the Go code in lesson 04 works with either.

### Installing OpenPLC (not run in this repo)

These steps are copied from the official READMEs. They were **not run** while writing this lesson, because the test machine has no Docker and OpenPLC needs root access to install.

**Editor v4.** Download the Linux AppImage from the [OpenPLC Editor releases page](https://github.com/Autonomy-Logic/openplc-editor/releases) (at the time of writing the latest release is v4.4.0, file `OpenPLC.Editor-4.4.0.AppImage`), then:

```bash
chmod +x OpenPLC.Editor-4.4.0.AppImage
./OpenPLC.Editor-4.4.0.AppImage
```

**Runtime v4, with Docker** (the README calls this the recommended way):

```bash
docker pull ghcr.io/autonomy-logic/openplc-runtime:latest

docker run -d \
  --name openplc-runtime \
  -p 8443:8443 \
  --cap-add=SYS_NICE \
  --cap-add=SYS_RESOURCE \
  -v openplc-runtime-data:/var/run/runtime \
  ghcr.io/autonomy-logic/openplc-runtime:latest
```

The README's command only publishes port 8443. To reach the Modbus server from outside the container you will most likely also need to publish the Modbus port you configure in the Editor (default 502), for example `-p 502:502`; this was not verified here.

**Runtime v4, without Docker** (native build from source):

```bash
git clone https://github.com/Autonomy-Logic/openplc-runtime.git
cd openplc-runtime
git checkout development
sudo ./install.sh --native
sudo ./start_openplc.sh
```

Then open the Editor, add the Runtime as a target (its IP address, port 8443), log in, upload the program, enable the Modbus server, and start the PLC.

### What happens when it runs

1. You write `bottle_line` in the Editor and assign `%IX0.0`, `%QX0.0`, `%QW0` and so on.
2. The Editor compiles the program and uploads it. The Runtime builds it into native code and loads it.
3. You press start. The Runtime begins the scan cycle at the task interval you configured.
4. Each scan it reads inputs (from real I/O, or nothing), runs `bottle_line`, writes outputs, and copies the located variables into the Modbus tables.
5. Your Go client connects to port 502 and reads holding register 0. It gets `bottle_count`.

### Why use OpenPLC to learn

A real PLC from Siemens, Rockwell or Mitsubishi needs the vendor's licensed software (often Windows only) and the hardware. OpenPLC is free, runs on Linux, follows IEC 61131-3, and speaks the same Modbus TCP your backend already speaks. What you learn about scans, timers, counters and register maps transfers directly to the commercial brands.

## Hands-on lab

You will run a scan-cycle simulator: a Python program that behaves like a PLC running the bottle line program, in simulated time so the output is the same on every machine. It implements the seal-in rung, the TON warning horn, the CTU box counter and the total bottle count, with a real input image and output image.

### Step 1: look at the program

Open [`lab/scan_cycle.py`](lab/scan_cycle.py). The important parts:

- `field_inputs(t)` describes what the wires are doing at time `t`: START pressed at 0.2 s, a bottle every 250 ms from 3.3 s to 9.8 s (26 bottles), a 20 ms glitch at 10.515 s, STOP pressed at 12 s.
- `TON` and `CTU` are small classes that follow the IEC rules described above.
- `run_logic()` holds the four rungs. It reads only `inputs` (the input image) and writes only `outputs` and `memory`.
- The main loop advances time in 5 ms steps but only runs a scan every 50 ms: read inputs, run logic, write outputs.

### Step 2: run it

```bash
cd phase-2-plc/03-plc-fundamentals/lab
python3 scan_cycle.py
```

Expected output (this is the real output from writing the lesson; it is the same on every run):

```
t= 0.200s  input  start pressed
t= 0.200s  output horn      -> ON
t= 3.200s  output horn      -> OFF
t= 3.200s  output conveyor  -> ON
t= 9.050s  output box_full  -> ON   (box counter CV = 24)
t= 9.100s  output box_full  -> OFF
t=10.515s  field: 20 ms glitch on the bottle sensor (no scan is reading right now)
t=12.000s  input  stop pressed
t=12.000s  output conveyor  -> OFF

270 scans in 13.5 s of simulated time
bottle_count (holding register 0) = 146
bottles in the current box (CTU CV) = 2
the 20 ms glitch was NOT seen: it started and ended between two scans
```

### Step 3: read the output

- **0.2 s → 3.2 s.** START seals in `run_request`. The horn sounds for exactly 3 s (the TON), then the conveyor starts.
- **9.05 s.** The 24th bottle: `box_full` turns ON. One scan later (9.10 s) the counter resets itself through `R`.
- **10.515 s.** The glitch happens between the 10.50 s and 10.55 s scans. No scan sees it: the count stays at 120 + 26 = 146.
- **12 s.** STOP drops `run_request`, the timer resets, the conveyor stops in the same scan.

### Step 4: experiment

Change one thing at a time and predict the result before you run it:

1. Set `SCAN_MS = 10`. Is the glitch seen now?
2. Change `TON(3_000)` to `TON(5_000)`. When does the conveyor start, and how many bottles are counted?
3. Move the STOP press to `5_000 <= t < 5_300`. What is left in the box counter?

<details><summary>What we got when we tried it</summary>

1. With a 10 ms scan there are 1350 scans, one of them lands inside the glitch: `the 20 ms glitch was seen by a scan` and `bottle_count = 147`. The PLC now counts a glitch as a bottle, which is its own problem: real programs filter inputs for this reason.
2. `output conveyor -> ON` at 5.200 s and `bottle_count = 138`. The bottles that passed before 5.2 s were not counted, because the counting rungs require `conveyor`.
3. `bottle_count = 127` and `CV = 7`. The counter keeps its value after STOP. Whether a half-full box should be kept or reset is a decision the machine builder has to make.

</details>

## Common mistakes

- **Counting levels instead of edges.** `IF bottle_sensor THEN count := count + 1` adds 1 on every scan while the bottle is in the beam, so one bottle becomes 3, 5 or 10. Use a counter block or `R_TRIG`.
- **Using the same output coil on two rungs.** The last rung wins, every scan, and the first rung appears to do nothing. Combine the conditions into one rung.
- **Expecting a pulse shorter than the scan to be seen.** Either make the signal longer in hardware, use a high-speed input, or lower the task interval.
- **Scaling with the wrong raw range.** Using 32767 or 65535 instead of 27648 on a Siemens card gives readings that are a few per cent off. Nothing fails; the numbers are just wrong. Check the card's manual.
- **Treating 0 mA as zero.** On a 4–20 mA input, raw 0 means 4 mA, a real 0 °C. A negative raw value (S7-1200: -1 to -4864, that is 1.185 to 4 mA) means the current is below the live zero, which is a transmitter or wiring fault (NAMUR NE 43: below 3.6 mA). A raw value of 32767 below 1.185 mA means a broken wire. None of these is 0 °C.
- **Old OpenPLC tutorials do not match your screen.** Tutorials that open `http://localhost:8080` are for Runtime v3. Runtime v4 has no web page; you control it from the Editor.

## Check your understanding

1. A sensor sends a 10 ms pulse. The PLC task interval is 50 ms. Will the program always see the pulse? Explain using the three steps of the scan.

   <details><summary>Answer</summary>No. Inputs are copied into the input image only at the start of each scan, every 50 ms. A 10 ms pulse that starts after one read and ends before the next one is never copied, so the logic never sees it. It is only seen if a read happens to fall inside the pulse.</details>

2. A 4–20 mA level transmitter is ranged 0–5 m. The S7-1200 card reports a raw value of 13824. What is the level? And what does a raw value of 32767 tell you?

   <details><summary>Answer</summary>13824 is half of 27648, so the current is 12 mA and the level is 2.5 m. 32767 means overflow or wire break: do not show it as a level, raise a sensor fault.</details>

3. In the seal-in rung, why does the motor keep running after START is released, and why does it not restart by itself after a power cut?

   <details><summary>Answer</summary>While running, the coil's own contact on the parallel branch is closed, so the rung stays powered without START. After a power cut the coil is OFF, so its branch contact is open, and nothing powers the rung until someone presses START again.</details>

4. You need an alarm that turns on only if the motor temperature has been above 80 °C for 10 continuous seconds. Which timer do you use and what goes into `IN` and `PT`?

   <details><summary>Answer</summary>A TON with `IN := temperature > 80.0` and `PT := T#10s`. Its `Q` is the alarm. If the temperature drops below 80 °C even briefly, `IN` goes FALSE and the timer resets.</details>

5. Why should your backend read the PLC's bottle counter instead of counting bottles from the sensor itself?

   <details><summary>Answer</summary>The PLC evaluates the sensor every scan (every 50 ms or faster) and counts each rising edge. The backend polls perhaps once per second over a network, so it sees only samples and misses or double-counts pulses. The counter in the PLC is the reliable record; the backend just reads it.</details>

## Further reading

- [OpenPLC Runtime v4 on GitHub](https://github.com/Autonomy-Logic/openplc-runtime) — installation, architecture and the REST API the Editor uses.
- [OpenPLC Editor releases](https://github.com/Autonomy-Logic/openplc-editor/releases) — download the Editor for Linux, Windows or macOS.
- [Autonomy Edge documentation](https://edge.autonomylogic.com/docs) — the current official OpenPLC documentation, including the Modbus server pages.
- [OpenPLC Runtime v3 on GitHub](https://github.com/thiagoralves/OpenPLC_v3) — the older, end-of-life runtime that most tutorials use.
- [IEC 61131-3:2025 in the IEC webstore](https://webstore.iec.ch/en/publication/68533) — the abstract of the standard and its list of languages.
- [TON](https://help.plc.abb.com/TON.html), [TOF](https://help.plc.abb.com/TOF.html) and [CTU](https://help.plc.abb.com/CTU.html) in ABB's PLC help — precise behaviour of the standard function blocks.
- [Measurement ranges of the analog inputs for current, S7-1200 manual](https://docs.tia.siemens.cloud/r/simatic_s7_1200_manual_collection_enus_20/technical-specifications/analog-signal-modules-sms/measurement-ranges-of-the-analog-inputs-for-current-sb-and-sm) — the 0–27648 range, overflow and wire-break values.
- [Ladder logic (Wikipedia)](https://en.wikipedia.org/wiki/Ladder_logic) and [IEC 61131-3 (Wikipedia)](https://en.wikipedia.org/wiki/IEC_61131-3) — background and history.
- [Current loop (Wikipedia)](https://en.wikipedia.org/wiki/Current_loop) — why 4–20 mA works the way it does.
- [Ladder logic tutorial (PLC Academy)](https://www.plcacademy.com/ladder-logic-tutorial/) — more ladder examples with pictures.

## Image credits

| File | Source | Author | Licence |
|---|---|---|---|
| `plc-panasonic-fp-xh.jpg` | [PLC Panasonic FP-XH C30T.jpg](https://commons.wikimedia.org/wiki/File:PLC_Panasonic_FP-XH_C30T.jpg) | Angga Panca Alam Anugrah | CC BY-SA 4.0 |
| `plc-output-module-fx2n-8eyr.jpg` | [PLC Digital Input Output Module.jpg](https://commons.wikimedia.org/wiki/File:PLC_Digital_Input_Output_Module.jpg) | Raihan | CC BY-SA 4.0 |
| `siemens-logo8-plc.jpg` | [Siemens sps logo 8 12-24 RCE-02.jpg](https://commons.wikimedia.org/wiki/File:Siemens_sps_logo_8_12-24_RCE-02.jpg) | MakeMagazinDE | CC BY-SA 4.0 |
| `pressure-transmitter-siemens.jpg` | [Pressure transmitter SIEMENS.jpg](https://commons.wikimedia.org/wiki/File:Pressure_transmitter_SIEMENS.jpg) | ZianMan | CC BY-SA 4.0 |
| `temperature-transmitter-thermowell.jpg` | [Temperature transmitter and thermowell.jpg](https://commons.wikimedia.org/wiki/File:Temperature_transmitter_and_thermowell.jpg) | Bitjungle | CC BY-SA 4.0 |
| `ladder-editor-screen.png` | [StxLadder-v1.4.9.png](https://commons.wikimedia.org/wiki/File:StxLadder-v1.4.9.png) | DoNothing | CC BY-SA 4.0 |

All other images (`scan-cycle.gif`, `ladder-seal-in.gif`, `ton-tof-timing.gif`, `counter-box-of-24.gif`, `analog-scaling.gif`, `iec-61131-3-languages.png`, `openplc-editor-runtime.png`) are generated by the scripts `p2_scan_cycle.py`, `p2_ladder_rung.py`, `p2_timers.py`, `p2_counter.py`, `p2_analog_scaling.py`, `p2_iec_languages.py` and `p2_openplc_parts.py` in [`tools/animations/`](../../tools/animations/) and are released with this repository.
