"""Lesson 14: reactive vs preventive vs predictive maintenance on one bearing.

All three rows use the same vibration history from the lab (the bearing
reaches the 4.5 mm/s limit on day 178). Reactive runs it to the breakdown,
preventive swaps it on a fixed 120-day calendar (an example interval), and
predictive swaps it on day 168: work order on day 154 (plan.py) plus the
14-day lead time.

    uv run --with pillow --with pandas python tools/animations/p5_maintenance_strategies.py
"""

import pandas as pd

from anim import *
from p5_chart import Axes

LESSON = "phase-5-ai-on-plant-data/14-predictive-maintenance"
OUT = lesson_images(LESSON) / "maintenance-strategies.gif"
daily = pd.read_csv(REPO / LESSON / "lab" / "data" / "bearing_daily.csv")
VIB = dict(zip(daily["day"], daily["vibration_mm_s"]))
LIMIT, FAIL, PREVENT, PREDICT = 4.5, 178, 120, 168
END = 200

ROWS = [
    ("Reactive", "fix it when it breaks", FAIL, RED, "breakdown", "unplanned stop, line down until a part arrives"),
    ("Preventive", f"swap every {PREVENT} days", PREVENT, AMBER, "planned swap", f"bearing still healthy: {FAIL - PREVENT} days of life thrown away"),
    ("Predictive", "swap when data says so", PREDICT, GREEN, "planned swap", f"planned stop {FAIL - PREDICT} days before the limit"),
]


def draw(day):
    img, d = new_frame()
    title(d, "Three ways to maintain the same bearing", "Same vibration history in every row; the only difference is when the bearing is changed")
    for i, (name, rule, swap, col, ev, note) in enumerate(ROWS):
        y0 = 100 + i * 116
        text(d, (32, y0 + 20), name, 20, col, bold=True)
        text(d, (32, y0 + 46), rule, 16, MUTED)
        ax = Axes((270, y0, 920, y0 + 66), (0, END), (0, 6))
        ax.frame(d, yticks=())
        ax.hline(d, LIMIT, RED, 1)
        xs = [x for x in range(0, min(day, swap) + 1)]
        ax.line(d, xs, [VIB[x] for x in xs], BLUE, 3)
        if day > swap:  # new bearing after the swap
            xs2 = list(range(swap + 1, day + 1))
            ax.line(d, xs2, [VIB[x - swap] for x in xs2], GREEN, 3)
        if day >= swap:
            px, py = ax.px(swap, VIB[swap])
            mark = RED if name == "Reactive" else col
            d.ellipse((px - 9, py - 9, px + 9, py + 9), fill=mark, outline=INK, width=2)
            text(d, (282, y0 + 34), f"{ev} on day {swap}", 16, mark, bold=True, anchor="lm")
            text(d, (272, y0 + 74), note, 16, mark)
        ax.vline(d, day, INK, 1)
    for x in range(0, END + 1, 50):
        px, _ = Axes((270, 0, 920, 1), (0, END), (0, 1)).px(x, 0)
        text(d, (px, 446), f"day {x}", 16, MUTED, anchor="ma")
    if day < PREVENT:
        cap = f"Day {day}: all three bearings run. Vibration is still low."
    elif day < PREDICT:
        cap = f"Day {day}: preventive already swapped a healthy bearing. Predictive watches the trend."
    elif day < FAIL:
        cap = f"Day {day}: predictive swaps in a planned stop, parts already on site."
    else:
        cap = f"Day {day}: reactive broke down on day {FAIL}. That stop was not planned."
    caption(d, cap)
    return img


if __name__ == "__main__":
    frames = [draw(t) for t in range(0, END + 1, 2)]
    save_gif(frames, OUT, ms=80, hold_last=35)
