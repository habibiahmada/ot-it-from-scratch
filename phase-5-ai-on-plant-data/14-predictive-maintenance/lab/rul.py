"""Step 2: estimate remaining useful life (RUL) by extending the trend.

On each check day we only use data up to that day (no peeking at the future):
  - linear model:       vib = a + b * day            (np.polyfit degree 1)
  - exponential model:  vib - healthy = exp(c + k * day)
                        fitted as a straight line on log(vib - healthy)
Then we solve for the day each model reaches the limit. RUL = that day - today.

Run after trend.py:  uv run --with numpy --with pandas python rul.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

LIMIT = 4.5    # mm/s, replace the bearing before the daily mean gets here
WINDOW = 30    # days of history used for each fit
DATA = Path(__file__).parent / "data"

daily = pd.read_csv(DATA / "bearing_daily.csv", parse_dates=["ts"]).set_index("ts")
healthy = daily.loc[daily["day"].between(7, 60), "vibration_mm_s"].mean()


def window(today: int) -> pd.DataFrame:
    """The last WINDOW days up to and including today."""
    return daily[(daily["day"] > today - WINDOW) & (daily["day"] <= today)]


def rul_linear(win):
    """Day the straight line reaches LIMIT, or None if it is not rising."""
    b, a = np.polyfit(win["day"], win["vibration_mm_s"], 1)  # highest power first
    return ((LIMIT - a) / b if b > 0 else None), (a, b)


def rul_exp(win):
    """Day the exponential curve reaches LIMIT, or None if it cannot be fitted."""
    excess = win["vibration_mm_s"] - healthy
    keep = excess > 0.02                     # log needs positive values
    if keep.sum() < 10:
        return None, None
    k, c = np.polyfit(win.loc[keep, "day"], np.log(excess[keep]), 1)
    return ((np.log(LIMIT - healthy) - c) / k if k > 0 else None), (c, k)


if __name__ == "__main__":
    actual = int(daily.loc[daily["vibration_mm_s"] >= LIMIT, "day"].iloc[0])
    print(f"healthy level {healthy:.3f} mm/s; daily mean first reaches {LIMIT} mm/s on day {actual}\n")
    print("today  true RUL   linear: cross  RUL    exponential: cross  RUL")
    for today in range(110, 180, 10):
        win = window(today)
        lin, _ = rul_linear(win)
        exp, _ = rul_exp(win)
        lin_s = f"{lin:6.1f} {lin - today:6.1f}" if lin else "   n/a    n/a"
        exp_s = f"{exp:6.1f} {exp - today:6.1f}" if exp else "   n/a    n/a"
        print(f"{today:5d}  {actual - today:6d}   {lin_s}         {exp_s}")
