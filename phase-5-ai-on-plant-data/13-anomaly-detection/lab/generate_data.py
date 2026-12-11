"""Simulate three days of minute data from the bottle-filling line.

Columns written to data/line_minute.csv:
  ts             timestamp, one row per minute
  bottles_per_min  bottles counted in that minute (delta of holding register 0)
  motor_temp_c   conveyor motor temperature (input register 0 divided by 10)
  event          ground truth: none, spike, jam or overheat

Day 1 is a clean day used as the "known good" baseline. Three problems are
injected on days 2 and 3 so we can check which detector finds which problem.

Run:  uv run --with numpy --with pandas python generate_data.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 7
START = "2026-11-02 06:00"  # a Monday, start of the morning shift
MINUTES = 3 * 24 * 60
AMBIENT = 30.0  # degrees C around the motor when the line is stopped
HEAT_PER_BOTTLE = 0.25  # each bottle/min of load adds this much to the steady temp
TAU_MIN = 20.0  # thermal time constant of the motor, in minutes

rng = np.random.default_rng(SEED)
ts = pd.date_range(START, periods=MINUTES, freq="min")
minute_of_day = (ts.hour * 60 + ts.minute).to_numpy()

# --- production: 60 bottles/min, a 30 minute break four hours into each shift
shift_start = np.array([6 * 60, 14 * 60, 22 * 60])
on_break = np.zeros(MINUTES, dtype=bool)
for s in shift_start:
    b = (s + 4 * 60) % 1440
    on_break |= (minute_of_day >= b) & (minute_of_day < b + 30)
bpm = np.where(on_break, 0, rng.normal(60, 2.0, MINUTES)).round().clip(0)

event = np.array(["none"] * MINUTES, dtype=object)
extra_heat = np.zeros(MINUTES)  # added to the steady temperature by a fault


def idx(day: int, hhmm: str) -> int:
    """Row index of a clock time on day 1, 2 or 3."""
    t = pd.Timestamp(START).normalize() + pd.Timedelta(days=day - 1) + pd.Timedelta(hhmm + ":00")
    return int((t - pd.Timestamp(START)) / pd.Timedelta(minutes=1))


# fault 1, day 2 15:40-16:05: bottles jam at the infeed, the motor strains
j0, j1 = idx(2, "15:40"), idx(2, "16:05")
bpm[j0:j1] = rng.normal(24, 3.0, j1 - j0).round()
extra_heat[j0:j1] = 12.0
event[j0:j1] = "jam"

# fault 2, day 3 12:30-14:30: the motor cooling fan slowly clogs, then is cleaned
o0, o1 = idx(3, "12:30"), idx(3, "14:30")
extra_heat[o0:o1] = np.linspace(0, 10.0, o1 - o0)
event[o0:o1] = "overheat"

# --- motor temperature: first-order lag toward a steady value
daily = 1.5 * np.sin(2 * np.pi * (minute_of_day - 9 * 60) / 1440)  # warmer afternoons
target = AMBIENT + daily + HEAT_PER_BOTTLE * bpm + extra_heat
temp = np.empty(MINUTES)
temp[0] = target[0]
alpha = 1 - np.exp(-1 / TAU_MIN)
for i in range(1, MINUTES):
    temp[i] = temp[i - 1] + alpha * (target[i] - temp[i - 1])
# the fan fault takes a while to cool down after cleaning: label that tail too
tail = (np.arange(MINUTES) >= o1) & (temp - (target - extra_heat) > 1.0) & (np.arange(MINUTES) < o1 + 90)
event[tail] = "overheat"

temp += rng.normal(0, 0.25, MINUTES)  # sensor noise

# fault 3, day 2 11:17: one bad reading (loose sensor wire), one minute only
s0 = idx(2, "11:17")
temp[s0] += 9.0
event[s0] = "spike"

# the PLC stores temperature as an integer in tenths of a degree (452 = 45.2 C)
temp = np.round(temp * 10) / 10

df = pd.DataFrame({"ts": ts, "bottles_per_min": bpm.astype(int), "motor_temp_c": temp, "event": event})
out = Path(__file__).parent / "data" / "line_minute.csv"
out.parent.mkdir(exist_ok=True)
df.to_csv(out, index=False)

print(f"wrote {out.name}: {len(df)} rows, {out.stat().st_size // 1024} KB")
print(df.groupby("event").size().rename("minutes").to_string())
print(df[["bottles_per_min", "motor_temp_c"]].describe().round(2).to_string())
