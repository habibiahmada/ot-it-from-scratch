"""Step 3: turn a daily RUL estimate into a maintenance decision.

Every day from day 100 we refit both models on the last 30 days. The planner
acts on the exponential estimate: when RUL drops below the spare-part lead
time plus a safety margin, it raises a work order.

Run after trend.py:  uv run --with numpy --with pandas python plan.py
"""

from rul import LIMIT, daily, rul_exp, rul_linear, window

LEAD_TIME = 14   # days to get a new bearing and book a stop
MARGIN = 7       # extra days in case the estimate is optimistic

actual = int(daily.loc[daily["vibration_mm_s"] >= LIMIT, "day"].iloc[0])
print(f"act when estimated RUL <= {LEAD_TIME + MARGIN} days\n")
print("day  lin RUL  exp RUL")
for today in range(100, actual + 1):
    lin, _ = rul_linear(window(today))
    exp, _ = rul_exp(window(today))
    lin_rul = lin - today if lin else None
    exp_rul = exp - today if exp else None
    if today % 10 == 0:
        fmt = lambda r: "n/a" if r is None else str(round(r))
        print(f"{today:3d}  {fmt(lin_rul):>7}  {fmt(exp_rul):>7}")
    if exp_rul is not None and exp_rul <= LEAD_TIME + MARGIN:
        print(f"\nday {today}: exponential RUL {exp_rul:.1f} days -> raise work order")
        print(f"limit actually reached on day {actual}: {actual - today} days of warning")
        lin_day = next((t for t in range(100, actual + 1)
                        if (r := rul_linear(window(t))[0]) and r - t <= LEAD_TIME + MARGIN), None)
        print(f"the linear model would have raised it on day {lin_day}: "
              f"{actual - lin_day if lin_day else 0} days of warning")
        break
