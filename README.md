# OT/IT from scratch

Learn to connect factory machines to software, starting from a web developer's point of view. You begin by reading one number from a simulated PLC and end with a small monitoring system, a dashboard, and AI on top of real production data.

![The automation pyramid, from sensors and PLCs at the bottom to MES and ERP at the top, with data moving up and orders moving down](phase-1-data-and-protocols/01-factory-basics/images/automation-pyramid.gif)

**OT** (Operational Technology) is the world of sensors, motors and PLCs on the factory floor. **IT** is the world of backends, databases and dashboards. This repo teaches the bridge between them. Every lab runs on a plain Linux laptop with simulators, so you do not need to buy any hardware.

## How each lesson works

Every lesson is a folder with the same shape (see [`LESSON_TEMPLATE.md`](LESSON_TEMPLATE.md)):

- `README.md` explains each topic in detail: what it is, what happens when it runs, an example from the same bottle-filling line used everywhere, and why factories do it that way.
- `images/` holds real photos of the equipment (from Wikimedia Commons, credited in each lesson) and animated GIFs for anything that moves: data on the wire, a scan cycle, a counter going up.
- `lab/` holds code you run yourself. Every output shown in a lesson was produced by running that code.

Read the lessons in order. Each one builds on the register map and the bottle line from the earlier ones.

## Curriculum

### Phase 1 · Data and protocols

| # | Lesson | What you learn |
|---|---|---|
| 01 | [Factory basics](phase-1-data-and-protocols/01-factory-basics/) | Sensors, actuators, digital and analog signals, the PLC and its scan cycle, the automation pyramid, OT versus IT. |
| 02 | [Modbus TCP](phase-1-data-and-protocols/02-modbus-tcp/) | The four data areas, function codes, raw frames byte by byte, exceptions, writing coils safely, polling with reconnect, 40001 addresses, 32-bit word order, RTU and RS-485. |

### Phase 2 · PLC

| # | Lesson | What you learn |
|---|---|---|
| 03 | [PLC fundamentals](phase-2-plc/03-plc-fundamentals/) | Digital and analog I/O, ladder logic, timers and counters, IEC 61131-3 languages, OpenPLC. |
| 04 | [PLC to software](phase-2-plc/04-plc-to-software/) | Mapping PLC variables to Modbus addresses, reading machine state from a backend, handling disconnects. |
| 05 | [Real hardware (optional)](phase-2-plc/05-real-hardware-optional/) | What changes with a real PLC or a Raspberry Pi running OpenPLC, wiring and safety basics. |

### Phase 3 · Data flow

| # | Lesson | What you learn |
|---|---|---|
| 06 | [MQTT and Node-RED](phase-3-data-flow/06-mqtt-and-node-red/) | Publish and subscribe, topics, QoS, a Mosquitto broker, Node-RED flows, Sparkplug B. |
| 07 | [Time series and reliability](phase-3-data-flow/07-time-series-and-reliability/) | Time-series tables, downsampling, buffering through outages, counter resets. |
| 08 | [OEE and production context](phase-3-data-flow/08-oee-and-production-context/) | Availability, performance and quality, downtime reasons, shifts and orders. |

### Phase 4 · SCADA and standards

| # | Lesson | What you learn |
|---|---|---|
| 09 | [SCADA and HMI](phase-4-scada-and-standards/09-scada-and-hmi/) | Tags, alarms, trends and historians, operator screen design. |
| 10 | [OPC UA](phase-4-scada-and-standards/10-opc-ua/) | The address space, browsing, subscriptions, security modes. |
| 11 | [OT security](phase-4-scada-and-standards/11-ot-security/) | Network zones, read-only first, IEC 62443 basics. |

### Project

| # | Lesson | What you build |
|---|---|---|
| 12 | [Portfolio project: Mini Line Monitor](project/12-mini-line-monitor/) | OpenPLC, a Go collector with store and forward, PostgreSQL and a Next.js dashboard, started with one command. |

### Phase 5 · AI on plant data

| # | Lesson | What you learn |
|---|---|---|
| 13 | [Anomaly detection](phase-5-ai-on-plant-data/13-anomaly-detection/) | Spotting unusual sensor behaviour with simple statistics and Isolation Forest. |
| 14 | [Predictive maintenance](phase-5-ai-on-plant-data/14-predictive-maintenance/) | Degradation trends and estimating remaining useful life. |
| 15 | [Computer vision for quality control](phase-5-ai-on-plant-data/15-computer-vision-qc/) | Classifying good and defective products from camera images. |
| 16 | [LLM production assistant](phase-5-ai-on-plant-data/16-llm-production-assistant/) | Answering questions from machine manuals and production data with retrieval and tool use. |

## Tools

- **Go** for clients, collectors and backends ([simonvetter/modbus](https://github.com/simonvetter/modbus) for Modbus).
- **Python** with [uv](https://docs.astral.sh/uv/) for simulators and AI ([pymodbus](https://github.com/pymodbus-dev/pymodbus)).
- Later lessons add OpenPLC, an MQTT broker, Node-RED, OPC UA and a time-series database. Exact versions are listed in each lesson.

## Repository layout

```
phase-N-name/NN-lesson/   one lesson: README.md, images/, lab/
project/                  the portfolio project
tools/animations/         scripts that generate every GIF and diagram (Pillow)
tools/fetch_commons.py    downloads freely licensed photos from Wikimedia Commons
LESSON_TEMPLATE.md        the structure every lesson follows
```

## Credits and licence

Photos come from Wikimedia Commons under free licences; the author and licence of each one are listed at the bottom of the lesson that uses it. Animations and diagrams are generated by the scripts in [`tools/animations/`](tools/animations/).
