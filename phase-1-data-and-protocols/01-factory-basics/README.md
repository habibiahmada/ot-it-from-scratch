# 01 · Factory basics

[Curriculum](../../README.md) · [Next: Modbus TCP →](../02-modbus-tcp/)

Before you can read data from a machine you need to know what is inside it. This lesson walks through one production line from the bottom up: the sensors that notice things, the actuators that move things, the PLC that decides what happens, and the software layers above it that turn all of that into reports. By the end you can look at a factory line and say where every number on a dashboard comes from.

![A bottle filling machine with bottles moving on a conveyor underneath](images/bottle-filling-line.jpg)

*A real bottle filling line. Empty bottles ride on the conveyor at the bottom, the round filler on top fills them. This lesson, and the rest of the repo, uses a line like this as its running example.*

## What you will learn

- [The running example: a bottle filling line](#the-running-example-a-bottle-filling-line)
- [Sensors: how a machine notices things](#sensors-how-a-machine-notices-things)
- [Actuators: how a machine moves things](#actuators-how-a-machine-moves-things)
- [Digital and analog signals](#digital-and-analog-signals)
- [The PLC, the machine's brain](#the-plc-the-machines-brain)
- [The scan cycle](#the-scan-cycle)
- [The automation pyramid](#the-automation-pyramid)
- [OT and IT](#ot-and-it)

## Before you start

Nothing to install. This lesson is reading only. The hands-on work starts in [lesson 02](../02-modbus-tcp/).

## The running example: a bottle filling line

Every lesson in this repo uses the same small line, so you never have to learn a new example:

1. A **conveyor** (a moving belt driven by an electric motor) carries empty bottles.
2. A **light sensor** across the belt notices each bottle that passes.
3. A **filler** fills the bottle with 330 ml of drink.
4. A **PLC** (Programmable Logic Controller, a small rugged computer that runs the machine) counts the bottles, watches the motor temperature, and stops the line if something goes wrong.

The animation below shows the one idea you need for the next lesson: each bottle that breaks the light beam turns the sensor ON for a moment, and the PLC adds one to a counter in its memory.

![Animated conveyor: each bottle breaks a light beam, the input LED blinks, and the PLC count goes up by one](images/bottle-line-counting.gif)

*Watch three things in sync: the beam turns red when a bottle blocks it, the input LED on the PLC lights up, and the number `hr[0]` goes up by one. `hr[0]` is the PLC memory cell your software will read in lesson 02.*

## Sensors: how a machine notices things

A **sensor** turns something physical (a bottle in the way, a temperature, a pressure) into an electrical signal the PLC can read. It is the machine's version of an input field in a web form: the only way information gets in.

The sensor on our line is a **photoelectric sensor**. It sends out a beam of light and watches for it to come back from a reflector on the other side of the belt. When a bottle blocks the beam, the light does not come back, and the sensor switches its output ON.

![A small yellow SICK photoelectric sensor with a lens on the front and a cable connector at the back](images/photoelectric-sensor-sick.png)

*A SICK photoelectric sensor. The round window on the front is where the light beam leaves and returns. The connector at the back carries power in and the ON/OFF signal out to the PLC.*

Common sensors on a line like this:

| Sensor | Notices | Typical output |
|---|---|---|
| Photoelectric | an object blocking a light beam | ON/OFF |
| Inductive proximity | metal close to its face, for example a bottle cap | ON/OFF |
| Temperature (RTD, thermocouple) | how hot a motor or liquid is | a number |
| Pressure | air or liquid pressure in a pipe | a number |
| Flow meter | how much liquid passed | a number or pulses |

**Example on our line.** The photoelectric sensor is wired to input 0 of the PLC. A bottle passes every second, so input 0 is ON for about 0.3 s, then OFF for 0.7 s, again and again.

**Why factories do it this way.** A sensor does one simple job and is cheap to replace. When it breaks, a technician swaps it in minutes without touching the program.

## Actuators: how a machine moves things

An **actuator** does the opposite of a sensor: it takes an electrical signal from the PLC and turns it into movement. If sensors are inputs, actuators are outputs.

Typical actuators:

- **Electric motors** drive conveyors and pumps. A motor is usually switched by a contactor (a heavy-duty relay) or controlled in speed by an inverter (also called a VFD, variable frequency drive).
- **Solenoid valves** open and close the flow of liquid or compressed air when a coil is energised.
- **Pneumatic cylinders** push or pull a rod using compressed air. They reject a bad bottle, clamp a part, or open a gate.

![A small silver SMC pneumatic cylinder held in a hand, with an air port at each end of the tube and a threaded piston rod sticking out on the left](images/pneumatic-cylinder.jpg)

*A small pneumatic cylinder. Look at the two round holes, one at each end of the tube: these are the air ports. Air into one port pushes the threaded rod on the left out; air into the other port pulls it back.*

![Animated cut-away of a pneumatic cylinder: the piston slides along the tube, pushing the rod out and pulling it back in](images/pneumatic-cylinder-animation.gif)

*Inside the cylinder, cut open. The piston with its blue seals slides along the tube and drags the rod with it. On a machine, the PLC switches a solenoid valve that sends compressed air to one side of the piston or the other.*

**Example on our line.** The conveyor motor is an actuator on output 0 of the PLC. A reject cylinder after the filler pushes under-filled bottles off the belt.

**Why factories do it this way.** The PLC output itself is weak (a 24 V signal). It never powers a motor directly. It switches a contactor or a valve, which switches the real power. That keeps dangerous voltages and currents away from the control electronics.

## Digital and analog signals

The wire between a sensor and a PLC carries one of two kinds of signal.

- A **digital signal** has two states only: ON or OFF. In most factories ON means 24 V DC on the wire and OFF means 0 V. The bottle sensor is digital.
- An **analog signal** carries a number. The most common standard is **4–20 mA**: the sensor lets a current flow that grows with what it measures. For a temperature sensor ranged 0–100 °C, 4 mA means 0 °C, 12 mA means 50 °C and 20 mA means 100 °C.

Why 4 mA and not 0 mA for the bottom of the range? Because a broken wire carries 0 mA. If the PLC ever reads 0 mA it knows the wire is broken, not that the motor is at 0 °C.

Inside the PLC, an analog input module converts that current into a whole number. Your software will later read that whole number. This is why in lesson 02 the temperature arrives as `452` and you divide by 10 to get 45.2 °C: the PLC stores numbers as integers and the engineer chose one decimal place of precision.

| Web developer view | Factory view |
|---|---|
| a boolean field | a digital input or output |
| an integer field with a unit in the docs | an analog value scaled into a register |

## The PLC, the machine's brain

A **PLC** (Programmable Logic Controller) is a computer built to sit in a dusty, hot, vibrating cabinet for 20 years and run one program over and over without stopping. Sensors are wired into its **input modules**, actuators into its **output modules**, and an engineer loads a program into its **CPU** (the main module that runs the program).

![A Siemens SIMATIC S7-1200 PLC: a grey CPU 1214C module with rows of small status LEDs, and two smaller expansion modules (SM 1222 and SM 1232) clipped to its right side](images/plc-siemens-s7-1200.jpg)

*A Siemens S7-1200, one of the most common small PLCs. Look for three things. The rows of tiny LEDs labelled `DI a 0 1 2 … 7` and `DQ a 0 1 2 … 7` are the digital inputs and outputs: each LED lights while its signal is ON, so input 0 would blink with every bottle. The flip-down covers above and below the LEDs hide the screw terminals where sensor and actuator wires go. The two narrow modules on the right (SM 1222 digital outputs, SM 1232 analog outputs) add more I/O. The `RUN/STOP` and `ERROR` LEDs on the far left show whether the program is running.*

In a real factory the PLC lives inside a **control cabinet** together with power supplies, contactors and terminal blocks.

![An engineer working at an open electrical control cabinet with a PLC rack mounted on the right side](images/control-cabinet-plc.jpg)

*An open control cabinet. The PLC is the row of modules on the right. Everything is mounted on a metal rail (a DIN rail) and every wire is labelled, so a technician can trace any signal.*

**Example on our line.** The PLC program says, in plain words: "if the run command is ON and the motor is cooler than 80 °C, switch the motor output ON; every time input 0 goes from OFF to ON, add 1 to the bottle counter."

**Why factories use a PLC and not a normal PC.** A PLC starts in seconds after a power cut, has no operating system updates that reboot it, tolerates heat and electrical noise, and runs its program with predictable timing. A server can crash and restart; a filling machine cannot pause half way through filling a bottle.

## The scan cycle

A PLC does not wait for events like a Node.js server does. It runs the same loop forever, many times per second. One pass through that loop is called a **scan cycle**:

1. **Read inputs.** Copy every input signal (all sensors) into memory at once.
2. **Run the program.** Execute the logic from top to bottom using that copy.
3. **Write outputs.** Copy the results to the output modules (motors, valves) at once.
4. Do housekeeping, such as answering network requests from software like yours, and start again.

A typical scan takes a few milliseconds. That speed matters: a bottle blocks the beam for 0.3 s, which is around a hundred scans, so the PLC never misses a bottle.

**Example on our line.** Scan 1 reads input 0 = OFF. Scan 2 reads input 0 = ON, the program sees the change from OFF to ON and adds 1 to the counter. Scans 3 to 100 still see ON but do not count again, because the program only counts the change.

**Web developer comparison.** It is closer to a game loop or `setInterval` with a very short interval than to an Express request handler. The important difference: the PLC loop has a guaranteed rhythm, and the factory relies on it.

## The automation pyramid

A factory's systems are usually drawn as a pyramid of five levels. The international standard IEC 62264 (based on ISA-95) numbers them from 0 at the bottom to 4 at the top.

![Animated pyramid built from the bottom up: sensors and actuators, PLC, SCADA and HMI, MES, ERP; then blue data packets travel up and amber order packets travel down](images/automation-pyramid.gif)

*The pyramid builds from the bottom. Then watch the two directions: blue packets carry measurements up (a bottle count of 121), amber packets carry decisions down (a production order that ends as "run ON" at the machine).*

| Level | Name | What lives there | Speed | Our bottle line |
|---|---|---|---|---|
| 0 | Field | sensors and actuators | microseconds to milliseconds | light sensor, conveyor motor |
| 1 | Control | PLC | milliseconds | counts bottles, protects the motor |
| 2 | Supervision | SCADA and HMI screens | seconds | operator screen showing count and temperature |
| 3 | Operations | MES (Manufacturing Execution System) | minutes to hours | which order runs, how many bottles per shift, OEE |
| 4 | Business | ERP (for example SAP) | days | sales orders, stock, finance |

A few of these terms in one line each:

- **HMI** (Human Machine Interface) is the touch screen next to a machine where the operator presses Start and sees alarms.
- **SCADA** (Supervisory Control and Data Acquisition) is the software that collects data from many PLCs and shows the whole plant on one screen.
- **MES** tracks production: which product, which batch, how many good and bad pieces.
- **ERP** is the business system that knows customers, orders and money.

**Why the pyramid matters to you.** As a software developer you will mostly work at levels 2 and 3, and you will build the bridge between them. Your code reads numbers from level 1 (the PLC) and sends them up to dashboards and databases. Lessons 02 to 12 of this repo build exactly that bridge.

**Web developer comparison.** The PLC is like a database that some other team owns: you read from it with a well-defined protocol, and you write to it only through agreed fields.

## OT and IT

Two worlds meet in this repo:

- **OT** (Operational Technology) is everything that controls physical things: sensors, PLCs, HMIs, SCADA. It is run by automation engineers and its first priority is that the machine runs safely without stopping.
- **IT** (Information Technology) is servers, databases, web apps and business software. Its first priority is usually that data is correct and private.

The job this repo trains you for sits in the middle: getting data out of OT into IT systems without breaking the machine. That is why you will see two rules again and again:

1. **Read freely, write carefully.** Reading a register cannot hurt a machine; writing one can start a motor.
2. **The PLC has the last word.** Your software may ask for something, but safety logic in the PLC decides.

## Common mistakes

- **Thinking the dashboard number is the sensor itself.** The sensor only says ON or OFF. The count is made by the PLC program. If the PLC restarts, its counter may restart too (you will see this happen in lesson 02).
- **Assuming the PLC is a normal network server.** It is a controller first. Answering your network requests is a low-priority side job in its scan cycle, so do not ask it for data hundreds of times per second.
- **Mixing up sensor and actuator.** Ask "does it tell the PLC something, or does the PLC tell it something?" Tells the PLC: sensor (input). Gets told: actuator (output).

## Check your understanding

1. A temperature sensor ranged 0–100 °C sends 4–20 mA. The PLC reads 0 mA. What is the most likely cause?

   <details><summary>Answer</summary>The wire is broken or the sensor lost power. A working sensor never sends less than 4 mA, which is exactly why the standard starts at 4 and not at 0.</details>

2. A bottle blocks the light beam for 0.3 s and the PLC scan takes 5 ms. How many scans see the sensor ON, and why is the bottle counted only once?

   <details><summary>Answer</summary>About 60 scans (0.3 s ÷ 0.005 s). The program counts the change from OFF to ON (a rising edge), not the ON state itself, so only the first of those scans adds 1.</details>

3. On which level of the automation pyramid does a screen showing "bottles per shift" for the plant manager belong, and where does the number originally come from?

   <details><summary>Answer</summary>Level 3 (MES) or level 2 (SCADA) depending on the plant. The number originally comes from level 1, the PLC counter, which counts the signals from the level 0 light sensor.</details>

4. Why does a PLC output switch a contactor instead of powering the conveyor motor directly?

   <details><summary>Answer</summary>The PLC output is a small 24 V signal. The motor needs far more voltage and current. The contactor uses the small signal to switch the large power, keeping dangerous energy away from the controller.</details>

## Further reading

- [Programmable logic controller (Wikipedia)](https://en.wikipedia.org/wiki/Programmable_logic_controller) — history, scan cycle, and how PLCs differ from PCs.
- [ANSI/ISA-95 (Wikipedia)](https://en.wikipedia.org/wiki/ANSI/ISA-95) — the standard behind the automation pyramid levels.
- [Current loop (Wikipedia)](https://en.wikipedia.org/wiki/Current_loop) — why 4–20 mA is used for analog signals.
- [Photoelectric sensor (Wikipedia)](https://en.wikipedia.org/wiki/Photoelectric_sensor) — through-beam, retro-reflective and diffuse sensors.

## Image credits

Animations `bottle-line-counting.gif` and `automation-pyramid.gif` are generated by [`tools/animations/`](../../tools/animations/). The other images come from Wikimedia Commons:

| File | Source | Author | Licence |
|---|---|---|---|
| `bottle-filling-line.jpg` | [File:Chaine embouteillage.jpg](https://commons.wikimedia.org/wiki/File:Chaine_embouteillage.jpg) | Olivier Lemoine | CC BY-SA 4.0 |
| `photoelectric-sensor-sick.png` | [File:SICK WL12G-3B2531 Photoelectric reflex switch angled1.png](https://commons.wikimedia.org/wiki/File:SICK_WL12G-3B2531_Photoelectric_reflex_switch_angled1.png) | Lucasbosch | CC BY-SA 3.0 |
| `pneumatic-cylinder.jpg` | [File:A pneumatic cylinder (Max. press 1.0MPa).jpg](https://commons.wikimedia.org/wiki/File:A_pneumatic_cylinder_(Max._press_1.0MPa).jpg) | Jonashtand | CC BY-SA 4.0 |
| `pneumatic-cylinder-animation.gif` | [File:Pneumatic cylinder (animation).gif](https://commons.wikimedia.org/wiki/File:Pneumatic_cylinder_(animation).gif) | Kamarton | CC BY 3.0 |
| `plc-siemens-s7-1200.jpg` | [File:Simatic S7-1200.JPG](https://commons.wikimedia.org/wiki/File:Simatic_S7-1200.JPG) | UlrichAAB | CC BY-SA 3.0 |
| `control-cabinet-plc.jpg` | [File:Electrical-engineer-control-plc.jpg](https://commons.wikimedia.org/wiki/File:Electrical-engineer-control-plc.jpg) | Combustion2016 | CC BY-SA 4.0 |
