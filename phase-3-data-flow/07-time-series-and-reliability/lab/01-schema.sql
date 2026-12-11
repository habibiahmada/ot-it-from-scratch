-- 01-schema.sql: two ways to store the same bottle-line data, plus two days of
-- one-second samples to play with. All times are UTC in this lab.
SET TIME ZONE 'UTC';

DROP TABLE IF EXISTS readings, filler_wide CASCADE;

-- Narrow ("long") table: one row per machine, tag and second.
-- Partitioned by day so that old days can be dropped as whole tables.
CREATE TABLE readings (
    ts      timestamptz      NOT NULL,
    machine text             NOT NULL,
    tag     text             NOT NULL,
    value   double precision NOT NULL,
    PRIMARY KEY (machine, tag, ts)
) PARTITION BY RANGE (ts);

CREATE TABLE readings_2026_12_09 PARTITION OF readings
    FOR VALUES FROM ('2026-12-09') TO ('2026-12-10');
CREATE TABLE readings_2026_12_10 PARTITION OF readings
    FOR VALUES FROM ('2026-12-10') TO ('2026-12-11');
CREATE TABLE readings_2026_12_11 PARTITION OF readings
    FOR VALUES FROM ('2026-12-11') TO ('2026-12-12');

-- Wide table: one row per second, one column per tag.
CREATE TABLE filler_wide (
    ts           timestamptz PRIMARY KEY,
    bottle_count integer     NOT NULL,
    motor_temp   real        NOT NULL,
    running      boolean     NOT NULL
);

-- Two days of fake but realistic data: a bottle every 2 s while running,
-- two stops per day (02:10-02:25 and 10:40-10:52), temperature drifting.
INSERT INTO filler_wide
SELECT ts,
       120 + sum(CASE WHEN run AND extract(epoch FROM ts)::bigint % 2 = 0 THEN 1 ELSE 0 END)
             OVER (ORDER BY ts) AS bottle_count,
       round((45 + 3 * sin(extract(epoch FROM ts) / 86400 * 2 * pi())
                 + 0.5 * sin(extract(epoch FROM ts) / 37))::numeric, 1) AS motor_temp,
       run
FROM (
    SELECT ts,
           NOT ((ts::time >= '02:10' AND ts::time < '02:25') OR
                (ts::time >= '10:40' AND ts::time < '10:52')) AS run
    FROM generate_series(timestamptz '2026-12-09 00:00:00',
                         timestamptz '2026-12-10 23:59:59',
                         interval '1 second') AS ts
) s;

-- The same data in the narrow shape: three rows per second.
INSERT INTO readings (ts, machine, tag, value)
SELECT ts, 'filler', t.tag, t.value
FROM filler_wide,
     LATERAL (VALUES ('bottle_count', bottle_count::double precision),
                     ('motor_temp',   motor_temp::double precision),
                     ('running',      CASE WHEN running THEN 1 ELSE 0 END)) AS t(tag, value);

ANALYZE readings;
ANALYZE filler_wide;

SELECT 'filler_wide' AS table_name, count(*) AS row_count,
       pg_size_pretty(pg_total_relation_size('filler_wide')) AS size_on_disk
FROM filler_wide
UNION ALL
SELECT 'readings', count(*),
       pg_size_pretty((SELECT sum(pg_total_relation_size(inhrelid))
                       FROM pg_inherits WHERE inhparent = 'readings'::regclass)::bigint)
FROM readings;
