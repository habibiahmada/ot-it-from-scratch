-- 02-queries.sql: the everyday question "what was the average motor
-- temperature between 13:00 and 14:00?" asked of both table shapes.
SET TIME ZONE 'UTC';

-- Narrow table: filter on machine + tag + time range (matches the primary key).
SELECT round(avg(value)::numeric, 2) AS avg_temp, count(*) AS samples
FROM readings
WHERE machine = 'filler' AND tag = 'motor_temp'
  AND ts >= '2026-12-10 13:00' AND ts < '2026-12-10 14:00';

-- Wide table: same question, the column name is the tag.
SELECT round(avg(motor_temp)::numeric, 2) AS avg_temp, count(*) AS samples
FROM filler_wide
WHERE ts >= '2026-12-10 13:00' AND ts < '2026-12-10 14:00';

-- How does Postgres answer it? Look for "Index Scan" and for only ONE partition.
EXPLAIN (COSTS OFF)
SELECT avg(value) FROM readings
WHERE machine = 'filler' AND tag = 'motor_temp'
  AND ts >= '2026-12-10 13:00' AND ts < '2026-12-10 14:00';

-- Without the time filter Postgres has to visit every partition.
EXPLAIN (COSTS OFF)
SELECT avg(value) FROM readings
WHERE machine = 'filler' AND tag = 'motor_temp';

-- Latest value of every tag (what a dashboard tile needs).
-- The obvious way reads every row of every partition:
SELECT DISTINCT ON (tag) tag, ts, value
FROM readings
WHERE machine = 'filler'
ORDER BY tag, ts DESC;

-- The index-friendly way: for each tag, walk the index backwards and stop at 1 row.
SELECT t.tag, r.ts, r.value
FROM (VALUES ('bottle_count'), ('motor_temp'), ('running')) AS t(tag)
CROSS JOIN LATERAL (
    SELECT ts, value FROM readings
    WHERE machine = 'filler' AND tag = t.tag
    ORDER BY ts DESC LIMIT 1
) r;
