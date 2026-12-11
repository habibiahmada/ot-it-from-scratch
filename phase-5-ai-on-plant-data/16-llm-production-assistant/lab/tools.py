"""Read-only tools the production assistant is allowed to call.

Each tool is a plain Python function with a fixed, parameterised SQL query.
The model never writes SQL itself: it can only pick a tool and fill in its
arguments, and the arguments are checked before the query runs.

The database is opened with SQLite's read-only mode (mode=ro), so even a bug
in this file cannot change production data. On PostgreSQL the same guarantee
comes from a database role that only has SELECT rights (see the README).

Run the tools directly, without any LLM:
    python tools.py
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

DB = Path(__file__).parent / "plant.db"
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _connect() -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    return con


def _check_day(value: str) -> str:
    if not isinstance(value, str) or not DAY.match(value):
        raise ValueError(f"day must look like 2026-12-10, got {value!r}")
    return value


OEE_SQL = """
WITH stops AS (
    SELECT day, shift, SUM(minutes) AS down_min
    FROM downtime_event GROUP BY day, shift
)
SELECT p.day, p.shift,
       p.planned_min,
       COALESCE(s.down_min, 0)                     AS down_min,
       p.planned_min - COALESCE(s.down_min, 0)     AS run_min,
       p.total_count, p.good_count
FROM production_shift p
LEFT JOIN stops s ON s.day = p.day AND s.shift = p.shift
WHERE p.day BETWEEN ? AND ?
ORDER BY p.day, p.shift
"""


def get_oee_per_shift(date_from: str, date_to: str) -> list[dict]:
    """Availability, performance, quality and OEE for every shift in a date range."""
    _check_day(date_from)
    _check_day(date_to)
    out = []
    with _connect() as con:
        for r in con.execute(OEE_SQL, (date_from, date_to)):
            run_s = r["run_min"] * 60
            availability = r["run_min"] / r["planned_min"]
            performance = r["total_count"] * 1.0 / run_s     # ideal cycle time is 1.0 s
            quality = r["good_count"] / r["total_count"]
            out.append({
                "day": r["day"], "shift": r["shift"],
                "planned_min": r["planned_min"], "downtime_min": r["down_min"],
                "total": r["total_count"], "good": r["good_count"],
                "rejects": r["total_count"] - r["good_count"],
                "availability": round(availability, 3),
                "performance": round(performance, 3),
                "quality": round(quality, 3),
                "oee": round(availability * performance * quality, 3),
            })
    return out


def list_downtime(day: str, shift: int | None = None, min_minutes: int = 0) -> dict:
    """Downtime events of one day (optionally one shift), plus totals per reason."""
    _check_day(day)
    if shift is not None and shift not in (1, 2, 3):
        raise ValueError("shift must be 1, 2 or 3")
    where = "day = ? AND minutes >= ?"
    args: list = [day, int(min_minutes)]
    if shift is not None:
        where += " AND shift = ?"
        args.append(shift)
    with _connect() as con:
        events = [dict(r) for r in con.execute(
            f"SELECT shift, started_at, minutes, reason, alarm_code FROM downtime_event "
            f"WHERE {where} ORDER BY started_at", args)]
        totals = [dict(r) for r in con.execute(
            f"SELECT reason, alarm_code, COUNT(*) AS stops, SUM(minutes) AS minutes "
            f"FROM downtime_event WHERE {where} GROUP BY reason, alarm_code "
            f"ORDER BY minutes DESC", args)]
    return {"events": events, "totals_by_reason": totals}


def search_manual(query: str, k: int = 3) -> list[dict]:
    """Top-k sections of the FX-200 manual for a query (the RAG tool)."""
    from rag_search import Retriever, load_chunks   # needs scikit-learn
    hits = Retriever(load_chunks()).search(query, k)
    return [{"source": c.source, "score": round(s, 3), "text": c.text} for s, c in hits]


# Tool definitions in the shape the Claude Messages API expects:
# name, description, input_schema (JSON Schema).
TOOLS = [
    {
        "name": "get_oee_per_shift",
        "description": (
            "Return availability, performance, quality and OEE for each shift of the "
            "bottle-filling line between two production days (inclusive). Also returns "
            "downtime minutes, total bottles, good bottles and rejects per shift. "
            "Shift 1 is 06:00-14:00, shift 2 is 14:00-22:00, shift 3 is 22:00-06:00. "
            "Use it to compare shifts or days."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "date_from": {"type": "string", "description": "First production day, YYYY-MM-DD"},
                "date_to": {"type": "string", "description": "Last production day, YYYY-MM-DD"},
            },
            "required": ["date_from", "date_to"],
        },
    },
    {
        "name": "list_downtime",
        "description": (
            "List the downtime events (machine stops) of one production day, with start time, "
            "minutes, reason and FX-200 alarm code, plus totals per reason. Optionally filter "
            "by shift and minimum duration. Use it to explain why availability or OEE dropped."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "day": {"type": "string", "description": "Production day, YYYY-MM-DD"},
                "shift": {"type": "integer", "enum": [1, 2, 3]},
                "min_minutes": {"type": "integer", "minimum": 0},
            },
            "required": ["day"],
        },
    },
    {
        "name": "search_manual",
        "description": (
            "Search the Filler FX-200 operator and maintenance manual. Returns the most "
            "relevant sections with a source reference such as 'FX-200 manual §5'. Use it "
            "for alarm meanings, causes and fixes. Cite the source in the answer."
        ),
        "input_schema": {
            "type": "object",
            "properties": {"query": {"type": "string"}},
            "required": ["query"],
        },
    },
]

REGISTRY = {"get_oee_per_shift": get_oee_per_shift,
            "list_downtime": list_downtime,
            "search_manual": search_manual}


def run_tool(name: str, args: dict) -> tuple[str, bool]:
    """Run one tool call. Returns (JSON text, is_error) ready for a tool_result block."""
    try:
        if name not in REGISTRY:
            raise ValueError(f"unknown tool {name}")
        return json.dumps(REGISTRY[name](**args)), False
    except Exception as e:  # the model gets the error text and can try again
        return f"{type(e).__name__}: {e}", True


if __name__ == "__main__":
    print("get_oee_per_shift('2026-12-09', '2026-12-10')")
    for row in get_oee_per_shift("2026-12-09", "2026-12-10"):
        print(f"  {row['day']} shift {row['shift']}: A={row['availability']:.3f} "
              f"P={row['performance']:.3f} Q={row['quality']:.3f} OEE={row['oee']:.3f} "
              f"down={row['downtime_min']} min rejects={row['rejects']}")
    print("\nlist_downtime('2026-12-10', shift=2) -> totals_by_reason")
    for t in list_downtime("2026-12-10", shift=2)["totals_by_reason"]:
        print(f"  {t['reason']:14s} {str(t['alarm_code']):5s} stops={t['stops']} minutes={t['minutes']}")
    print("\nrun_tool('list_downtime', {'day': 'yesterday'})")
    print("  ", run_tool("list_downtime", {"day": "yesterday"}))
    print("\nwrite attempt through the read-only connection:")
    try:
        _connect().execute("DELETE FROM downtime_event")
    except sqlite3.OperationalError as e:
        print("   sqlite3.OperationalError:", e)
