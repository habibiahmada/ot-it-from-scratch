"""Simulate 200 days of hourly condition data from the conveyor motor bearing.

Columns written to data/bearing_hourly.csv:
  ts              timestamp, one row per hour
  vibration_mm_s  vibration velocity, RMS, in mm/s (from a sensor on the bearing housing)
  bearing_temp_c  bearing housing temperature in degrees C

The bearing is healthy until day 95. Then a small defect starts and grows a bit
faster every day (exponential growth), which is how rolling-element bearing
damage usually develops. The script also prints the day the noise-free curve
reaches the replacement limit, so the RUL estimates can be checked.

Run:  uv run --with numpy --with pandas python generate_data.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 11
DAYS = 200
START = "2026-04-01"
ONSET_DAY = 95       # defect starts
BASE_VIB = 1.1       # mm/s, healthy bearing
GROWTH = 0.035       # per day: the defect part grows about 3.6% per day
AMP = 0.197          # mm/s, size of the defect term at onset
LIMIT = 4.5          # mm/s, the replacement limit chosen for this example

rng = np.random.default_rng(SEED)
hours = DAYS * 24
ts = pd.date_range(START, periods=hours, freq="h")
day = np.arange(hours) / 24.0

defect = np.where(day >= ONSET_DAY, AMP * (np.exp(GROWTH * (day - ONSET_DAY)) - 1), 0.0)
clean = BASE_VIB + defect

# load changes with the production schedule: lighter load at night (22:00-06:00)
night = (ts.hour >= 22) | (ts.hour < 6)
load = np.where(night, 0.9, 1.0)
vib = clean * load * rng.lognormal(0, 0.08, hours)  # multiplicative measurement noise

ambient = 28 + 2.0 * np.sin(2 * np.pi * (ts.hour.to_numpy() - 9) / 24)
temp = ambient + 22 * load + 1.6 * defect + rng.normal(0, 0.4, hours)

df = pd.DataFrame({"ts": ts, "vibration_mm_s": vib.round(3), "bearing_temp_c": temp.round(2)})
out = Path(__file__).parent / "data" / "bearing_hourly.csv"
out.parent.mkdir(exist_ok=True)
df.to_csv(out, index=False)

true_day = ONSET_DAY + np.log((LIMIT - BASE_VIB) / AMP + 1) / GROWTH
print(f"wrote {out.name}: {len(df)} rows, {out.stat().st_size // 1024} KB")
print(f"noise-free daytime vibration reaches {LIMIT} mm/s on day {true_day:.1f}")
