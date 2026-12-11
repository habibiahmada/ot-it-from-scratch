"""Step 4: put all detectors side by side, and try the two best ones together.

Run after zscore_detect.py and iforest_detect.py:
  uv run --with numpy --with pandas --with tabulate python compare.py

(tabulate is only needed for the Markdown table at the end.)
"""

import pandas as pd

from common import load, report, split

df = load()
_, test = split(df)
z = pd.read_csv("data/zscore_result.csv", parse_dates=["ts"]).set_index("ts")
f = pd.read_csv("data/iforest_result.csv", parse_dates=["ts"]).set_index("ts")

flag_b = (z["z_fixed_run"].abs() > 3) & z["settled"]
combined = report("E. B or D (z-score running only, or Isolation Forest)", test, flag_b | f["if_flag"])

rows = pd.concat([pd.read_csv("data/zscore_summary.csv"), pd.read_csv("data/iforest_summary.csv"),
                  pd.DataFrame([combined])], ignore_index=True)
print()
print(rows.to_markdown(index=False))
