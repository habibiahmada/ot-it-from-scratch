"""Lesson 14: extend the trend to the limit and read off the remaining useful life.

For each 'today' from day 110 to day 178, fit a straight line and an
exponential curve to the last 30 daily means (the lab's rul.py functions) and
extend both until they reach the 4.5 mm/s replacement limit.

Run the lab first (generate_data.py, trend.py), then:
    uv run --with pillow --with pandas --with numpy python tools/animations/p5_rul_extrapolation.py
"""

import sys

import numpy as np

from anim import *
from p5_chart import Axes, legend

LESSON = "phase-5-ai-on-plant-data/14-predictive-maintenance"
OUT = lesson_images(LESSON) / "rul-extrapolation.gif"
sys.path.insert(0, str(REPO / LESSON / "lab"))
from rul import LIMIT, WINDOW, daily, healthy, rul_exp, rul_linear, window  # noqa: E402

ACT = 21  # lead time 14 + margin 7, as in plan.py
ACTUAL = int(daily.loc[daily["vibration_mm_s"] >= LIMIT, "day"].iloc[0])
ax = Axes((80, 112, 640, 420), (80, 240), (0, 6))


def draw(today, order_day):
    img, d = new_frame()
    title(d, "Remaining useful life: extend the trend to the limit",
          f"Each day: fit the last {WINDOW} daily means, extend the fit to {LIMIT} mm/s")
    ax.frame(d, xticks=range(80, 241, 40), yticks=range(0, 7, 2), xfmt=lambda v: f"day {v}",
             ylabel="vibration mm/s (daily mean)")
    win = window(today)
    a, b = ax.px(win["day"].iloc[0], 6), ax.px(today, 0)
    d.rectangle((a[0], a[1] + 1, b[0], b[1] - 1), fill=BLUE_SOFT)
    ax.hline(d, LIMIT, RED, 2, label="limit 4.5 mm/s", label_side="l")
    seen = daily[(daily["day"] >= 80) & (daily["day"] <= today)]
    for x, y in zip(seen["day"], seen["vibration_mm_s"]):
        ax.dot(d, x, y, 3, STEEL)

    lin, (la, lb) = rul_linear(win)
    exp, ep = rul_exp(win)
    xs = np.linspace(win["day"].iloc[0], 240, 120)
    yl = la + lb * xs
    ax.dashed(d, xs[yl <= 6], yl[yl <= 6], MUTED, 3)  # stop at the top of the chart, do not flatten
    if ep:
        c, k = ep
        xe = xs[xs <= (exp if exp else 240) + 0.01]
        ax.line(d, xe, healthy + np.exp(c + k * xe), BLUE, 3)
    ax.vline(d, today, INK, 2)
    text(d, (ax.px(today, 0)[0], ax.y0 + 8), "today", 16, INK, bold=True, anchor="ma")
    if exp and exp <= 240:
        px, py = ax.px(exp, LIMIT)
        d.ellipse((px - 7, py - 7, px + 7, py + 7), fill=BLUE, outline=INK, width=2)
    legend(d, 86, 466, [(STEEL, "daily mean", "dot"), (BLUE_SOFT, f"last {WINDOW} days", "band"),
                        (MUTED, "linear fit", "dash"), (BLUE, "exponential fit", "line")])

    box(d, (664, 112, 930, 420), fill=PANEL, outline=LINE)
    text(d, (684, 138), f"today: day {today}", 20, bold=True)
    text(d, (684, 180), "linear RUL", 17, MUTED)
    text(d, (920, 180), f"{lin - today:.0f} days" if lin else "n/a", 18, bold=True, anchor="ra")
    text(d, (684, 212), "exponential RUL", 17, MUTED)
    text(d, (920, 212), f"{exp - today:.0f} days" if exp else "n/a", 18, BLUE, bold=True, anchor="ra")
    text(d, (684, 254), f"act when RUL ≤ {ACT} days", 16, MUTED)
    if order_day and today >= order_day:
        box(d, (684, 284, 910, 340), "work order raised", fill=AMBER_SOFT, outline=AMBER, size=18,
            color=AMBER, sub=f"on day {order_day}")
    if today >= ACTUAL:
        text(d, (684, 362), f"limit reached: day {ACTUAL}", 17, RED, bold=True)
        text(d, (684, 388), f"warning: {ACTUAL - order_day} days", 17, RED, bold=True)

    if today >= ACTUAL:
        cap, col = f"Day {ACTUAL}: limit reached. The work order went out {ACTUAL - order_day} days earlier.", RED
    elif order_day and today >= order_day:
        cap, col = "Exponential RUL is under the lead time + margin: order the bearing, book a stop.", AMBER
    elif lin and lin - today > 100:
        cap, col = f"The straight line is far too optimistic ({lin - today:.0f} days). Wear speeds up.", INK
    else:
        cap, col = "Both fits are redone every day with the newest data, so the estimate updates.", INK
    caption(d, cap, col)
    return img


def order_day():
    for t in range(100, ACTUAL + 1):
        e, _ = rul_exp(window(t))
        if e and e - t <= ACT:
            return t
    return None


if __name__ == "__main__":
    od = order_day()
    days = list(range(110, ACTUAL, 2)) + [ACTUAL]
    frames = []
    for t in days:
        frames += [draw(t, od)] * (6 if t == od or t == od + 1 else 2)
    save_gif(frames, OUT, ms=110, hold_last=30)
    print("work order day", od, "actual", ACTUAL)
