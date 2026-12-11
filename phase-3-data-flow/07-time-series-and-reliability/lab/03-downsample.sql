-- 03-downsample.sql: roll one-second rows up into one-minute rows,
-- then apply a retention rule to the raw data.
SET TIME ZONE 'UTC';

DROP TABLE IF EXISTS readings_1m;

-- One row per machine, tag and minute. Keep min/max/count, not only avg:
-- an average hides the short spike that tripped the motor.
CREATE TABLE readings_1m (
    bucket  timestamptz      NOT NULL,
    machine text             NOT NULL,
    tag     text             NOT NULL,
    avg     double precision NOT NULL,
    min     double precision NOT NULL,
    max     double precision NOT NULL,
    last    double precision NOT NULL,
    samples integer          NOT NULL,
    PRIMARY KEY (machine, tag, bucket)
);

-- date_bin('1 minute', ts, origin) floors ts to the start of its minute.
-- ON CONFLICT makes the job safe to run again (e.g. from a cron every minute).
INSERT INTO readings_1m
SELECT date_bin('1 minute', ts, timestamptz '2000-01-01') AS bucket,
       machine, tag,
       avg(value), min(value), max(value),
       (array_agg(value ORDER BY ts DESC))[1] AS last,
       count(*)
FROM readings
GROUP BY 1, 2, 3
ON CONFLICT (machine, tag, bucket) DO UPDATE
SET avg = EXCLUDED.avg, min = EXCLUDED.min, max = EXCLUDED.max,
    last = EXCLUDED.last, samples = EXCLUDED.samples;

SELECT (SELECT count(*) FROM readings)    AS raw_rows,
       (SELECT count(*) FROM readings_1m) AS rollup_rows;

-- Four minutes of motor temperature, one row per minute instead of 240 rows.
SELECT bucket, round(avg::numeric, 2) AS avg_temp, min, max, samples
FROM readings_1m
WHERE machine = 'filler' AND tag = 'motor_temp'
  AND bucket >= '2026-12-10 02:08' AND bucket < '2026-12-10 02:12'
ORDER BY bucket;

-- Counters are different: never average them. Bottles made per hour is the
-- difference between the last count of this hour and the last of the previous hour.
SELECT hour, bottles_made
FROM (
    SELECT date_bin('1 hour', bucket, timestamptz '2000-01-01') AS hour,
           max(last) - lag(max(last)) OVER (ORDER BY date_bin('1 hour', bucket, timestamptz '2000-01-01')) AS bottles_made
    FROM readings_1m
    WHERE machine = 'filler' AND tag = 'bottle_count'
    GROUP BY 1
) h
WHERE hour >= '2026-12-10 01:00' AND hour < '2026-12-10 04:00'
ORDER BY hour;

-- Retention, option 1: DELETE row by row. Postgres must find every row, and the
-- disk space only becomes reusable after VACUUM.
DELETE FROM readings
WHERE ts >= '2026-12-09 00:00' AND ts < '2026-12-09 01:00';

-- Retention, option 2: drop a whole day partition. No row scan, the files are
-- simply removed. This is what TimescaleDB retention does with its chunks.
DROP TABLE readings_2026_12_09;

SELECT (SELECT count(*) FROM readings)    AS raw_rows_left,
       (SELECT count(*) FROM readings_1m) AS rollup_rows_kept,
       (SELECT min(ts) FROM readings)     AS oldest_raw;
