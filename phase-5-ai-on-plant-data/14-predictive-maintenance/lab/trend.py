"""Step 1: turn noisy hourly readings into a trend you can see.

  1. resample hourly data to one mean value per day
  2. smooth with a 7-day rolling mean
  3. fit a straight line to the last 30 days and read its slope

Run:  uv run --with numpy --with pandas python trend.py
"""

import numpy as np
import pandas as pd

df = pd.read_csv("data/bearing_hourly.csv", parse_dates=["ts"]).set_index("ts")
daily = df.resample("1D").mean()                 # 24 hourly values -> 1 daily mean
daily["day"] = np.arange(len(daily))             # day 0 = 2026-04-01
daily["vib_7d"] = daily["vibration_mm_s"].rolling(7).mean()
daily["temp_7d"] = daily["bearing_temp_c"].rolling(7).mean()

print("hourly std of vibration on a healthy week:",
      round(df["vibration_mm_s"].iloc[: 7 * 24].std(), 3), "mm/s")
print("daily-mean std on the same weeks:        ",
      round(daily["vibration_mm_s"].iloc[7:60].std(), 3), "mm/s\n")

print(" day  date        vib 7d  slope 30d     temp 7d  slope 30d")
for d in [40, 80, 100, 120, 140, 160]:
    win = daily[(daily["day"] > d - 30) & (daily["day"] <= d)]
    vib_slope = np.polyfit(win["day"], win["vibration_mm_s"], 1)[0]   # mm/s per day
    temp_slope = np.polyfit(win["day"], win["bearing_temp_c"], 1)[0]  # C per day
    row = daily[daily["day"] == d].iloc[0]
    print(f"{d:4d}  {row.name.date()}  {row['vib_7d']:5.2f}   {vib_slope:+.4f}/day   "
          f"{row['temp_7d']:5.1f}   {temp_slope:+.3f}/day")

daily.round(4).to_csv("data/bearing_daily.csv")
print("\nwrote data/bearing_daily.csv")
