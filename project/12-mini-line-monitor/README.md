# 12 · Portfolio project: Mini Line Monitor

[← Previous: OT security](../../phase-4-scada-and-standards/11-ot-security/) · [Curriculum](../../README.md) · [Next: Anomaly detection →](../../phase-5-ai-on-plant-data/13-anomaly-detection/)

This is the capstone of lessons 01–11. You build one system that a recruiter can start with a single command: an OpenPLC program runs a small bottle line, a Go backend reads it over Modbus TCP and stores every reading in PostgreSQL without losing data when the database goes away, and a Next.js dashboard shows the machine status, output per shift, OEE and downtime history. This page is the project brief and build guide: the architecture, six milestones with acceptance criteria, the repository layout, data model, API, dashboard pages, Compose services, and how to record a convincing demo video. The lab gives you a working first slice (a Go collector that polls a simulated line and serves JSON) that runs on a plain laptop.

![A bottling hall seen from above: hundreds of green bottles move on stainless steel conveyors that curve through the room, driven by orange gear motors on the conveyor frames](images/bottling-line-conveyors.jpg)

*A real bottling line. Each orange gear motor drives one conveyor section, and a PLC decides when each one runs. Your project is a small digital version of one section of this: one conveyor, one light sensor that counts bottles, one motor temperature.*

## What you will learn

- [The project in one picture](#the-project-in-one-picture)
- [Milestones and acceptance criteria](#milestones-and-acceptance-criteria)
- [Suggested repository layout](#suggested-repository-layout)
- [Machine logic in OpenPLC](#machine-logic-in-openplc)
- [Go backend and PostgreSQL](#go-backend-and-postgresql)
- [Next.js dashboard](#nextjs-dashboard)
- [Docker Compose](#docker-compose)
- [README and demo video](#readme-and-demo-video)
- [Hands-on lab: the first working slice](#hands-on-lab-the-first-working-slice)

## Before you start

You need the lessons this project combines. The table says what each one contributes.

| Lesson | What you reuse here |
|---|---|
| [01 Factory basics](../../phase-1-data-and-protocols/01-factory-basics/) | sensors, actuators, the bottle line |
| [02 Modbus TCP](../../phase-1-data-and-protocols/02-modbus-tcp/) | register map, the Go client, polling with reconnect, the line simulator |
| [03 PLC fundamentals](../../phase-2-plc/03-plc-fundamentals/) | ladder logic, timers, counters, scan cycle |
| [04 PLC to software](../../phase-2-plc/04-plc-to-software/) | OpenPLC's Modbus map, reading machine state |
| [06 MQTT and Node-RED](../../phase-3-data-flow/06-mqtt-and-node-red/) | optional: publish the same data over MQTT |
| [07 Time-series and reliability](../../phase-3-data-flow/07-time-series-and-reliability/) | time-series tables, TimescaleDB, store and forward |
| [08 OEE and production context](../../phase-3-data-flow/08-oee-and-production-context/) | availability, performance, quality, shifts, downtime reasons |
| [09 SCADA and HMI](../../phase-4-scada-and-standards/09-scada-and-hmi/) | what an operator screen needs, alarms |
| [11 OT security](../../phase-4-scada-and-standards/11-ot-security/) | read-only first, network separation |

Tools and versions:

- **For the lab slice** (run in this repo): Go 1.27.4, Python 3.12 with [`uv`](https://docs.astral.sh/uv/), pymodbus 3.16.2 (same as lesson 02), [`github.com/simonvetter/modbus`](https://github.com/simonvetter/modbus) v1.6.4, [`modernc.org/sqlite`](https://pkg.go.dev/modernc.org/sqlite) v1.64.0 (a SQLite driver written in pure Go, so no C compiler is needed).
- **For the full project** (your build task): Docker with the Compose plugin, the OpenPLC Runtime v3 ([source](https://github.com/thiagoralves/OpenPLC_v3)), PostgreSQL 17 with TimescaleDB, Node.js 22 and Next.js with the App Router. Docker was not available on the machine used to write this lesson, so the Compose parts below were **not run in this repo**. They follow the official documentation, which is linked at each step.

## The project in one picture

![Architecture diagram. Left, a grey "OT: plant floor" zone: a light sensor (discrete input 0) and a conveyor motor (coil 0, input register 0) wired to the OpenPLC runtime, which runs ladder logic and a Modbus server and keeps the bottle count in holding register 0. A blue arrow labelled "Modbus TCP, read-only" goes to the Go backend inside a dashed blue "docker compose up" boundary. The Go backend polls every second and serves a REST API; it inserts into PostgreSQL with TimescaleDB, and when the database is down it writes to a local buffer that is replayed later. A Next.js dashboard (status, OEE, downtime) calls GET /api on the backend. A grey dashed line labelled publish goes to an optional MQTT broker for an HMI screen](images/architecture.png)

*Read it left to right. Everything inside the dashed blue box starts with one `docker compose up`. Only one arrow touches the PLC, and it only reads.*

The parts and their jobs:

| Part | Job | Talks to |
|---|---|---|
| **OpenPLC runtime** | runs the machine logic: start/stop, bottle counter, temperature alarm | answers Modbus TCP requests |
| **Go backend** | polls the PLC every second, stores readings, detects state changes, serves the API | PLC (Modbus, read-only), PostgreSQL (SQL), dashboard (HTTP JSON) |
| **Local buffer** | holds readings while PostgreSQL is unreachable | a file on the backend's disk |
| **PostgreSQL + TimescaleDB** | the history: readings, events, downtime, shifts | backend only |
| **Next.js dashboard** | live status, today's numbers, OEE per shift, downtime list | backend API only |
| **MQTT broker** (bonus) | publishes the same values for an HMI or Node-RED | backend publishes, HMI subscribes |

Why this shape? It is the smallest version of what real plants run. The PLC keeps controlling the machine even if every IT system is down. The backend is the only bridge between OT and IT, so there is exactly one place to secure and one place to fix the register map. The dashboard never talks to the PLC, so a bug in the web app cannot stop a conveyor (lesson 11).

![Animation: a bottle passes a light sensor once per second; the OpenPLC counter in holding register 0 goes up; a blue packet with the timestamp travels to the Go backend and on to PostgreSQL, and the Next.js dashboard shows the new bottle count. Then PostgreSQL gets a red cross: packets now drop into an amber local buffer, which fills up to several readings while the dashboard says stale. When PostgreSQL returns, the buffered packets are replayed oldest first, the row grid fills in timestamp order with amber cells for replayed rows, and the dashboard returns to live with all 16 readings stored](images/data-flow.gif)

*Blue packets went straight to the database; amber packets waited in the buffer. The grid at the bottom right is the database table in timestamp order: no gaps and no reordering after the outage. That is the property your demo video must show.*

## Milestones and acceptance criteria

Build the project in six milestones. Each one ends with something that works and that you could show. Do not start the next one until the acceptance criteria of the current one pass. An **acceptance criterion** is a check anyone can run that says "done" or "not done", with no discussion.

![Animation: a list of six milestones on the left, ticked off one by one; on the right the system diagram grows with them: OpenPLC first, then the Go backend and PostgreSQL, then the buffer, then the Next.js dashboard, then a docker compose boundary around everything, and finally a README, diagram and video box](images/milestones.gif)

*Each step adds one part and one proof. The caption under each frame is that milestone's main acceptance criterion.*

### M1: machine logic in OpenPLC

- [ ] A start command runs the conveyor, a stop command stops it; the run state stays on after the start command is released (a **seal-in**, lesson 03).
- [ ] While the conveyor runs, a simulated light sensor pulses once per second and the bottle counter (holding register 0) goes up by one per pulse.
- [ ] A simulated motor temperature rises while running and falls while stopped; above a limit, an alarm coil turns on and the conveyor stops.
- [ ] From your laptop, the lesson 02 Go client reads the counter and temperature from the OpenPLC runtime on its Modbus port.

### M2: Go collector to PostgreSQL

- [ ] The backend polls every second and inserts one row per poll, with a UTC timestamp taken at the moment of the poll.
- [ ] Killing the PLC (or the simulator) does not crash the backend; it logs one "offline" event and reconnects by itself when the PLC is back.
- [ ] The register map lives in one config file or one Go file. Pointing the backend at a different address map needs no other code change.
- [ ] Counter resets are handled: if the count goes down, the backend records a reset event and does not compute negative production.

### M3: store and forward

- [ ] Stop PostgreSQL for 60 seconds while the backend runs, then start it again. Afterwards the table has one row for every second of the outage, with the original timestamps, in order.
- [ ] Replaying the buffer twice (for example after a crash during replay) creates no duplicate rows.
- [ ] Restarting the backend during an outage loses nothing: the buffer is a file, not a Go slice in memory.

### M4: Next.js dashboard

- [ ] The live page shows machine state, bottles this shift, motor temperature and OEE this shift, and updates within 2 seconds of a change.
- [ ] The OEE page shows availability, performance, quality and OEE for each shift of a chosen day, using the formulas from lesson 08.
- [ ] The downtime page lists every stop longer than a threshold, with its duration, and lets a supervisor pick a reason from a fixed list.
- [ ] When the backend is unreachable, the dashboard says so clearly instead of showing stale numbers as if they were live.

### M5: Docker Compose

- [ ] On a machine with only Docker and Git, `git clone` followed by `docker compose up --build` starts every service, and the dashboard shows live data within 2 minutes.
- [ ] Services start in the right order: the backend waits until PostgreSQL is healthy.
- [ ] Database data survives `docker compose down` followed by `docker compose up` (a named volume).
- [ ] No passwords are committed: they come from a `.env` file that is in `.gitignore`, with a `.env.example` committed instead.

### M6: README and demo video

- [ ] The README answers, in this order: what problem, what it looks like (screenshot or GIF), how to run it (one command), how it works (the architecture diagram), what you learned.
- [ ] A 2–3 minute video shows: conveyor start, counter moving, database outage with no data lost, OEE per shift, a downtime reason being set.
- [ ] Someone who has never seen the project can start it from the README alone. Ask a friend and watch them try, without helping.

## Suggested repository layout

A separate GitHub repository, not a folder in this learning repo:

```
mini-line-monitor/
├── README.md                 the project's front page (M6)
├── docker-compose.yml        every service (M5)
├── .env.example              variable names with harmless example values
├── docs/
│   ├── architecture.png
│   └── demo.gif              short loop for the README
├── plc/
│   ├── bottle_line.st        the program exported from OpenPLC Editor (M1)
│   └── register-map.md       every Modbus address and what it means
├── backend/                  Go module (M2, M3)
│   ├── Dockerfile
│   ├── go.mod
│   ├── cmd/collector/main.go
│   ├── internal/plc/         Modbus client and register map
│   ├── internal/store/       PostgreSQL writer and the file buffer
│   ├── internal/api/         HTTP handlers
│   └── migrations/           SQL files, numbered 001_..., 002_...
└── dashboard/                Next.js app (M4)
    ├── Dockerfile
    ├── package.json
    └── app/
        ├── layout.tsx        navigation shared by all pages
        ├── page.tsx          /          live status
        ├── oee/page.tsx      /oee       OEE per shift
        └── downtime/page.tsx /downtime  downtime list and reasons
```

Why this layout: each folder is one Compose service with its own `Dockerfile`, so the repo structure and the architecture diagram match one to one. `internal/` is the Go convention for packages that other modules may not import. The `app/` folder follows the Next.js App Router conventions: a folder is a URL segment, `page.tsx` makes it a public page, `layout.tsx` wraps its children ([project structure docs](https://nextjs.org/docs/app/getting-started/project-structure)).

## Machine logic in OpenPLC

### What it is

**OpenPLC** is an open-source PLC: the **OpenPLC Editor** is where you write the program in the IEC 61131-3 languages (ladder, structured text and others), and the **OpenPLC Runtime** runs it on a PC, a Raspberry Pi or in a Docker container and exposes its memory over Modbus TCP (lesson 04). For this project the runtime replaces a real PLC; the program is the same one you would load onto hardware.

### What the program must do

The bottle line has four jobs, each a few rungs of ladder logic (lesson 03):

1. **Start/stop with seal-in.** A start command sets the run output; the run output keeps itself on through its own contact; a stop command or an alarm breaks the circuit.
2. **Simulated sensor.** With no real sensor, two timers make a pulse: on for 0.3 s, off for 0.7 s, only while the conveyor runs. This is a standard **pulse generator** (blinker) built from two timers.
3. **Bottle counter.** A counter (CTU, count up) adds one on every rising edge of the sensor pulse and its value is copied into a 16-bit output word that clients read as a holding register.
4. **Simulated temperature and alarm.** Every second while running, add a little to a temperature word; while stopped, subtract a little, never below room temperature. If it passes the alarm limit, set an alarm coil and stop the line.

### The register map, and why it changes

In OpenPLC, a program's **located variables** (the `%` addresses) are what Modbus clients see. The OpenPLC Runtime v3 source ([`webserver/core/modbus.cpp`](https://github.com/thiagoralves/OpenPLC_v3)) maps them like this for its own Modbus server:

| OpenPLC address | IEC meaning | Modbus area and address |
|---|---|---|
| `%IX0.0` … | digital input bits | discrete inputs from 0 (`%IX0.0` = 0, `%IX0.7` = 7, `%IX1.0` = 8) |
| `%QX0.0` … | digital output bits | coils from 0 |
| `%IW0` … | analog input words | input registers from 0 |
| `%QW0` … | analog output words | holding registers from 0 |
| `%MW0` … | memory words | holding registers from 1024 |

Here is the catch. A value your program *calculates*, such as the simulated temperature, must live in an output or memory word; a program does not write its own input words, because the I/O layer refreshes them from hardware every scan. So with OpenPLC the simulated temperature is a holding register, not input register 0 as in the lesson 02 simulator. A suggested map for the project:

| Tag | OpenPLC | Modbus | Who writes it |
|---|---|---|---|
| `conveyor_run` | `%QX0.0` | coil 0 | the program (seal-in) |
| `temp_alarm` | `%QX0.1` | coil 1 | the program |
| `cmd_start` | `%QX0.2` | coil 2 | the operator panel (HMI) |
| `cmd_stop` | `%QX0.3` | coil 3 | the operator panel (HMI) |
| `bottle_count` | `%QW0` | holding register 0 | the program |
| `motor_temp_x10` | `%QW1` | holding register 1 | the program (simulated) |

With a real temperature input card, `motor_temp_x10` would come back to `%IW0`, input register 0. That is exactly why M2 asks for the register map in one place: the same backend must read the lesson 02 simulator during development (temperature in input register 0) and OpenPLC in the demo (holding register 1), with one config change. Write the final map in `plc/register-map.md`; it is the contract between the PLC and the software.

### How the demo drives it

The backend never writes. Start and stop come from somewhere else, as in a real plant:

- the HMI screen from lesson 09, writing `cmd_start` / `cmd_stop`;
- or the small `conveyor` tool from lesson 02, pointed at coil 2 or 3.

Two runtime details to check during M1, both from the OpenPLC Runtime v3 source: the runtime's Modbus server port is a setting with default `502`, and the default database ships with "start in run mode" set to false, so after loading a program you press **Start PLC** in the web interface (or enable start-in-run-mode in Settings, which matters for M5, where nobody should have to click). The web interface listens on port 8080; the account that ships with it has the username `openplc`. Change its password.

**Why factories split it this way.** Control logic lives in the PLC because the PLC is deterministic and keeps running when networks fail. Software reads results; it does not reimplement the logic. If your Go code ever needs to know "is the line running", it reads `conveyor_run`. It does not guess from the bottle count.

## Go backend and PostgreSQL

### What it is

One Go program, three jobs: **collect** (poll the PLC every second), **store** (write to PostgreSQL, or to the buffer when PostgreSQL is down), **serve** (the JSON API for the dashboard). The lab slice below already does collect and serve, with SQLite instead of PostgreSQL.

### What happens every second

1. A `time.Ticker` fires (lesson 02).
2. The collector reads coil 0, the bottle count and the temperature, and stamps the reading with the current UTC time. The timestamp is taken **at poll time**, never at insert time, because inserts may happen minutes later during a replay.
3. It compares with the previous reading: did the run state change? did the count go down (a reset)? did the PLC just come back? Each change becomes an event row.
4. It tries to insert into PostgreSQL. If that fails, the reading is appended to the buffer file instead.
5. A separate goroutine replays the buffer, oldest first, whenever the database is reachable again. While the buffer is not empty, new readings also go to the buffer, so the order never changes.

The replay must be **idempotent**: replaying the same reading twice must not create two rows. Give the readings table a primary key on `(line_id, ts)` and insert with `ON CONFLICT DO NOTHING`. Then a crash halfway through a replay is harmless: the next replay skips rows that already exist.

### Data model

A starting point, using the patterns from lessons 07 and 08:

```sql
CREATE TABLE readings (
  line_id      text        NOT NULL,
  ts           timestamptz NOT NULL,          -- poll time, UTC
  running      boolean     NOT NULL,
  bottle_count integer     NOT NULL,          -- raw PLC counter, may reset
  motor_temp_c real        NOT NULL,
  temp_alarm   boolean     NOT NULL,
  PRIMARY KEY (line_id, ts)
);
-- make it a TimescaleDB hypertable on ts, as in lesson 07

CREATE TABLE events (
  line_id text        NOT NULL,
  ts      timestamptz NOT NULL,
  kind    text        NOT NULL,   -- plc_online, plc_offline, line_started, line_stopped, counter_reset, temp_alarm
  detail  text        NOT NULL DEFAULT ''
);

CREATE TABLE shifts (
  name        text PRIMARY KEY,   -- morning, afternoon, night
  starts_at   time NOT NULL,
  ends_at     time NOT NULL,
  target_bpm  integer NOT NULL    -- ideal bottles per minute, for OEE performance
);

CREATE TABLE downtime (
  id          bigserial PRIMARY KEY,
  line_id     text        NOT NULL,
  started_at  timestamptz NOT NULL,
  ended_at    timestamptz,                    -- NULL while the line is still stopped
  reason_code text,                           -- NULL until a supervisor picks one
  comment     text
);
```

Design notes:

- **Store the raw counter, compute production later.** Bottles in a period = sum of positive differences between consecutive counts, treating a drop as a reset. Storing raw values means you can fix the calculation later without losing data.
- **`timestamptz` everywhere.** PostgreSQL stores it as UTC and converts on output; shift boundaries are then computed in the plant's time zone in one place.
- **Downtime rows come from events.** `line_stopped` opens a row, `line_started` closes it. The reason is filled in by a person on the dashboard, because only people know why the line stopped (lesson 08).

### API endpoints

| Method and path | Returns | Used by |
|---|---|---|
| `GET /api/health` | `200 OK` when the process runs and can reach PostgreSQL | Compose healthcheck |
| `GET /api/status` | PLC online, latest reading, current shift's count and OEE | live page, every 1–2 s |
| `GET /api/readings?from=…&to=…&step=1m` | time series, downsampled per step | trend chart |
| `GET /api/oee?date=2026-12-11` | availability, performance, quality, OEE per shift | OEE page |
| `GET /api/downtime?from=…&to=…` | downtime rows with duration and reason | downtime page |
| `PATCH /api/downtime/{id}` | sets `reason_code` and `comment` | downtime page |
| `GET /api/events?limit=50` | latest events | live page |

`PATCH /api/downtime/{id}` writes to the database, never to the PLC. No endpoint writes to the PLC. If you later add remote start/stop, it belongs in the HMI with its own authentication and an audit log, not in the reporting API (lesson 11).

**Web developer comparison.** This is an ordinary REST backend. The only unusual part is the source of truth: instead of users submitting forms, a machine produces a row every second whether anyone is watching or not.

## Next.js dashboard

### What it is

The dashboard is for supervisors and managers, not operators: they want to know how the line is doing, not to control it. It is the part closest to what you already do as a web developer, so it is where your polish shows most.

![Wireframe of the live page: a dark top bar with "Mini Line Monitor" and tabs Live, OEE and Downtime; four tiles for machine state (RUNNING since 14:02, green), bottles this shift (4 812 of target 5 400), motor temperature (45.2 °C, alarm at 80 °C) and OEE this shift (78 %, A 94, P 86, Q 97); below, a line chart of bottles per minute over the last 60 minutes with an 8-minute stop outlined in amber, and a list of recent events](images/dashboard-wireframe.png)

*A wireframe, not a screenshot: the numbers are placeholders. Four tiles answer the four first questions (is it running, how much, is it healthy, how well), then the chart shows the last hour and the list says what happened.*

### Pages

| Route | File | Content | Refresh |
|---|---|---|---|
| `/` | `app/page.tsx` | four status tiles, last-hour chart, recent events | poll `/api/status` every 1–2 s |
| `/oee` | `app/oee/page.tsx` | day picker; per shift: availability, performance, quality, OEE | on load and on date change |
| `/downtime` | `app/downtime/page.tsx` | table of stops with duration, reason drop-down, comment | on load and after each edit |

### How the App Router fits

From the Next.js documentation:

- A folder inside `app/` is a URL segment, and a `page.tsx` file makes that segment a public page. `layout.tsx` wraps all pages below it, which is where the top navigation goes.
- Layouts and pages are **Server Components** by default: they run on the server, can `await` data before rendering, and send no JavaScript for themselves to the browser. The OEE and downtime pages fit this model well.
- A component that needs state, effects or browser APIs starts with the `"use client"` directive. The live tiles need that, because they re-fetch every second.

So a sensible split is: `app/page.tsx` (server) renders the layout and the first data; a small `LiveTiles` client component polls a Next.js route handler, `app/api/status/route.ts`, with `setInterval` inside `useEffect` and re-renders the tiles. The route handler runs on the server and forwards the request to `process.env.BACKEND_URL` (`http://backend:8080` inside Compose), so the browser never needs the backend's address. Only variables prefixed `NEXT_PUBLIC_` reach browser code, and they are inlined at `next build` time, so do not use them for a URL that only resolves inside the Compose network.

**Polling or push?** Polling `/api/status` every 1–2 seconds is simple, easy to debug, and plenty for one line. Server-sent events or WebSockets are worth it for many lines or many viewers; for this project, polling is the honest choice, and you can say why in the README.

**Accessibility and states.** Do not encode state by colour alone: "RUNNING" in green and "STOPPED" in red should also differ in text. Show a clear "backend unreachable" banner and a "last updated" time, so a frozen screen is never mistaken for a quiet line.

## Docker Compose

### What it is

**Docker Compose** runs several containers as one application, described in one YAML file. `docker compose up` builds and starts them all on a private network where each service is reachable by its service name (the backend connects to `postgres:5432`, not to `localhost`). For a portfolio project this is the difference between "clone, read three pages of setup, give up" and "clone, one command, it works".

### Services

| Service | Image or build | Ports on your laptop | Notes |
|---|---|---|---|
| `openplc` | built from the [OpenPLC_v3](https://github.com/thiagoralves/OpenPLC_v3) repository's `Dockerfile` | `8080` (web UI) | Modbus on 502 inside the Compose network; its README runs it with `--privileged` |
| `postgres` | `timescale/timescaledb:2.32.3-pg17` | none needed | named volume for data, healthcheck with `pg_isready` |
| `backend` | `./backend` (Go, `golang:1.27-alpine` to build) | `8081` | waits for `postgres` to be healthy; volume for the buffer file |
| `dashboard` | `./dashboard` (`node:22-alpine`) | `3000` | talks to `backend` by service name |
| `mosquitto` (bonus) | `eclipse-mosquitto` | `1883` | needs a config file with a listener (lesson 06) |

Image tags were checked on Docker Hub while writing this lesson; pin exact versions in your file so the demo still works a year from now.

### A starting `docker-compose.yml`

Not run in this repo (no Docker on the writing machine). The syntax follows the [Compose services reference](https://docs.docker.com/reference/compose-file/services/) and the [startup order guide](https://docs.docker.com/compose/how-tos/startup-order/).

```yaml
services:
  openplc:
    build: ./openplc            # a clone or git submodule of OpenPLC_v3
    privileged: true
    ports:
      - "8080:8080"

  postgres:
    image: timescale/timescaledb:2.32.3-pg17
    environment:
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
      POSTGRES_DB: line
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U $${POSTGRES_USER} -d $${POSTGRES_DB}"]
      interval: 10s
      timeout: 10s
      retries: 5
      start_period: 30s

  backend:
    build: ./backend
    environment:
      PLC_URL: tcp://openplc:502
      DATABASE_URL: postgres://${POSTGRES_USER}:${POSTGRES_PASSWORD}@postgres:5432/line
      BUFFER_PATH: /data/buffer.db
    volumes:
      - buffer:/data
    ports:
      - "8081:8080"
    depends_on:
      postgres:
        condition: service_healthy
      openplc:
        condition: service_started
    restart: unless-stopped

  dashboard:
    build: ./dashboard
    environment:
      BACKEND_URL: http://backend:8080
    ports:
      - "3000:3000"
    depends_on:
      - backend

volumes:
  pgdata:
  buffer:
```

What to notice:

- `$${POSTGRES_USER}` with two dollar signs: Compose would otherwise substitute the variable itself when reading the file; `$$` passes a literal `$` so the shell inside the container expands it. This form is taken from the Compose startup-order guide.
- `${POSTGRES_USER}` with one dollar sign is filled from your `.env` file. Commit `.env.example`, never `.env`.
- `condition: service_healthy` makes the backend wait for the healthcheck to pass, not just for the container to exist. The other conditions are `service_started` and `service_completed_successfully`.
- `restart: unless-stopped` brings the backend back after a crash, but not after you stop it on purpose.
- The **buffer is a named volume**. If it lived only inside the container, `docker compose up --build` during an outage would delete the buffered readings, and M3's "nothing lost" would be false.

### The outage test

M3's acceptance test with Compose, for your demo:

```bash
docker compose stop postgres      # outage starts; the backend keeps polling into the buffer
sleep 60
docker compose start postgres     # the backend replays the buffer
```

Then count the rows for that minute in PostgreSQL: there should be about 60.

## README and demo video

### The README

Your project README is a landing page for a busy person. A recruiter or hiring engineer gives it about a minute. In order:

1. **One sentence**: what it is. "A monitoring system for a simulated bottling line: PLC → Go → PostgreSQL → Next.js, with no data lost during outages."
2. **A GIF or screenshot** of the dashboard, right under the title.
3. **Quick start**: `git clone …` and `docker compose up --build`, then which URL to open.
4. **Architecture**: the diagram and three lines on each part.
5. **Things that were hard**: store and forward, counter resets, the register map. This is the part engineers read most closely, because it shows how you think.
6. **What you would do next**: anomaly detection and predictive maintenance (lessons 13 and 14), a camera for quality control, an LLM assistant.

### The demo video

Two to three minutes, screen recording with your voice. The story:

| Time | Show | Say |
|---|---|---|
| 0:00–0:20 | the architecture diagram | the problem and the five parts |
| 0:20–0:50 | press start on the HMI; dashboard tiles change to RUNNING; the count moves | data path PLC → backend → database → browser |
| 0:50–1:40 | `docker compose stop postgres`; dashboard shows the outage banner; wait; start it again; the chart fills the gap | store and forward, original timestamps, no duplicates |
| 1:40–2:10 | stop the line, then open the downtime page and pick a reason | where downtime reasons come from |
| 2:10–2:40 | the OEE page for today, per shift | availability × performance × quality |
| 2:40–3:00 | the repo and the README | how to run it, what is next |

Recording tips: use [OBS Studio](https://obsproject.com/) or your desktop's built-in screen recorder; record at 1080p; enlarge the browser and terminal font; rehearse once; cut dead time. Put the video on a platform that plays without login, link it at the top of the README, and include a short GIF of the same flow for people who will not click play.

## Hands-on lab: the first working slice

The full stack needs Docker. This lab builds the part that does not: the Go collector, polling the lively bottle-line simulator from lesson 02 once per second, writing every reading into SQLite, logging online/offline and start/stop events, and serving the JSON API the dashboard will use. SQLite stands in for PostgreSQL here; swapping it is part of M2 and M3.

Every command below was run while writing this lesson and the outputs are real. (While writing, other lessons' simulators were already using ports 5020 and 8080 on the same machine, so the run used 5060 and 8160; the ports in the commands and outputs below are written as the 5020 and 8080 you will use. Nothing else was changed.)

| File | What it is |
|---|---|
| [`collector/main.go`](lab/collector/main.go) | flags, the 1-second poll loop, event detection, HTTP routes |
| [`collector/plc.go`](lab/collector/plc.go) | the register map in one block, and a read-only Modbus reader that reconnects |
| [`collector/store.go`](lab/collector/store.go) | SQLite schema, inserts and queries |
| [`collector/go.mod`](lab/collector/go.mod) | Go 1.27.4, simonvetter/modbus v1.6.4, modernc.org/sqlite v1.64.0 |

### Step 1: start the line simulator

In a first terminal, from the repository root:

```bash
uv run --with pymodbus==3.16.2 python phase-1-data-and-protocols/02-modbus-tcp/lab/line_simulator.py
```

Expected output (pymodbus 3.16 prints a deprecation notice for the data-block classes; it is harmless):

```
ModbusDeviceContext, ModbusSequentialDataBlock, ModbusSparseDataBlock are deprecated and will be removed in v4.
Please convert to SimData/SimDevice.
Please read https://pymodbus.readthedocs.io/en/dev/source/upgrade_40.html#convert-to-simdata-simdevice
ModbusServerContext is deprecated and will be removed in v4.
Please convert to SimData/SimDevice.
Please read https://pymodbus.readthedocs.io/en/dev/source/upgrade_40.html#convert-to-simdata-simdevice
Bottle line simulator on port 5020 (coil 0 = run, write 0 to stop)
```

The conveyor starts running: one bottle per second, the count in holding register 0 starts at 120.

### Step 2: start the collector

In a second terminal:

```bash
cd project/12-mini-line-monitor/lab/collector
go run . -plc tcp://localhost:5020 -db line.db -http :8080
```

Expected output:

```
2026/12/11 18:30:54 collector polling tcp://localhost:5020, API on :8080
2026/12/11 18:30:55 PLC online: count=126 temp=46.0 C
```

The first `go run` downloads the modules and compiles, which takes a little while.

### Step 3: ask the API

In a third terminal:

```bash
curl -s localhost:8080/api/status
```

Expected output (your timestamps and values will differ):

```json
{"plc_online":true,"latest":{"ts":"2026-12-11T11:31:02.884372539Z","running":true,"sensor":false,"bottle_count":133,"motor_temp_c":47.1}}
```

### Step 4: pull the plug

Stop the simulator with Ctrl+C in the first terminal. The collector does not crash; it logs one line:

```
2026/12/11 18:31:03 PLC offline: EOF
```

and the API reports it, still showing the last good reading:

```bash
curl -s localhost:8080/api/status
```

```json
{"plc_online":false,"last_error":"connect tcp://localhost:5020: dial tcp [::1]:5020: connect: connection refused","latest":{"ts":"2026-12-11T11:31:02.884372539Z","running":true,"sensor":false,"bottle_count":133,"motor_temp_c":47.1}}
```

`EOF` (end of file) means the simulator closed the connection in the middle of a request. On the next polls the collector tries to reconnect and gets `connection refused`, because nothing is listening on the port.

### Step 5: bring it back

Start the simulator again (step 1). Within a second:

```
2026/12/11 18:31:07 PLC online: count=120 temp=45.2 C
```

```bash
curl -s "localhost:8080/api/readings?limit=3"
curl -s localhost:8080/api/events
```

```json
[{"ts":"2026-12-11T11:31:12.883443266Z","running":true,"sensor":true,"bottle_count":125,"motor_temp_c":45.5},{"ts":"2026-12-11T11:31:11.883393676Z","running":true,"sensor":true,"bottle_count":124,"motor_temp_c":45.4},{"ts":"2026-12-11T11:31:10.884406916Z","running":true,"sensor":true,"bottle_count":123,"motor_temp_c":45.4}]
[{"ts":"2026-12-11T11:31:07.881888768Z","kind":"plc_online","detail":""},{"ts":"2026-12-11T11:31:03.883066622Z","kind":"plc_offline","detail":"EOF"},{"ts":"2026-12-11T11:30:55.887783631Z","kind":"plc_online","detail":""}]
```

Look closely at two things, because they are M2 work for you:

- **The count went from 133 down to 120.** The restarted simulator began counting from 120 again, like a PLC after a power cycle. The collector stores what it reads; it does not yet notice the reset. Production computed as "last count minus first count" would now be wrong.
- **`sensor` is `true` in every row after the restart** (and was `false` in every row before it). The sensor is ON for 0.3 s of each second and the collector polls once per second at nearly the same point of the cycle, so it keeps catching the same phase. Lesson 02 explains this aliasing; it is why the collector reads the PLC's counter and treats the sensor bit as a display value only.

### Step 6: look inside the database

Stop the simulator with Ctrl+C, wait a second so the collector logs it, then stop the collector too. Read the SQLite file with Python's built-in `sqlite3` module (no extra install):

```bash
python3 -c "
import sqlite3; c = sqlite3.connect('line.db')
print(c.execute('select count(*), min(ts), max(ts) from readings').fetchone())
for r in c.execute('select ts, kind, detail from events order by ts'): print(r)
"
```

Expected output:

```
(14, '2026-12-11T11:30:55.884908349Z', '2026-12-11T11:31:12.883443266Z')
('2026-12-11T11:30:55.887783631Z', 'plc_online', '')
('2026-12-11T11:31:03.883066622Z', 'plc_offline', 'EOF')
('2026-12-11T11:31:07.881888768Z', 'plc_online', '')
('2026-12-11T11:31:13.880975019Z', 'plc_offline', 'EOF')
```

14 readings in 18 seconds: the 4-second gap is the simulator outage. Those seconds are lost forever, because the PLC itself was unreachable; no buffer can fix that. The buffer of M3 protects against the *database* being down while the PLC is still readable, which is the common case. The last event is the simulator being stopped at the start of this step.

### Your build tasks from here

1. **M2:** replace `store.go` with a PostgreSQL writer (`github.com/jackc/pgx` is the usual Go driver), add the `counter_reset` event, and move the register map into a config file.
2. **M3:** keep SQLite, but as the buffer: when the PostgreSQL insert fails, write to SQLite; a goroutine replays and deletes rows after a successful `ON CONFLICT DO NOTHING` insert.
3. **M1, M4, M5, M6** as described above.

## Common mistakes

- **`connect: connection refused`** from the collector at start-up. Nothing listens on the PLC port. Start the simulator (or OpenPLC) first, and use the same port on both sides.
- **`listen tcp :8080: bind: address already in use`.** Another program, often an earlier collector or the OpenPLC web interface, already uses the port. Pick another one with `-http :8081`, or find the program with `ss -ltnp | grep 8080`.
- **Production goes negative after a PLC restart.** The counter reset. Detect a drop in the raw count and treat it as a reset (M2).
- **Duplicate rows after a replay.** The insert is not idempotent. Add a primary key on `(line_id, ts)` and `ON CONFLICT DO NOTHING`.
- **Readings replayed with the replay time.** The timestamp must be taken when the PLC was read and stored with the reading in the buffer, not set by `now()` when the row finally reaches PostgreSQL.
- **The backend starts before PostgreSQL is ready, and exits.** `depends_on` with a plain list only waits for the container to start. Use `condition: service_healthy` with a healthcheck, and still let the backend retry on its own.
- **`localhost` inside a container.** In Compose, `localhost` is the container itself. Use the service name: `postgres:5432`, `openplc:502`, `backend:8080`.
- **OpenPLC answers but all values are zero.** The program is loaded but not running. Press Start PLC in the web interface, or enable start in run mode.
- **Temperature reads as a constant 0 from OpenPLC.** You are reading input register 0, but the simulated temperature lives in holding register 1 (`%QW1`). Fix the register map, not the code.

## Check your understanding

1. The dashboard must never write to the PLC. Where do start and stop commands come from in this project, and why there?

   <details><summary>Answer</summary>From the operator panel (the HMI of lesson 09) or a separate tool, writing the command coils that the PLC program reads. Control stays with the people at the machine and with the PLC logic; the reporting stack (backend API and dashboard) stays read-only toward the PLC, so a web bug or a stolen dashboard login cannot move a conveyor.</details>

2. PostgreSQL is down for 60 seconds. Name three properties the buffer must have so that M3 passes.

   <details><summary>Answer</summary>It is stored on disk, not only in memory, so a backend restart does not lose it; it keeps the original poll timestamps and replays oldest first, with new readings queued behind it while it is not empty; and the replay is idempotent (primary key plus `ON CONFLICT DO NOTHING`), so a crash during replay creates no duplicates.</details>

3. Why is the simulated temperature in holding register 1 with OpenPLC, but in input register 0 with the lesson 02 simulator?

   <details><summary>Answer</summary>In OpenPLC, input words (`%IW`) are filled by the I/O layer from hardware; a value the program calculates must live in an output or memory word, and `%QW1` is holding register 1 on OpenPLC's Modbus server. A Python simulator can put any value in any area. On real hardware with a temperature input card, the value would be in `%IW0`, input register 0 again.</details>

4. In the lab, `sensor` had the same value in every row of one simulator run (all `false` before the restart, all `true` after it). Is the collector broken? What should the backend use to count bottles?

   <details><summary>Answer</summary>No. The 0.3-second sensor pulse and the 1-second poll are in step, so every poll lands in the same phase of the cycle (aliasing). The PLC scans every few milliseconds and counts every pulse into holding register 0; the backend should compute production from that counter.</details>

5. In `docker-compose.yml`, what is the difference between `depends_on: [postgres]` and `depends_on: {postgres: {condition: service_healthy}}`?

   <details><summary>Answer</summary>The short form only waits until the PostgreSQL container has started, which can be seconds before the database accepts connections. The long form waits until the service's healthcheck (here `pg_isready`) passes.</details>

## Further reading

- [Docker Compose documentation](https://docs.docker.com/compose/) — concepts and the `docker compose` command.
- [Compose file reference: services](https://docs.docker.com/reference/compose-file/services/) — `build`, `ports`, `environment`, `volumes`, `depends_on`, `restart`.
- [Control startup order in Compose](https://docs.docker.com/compose/how-tos/startup-order/) — `service_healthy` and the `pg_isready` healthcheck used above.
- [Next.js App Router](https://nextjs.org/docs/app) and [Server and Client Components](https://nextjs.org/docs/app/getting-started/server-and-client-components) — pages, layouts, `"use client"`.
- [Next.js project structure](https://nextjs.org/docs/app/getting-started/project-structure) — the folder and file conventions.
- [OpenPLC Runtime v3 source](https://github.com/thiagoralves/OpenPLC_v3) — install script, `Dockerfile`, and `webserver/core/modbus.cpp` for the address mapping.
- [Autonomy Logic (OpenPLC)](https://autonomylogic.com/) — the OpenPLC project site, with the editor download.
- [simonvetter/modbus](https://github.com/simonvetter/modbus) — the Go Modbus client.
- [modernc.org/sqlite](https://pkg.go.dev/modernc.org/sqlite) — the pure-Go SQLite driver used in the lab.
- [PostgreSQL documentation](https://www.postgresql.org/docs/current/) and [date/time types](https://www.postgresql.org/docs/current/datatype-datetime.html) — `timestamptz`.
- [TimescaleDB documentation](https://docs.timescale.com/) — hypertables and continuous aggregates.
- [Go time.Ticker](https://pkg.go.dev/time#Ticker) — the 1-second poll loop.
- [Backend roadmap (roadmap.sh)](https://roadmap.sh/backend), [Go roadmap](https://roadmap.sh/golang), [Next.js roadmap](https://roadmap.sh/nextjs), [Docker roadmap](https://roadmap.sh/docker) — the wider skills this project exercises.

## Image credits

| File | Source | Author | Licence |
|---|---|---|---|
| `bottling-line-conveyors.jpg` | [Krostitzer Brauerei - Abfuellung.jpg](https://commons.wikimedia.org/wiki/File:Krostitzer_Brauerei_-_Abfuellung.jpg) | ChristianBier | CC BY-SA 3.0 |

The diagrams and GIFs are generated by [`tools/animations/proj_architecture.py`](../../tools/animations/proj_architecture.py), [`proj_data_flow.py`](../../tools/animations/proj_data_flow.py), [`proj_milestones.py`](../../tools/animations/proj_milestones.py) and [`proj_dashboard_wireframe.py`](../../tools/animations/proj_dashboard_wireframe.py), and are released with this repository.
