"""Create plant.db, a SQLite stand-in for the Mini Line Monitor PostgreSQL database.

Three days of the bottle line, three shifts a day:
  shift 1 06:00-14:00, shift 2 14:00-22:00, shift 3 22:00-06:00

Tables
  production_shift  one row per shift: planned minutes, ideal cycle time,
                    bottles counted (total) and bottles that passed inspection (good)
  downtime_event    one row per stop: when, how long, reason, alarm code

The data is invented but follows one story: yesterday (2026-12-10) shift 2
had repeated capper torque faults (alarm A21) and a long changeover.

Run:
    python make_db.py
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

DB = Path(__file__).parent / "plant.db"

SCHEMA = """
CREATE TABLE production_shift (
    day            TEXT    NOT NULL,   -- production day, YYYY-MM-DD
    shift          INTEGER NOT NULL,   -- 1, 2 or 3
    planned_min    INTEGER NOT NULL,   -- shift length minus planned breaks
    ideal_cycle_s  REAL    NOT NULL,   -- seconds per bottle at rated speed
    total_count    INTEGER NOT NULL,   -- bottles counted by the light sensor
    good_count     INTEGER NOT NULL,   -- bottles not rejected
    PRIMARY KEY (day, shift)
);
CREATE TABLE downtime_event (
    id          INTEGER PRIMARY KEY,
    day         TEXT    NOT NULL,
    shift       INTEGER NOT NULL,
    started_at  TEXT    NOT NULL,      -- local time, YYYY-MM-DD HH:MM
    minutes     INTEGER NOT NULL,
    reason      TEXT    NOT NULL,      -- e.g. CAPPER_TORQUE, CHANGEOVER, JAM
    alarm_code  TEXT                   -- FX-200 alarm, NULL if none
);
"""

# (day, shift, total, good)
SHIFTS = [
    ("2026-12-08", 1, 23620, 23410), ("2026-12-08", 2, 23280, 23050), ("2026-12-08", 3, 23710, 23500),
    ("2026-12-09", 1, 23540, 23330), ("2026-12-09", 2, 23390, 23170), ("2026-12-09", 3, 23650, 23440),
    ("2026-12-10", 1, 23480, 23250), ("2026-12-10", 2, 19800, 19100), ("2026-12-10", 3, 23300, 23070),
]

# (day, shift, started_at, minutes, reason, alarm_code)
DOWNTIME = [
    ("2026-12-08", 1, "2026-12-08 09:12", 12, "JAM", "A30"),
    ("2026-12-08", 1, "2026-12-08 11:40", 8, "NOZZLE_CLEAN", "A17"),
    ("2026-12-08", 2, "2026-12-08 15:05", 18, "CHANGEOVER", None),
    ("2026-12-08", 2, "2026-12-08 19:30", 6, "JAM", "A30"),
    ("2026-12-08", 3, "2026-12-09 01:15", 14, "JAM", "A30"),
    ("2026-12-09", 1, "2026-12-09 07:50", 10, "AIR_PRESSURE", "A12"),
    ("2026-12-09", 1, "2026-12-09 12:20", 9, "JAM", "A30"),
    ("2026-12-09", 2, "2026-12-09 16:45", 22, "CHANGEOVER", None),
    ("2026-12-09", 3, "2026-12-10 02:30", 15, "NOZZLE_CLEAN", "A17"),
    ("2026-12-10", 1, "2026-12-10 08:05", 11, "JAM", "A30"),
    ("2026-12-10", 1, "2026-12-10 10:55", 9, "AIR_PRESSURE", "A12"),
    # yesterday, shift 2: the bad one
    ("2026-12-10", 2, "2026-12-10 14:10", 42, "CHANGEOVER", None),
    ("2026-12-10", 2, "2026-12-10 15:20", 4, "CAPPER_TORQUE", "A21"),
    ("2026-12-10", 2, "2026-12-10 16:05", 5, "CAPPER_TORQUE", "A21"),
    ("2026-12-10", 2, "2026-12-10 17:12", 7, "CAPPER_TORQUE", "A21"),
    ("2026-12-10", 2, "2026-12-10 18:40", 6, "CAPPER_TORQUE", "A21"),
    ("2026-12-10", 2, "2026-12-10 19:55", 8, "CAPPER_TORQUE", "A21"),
    ("2026-12-10", 2, "2026-12-10 21:02", 8, "CAPPER_TORQUE", "A21"),
    ("2026-12-10", 2, "2026-12-10 21:30", 3, "JAM", "A30"),
    ("2026-12-10", 3, "2026-12-11 03:40", 16, "JAM", "A30"),
]


def main() -> None:
    DB.unlink(missing_ok=True)
    con = sqlite3.connect(DB)
    con.executescript(SCHEMA)
    con.executemany("INSERT INTO production_shift VALUES (?, ?, 450, 1.0, ?, ?)", SHIFTS)
    con.executemany("INSERT INTO downtime_event (day, shift, started_at, minutes, reason, alarm_code)"
                    " VALUES (?, ?, ?, ?, ?, ?)", DOWNTIME)
    con.commit()
    n1 = con.execute("SELECT count(*) FROM production_shift").fetchone()[0]
    n2 = con.execute("SELECT count(*) FROM downtime_event").fetchone()[0]
    print(f"wrote {DB.name}: {n1} shifts, {n2} downtime events")


if __name__ == "__main__":
    main()
