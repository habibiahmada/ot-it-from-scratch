"""Lesson 13: how a z-score turns 'is this temperature odd?' into one number.

Uses the real day-1 running temperatures from the lesson's lab data, so run
the lab's generate_data.py first. Then:
    uv run --with pillow --with pandas python tools/animations/p5_zscore_basics.py
"""

import sys

import numpy as np
import pandas as pd

from anim import *
from p5_chart import Axes

LESSON = "phase-5-ai-on-plant-data/13-anomaly-detection"
OUT = lesson_images(LESSON) / "zscore-basics.gif"
sys.path.insert(0, str(REPO / LESSON / "lab"))
from common import load, split  # noqa: E402

train, _ = split(load())
temps = train.loc[train["settled"], "motor_temp_c"].to_numpy()
MU, SD = temps.mean(), temps.std(ddof=1)
BINS = np.arange(39.95, 56.0, 0.3)  # 0.3 wide = exactly three 0.1 °C steps per bar
FULL, _ = np.histogram(temps, BINS)
ax = Axes((70, 120, 650, 420), (40, 56), (0, FULL.max() * 1.15))

NEW = [(46.0, "A normal minute"), (53.9, "The 11:17 spike")]
F_FILL, F_STATS, F_NEW1, F_NEW2, F_END = 36, 66, 96, 136, 176


def draw(f):
    img, d = new_frame()
    title(d, "z-score: how unusual is this reading?",
          f"Day 1, {len(temps)} minutes while the line runs: motor temperature in °C")
    ax.frame(d, xticks=range(40, 57, 2), yticks=range(0, int(FULL.max() * 1.15), 50),
             xlabel="motor temperature (°C)", ylabel="minutes")

    p_stats = phase(f, F_FILL, 24)
    if p_stats > 0:  # shaded bands: ±3, ±2, ±1 standard deviations
        for k, col in ((3, mix(BLUE_SOFT, PANEL, 0.55)), (2, mix(BLUE_SOFT, PANEL, 0.25)), (1, BLUE_SOFT)):
            if p_stats >= (3 - k + 1) / 3:
                a = ax.px(MU - k * SD, ax.ymax)
                b = ax.px(MU + k * SD, 0)
                d.rectangle((a[0], a[1] + 2, b[0], b[1] - 1), fill=col)
                text(d, ((a[0] + ax.px(MU - (k - 1) * SD, 0)[0]) / 2, ax.y0 + 16), f"{k}σ", 16, BLUE, bold=True, anchor="mm")

    # histogram fills up as minutes arrive
    n = int(len(temps) * ease(phase(f, 0, F_FILL)))
    counts, _ = np.histogram(temps[:n], BINS)
    for c, lo in zip(counts, BINS[:-1]):
        if c:
            a, b = ax.px(lo + 0.02, c), ax.px(lo + 0.28, 0)
            d.rectangle((a[0], a[1], b[0], b[1] - 1), fill=STEEL)
    if p_stats > 0:
        x, _ = ax.px(MU, 0)
        d.line((x, ax.y0, x, ax.y1), fill=GREEN, width=3)

    # right panel: the formula and the numbers
    box(d, (680, 120, 930, 420), fill=PANEL, outline=LINE)
    text(d, (700, 146), "z = (x − mean) / std", 18, bold=True, mono=False)
    if p_stats > 0:
        text(d, (700, 188), f"mean = {MU:.2f} °C", 17, GREEN, bold=True)
        text(d, (700, 216), f"std  = {SD:.2f} °C", 17, BLUE, bold=True)
        text(d, (700, 244), f"±3σ: {MU - 3 * SD:.1f} to {MU + 3 * SD:.1f} °C", 16, MUTED)

    cap = f"Each bar counts minutes at that temperature. {n} of {len(temps)} minutes so far."
    color = INK
    if f >= F_FILL:
        cap = "Mean = the centre. Standard deviation (std, σ) = how wide the normal spread is."
    for i, (x, label) in enumerate(NEW):
        start = (F_NEW1, F_NEW2)[i]
        if f < start:
            continue
        p = ease(phase(f, start, 14))
        z = (x - MU) / SD
        bad = abs(z) > 3
        col = RED if bad else GREEN
        px, _ = ax.px(x, 0)
        py = lerp(ax.y0 - 10, ax.y1 - 14, p)
        if f < (F_NEW2 if i == 0 else F_END):
            d.ellipse((px - 10, py - 10, px + 10, py + 10), fill=col, outline=INK, width=2)
            yy = 292
            text(d, (700, yy), f"new x = {x:.1f} °C", 17, bold=True)
            if p >= 1:
                text(d, (700, yy + 30), f"z = ({x:.1f} − {MU:.2f}) / {SD:.2f}", 16, MUTED)
                text(d, (700, yy + 60), f"z = {z:+.1f}", 22, col, bold=True)
                text(d, (700, yy + 94), "ANOMALY: |z| > 3" if bad else "normal: |z| ≤ 3", 17, col, bold=True)
                cap = (f"{label}: {x:.1f} °C is {abs(z):.1f} std above the mean, far outside ±3σ. Flag it."
                       if bad else f"{label}: {x:.1f} °C is {z:.1f} std from the mean, inside the normal spread.")
                color = col
        else:
            d.ellipse((px - 6, ax.y1 - 20, px + 6, ax.y1 - 8), fill=col)
    caption(d, cap, color)
    return img


if __name__ == "__main__":
    print(f"mean {MU:.3f} std {SD:.3f}")
    save_gif([draw(f) for f in range(F_END)], OUT, ms=90, hold_last=20)
