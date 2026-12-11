"""Step 1 and 2: z-score detectors on motor temperature.

  A. fixed z-score: mean and standard deviation learned from day 1
  B. same, but only judged while the line is running and settled
  C. rolling z-score: compare each minute with the previous 60 minutes

Run:  uv run --with numpy --with pandas python zscore_detect.py
"""

import pandas as pd

from common import load, report, split

LIMIT = 3.0  # flag when the value is more than 3 standard deviations away

df = load()
train, test = split(df)
temp = df["motor_temp_c"]

# A. one mean and one standard deviation for the whole day
mu, sigma = train["motor_temp_c"].mean(), train["motor_temp_c"].std()
z_fixed = (temp - mu) / sigma
print(f"day 1 baseline: mean {mu:.2f} C, std {sigma:.2f} C -> band {mu - LIMIT * sigma:.1f} .. {mu + LIMIT * sigma:.1f} C")
rows = [report("A. fixed z-score, all minutes", test, z_fixed.abs() > LIMIT)]

# B. learn and judge only minutes where the line runs and the motor is settled
run = train[train["settled"]]
mu_r, sigma_r = run["motor_temp_c"].mean(), run["motor_temp_c"].std()
z_run = (temp - mu_r) / sigma_r
print(f"\nrunning-only baseline: mean {mu_r:.2f} C, std {sigma_r:.2f} C -> band {mu_r - LIMIT * sigma_r:.1f} .. {mu_r + LIMIT * sigma_r:.1f} C")
rows.append(report("B. fixed z-score, running only", test, (z_run.abs() > LIMIT) & df["settled"]))

# C. rolling: the last 60 minutes are the baseline; shift(1) keeps the
#    current minute out of its own baseline
roll_mean = temp.rolling(60, min_periods=60).mean().shift(1)
roll_std = temp.rolling(60, min_periods=60).std().shift(1)
z_roll = (temp - roll_mean) / roll_std
rows.append(report("C. rolling 60 min z-score, running only", test, (z_roll.abs() > LIMIT) & df["settled"]))

# keep the numbers for the comparison script and the animation
out = df[["bottles_per_min", "motor_temp_c", "event", "settled"]].copy()
out["z_fixed_run"] = z_run.round(3)
out["roll_mean"] = roll_mean.round(3)
out["roll_std"] = roll_std.round(4)
out["z_roll"] = z_roll.round(3)
out.to_csv("data/zscore_result.csv")
pd.DataFrame(rows).to_csv("data/zscore_summary.csv", index=False)
print("\nwrote data/zscore_result.csv and data/zscore_summary.csv")
