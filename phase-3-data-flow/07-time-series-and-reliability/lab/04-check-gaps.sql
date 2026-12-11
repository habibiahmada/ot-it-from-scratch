-- 04-check-gaps.sql: did every second survive the outage, in order?
SET TIME ZONE 'UTC';

SELECT count(*) AS rows, min(ts) AS first, max(ts) AS last,
       extract(epoch FROM max(ts) - min(ts))::int + 1 AS seconds_covered
FROM collected;

-- A gap is any step between neighbouring rows that is not exactly 1 second.
SELECT ts, step FROM (
    SELECT ts, ts - lag(ts) OVER (ORDER BY ts) AS step FROM collected
) s
WHERE step <> interval '1 second';

-- The counter must go up by exactly 1 each second. Count the exceptions.
SELECT count(*) AS bad_steps
FROM (SELECT value - lag(value) OVER (ORDER BY ts) AS diff FROM collected) d
WHERE diff IS NOT NULL AND diff <> 1;
