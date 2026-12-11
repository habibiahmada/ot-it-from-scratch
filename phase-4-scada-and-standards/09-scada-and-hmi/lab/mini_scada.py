"""A tiny SCADA core: tag database, polling, one alarm and a historian.

Run the simulator first, then in a second terminal:
    uv run --with pymodbus==3.16.2 python mini_scada.py --seconds 34

What it does every 0.5 s:
  1. reads every tag from the simulator over Modbus TCP (port 5020)
  2. feeds the motor temperature into an alarm state machine
     (ISA-18.2 core states: NORMAL, UNACK, ACKED, RTN_UNACK)
  3. stores the temperature in a SQLite "historian" only when it changed
     by more than 0.5 C (or 10 s passed), like a real historian's deadband
At the end it prints a trend summary from the historian.
"""

import argparse
import asyncio
import sqlite3
import time
from dataclasses import dataclass

from pymodbus.client import AsyncModbusTcpClient

# --- 1. the tag database ------------------------------------------------------
# A tag is a name for one value in the PLC. Screens, alarms and trends use the
# name; only this table knows the Modbus address and the scaling.
TAGS = {
    "Line1.Conveyor.RunCmd":     {"area": "coil",     "addr": 0, "scale": None, "unit": ""},
    "Line1.Filler.BottleSensor": {"area": "discrete", "addr": 0, "scale": None, "unit": ""},
    "Line1.Filler.BottleCount":  {"area": "holding",  "addr": 0, "scale": 1,    "unit": "bottles"},
    "Line1.Filler.MotorTemp":    {"area": "input",    "addr": 0, "scale": 0.1,  "unit": "C"},
}


async def read_tag(client: AsyncModbusTcpClient, tag: dict):
    area, addr = tag["area"], tag["addr"]
    if area == "coil":
        return (await client.read_coils(addr, count=1)).bits[0]
    if area == "discrete":
        return (await client.read_discrete_inputs(addr, count=1)).bits[0]
    if area == "holding":
        raw = (await client.read_holding_registers(addr, count=1)).registers[0]
    else:
        raw = (await client.read_input_registers(addr, count=1)).registers[0]
    return round(raw * tag["scale"], 1)


# --- 2. the alarm -------------------------------------------------------------
@dataclass
class Alarm:
    name: str
    limit: float        # becomes active at or above this value
    deadband: float     # must fall below limit - deadband to clear
    on_delay: int       # samples in a row above the limit before it is raised
    priority: str
    state: str = "NORMAL"
    _over: int = 0
    active: bool = False

    def update(self, value: float) -> str | None:
        """Feed one sample. Returns the event name if the state changed."""
        if value >= self.limit:
            self._over += 1
        else:
            self._over = 0
        was_active = self.active
        if not self.active and self._over >= self.on_delay:
            self.active = True
        elif self.active and value < self.limit - self.deadband:
            self.active = False
        if self.active and not was_active:
            # NORMAL -> UNACK, or RTN_UNACK -> UNACK if it comes back before ack
            self.state = "UNACK"
            return "raised"
        if was_active and not self.active:
            self.state = "NORMAL" if self.state == "ACKED" else "RTN_UNACK"
            return "cleared"
        return None

    def acknowledge(self) -> str | None:
        if self.state == "UNACK":
            self.state = "ACKED"
            return "acknowledged"
        if self.state == "RTN_UNACK":
            self.state = "NORMAL"
            return "acknowledged"
        return None


def naive_alarm_count(samples: list[float], limit: float) -> int:
    """How many times an alarm with no deadband and no delay would have fired."""
    fired, above = 0, False
    for v in samples:
        if v >= limit and not above:
            fired += 1
        above = v >= limit
    return fired


# --- 3. the historian ---------------------------------------------------------
class Historian:
    def __init__(self, path: str, deadband: float, max_gap_s: float):
        self.db = sqlite3.connect(path)
        self.db.execute("DROP TABLE IF EXISTS samples")
        self.db.execute("CREATE TABLE samples (tag TEXT, ts REAL, value REAL)")
        self.deadband, self.max_gap_s = deadband, max_gap_s
        self.last: dict[str, tuple[float, float]] = {}

    def record(self, tag: str, ts: float, value: float) -> bool:
        prev = self.last.get(tag)
        if prev and abs(value - prev[1]) <= self.deadband and ts - prev[0] < self.max_gap_s:
            return False                       # inside the deadband: skip
        self.db.execute("INSERT INTO samples VALUES (?, ?, ?)", (tag, ts, value))
        self.last[tag] = (ts, value)
        return True


async def main(seconds: float) -> None:
    client = AsyncModbusTcpClient("127.0.0.1", port=5020)
    await client.connect()
    alarm = Alarm("Line1.Filler.MotorTemp.HI", limit=80.0, deadband=2.0, on_delay=2, priority="High")
    hist = Historian("historian.db", deadband=0.5, max_gap_s=10)
    ack_after = [3, 10]                        # the scripted operator: fast the first time, slow the second
    raised_at, temps, stored, raised_count = None, [], 0, 0
    t0 = time.monotonic()
    n = 0
    while (t := time.monotonic() - t0) < seconds:
        values = {name: await read_tag(client, tag) for name, tag in TAGS.items()}
        temp = values["Line1.Filler.MotorTemp"]
        temps.append(temp)
        stored += hist.record("Line1.Filler.MotorTemp", t, temp)

        events = []
        if (ev := alarm.update(temp)) is not None:
            events.append(ev)
            if ev == "raised":
                raised_at = n
                raised_count += 1
        if raised_at is not None and ack_after and n - raised_at == ack_after[0]:
            if (ev := alarm.acknowledge()) is not None:
                events.append("operator " + ev)
            ack_after.pop(0)
            raised_at = None
        note = ("  <- " + ", ".join(events)) if events else ""
        print(f"t={t:5.1f}s  MotorTemp={temp:5.1f} C  BottleCount={values['Line1.Filler.BottleCount']}"
              f"  alarm={alarm.state:<9}{note}")
        n += 1
        await asyncio.sleep(0.5 - ((time.monotonic() - t0) % 0.5))
    client.close()
    hist.db.commit()

    print()
    print(f"polled {len(temps)} samples, historian stored {stored} rows "
          f"({100 * stored // len(temps)}%)")
    print(f"an alarm with no deadband and no on-delay would have fired "
          f"{naive_alarm_count(temps, 80.0)} times; ours fired "
          f"{raised_count} times")
    print("trend from the historian, 5 s buckets:")
    rows = hist.db.execute(
        "SELECT CAST(ts / 5 AS INT) * 5 AS bucket, MIN(value), ROUND(AVG(value), 1), MAX(value), COUNT(*)"
        " FROM samples WHERE tag = ? GROUP BY bucket ORDER BY bucket",
        ("Line1.Filler.MotorTemp",),
    ).fetchall()
    for bucket, lo, avg, hi, count in rows:
        bar = "#" * int((hi - 40) / 2)
        print(f"  {bucket:3d}-{bucket + 5:<3d}s  min {lo:5.1f}  avg {avg:5.1f}  max {hi:5.1f}  rows {count:2d}  {bar}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--seconds", type=float, default=34)
    asyncio.run(main(p.parse_args().seconds))
