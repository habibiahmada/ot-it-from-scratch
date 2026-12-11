# 09 · SCADA and HMI

[← Previous: OEE and production context](../../phase-3-data-flow/08-oee-and-production-context/) · [Curriculum](../../README.md) · [Next: OPC UA →](../10-opc-ua/)

So far you have read registers, stored them and turned them into OEE. A factory does not hand those numbers to operators as JSON. It gives them a SCADA system: a tag database, alarms that demand a response, trends drawn from a historian, and screens designed to be read from three metres away in a hurry. After this lesson you can explain each of those parts, design a sensible operator screen for the bottle line, and run a tiny SCADA core of your own in about 200 lines of Python.

![A SCADA control room with curved operator desks and several monitors per desk](images/scada-control-room.jpg)

*The control room of a water reclamation plant. Each desk is an operator station with several SCADA screens. Operators supervise from here; the PLCs out in the plant do the actual control.*

## What you will learn

- [What SCADA and HMI are](#what-scada-and-hmi-are)
- [Tags](#tags)
- [Alarms](#alarms)
- [Trends and historians](#trends-and-historians)
- [Designing operator screens](#designing-operator-screens)
- [FUXA or Ignition](#fuxa-or-ignition)
- [Hands-on lab: a mini SCADA core](#hands-on-lab-a-mini-scada-core)
- [Common mistakes](#common-mistakes)
- [Check your understanding](#check-your-understanding)
- [Further reading](#further-reading)
- [Image credits](#image-credits)

## Before you start

- You know the bottle line register map from lessons 01 and 02: coil 0 is the conveyor run command, discrete input 0 is the bottle sensor, input register 0 is the motor temperature times ten (452 means 45.2 °C), holding register 0 is the bottle count (starts at 120).
- Python 3.12 and [uv](https://docs.astral.sh/uv/). The lab uses `pymodbus==3.16.2`, the same version as phase 1.
- Lesson 06 or 07 (time-series storage) helps for the historian section, but is not required.

## What SCADA and HMI are

**SCADA** stands for Supervisory Control and Data Acquisition. It is the software layer that collects data from many PLCs, shows it to people, raises alarms and keeps history. The word *supervisory* matters: a SCADA system watches and gives high-level commands (start line, change recipe), but the fast control loops stay inside the PLCs. If the SCADA server crashes, the PLC keeps filling bottles.

An **HMI**, a human-machine interface, is a screen an operator uses to see and operate a machine. The word is used for two things:

- a touch panel bolted to one machine, wired to that machine's PLC (an *operator panel*);
- the screens of a SCADA system on PCs in a control room.

![An operator's gloved finger touching an HMI touch screen on a machine, with a red emergency stop button beside it](images/hmi-touch-panel-machine.jpg)

*An HMI touch panel on a welding machine. Look at the on-screen buttons (GASKET PRESS ON, CONVEYOR OFF, HEATER ON) and at the physical red emergency stop to the right. Safety functions like that stop button are hard-wired, never only on the screen.*

Older SCADA systems used a wall-sized mimic board or a desk full of lamps and switches. The process was drawn on the panel and every lamp was wired to a signal.

![An operator leaning over a large desk-mounted mimic panel with rows of small coloured lamps and switches](images/scada-mimic-console.jpg)

*A SCADA console used to balance an electrical load. The coloured lamps and switches on the sloped desk are a hard-wired mimic of the network. Modern systems draw the same picture on screens.*

### What a SCADA system is made of

A typical SCADA product has these parts, and every one of them maps to something you already build:

| SCADA part | What it does | The web developer version |
|---|---|---|
| Drivers / device connections | Talk Modbus, OPC UA, S7 and so on to PLCs | An API client or SDK |
| Tag database | Named values with address, type, scaling | A typed config or schema |
| Alarm server | Evaluates limits, tracks acknowledgement | A rules engine plus an incident tracker |
| Historian | Stores tag values over time | A time-series table |
| HMI screens | Pictures bound to tags | A frontend bound to a store |
| Clients | Operator stations, web clients | Browsers |

### What happens when it runs

1. A driver polls each PLC on a schedule, for example every 500 ms, or subscribes to changes if the protocol supports it (lesson 10).
2. Each value lands in a tag. The tag applies scaling and quality, for example raw 452 becomes 45.2 °C with quality Good.
3. The alarm server compares the new tag value with its limits.
4. The historian decides whether to store the value.
5. Every open screen that shows the tag redraws that one value.
6. When an operator presses a button, the screen writes to a tag, and the driver writes to the PLC address behind it.

### Why factories do it this way

One SCADA server can supervise hundreds of PLCs from different vendors. Operators get one consistent way to see everything. Engineers change a screen without touching PLC code, and the PLC keeps running safely if the SCADA network goes down. That separation, control in the PLC and supervision in SCADA, is the main idea of this lesson.

## Tags

A **tag** is a named variable in a SCADA system that is bound to one data source, usually one PLC address. `Line1.Filler.MotorTemp` is a tag. The address behind it is input register 0 on the filler PLC. Screens, alarms, trends and scripts use the name; only the tag knows the address.

![Animation: values are read from PLC memory cells into a tag database, then the screen, alarm check and historian use the tag names](images/tag-polling.gif)

*One poll cycle: each address is read once and written into its tag. The scaling (raw 452 becomes 45.2 °C) happens in the tag. The three consumers on the right only see tag names.*

### What a tag holds

A tag is more than a value. In most products it carries:

- **name**, usually a path such as `Site/Area/Line/Equipment/Signal`;
- **data source**: device, address, data type (bool, int16, float32, string);
- **scaling**: raw to engineering units, for example `value = raw × 0.1`;
- **engineering unit**: °C, bottles, bar;
- **value**, **timestamp** and **quality**. Quality says whether the value can be trusted. If the PLC stops answering, the tag keeps its last value but its quality becomes Bad, and a good screen shows that (often by greying the number out);
- optional **alarm settings** and **history settings**.

### A concrete example

The tag database for the bottle line in the lab:

```python
TAGS = {
    "Line1.Conveyor.RunCmd":     {"area": "coil",     "addr": 0, "scale": None, "unit": ""},
    "Line1.Filler.BottleSensor": {"area": "discrete", "addr": 0, "scale": None, "unit": ""},
    "Line1.Filler.BottleCount":  {"area": "holding",  "addr": 0, "scale": 1,    "unit": "bottles"},
    "Line1.Filler.MotorTemp":    {"area": "input",    "addr": 0, "scale": 0.1,  "unit": "C"},
}
```

If the PLC programmer moves the temperature to input register 4, you change one line. Every screen, alarm and trend keeps working, because they never knew the address.

### Naming tags

Plants live with their tag names for decades, so the naming scheme is decided early and written down. Common rules:

- Follow the plant hierarchy: site, area, line, equipment, signal. Anyone can then guess where a tag lives.
- One spelling per thing. Not `Temp` on one machine and `Temperature` on another.
- Put the unit in the tag's metadata, not in the name.
- Never reuse a tag name for a different signal.

### The web developer comparison

A tag is close to a named, typed environment variable or a field in a config schema: code refers to `DATABASE_URL`, not to the IP address behind it. It is also close to a store in a frontend framework: components subscribe to `motorTemp`, and only the store knows how it is fetched. The difference is that a tag also carries a quality and a timestamp, and that the value behind it changes many times per second.

## Alarms

An **alarm** is defined by the ISA-18.2 alarm management standard as an audible and/or visible means of telling the operator about an equipment malfunction, process deviation or abnormal condition that requires a timely response. The last three words are the important part: if nobody needs to do anything, it should not be an alarm. It can be an event in a log instead.

![A Siemens SIMATIC HMI touch panel showing a tank process, with a warning triangle and the number 1 in the top-left corner](images/simatic-hmi-alarm-indicator.jpg)

*A small machine HMI. The warning triangle with a 1 in the top-left corner is the alarm indicator: one alarm is waiting. Touching it opens the alarm list.*

### The alarm lifecycle

An alarm is a small state machine. Two questions decide its state: *is the condition still true?* and *has an operator acknowledged it?* To **acknowledge** (ACK) means the operator confirms that they have seen the alarm. It does not fix anything.

ISA-18.2 draws the core states as:

| State | Condition | Acknowledged | Typical indication |
|---|---|---|---|
| A Normal | not active | yes | nothing |
| B Unacknowledged | active | no | blinking, horn |
| C Acknowledged | active | yes | steady colour, silent |
| D Returned to normal, unacknowledged | not active | no | still in the list |

The standard adds three suppression states: **shelved** (an operator hides a nuisance alarm temporarily, with a time limit), **suppressed by design** (logic hides it, for example low-flow alarms while a pump is deliberately stopped) and **out of service** (removed for maintenance). These are documented in the Siemens white paper listed in Further reading, which summarises ISA-18.2.

![Animation: a mock operator screen shows a motor temperature rising above 80 °C; the alarm goes from Normal to Unacknowledged, the operator presses ACK, then it returns to Normal. A second run clears before ACK and passes through Returned-to-normal unacknowledged](images/alarm-lifecycle.gif)

*Watch the state diagram on the right. First run: A → B → C → A. Second run: the temperature drops before anyone acknowledges, so the alarm goes B → D and waits in the list until the operator acknowledges it.*

### What happens step by step

Take the motor temperature alarm on the bottle line: limit 80.0 °C, deadband 2.0 °C, on-delay 2 samples.

1. Every 0.5 s the new temperature arrives.
2. If it is 80.0 or higher, a counter goes up. If not, the counter resets. This is the **on-delay**: the value must stay over the limit for 2 samples in a row before the alarm is raised. One noisy sample does nothing.
3. When the counter reaches 2, the alarm becomes active and unacknowledged (state B). The operator screen starts blinking and the horn sounds.
4. The operator presses ACK: state C. Blinking and horn stop; the colour stays.
5. The temperature has to fall below 80.0 − 2.0 = 78.0 °C before the alarm clears. That gap is the **deadband** (also called hysteresis). Without it, a value wobbling between 79.9 and 80.1 would raise and clear the alarm again and again. That is called a **chattering** alarm.
6. Cleared after ACK: back to state A. Cleared before ACK: state D, still listed, until someone acknowledges.

The lab's real output shows both effects. The simulator wobbles around 80 °C several times:

```text
t=  2.0s  MotorTemp= 80.3 C  BottleCount=132  alarm=NORMAL
t=  2.5s  MotorTemp= 79.7 C  BottleCount=133  alarm=NORMAL
t=  3.0s  MotorTemp= 80.5 C  BottleCount=134  alarm=NORMAL
...
t=  5.0s  MotorTemp= 81.5 C  BottleCount=138  alarm=NORMAL
t=  5.5s  MotorTemp= 83.2 C  BottleCount=139  alarm=UNACK      <- raised
...
an alarm with no deadband and no on-delay would have fired 8 times; ours fired 2 times
```

### Priority and alarm floods

Each alarm gets a **priority** based on how bad the consequence is and how fast the operator must respond. The Siemens summary of ISA-18.2 recommends no more than three or four priorities, with no more than about 5 % of alarms configured as the highest priority.

An **alarm flood** happens when a plant upset produces more alarms than a person can handle. The same summary gives the targets: an operator should see no more than one to two alarms every ten minutes in normal operation, and a ten-minute period with more than ten alarms counts as a flood. It also notes that often most alarms (up to 80 %) come from a small number of tags, the "bad actors". Fixing those few tags is the fastest win.

Alarm **rationalization** is the review where each alarm must justify itself: what is the consequence, what should the operator do, how much time do they have. Alarms with no answer are deleted.

### Alarms outside the screen

Important alarms also leave the screen. Many machines have a **stack light** (also called a signal tower or andon light): a column of coloured lamps that the PLC switches, so people on the shop floor see the machine state from far away. A horn is often mounted on top.

![A stack light with red, amber and green segments mounted on a large machine](images/stack-light.jpg)

*A three-colour stack light on a large self-propelled machine. On a production line the meaning of each colour (for example red for a fault, amber for a warning, green for running) is defined by the plant, and the PLC drives each lamp from an output.*

### Why factories do it this way

An operator watches hundreds of values. Too many alarms train people to acknowledge without reading, which is how real incidents get missed. The state machine makes sure nothing is silently lost (D keeps a cleared alarm visible), while deadband, on-delay and rationalization keep the list short enough to be taken seriously.

### The web developer comparison

An alarm system is very close to on-call alerting: Prometheus alert rules with `for: 2m` (the on-delay), Alertmanager grouping, PagerDuty's *acknowledged* versus *resolved*. "Every page must be actionable" is the same rule as "every alarm needs a response". The difference is the cost: a missed page delays a fix; a missed alarm can hurt someone standing next to the machine.

## Trends and historians

A **trend** is a chart of one or more tag values over time, for example motor temperature during the last shift. A **historian** is the database behind it: a system that records tag values continuously, often for years, and answers questions like "average temperature per minute last Tuesday".

![Animation: a temperature trend line is drawn sample by sample with a red HI 80 line; filled dots are stored in the historian table on the right, hollow dots are skipped](images/trend-historian.gif)

*Samples arrive every 0.5 s. Blue dots changed by more than 0.5 °C since the last stored value and are written to the historian; grey dots are skipped. The trend still shows every real change with fewer rows.*

### What happens step by step

1. The historian receives each new tag value with its timestamp and quality.
2. It applies a **deadband** (also called exception or compression deviation): if the value moved less than a set amount since the last stored value, and not too much time has passed, it is skipped.
3. Stored rows go into a table keyed by tag and time.
4. A trend query asks for a time range and usually an aggregate per bucket: min, max, average per minute.
5. Old data is often reduced to aggregates (for example hourly) to save space.

### A concrete example

The lab historian stores the motor temperature only when it moved more than 0.5 °C, or when 10 s have passed. In the real run it kept 48 of 68 samples, and the 5-second summary still shows the alarm episode clearly:

```text
polled 68 samples, historian stored 48 rows (70%)
trend from the historian, 5 s buckets:
    0-5  s  min  65.0  avg  76.2  max  80.5  rows  8  ####################
    5-10 s  min  64.0  avg  79.5  max  87.0  rows  9  #######################
   10-15 s  min  45.2  avg  50.3  max  58.0  rows  4  #########
```

A value that sits at 45.2 °C for an hour costs almost nothing; a value that moves fast is stored at full resolution.

### Why factories do it this way

A plant with 50 000 tags polled every second creates 4.3 billion values per day. Storing only changes keeps that manageable. Historians also keep the tag's quality with each value, so a gap caused by a broken cable is not mistaken for a real zero, and they are built to keep writing when the network to the business systems is down.

### The web developer comparison

A historian is a time-series database with industrial packaging. The lab's SQLite table is the same idea as the TimescaleDB hypertable from phase 3, and the trend query is a `GROUP BY time_bucket(...)`. Commercial historians add tag browsing, quality codes, compression and drivers, but if you can design a good time-series schema you already understand the core.

## Designing operator screens

An operator screen is not a management dashboard. It is used all shift long, often from a distance, by someone who must notice the one abnormal thing among hundreds of normal ones and act within seconds. The ISA-101 standard (*Human Machine Interfaces for Process Automation Systems*) covers how to design, build and maintain these screens. The style most guides recommend is often called **high-performance HMI**.

### The main rules

1. **Grey by default.** Normal equipment is drawn in shades of grey. A running motor is not green and a stopped one is not red, because running and stopped are both normal.
2. **Colour means abnormal.** Red, amber and similar colours are reserved for alarms. When something is coloured, it needs attention.
3. **Never colour alone.** About 8-12 % of men have some colour vision deficiency (figure from the Siemens ISA-18.2 white paper). Alarms also get a shape and a letter or number, for example a red diamond with H for a high alarm.
4. **Show values in context.** A bare `82.4` says little. An analog bar with the normal range shaded and the limit marked says "too hot, and by how much" in one glance.
5. **Trends next to key values.** Direction matters as much as the number: 78 °C and rising fast is worse than 79 °C and steady.
6. **A display hierarchy.** An overview for the whole line, then drill-down screens per machine, then detail and diagnostics. Navigation is always in the same place.
7. **Safe commands.** Big targets, confirmation for anything that moves equipment, and a clear difference between a status and a button.

### The bottle line screen

![Mock operator screen for Line 1 in grey tones; the only colour is the red alarm marker on the Capper, the red temperature value and pointer, and the red alarm row at the bottom](images/operator-screen-bottle-line.png)

*A mock overview screen for the bottle line. Almost everything is grey. Your eye goes straight to the three red elements, and they all describe the same problem.*

What each numbered callout shows:

1. **Navigation bar** in a fixed place: overview, one screen per machine, trends, alarms.
2. **Process overview**: stations drawn as simple grey blocks. Running is dark grey, stopped is outlined and labelled STOPPED (stopped by the operator is normal, so it is not red). The Capper carries a red diamond with H: a high alarm lives here.
3. **Production context** for the shift: good bottles, rate against target, OEE with its three factors from lesson 08. Plain numbers, no gauges.
4. **Analog indicators**: each bar shades the normal range and marks the alarm limit. Motor temperature 82.4 °C sits past the 80 °C limit, so only that pointer and value turn red. Current and vibration are normal, so they stay grey.
5. **Trend** of the alarming value over the last 30 minutes, with the limit line. The operator sees that this is a steady climb, not a spike, which suggests a cooling problem.
6. **Alarm banner**: time, priority, a message that says what to check, the state (UNACK) and the ACK button.

The screen is generated by `tools/animations/p4_operator_screen.py`, so you can change it and render it again.

### Why factories do it this way

Colourful screens with 3D pumps and green running motors hide problems: when everything is coloured, an alarm colour does not stand out. A grey screen makes the abnormal situation visible from across the room, and the operator spends attention only where it is needed.

### The web developer comparison

This is the opposite of most marketing UIs and close to good monitoring dashboards: a Grafana board where everything is neutral and only a breached threshold turns red. The rules about colour-blind users and big touch targets are the same accessibility rules you know from WCAG, with higher stakes.

## FUXA or Ignition

You do not build a SCADA system from scratch at work. You configure a product. Two good options for learning:

**FUXA** is an open-source, web-based SCADA/HMI (MIT licence). Its backend runs on Node.js and its editor runs in the browser. According to its README it supports Modbus RTU/TCP, Siemens S7, OPC UA, BACnet IP, MQTT, Ethernet/IP and more, and it includes a historian that can use SQLite or InfluxDB. It is light enough for a laptop.

**Ignition** by Inductive Automation is a commercial SCADA platform that is widely used in industry. **Ignition Maker Edition** is free for personal, non-commercial use by individuals. Its product page lists limits of 10 000 tags and 10 concurrent user sessions, no redundancy, and up to three active licences. It includes the Perspective module for screens, OPC UA, the historian, alarm notification and drivers for Modbus, Allen-Bradley, Siemens and others. Businesses and non-profits may not use it, and it cannot be used for customer demos.

| | FUXA | Ignition Maker Edition |
|---|---|---|
| Licence | MIT, open source | Free, personal non-commercial use only |
| Runs on | Node.js (Node 22 LTS recommended) or Docker | A gateway service with a web interface, installed from the official download |
| Screens | Browser editor, SVG | Perspective module |
| Good for | Quick experiments on a laptop | Learning the tool many integrators use; good on a CV |

### Install FUXA (official steps, not run in this repo)

From the FUXA README. With npm:

```bash
npm install -g --unsafe-perm @frangoteam/fuxa
fuxa
```

Or with Docker:

```bash
docker pull frangoteam/fuxa:latest
docker run -d -p 1881:1881 frangoteam/fuxa:latest
```

Then open `http://localhost:1881`. To connect it to the bottle line: start `lab/line_sim.py`, add a Modbus TCP device in FUXA pointing at `127.0.0.1:5020`, create tags for input register 0 (scale 0.1) and holding register 0, then bind them to a value display and a trend on a new view.

### Install Ignition Maker Edition (official steps, not run in this repo)

1. Create an Inductive Automation account on the Maker Edition page and download the Ignition installer for your OS.
2. Install it. The gateway's web interface listens on HTTP port 8088 by default (HTTPS 8043).
3. During commissioning, choose **Maker Edition**, accept the licence, create the admin user and activate the Maker licence.
4. Open `http://localhost:8088`, add a Modbus TCP device for `127.0.0.1:5020`, and build a Perspective view with the motor temperature and bottle count.

### Why these and not a custom app

A SCADA product already solves the hard parts: drivers, tag quality, alarm state, history, user rights and audit trails. As a developer you will often build *around* it: reading its historian, feeding an MES, or adding a web app in the DMZ (lesson 11). Knowing how these products think makes that integration much easier.

## Hands-on lab: a mini SCADA core

You will run a simulated bottle line and a small SCADA core that has the four parts of this lesson: a tag database, polling, one alarm with deadband and on-delay, and a historian with a deadband. The code is in [`lab/`](lab/).

1. Start the simulator in one terminal:

   ```bash
   cd phase-4-scada-and-standards/09-scada-and-hmi/lab
   uv run --with pymodbus==3.16.2 python line_sim.py
   ```

   Expected output (pymodbus 3.16 prints deprecation warnings for the classic datastore API; they are harmless):

   ```text
   ModbusDeviceContext, ModbusSequentialDataBlock, ModbusSparseDataBlock are deprecated and will be removed in v4.
   ...
   Bottle line simulator on port 5020, temperature curve has 34 steps
   ```

   The simulator follows a scripted temperature curve every 0.5 s: normal, warming up, wobbling around 80 °C, overheating to 87 °C, then cooling down.

2. In a second terminal, run the SCADA core for 34 seconds:

   ```bash
   uv run --with pymodbus==3.16.2 python mini_scada.py --seconds 34
   ```

   Output from the run while writing this lesson (middle lines trimmed):

   ```text
   t=  0.0s  MotorTemp= 65.0 C  BottleCount=128  alarm=NORMAL
   t=  0.5s  MotorTemp= 70.0 C  BottleCount=129  alarm=NORMAL
   t=  1.0s  MotorTemp= 75.0 C  BottleCount=130  alarm=NORMAL
   t=  1.5s  MotorTemp= 79.0 C  BottleCount=131  alarm=NORMAL
   t=  2.0s  MotorTemp= 80.3 C  BottleCount=132  alarm=NORMAL
   t=  2.5s  MotorTemp= 79.7 C  BottleCount=133  alarm=NORMAL
   t=  3.0s  MotorTemp= 80.5 C  BottleCount=134  alarm=NORMAL
   t=  3.5s  MotorTemp= 79.9 C  BottleCount=135  alarm=NORMAL
   t=  4.0s  MotorTemp= 80.2 C  BottleCount=136  alarm=NORMAL
   t=  4.5s  MotorTemp= 79.6 C  BottleCount=137  alarm=NORMAL
   t=  5.0s  MotorTemp= 81.5 C  BottleCount=138  alarm=NORMAL
   t=  5.5s  MotorTemp= 83.2 C  BottleCount=139  alarm=UNACK      <- raised
   t=  6.0s  MotorTemp= 85.1 C  BottleCount=140  alarm=UNACK
   t=  6.5s  MotorTemp= 86.4 C  BottleCount=141  alarm=UNACK
   t=  7.0s  MotorTemp= 87.0 C  BottleCount=142  alarm=ACKED      <- operator acknowledged
   t=  7.5s  MotorTemp= 86.8 C  BottleCount=143  alarm=ACKED
   t=  8.0s  MotorTemp= 82.0 C  BottleCount=144  alarm=ACKED
   t=  8.5s  MotorTemp= 76.0 C  BottleCount=145  alarm=NORMAL     <- cleared
   ...
   t= 24.5s  MotorTemp= 86.8 C  BottleCount=177  alarm=UNACK
   t= 25.0s  MotorTemp= 82.0 C  BottleCount=178  alarm=UNACK
   t= 25.5s  MotorTemp= 76.0 C  BottleCount=179  alarm=RTN_UNACK  <- cleared
   t= 26.0s  MotorTemp= 70.0 C  BottleCount=180  alarm=RTN_UNACK
   t= 26.5s  MotorTemp= 64.0 C  BottleCount=181  alarm=RTN_UNACK
   t= 27.0s  MotorTemp= 58.0 C  BottleCount=182  alarm=RTN_UNACK
   t= 27.5s  MotorTemp= 52.0 C  BottleCount=183  alarm=NORMAL     <- operator acknowledged
   ...

   polled 68 samples, historian stored 48 rows (70%)
   an alarm with no deadband and no on-delay would have fired 8 times; ours fired 2 times
   trend from the historian, 5 s buckets:
       0-5  s  min  65.0  avg  76.2  max  80.5  rows  8  ####################
       5-10 s  min  64.0  avg  79.5  max  87.0  rows  9  #######################
      10-15 s  min  45.2  avg  50.3  max  58.0  rows  4  #########
      15-20 s  min  50.0  avg  68.2  max  80.3  rows  9  ####################
      20-25 s  min  79.9  avg  83.4  max  87.0  rows  7  #######################
      25-30 s  min  45.2  avg  61.6  max  82.0  rows  8  #####################
      30-35 s  min  50.0  avg  55.0  max  60.0  rows  3  ##########
   ```

   Your first values and exact counts depend on when you start the second terminal, because the simulator is already running its curve.

3. Read the output with the alarm lifecycle in mind:
   - From 2.0 s to 4.5 s the value goes over 80.0 three times (80.3, 80.5, 80.2), each time for one sample only. The on-delay needs two samples in a row, so nothing happens. A naive alarm would have fired on each of those three crossings.
   - At 5.5 s the second sample in a row is over the limit: state UNACK.
   - The scripted operator acknowledges 3 samples later (first run): ACKED, then NORMAL once the value drops below 78.0.
   - In the second run the operator is slow (10 samples). The value drops below 78.0 at 25.5 s first, so the alarm goes to RTN_UNACK and stays there until the acknowledgement at 27.5 s.

4. Open `historian.db` with any SQLite tool and look at the `samples` table. Count how many rows have the value 45.2.

5. Experiments to try:
   - Set `on_delay=1` and `deadband=0.0` in `mini_scada.py` and run again. Count how often the alarm is raised.
   - Change the historian deadband to `0.0` and compare the number of stored rows.
   - Add a second alarm: `Line1.Filler.MotorTemp.HIHI` at 86.0 °C with a higher priority.

## Common mistakes

**`pymodbus.exceptions.ConnectionException: Modbus Error: [Connection] Not connected[AsyncModbusTcpClient 127.0.0.1:5020]`** in `mini_scada.py`. The simulator is not running, or it runs on another port. Start `line_sim.py` first and check that both files use port 5020.

**`RuntimeError: Could not start listen, please check address.`** when starting `line_sim.py`. Another Modbus simulator (for example the one from lesson 02) still listens on port 5020. Stop it first, or change the port in both files.

**Values that never change.** If you read with a different pymodbus major version, the classic `ModbusDeviceContext` API may behave differently. This lab is tested with `pymodbus==3.16.2`; pin that version with `uv run --with`.

**An alarm that chatters.** If your alarm goes active and normal every second, you forgot the deadband or used the same value for raising and clearing. Raise at the limit, clear at limit minus deadband.

**Bright colours everywhere.** If a running motor is green and a stopped one is red, operators learn to ignore red. Keep normal states grey.

## Check your understanding

1. Your PLC programmer moves the motor temperature from input register 0 to input register 4. What do you change in a SCADA system with a good tag database, and what keeps working?

   <details>
   <summary>Answer</summary>

   Only the address in the tag `Line1.Filler.MotorTemp`. Screens, alarms, trends and scripts refer to the tag name, so they keep working without changes.
   </details>

2. The temperature reads 80.3, 79.8, 80.1, 79.9 in four samples. Limit 80.0, deadband 2.0, on-delay 2 samples. Is the alarm raised? Why?

   <details>
   <summary>Answer</summary>

   No. The value is never over the limit for two samples in a row, so the on-delay never completes. The deadband would matter only after the alarm is active: it then needs a value below 78.0 to clear.
   </details>

3. An alarm cleared on its own at 03:12 before the night operator saw it. Which ISA-18.2 state is it in, and why does that state exist?

   <details>
   <summary>Answer</summary>

   D, returned to normal but unacknowledged. It keeps the alarm visible so the operator still learns that something abnormal happened, even though it is over.
   </details>

4. Why is a running conveyor drawn dark grey instead of green on a high-performance HMI?

   <details>
   <summary>Answer</summary>

   Running is a normal state. If normal states use strong colours, alarm colours stop standing out. Colour is kept for abnormal conditions that need attention.
   </details>

5. Your historian stores a value only when it changes by more than 0.5 °C. A sensor sits at exactly 45.2 °C for an hour. How does the historian still show that the sensor was alive, and not disconnected?

   <details>
   <summary>Answer</summary>

   It also stores a value when a maximum time has passed (10 s in the lab) and it stores the quality with each value. A Bad quality marks a disconnected sensor; Good values at regular intervals show a live sensor that simply did not change.
   </details>

## Further reading

- [Setting a new standard in alarm management (Siemens white paper on ISA-18.2)](https://assets.new.siemens.com/siemens/assets/api/uuid:234f1026-298f-49dc-8961-0c5223c38588/white-paper-alarm-management-2021-final.pdf): alarm definition, states, suppression and the rate targets used above.
- [ISA-101 standards (ISA)](https://www.isa.org/standards-and-publications/isa-standards/isa-101-standards): the standard for HMI design.
- [FUXA on GitHub](https://github.com/frangoteam/FUXA) and the [FUXA wiki](https://github.com/frangoteam/FUXA/wiki).
- [Ignition Maker Edition](https://inductiveautomation.com/ignition/maker-edition) and [Downloading and installing Ignition](https://docs.inductiveautomation.com/docs/8.3/getting-started/startup-guide/downloading-and-installing-ignition).
- [pymodbus documentation](https://pymodbus.readthedocs.io/en/latest/).
- [SCADA (Wikipedia)](https://en.wikipedia.org/wiki/SCADA) and [Operational historian (Wikipedia)](https://en.wikipedia.org/wiki/Operational_historian).

## Image credits

Animations and the operator screen mock-up are generated by scripts in [`tools/animations/`](../../tools/animations/) (`p4_tag_polling.py`, `p4_alarm_lifecycle.py`, `p4_trend_historian.py`, `p4_operator_screen.py`).

| File | Source | Author | Licence |
|---|---|---|---|
| `scada-control-room.jpg` | [NEWater S.C.A.D.A. room.jpg](https://commons.wikimedia.org/wiki/File:NEWater_S.C.A.D.A._room.jpg) | Z22 | CC BY-SA 4.0 |
| `hmi-touch-panel-machine.jpg` | [Worker interacts with machine control panel in a manufacturing facility.jpg](https://commons.wikimedia.org/wiki/File:Worker_interacts_with_machine_control_panel_in_a_manufacturing_facility.jpg) | Shixart1985 | CC BY 2.0 |
| `scada-mimic-console.jpg` | [US Navy 110328-N-OJ170-009 ... SCADA system ...](https://commons.wikimedia.org/wiki/File:US_Navy_110328-N-OJ170-009_Hideji_Kawasaki_operates_the_supervisory_control_and_data_acquisition_(SCADA)_system_to_balance_an_electrical_load_insid.jpg) | U.S. Navy photo by Joe Schmitt | Public domain |
| `simatic-hmi-alarm-indicator.jpg` | [SIMATIC HMI.jpg](https://commons.wikimedia.org/wiki/File:SIMATIC_HMI.jpg) | ZianMan | CC BY-SA 4.0 |
| `stack-light.jpg` | [Signalsäule an einer grossen selbstfahrenden Baumaschine (rot gelb grün).jpg](https://commons.wikimedia.org/wiki/File:Signals%C3%A4ule_an_einer_grossen_selbstfahrenden_Baumaschine_(rot_gelb_gr%C3%BCn).jpg) | User:Mattes | Public domain |
