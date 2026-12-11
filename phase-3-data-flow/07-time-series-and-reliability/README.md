# 07 · Time series and reliability

[← Previous: MQTT and Node-RED](../06-mqtt-and-node-red/) · [Curriculum](../../README.md) · [Next: OEE and production context →](../08-oee-and-production-context/)

The bottle line now publishes its values every second. In this lesson you store them so they can be charted and summed later, and you make sure none are lost when the network or the database has a bad minute. You will design time-series tables in real PostgreSQL, compare two table shapes, roll one-second data up into one-minute rows, drop old data the cheap way, and build a store-and-forward collector that survives a database outage without losing or reordering a single reading.

![Four screens of a plant control system showing live values next to drawings of turbines, pumps and pipes](images/scada-chiller-plant.jpg)

*An operator desk in a power and chiller plant. Every small green or black box on these screens is a live value that changes every second or so. Behind screens like these sits a time-series store (often called a **historian**) that keeps every value with its timestamp, so the trend for last night can be drawn this morning.*

## What you will learn

- [Time-series table design](#time-series-table-design)
- [TimescaleDB](#timescaledb)
- [Downsampling and retention](#downsampling-and-retention)
- [Buffering when the connection drops (store and forward)](#buffering-when-the-connection-drops-store-and-forward)
- [Hands-on lab](#hands-on-lab)
- [Common mistakes](#common-mistakes)
- [Check your understanding](#check-your-understanding)
- [Further reading](#further-reading)
- [Image credits](#image-credits)

## Before you start

From lesson 06 you know that the gateway publishes `plant1/line1/filler/bottle_count`, `motor_temp` and `running` as JSON with a timestamp. A subscriber that writes these into a database is the starting point of this lesson.

| Tool | Version | Used for |
|---|---|---|
| Go | 1.27.4 | `runsql` (a tiny psql stand-in) and the store-and-forward collector |
| `github.com/jackc/pgx/v5` | v5.13.0 | PostgreSQL driver for Go |
| `modernc.org/sqlite` | v1.64.0 | SQLite driver written in pure Go (no C compiler needed) |
| Node.js | 22.23.3 | runs the database |
| `@electric-sql/pglite-socket` | 0.3.3 (PGlite 0.6.3) | real PostgreSQL compiled to WebAssembly, served on a normal Postgres port |

**Why PGlite?** Docker and a system PostgreSQL are not available on every laptop. **PGlite** is the PostgreSQL source code compiled to WebAssembly, and `pglite-server` exposes it on TCP port 5432 like a normal server, so any Postgres driver can connect. In this lab it reports itself as:

```text
PostgreSQL 19.0 (PGlite 0.6.3) on wasm32-unknown-emscripten, compiled by emcc (...) 6.0.13 (...), 32-bit
```

Everything in the SQL files is plain PostgreSQL and runs the same on a normal server. PGlite cannot load the TimescaleDB extension, so the TimescaleDB section shows the official install steps and SQL marked "not run in this repo".

## Time-series table design

### What it is

**Time-series data** is a stream of measurements, each stamped with the time it was taken: the motor temperature at 13:00:01, at 13:00:02, and so on. Three things make it different from the user and order tables you know:

- rows are only **appended**, almost never updated;
- there are **many** of them: one tag sampled every second is 86,400 rows a day, and a plant has thousands of tags;
- almost every query has a **time range**: "the last hour", "yesterday's night shift".

A **tag** is plant language for one named value, for example `motor_temp` of the filler. (In lesson 06 the same thing was a topic or a metric.)

There are two common table shapes:

![The same second of data stored as three narrow rows and as one wide row](images/narrow-vs-wide.png)

*Narrow: one row per machine, tag and timestamp. Wide: one row per timestamp with one column per tag. The size numbers come from the lab below.*

- **Narrow** (also called "long" or "entity-attribute-value"): `(ts, machine, tag, value)`. A new tag needs no schema change, and one table holds every machine. The price: three times the rows for three tags, the machine and tag names repeated in every row, and every value squeezed into one type (`double precision`).
- **Wide**: `(ts, bottle_count, motor_temp, running)`. Compact and typed, and one row is a complete snapshot of the machine. The price: a new sensor means `ALTER TABLE`, and different machine types need different tables.

### What happens step by step

When a query like "average motor temperature between 13:00 and 14:00" runs:

1. PostgreSQL looks for an index that matches the `WHERE` clause. With a primary key `(machine, tag, ts)`, the rows of one tag are stored in time order inside the index, so the database jumps to `filler / motor_temp / 13:00` and reads forward until 14:00.
2. If the table is **partitioned** by time (split into one physical table per day, see below), PostgreSQL first throws away every partition whose time range cannot match. This is called **partition pruning**.
3. Only the 3,600 matching rows are read and averaged.

Without a time filter, PostgreSQL has no choice but to read every partition from start to end (a **sequential scan**). That is fine for a few thousand rows and painful for a few billion.

**Partitioning** in PostgreSQL means declaring one parent table with `PARTITION BY RANGE (ts)` and attaching child tables, each holding one range (here one day). Your queries still use the parent name; the database routes inserts and reads to the right child.

### On the bottle line

The lab creates both shapes and fills them with two days of one-second samples for the filler: 172,800 wide rows, or 518,400 narrow rows (three tags). Then it asks the same question of both:

```text
> SELECT round(avg(value)::numeric, 2) AS avg_temp, count(*) AS samples
avg_temp  samples
43.87     3600
(SELECT 1, 1 rows shown, 2 ms)

> SELECT round(avg(motor_temp)::numeric, 2) AS avg_temp, count(*) AS samples
avg_temp  samples
43.87     3600
(SELECT 1, 1 rows shown, 1 ms)
```

The same answer, both fast, because both use an index on time. The query plan shows that only the Dec 10 partition is touched:

```text
Aggregate
  ->  Bitmap Heap Scan on readings_2026_12_10 readings
        ...
        ->  Bitmap Index Scan on readings_2026_12_10_pkey
```

The difference is size: 12 MB for the wide table, 69 MB for the narrow one, mostly because `'filler'` and `'motor_temp'` are stored again in every row and in the primary key index.

A second lesson from the lab: "show the latest value of every tag", the question every dashboard tile asks. The obvious `SELECT DISTINCT ON (tag) ... ORDER BY tag, ts DESC` took 859 ms because it read all 518,400 rows. Asking the index for "the newest row of this tag" once per tag took 1 ms.

### Why factories do it this way

Plants usually store raw tags narrow, because tags are added all the time and nobody wants a schema migration for each new sensor. Machine-level summaries (one row per machine per minute, per shift) are often wide, because they have a fixed set of columns and are read by reports. Either way the rules are the same: every row has a timestamp in UTC (`timestamptz`), every index leads with what you filter on (machine, tag) and ends with time, and every query has a time range.

### Compared with what you know

- The narrow table is the same shape as an event log or an analytics table (`user_id, event, value, created_at`), and the same advice applies: index `(user_id, created_at)` and always filter on time.
- Partitioning by day is like the per-day log files that `logrotate` creates: you never search all of them if you know the date, and deleting an old day is deleting one file.
- If you have used MongoDB's time-series collections or InfluxDB, the narrow table is roughly their "measurement + tags + field" model written as plain SQL.

## TimescaleDB

### What it is

**TimescaleDB** is a PostgreSQL extension for time-series data, made by the company now called Tiger Data. It keeps everything you know from PostgreSQL (SQL, indexes, joins, `pgx`, backups) and adds three things that this lesson builds by hand in plain SQL:

| You build by hand in the lab | TimescaleDB gives you |
|---|---|
| A table `PARTITION BY RANGE (ts)` and one partition per day, created by you | a **hypertable**: one table split automatically into **chunks** by time |
| An `INSERT ... SELECT date_bin(...) GROUP BY` job that you run from cron | a **continuous aggregate**: a materialized view with `time_bucket()` that refreshes itself on a schedule |
| `DROP TABLE readings_2026_12_09` when a day gets too old | a **retention policy**: `add_retention_policy()` drops old chunks in the background |

![A hypertable split into daily chunks: inserts go to the newest chunk, a time filter scans only one chunk, retention drops the oldest chunk](images/hypertable-chunks.gif)

*One table for SQL, many chunks on disk. Watch which chunks light up in each phase: new rows, then a query for the last hour, then retention.*

### What happens step by step

1. You create a normal table and turn it into a hypertable. TimescaleDB partitions it by the time column. The default chunk interval is 7 days; you can make it smaller for very busy tables.
2. On every insert, TimescaleDB finds the chunk for that timestamp and creates it if it does not exist yet. Recent chunks are small and hot, which keeps their indexes in memory.
3. A query with a time filter skips chunks that cannot match (the same idea as partition pruning).
4. Background jobs refresh continuous aggregates and drop old chunks according to the policies you set.

### On the bottle line (not run in this repo)

TimescaleDB cannot be loaded into PGlite, so the SQL below was **not executed** while writing this lesson. It follows the official API reference linked in Further reading.

Install on Ubuntu (official steps, abbreviated, not run in this repo):

```bash
sudo apt install gnupg postgresql-common apt-transport-https lsb-release wget
sudo /usr/share/postgresql-common/pgdg/apt.postgresql.org.sh
echo "deb https://packagecloud.io/timescale/timescaledb/ubuntu/ $(lsb_release -c -s) main" | sudo tee /etc/apt/sources.list.d/timescaledb.list
wget --quiet -O - https://packagecloud.io/timescale/timescaledb/gpgkey | sudo gpg --dearmor -o /etc/apt/trusted.gpg.d/timescaledb.gpg
sudo apt update
sudo apt install timescaledb-2-postgresql-18 postgresql-client-18
sudo timescaledb-tune
sudo systemctl restart postgresql
```

Then, in `psql` (not run in this repo):

```sql
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- TimescaleDB 2.20 and newer: create the hypertable directly.
CREATE TABLE readings (
    ts      timestamptz      NOT NULL,
    machine text             NOT NULL,
    tag     text             NOT NULL,
    value   double precision NOT NULL
) WITH (
    tsdb.hypertable,
    tsdb.partition_column = 'ts',
    tsdb.chunk_interval   = '1 day'
);

-- Older versions: create a plain table, then convert it.
-- SELECT create_hypertable('readings', 'ts', chunk_time_interval => INTERVAL '1 day');

-- One-minute summary that keeps itself up to date.
CREATE MATERIALIZED VIEW readings_1m
WITH (timescaledb.continuous) AS
SELECT time_bucket('1 minute', ts) AS bucket,
       machine, tag,
       avg(value) AS avg, min(value) AS min, max(value) AS max, count(*) AS samples
FROM readings
GROUP BY bucket, machine, tag
WITH NO DATA;

-- Refresh every minute, looking back one day.
SELECT add_continuous_aggregate_policy('readings_1m',
    start_offset      => INTERVAL '1 day',
    end_offset        => INTERVAL '1 minute',
    schedule_interval => INTERVAL '1 minute');

-- Keep raw rows 7 days, summaries 2 years.
SELECT add_retention_policy('readings',    drop_after => INTERVAL '7 days');
SELECT add_retention_policy('readings_1m', drop_after => INTERVAL '2 years');
```

Two details from the documentation worth knowing:

- A retention policy drops **whole chunks** that are entirely older than `drop_after`. A chunk that is only partly past the cutoff waits for a later run.
- If a continuous aggregate is refreshed over a time range whose raw data has already been dropped, its buckets for that range are removed too. Keep the refresh window (`start_offset`) shorter than the raw retention (`drop_after`), as above: 1 day against 7 days.

### Why factories use it

A historian is the oldest piece of software in many plants, and the traditional ones are proprietary databases with their own query languages. TimescaleDB is attractive for new systems because it stores time series efficiently and still speaks SQL, so the OEE report in lesson 08 can `JOIN` sensor data with the shift table and the product table in one query. Dedicated time-series databases (InfluxDB, QuestDB and others) are the alternative; they can be faster for pure time-series work but make relational joins harder.

### Compared with what you know

A hypertable is PostgreSQL partitioning with the partition maintenance done for you. A continuous aggregate is a `MATERIALIZED VIEW` that refreshes only the time buckets that changed, instead of you running `REFRESH MATERIALIZED VIEW` from a cron job and recomputing everything. A retention policy is the cron job `DELETE FROM ... WHERE ts < now() - interval '7 days'`, done by dropping files instead of deleting rows.

## Downsampling and retention

### What it is

**Downsampling** means replacing many detailed rows with fewer summary rows: sixty one-second readings become one row for the minute with the average, minimum, maximum and the number of samples. **Retention** is the rule for how long each level of detail is kept, for example raw data 7 days, minute data 2 years.

![Sixty one-second rows become one minute row, three times; then the raw rows are deleted and the minute rows stay](images/downsample-and-retention.gif)

*Left: the raw table filling up second by second. Right: one summary row per complete minute. At the end the raw rows pass their age limit and are dropped, but the summary survives.*

### What happens step by step

1. A job runs every minute (or TimescaleDB's refresh policy does).
2. It groups the raw rows by machine, tag and **time bucket**. In plain PostgreSQL 14 and newer, `date_bin('1 minute', ts, origin)` floors a timestamp to the start of its bucket; TimescaleDB's `time_bucket('1 minute', ts)` does the same.
3. It writes one row per group with `avg`, `min`, `max`, `count`, and for counters the last value. `ON CONFLICT ... DO UPDATE` makes the job safe to run twice over the same minute.
4. A separate rule drops raw data older than the retention limit, ideally by dropping a whole partition.

### On the bottle line

From the lab (`03-downsample.sql`): two days of raw data, 518,400 rows, become 8,640 minute rows (2 days × 1,440 minutes × 3 tags):

```text
raw_rows  rollup_rows
518400    8640
```

Four minutes of motor temperature now take four rows:

```text
bucket               avg_temp  min    max    samples
2026-12-10 02:08:00  46.23     46.10  46.50  60
2026-12-10 02:09:00  46.88     46.50  47.10  60
2026-12-10 02:10:00  46.96     46.70  47.10  60
2026-12-10 02:11:00  46.31     46.10  46.60  60
```

Why keep `min` and `max` when you have the average? Because a motor that ran at 46 °C on average but touched 80 °C for ten seconds tripped its overload, and the average alone hides that.

**Counters need different treatment.** `bottle_count` only goes up. Its average over a minute means nothing. What you want is "how many bottles were made in this hour": the last count of the hour minus the last count of the previous hour. The lab stores `last` in the rollup and uses the window function `lag()`:

```text
hour                 bottles_made
2026-12-10 01:00:00  1800.00
2026-12-10 02:00:00  1350.00
2026-12-10 03:00:00  1800.00
```

1,800 bottles per hour is one every 2 seconds. The 02:00 hour shows 1,350 because the generated data has a 15-minute stop from 02:10 to 02:25 (450 bottles fewer). That stop is exactly the kind of loss lesson 08 turns into an OEE number.

Retention, two ways:

```text
> DELETE FROM readings          -- one hour of Dec 9
(DELETE 10800, 0 rows shown, 8 ms)

> DROP TABLE readings_2026_12_09;
(DROP TABLE, 0 rows shown, 6 ms)
```

On this small data set both are fast. The difference grows with size: `DELETE` must find and mark every row, the space is only reusable after `VACUUM`, and the indexes must be cleaned too; `DROP TABLE` on a partition removes its files. After both, the minute summary is still complete:

```text
raw_rows_left  rollup_rows_kept  oldest_raw
259200         8640              2026-12-10 00:00:00
```

### Why factories do it this way

Nobody looks at last March's motor temperature second by second, but people do look at its daily maximum and at the monthly trend. Raw data is useful for a short time (investigating an alarm, tuning a machine); summaries are useful for years (reports, audits, predictive maintenance training data). Keeping both levels with different retention keeps disks small and long-range charts fast: a one-month chart at minute resolution reads about 43,000 rows per tag instead of 2.6 million.

### Compared with what you know

This is the same idea as web analytics: you keep raw page-view events for a few weeks and daily aggregates forever. The SQL is an ordinary `GROUP BY` over a rounded timestamp, the job is a cron job, and the retention is a scheduled `DELETE` (or, better, a dropped partition).

## Buffering when the connection drops (store and forward)

### What it is

**Store and forward** means: write every reading to local, durable storage first, then forward it to the central database, and delete the local copy only after the database confirms it has the data. If the central database or the network is down, readings pile up locally and are sent later, in their original order, with their original timestamps.

The local storage is often called the **outbox** or **buffer**. On a gateway it is usually a file: SQLite, an append-only log, or a queue.

![Readings flow from the collector into a local SQLite outbox and on to PostgreSQL; during an outage they pile up, afterwards they drain oldest first](images/store-and-forward.gif)

*Watch the outbox in the middle. While PostgreSQL is down it fills up; when PostgreSQL comes back, the rows leave oldest first and arrive in order.*

### What happens step by step

The lab collector (`lab/collector/main.go`) has two loops:

1. **Producer, every second:** `INSERT INTO outbox (ts, machine, tag, value)` in a local SQLite file. The outbox has an `id INTEGER PRIMARY KEY AUTOINCREMENT`, so the id is the order the readings were made in.
2. **Forwarder, every second:**
   1. If there is no PostgreSQL connection, try to connect (2 second timeout). If that fails, print how many rows are waiting and try again next second.
   2. Read up to 100 rows from the outbox `ORDER BY id`.
   3. In one PostgreSQL transaction, insert them with `ON CONFLICT DO NOTHING`.
   4. After `COMMIT` succeeds, `DELETE FROM outbox WHERE id <= <last id sent>`.
   5. If anything fails, close the connection and start again from step 1. Nothing was deleted locally, so nothing is lost.

Two details make it safe:

- **Delete only after commit.** If the gateway crashes between `COMMIT` and the local `DELETE`, the same rows are sent again after restart. That is "at least once", like MQTT QoS 1.
- **Idempotent insert.** The central table's primary key is `(machine, tag, ts)`, so a second copy of the same reading hits `ON CONFLICT DO NOTHING` and is ignored. At least once plus idempotent writes gives you the effect of exactly once.

### On the bottle line

In the lab run the collector made one bottle-count reading per second. After 8 seconds the database was stopped for about 15 seconds, then started again with the same data directory:

```text
18:53:47 forwarded   1 rows, left in outbox: 0
18:53:48 postgres DOWN  conn closed
18:53:49 postgres DOWN  waiting in outbox: 2
...
18:54:03 postgres DOWN  waiting in outbox: 16
18:54:04 postgres UP    connected
18:54:04 forwarded  17 rows, left in outbox: 0
18:54:05 forwarded   1 rows, left in outbox: 0
```

The check query (`04-check-gaps.sql`) then looks for any step between neighbouring rows that is not exactly one second, and any counter step that is not exactly +1:

```text
rows  first                last                 seconds_covered
30    2026-12-11 11:53:41  2026-12-11 11:54:10  30
...
bad_steps
0
```

30 rows for 30 seconds, no gaps, the counter always rising by one: the outage is invisible in the data.

### Why factories do it this way

Plant networks fail in boring ways: a switch is rebooted, a VPN to the cloud drops, the database server is patched on Sunday night. Machines do not stop for that, and a hole in the production data breaks everything built on top: the OEE in lesson 08 would count a running machine as stopped, the shift report would miss bottles, and an audit would find missing records. Commercial historians and gateways advertise this feature under the same name, "store and forward". The local buffer must be sized for the longest outage you want to survive; one reading per second per tag is about 86,400 rows per tag per day.

### Compared with what you know

- This is the **transactional outbox** pattern from microservices: write the event to a local table in the same transaction as your change, and let a relay publish it later.
- It is also what an offline-first web or mobile app does: save to IndexedDB or SQLite on the device, sync to the server when online, and use ids or upserts so a retried sync does not create duplicates.
- MQTT QoS 1 with a persistent session is a store and forward between gateway and broker, but only for that one hop and only as long as the broker (and the paho client's in-memory store) keeps the messages. A local outbox in front of the database covers the hop that matters for your data.

## Hands-on lab

All files are in [`lab/`](lab/):

```text
lab/
  pg/package.json        starts PGlite on port 5432 (npm run db)
  runsql/main.go         runs a .sql file and prints the results, like psql
  01-schema.sql          narrow + wide tables, 2 days of one-second data
  02-queries.sql         the same question asked of both shapes, plus query plans
  03-downsample.sql      minute rollup, counter per hour, retention
  collector/main.go      store and forward: SQLite outbox -> PostgreSQL
  reset-collected.sql    empties the table the collector writes to
  04-check-gaps.sql      proves no reading was lost or reordered
```

> **A note on the output below.** While this lesson was written, other programs on the same machine used port 5432, so the database ran on port 5440 and the Go programs got `DATABASE_URL=postgres://postgres@localhost:5440/postgres?sslmode=disable`. Both Go programs read `DATABASE_URL` and fall back to port 5432. The output is otherwise unedited; timings in milliseconds will differ on your machine.

### 1. Start PostgreSQL (terminal 1)

```bash
cd phase-3-data-flow/07-time-series-and-reliability/lab/pg
npm install
npm run db
```

```text
Initializing PGLite with database: ./data
Debug level: 0
PGlite database initialized
PGLiteSocketServer listening on {"port":5432,"host":"127.0.0.1"}
```

The data lives in `pg/data/` and survives a restart. Delete that folder to start from scratch.

### 2. Create the tables and the data (terminal 2)

```bash
cd phase-3-data-flow/07-time-series-and-reliability/lab
go run ./runsql 01-schema.sql
```

The interesting lines:

```text
> INSERT INTO filler_wide
(INSERT 0 172800, 0 rows shown, 2087 ms)

> INSERT INTO readings (ts, machine, tag, value)
(INSERT 0 518400, 0 rows shown, 2750 ms)

> SELECT 'filler_wide' AS table_name, count(*) AS row_count,
table_name   row_count  size_on_disk
filler_wide  172800     12 MB
readings     518400     69 MB
```

### 3. Ask questions

```bash
go run ./runsql 02-queries.sql
```

```text
> SELECT round(avg(value)::numeric, 2) AS avg_temp, count(*) AS samples
avg_temp  samples
43.87     3600
(SELECT 1, 1 rows shown, 2 ms)

> SELECT round(avg(motor_temp)::numeric, 2) AS avg_temp, count(*) AS samples
avg_temp  samples
43.87     3600
(SELECT 1, 1 rows shown, 1 ms)

> EXPLAIN (COSTS OFF)
QUERY PLAN
Aggregate
  ->  Bitmap Heap Scan on readings_2026_12_10 readings
        Recheck Cond: ((machine = 'filler'::text) AND (tag = 'motor_temp'::text) AND (ts >= '2026-12-10 13:00:00+00'::timestamp with time zone) AND (ts < '2026-12-10 14:00:00+00'::timestamp with time zone))
        ->  Bitmap Index Scan on readings_2026_12_10_pkey
              Index Cond: ((machine = 'filler'::text) AND (tag = 'motor_temp'::text) AND (ts >= '2026-12-10 13:00:00+00'::timestamp with time zone) AND (ts < '2026-12-10 14:00:00+00'::timestamp with time zone))
(EXPLAIN, 5 rows shown, 2 ms)

> EXPLAIN (COSTS OFF)
QUERY PLAN
Aggregate
  ->  Append
        ->  Seq Scan on readings_2026_12_09 readings_1
              Filter: ((machine = 'filler'::text) AND (tag = 'motor_temp'::text))
        ->  Seq Scan on readings_2026_12_10 readings_2
              Filter: ((machine = 'filler'::text) AND (tag = 'motor_temp'::text))
        ->  Seq Scan on readings_2026_12_11 readings_3
              Filter: ((machine = 'filler'::text) AND (tag = 'motor_temp'::text))
(EXPLAIN, 8 rows shown, 0 ms)

> SELECT DISTINCT ON (tag) tag, ts, value
tag           ts                   value
bottle_count  2026-12-10 23:59:59  84900.00
motor_temp    2026-12-10 23:59:59  45.40
running       2026-12-10 23:59:59  1.00
(SELECT 3, 3 rows shown, 859 ms)

> SELECT t.tag, r.ts, r.value
tag           ts                   value
bottle_count  2026-12-10 23:59:59  84900.00
motor_temp    2026-12-10 23:59:59  45.40
running       2026-12-10 23:59:59  1.00
(SELECT 3, 3 rows shown, 1 ms)
```

Read the two plans side by side. With a time range: one partition, index scan. Without: every partition, sequential scan. And the last two queries give the same answer, 859 ms against 1 ms; open `02-queries.sql` to see the `LATERAL ... ORDER BY ts DESC LIMIT 1` trick.

Check the counter: 120 + 86,400 bottles over two days, minus two stops a day (15 and 12 minutes, 810 bottles a day): 120 + 86,400 − 1,620 = 84,900.

### 4. Downsample and apply retention

```bash
go run ./runsql 03-downsample.sql
```

```text
> INSERT INTO readings_1m
(INSERT 0 8640, 0 rows shown, 909 ms)

> SELECT (SELECT count(*) FROM readings)    AS raw_rows,
raw_rows  rollup_rows
518400    8640
(SELECT 1, 1 rows shown, 46 ms)

> SELECT bucket, round(avg::numeric, 2) AS avg_temp, min, max, samples
bucket               avg_temp  min    max    samples
2026-12-10 02:08:00  46.23     46.10  46.50  60
2026-12-10 02:09:00  46.88     46.50  47.10  60
2026-12-10 02:10:00  46.96     46.70  47.10  60
2026-12-10 02:11:00  46.31     46.10  46.60  60
(SELECT 4, 4 rows shown, 0 ms)

> SELECT hour, bottles_made
hour                 bottles_made
2026-12-10 01:00:00  1800.00
2026-12-10 02:00:00  1350.00
2026-12-10 03:00:00  1800.00
(SELECT 3, 3 rows shown, 2 ms)

> DELETE FROM readings
(DELETE 10800, 0 rows shown, 8 ms)

> DROP TABLE readings_2026_12_09;
(DROP TABLE, 0 rows shown, 6 ms)

> SELECT (SELECT count(*) FROM readings)    AS raw_rows_left,
raw_rows_left  rollup_rows_kept  oldest_raw
259200         8640              2026-12-10 00:00:00
(SELECT 1, 1 rows shown, 47 ms)
```

This file drops the Dec 9 partition, so run `01-schema.sql` again before running it a second time.

### 5. Store and forward through a database outage

Empty the target table, then start the collector (terminal 2):

```bash
go run ./runsql reset-collected.sql
go run ./collector
```

After about 8 seconds, go to terminal 1 and stop the database with Ctrl+C. Wait about 15 seconds, then start it again with `npm run db`. Watch terminal 2:

```text
18:53:41 postgres UP    connected
18:53:41 forwarded   1 rows, left in outbox: 0
18:53:42 forwarded   1 rows, left in outbox: 0
18:53:43 forwarded   1 rows, left in outbox: 0
18:53:44 forwarded   1 rows, left in outbox: 0
18:53:45 forwarded   1 rows, left in outbox: 0
18:53:46 forwarded   1 rows, left in outbox: 0
18:53:47 forwarded   1 rows, left in outbox: 0
18:53:48 postgres DOWN  conn closed
18:53:49 postgres DOWN  waiting in outbox: 2
18:53:50 postgres DOWN  waiting in outbox: 3
18:53:51 postgres DOWN  waiting in outbox: 4
18:53:52 postgres DOWN  waiting in outbox: 5
18:53:53 postgres DOWN  waiting in outbox: 6
18:53:54 postgres DOWN  waiting in outbox: 7
18:53:55 postgres DOWN  waiting in outbox: 8
18:53:56 postgres DOWN  waiting in outbox: 9
18:53:57 postgres DOWN  waiting in outbox: 10
18:53:58 postgres DOWN  waiting in outbox: 11
18:53:59 postgres DOWN  waiting in outbox: 12
18:54:00 postgres DOWN  waiting in outbox: 13
18:54:01 postgres DOWN  waiting in outbox: 14
18:54:02 postgres DOWN  waiting in outbox: 15
18:54:03 postgres DOWN  waiting in outbox: 16
18:54:04 postgres UP    connected
18:54:04 forwarded  17 rows, left in outbox: 0
18:54:05 forwarded   1 rows, left in outbox: 0
18:54:06 forwarded   1 rows, left in outbox: 0
18:54:07 forwarded   1 rows, left in outbox: 0
18:54:08 forwarded   1 rows, left in outbox: 0
18:54:09 forwarded   1 rows, left in outbox: 0
18:54:10 forwarded   1 rows, left in outbox: 0
```

At 18:53:48 the forwarder's open connection broke in the middle of a batch, so that reading stayed in the outbox. At 18:54:04 the 16 waiting rows plus the new one went out in one transaction. Stop the collector with Ctrl+C. (While writing this lesson the processes were stopped with `kill -INT`, which is what Ctrl+C sends.)

### 6. Prove nothing was lost

```bash
go run ./runsql 04-check-gaps.sql
```

```text
> SELECT count(*) AS rows, min(ts) AS first, max(ts) AS last,
rows  first                last                 seconds_covered
30    2026-12-11 11:53:41  2026-12-11 11:54:10  30
(SELECT 1, 1 rows shown, 4 ms)

> SELECT ts, step FROM (
ts  step
(SELECT 0, 0 rows shown, 2 ms)

> SELECT count(*) AS bad_steps
bad_steps
0
(SELECT 1, 1 rows shown, 2 ms)
```

No row with a step other than one second, and no counter jump other than +1.

### 7. Try it yourself

These variations were not run while writing the lesson; predict the result first, then check.

- Stop the database for a whole minute. The outbox should grow to about 60 and drain in one batch (the batch limit is 100).
- Stop the **collector** (Ctrl+C) while the database is down, start the database, then start the collector again. The rows from before the restart should still be in `buffer.db` and go out first.
- Comment out the outbox `DELETE` in `sendBatch` and run for a few seconds. The same rows are sent again every second; does `04-check-gaps.sql` show duplicates? (It should not, thanks to `ON CONFLICT DO NOTHING`.)

## Common mistakes

**A query without a time range on a big table.** The second plan in step 3 (`Seq Scan` on every partition) is what every dashboard query looks like when someone forgets `WHERE ts >= ...`. On 518,400 rows it is fine; on two years of a thousand tags it is not.

**Inserting into a partitioned table with no partition for that date.** Inserting a reading for 2027-01-05 into the lab's `readings` table gives:

```text
2026/12/11 18:57:02 ERROR: no partition of relation "readings" found for row (SQLSTATE 23514)
```

This is why the collector writes to its own unpartitioned `collected` table: you might run the lab on any date. With plain PostgreSQL partitioning you must create future partitions ahead of time (a daily job, or the `pg_partman` extension); TimescaleDB creates chunks automatically.

**Averaging a counter.** The average of `bottle_count` over an hour is a meaningless number around 40,000. Use the difference between the last value of this bucket and the last value of the previous one.

**Local time in the database.** Store `timestamptz` and keep the server and the gateway on UTC (or at least store with an offset). A plain `timestamp` written in local time becomes ambiguous for one hour every autumn in countries with daylight saving time.

**Deleting the outbox row before the remote commit.** If you `DELETE` locally first and the remote insert then fails, the reading is gone for good. The order is always: send, commit, then delete.

**Replaying without idempotency.** Without a primary key and `ON CONFLICT DO NOTHING` (or an upsert), every retry after a timeout inserts duplicates, and lesson 08 would count bottles twice.

**Stopping PGlite while a client is connected.** The collector prints `postgres DOWN  conn closed` and moves on; that is the point of the lab. A program without reconnect logic would instead die with a "conn closed" or "connection refused" error and lose every reading until someone restarts it.

## Check your understanding

1. Your narrow table has the primary key `(machine, tag, ts)`. Which of these queries can use it well: (a) `WHERE machine='filler' AND tag='motor_temp' AND ts > now() - interval '1 hour'`, (b) `WHERE ts > now() - interval '1 hour'`, (c) `WHERE tag='motor_temp'`?

<details><summary>Answer</summary>

(a) is ideal: it fixes the leading columns and gives a range on the last one. (b) cannot use this index efficiently because the leading columns are not fixed; it needs an index on `ts` (or partition pruning to at least limit the scan). (c) skips the first column and has no time range, so it reads a lot of data either way.

</details>

2. Why does the minute rollup keep `min`, `max` and `samples` and not only `avg`?

<details><summary>Answer</summary>

`min` and `max` keep short peaks and dips visible (a ten-second overheat disappears in an average). `samples` tells you whether the minute was complete: 60 means every second arrived, 12 means the gateway was offline for most of that minute, and the average is less trustworthy.

</details>

3. TimescaleDB's retention policy is set to `drop_after => INTERVAL '7 days'` and the continuous aggregate refresh uses `start_offset => INTERVAL '30 days'`. What goes wrong?

<details><summary>Answer</summary>

The refresh window reaches back 30 days, but raw data older than 7 days is gone. When the policy refreshes buckets between 7 and 30 days old, it finds no raw rows and removes those buckets from the aggregate. The refresh window must start inside the retention window (for example `start_offset` of 1 day).

</details>

4. In the collector, the forwarder deletes outbox rows only after `COMMIT`. What happens if the gateway loses power right after `COMMIT` but before the `DELETE`, and why is that acceptable?

<details><summary>Answer</summary>

After restart the same rows are still in the outbox and are sent again. PostgreSQL already has them, so `ON CONFLICT DO NOTHING` ignores the copies. Sending twice is harmless; losing data is not. This is at-least-once delivery made safe by idempotent writes.

</details>

5. A plant keeps raw one-second data for 7 days and minute summaries for 2 years. Roughly how many rows does a one-month chart of one tag read from each level?

<details><summary>Answer</summary>

Raw data does not even cover a month (only 7 days are kept). From the minute rollup: about 30 × 1,440 = 43,200 rows. At one-second resolution the same month would be about 2.6 million rows.

</details>

## Further reading

- [PostgreSQL: table partitioning](https://www.postgresql.org/docs/current/ddl-partitioning.html)
- [PostgreSQL: date/time functions, including `date_bin`](https://www.postgresql.org/docs/current/functions-datetime.html)
- [PostgreSQL: window functions, including `lag`](https://www.postgresql.org/docs/current/functions-window.html)
- [TimescaleDB: install on Linux](https://www.tigerdata.com/docs/self-hosted/latest/install/installation-linux)
- [TimescaleDB: `CREATE TABLE` for hypertables](https://www.tigerdata.com/docs/api/latest/hypertable/create_table) and the older [`create_hypertable()`](https://www.tigerdata.com/docs/api/latest/hypertable/create_hypertable_old)
- [TimescaleDB: create a continuous aggregate](https://www.tigerdata.com/docs/use-timescale/latest/continuous-aggregates/create-a-continuous-aggregate) and [`add_continuous_aggregate_policy()`](https://www.tigerdata.com/docs/api/latest/continuous-aggregates/add_continuous_aggregate_policy)
- [TimescaleDB: `add_retention_policy()`](https://www.tigerdata.com/docs/api/latest/data-retention/add_retention_policy) and [data retention with continuous aggregates](https://www.tigerdata.com/docs/use-timescale/latest/data-retention/data-retention-with-continuous-aggregates)
- [PGlite](https://pglite.dev/) and [pglite-socket](https://pglite.dev/docs/pglite-socket)
- [pgx, the Go PostgreSQL driver](https://pkg.go.dev/github.com/jackc/pgx/v5)
- [modernc.org/sqlite](https://pkg.go.dev/modernc.org/sqlite)

## Image credits

Animations and diagrams without a row below are generated by scripts in [`tools/animations/`](../../tools/animations/) (`p3_table_shapes.py`, `p3_hypertable.py`, `p3_downsample.py`, `p3_store_forward.py`).

| File | Source | Author | Licence |
|---|---|---|---|
| `scada-chiller-plant.jpg` | [Chiller plant SCADA system.jpg](https://commons.wikimedia.org/wiki/File:Chiller_plant_SCADA_system.jpg) | Rsparks3 | CC0 |
