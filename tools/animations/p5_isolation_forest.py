"""Lesson 13: Isolation Forest isolates odd points with few random cuts.

Draws one random isolation tree (the same procedure as the original paper:
pick a random feature, pick a random split between the min and max of the
points still in play, keep the side with the target) for two real minutes
from the lab data: the jam at 16:00 on day 2 and an ordinary minute of day 1.
The final frame shows the average number of cuts over 1000 such trees and the
scikit-learn score_samples value the lab computed for both minutes.

Run the lab first (generate_data.py, iforest_detect.py), then:
    uv run --with pillow --with pandas --with numpy python tools/animations/p5_isolation_forest.py
"""

import numpy as np
import pandas as pd

from anim import *
from p5_chart import Axes

LESSON = "phase-5-ai-on-plant-data/13-anomaly-detection"
OUT = lesson_images(LESSON) / "isolation-forest.gif"
res = pd.read_csv(REPO / LESSON / "lab" / "data" / "iforest_result.csv", parse_dates=["ts"]).set_index("ts")

day1 = res[(res.index < "2026-11-03 06:00") & res["settled"]]
sample = day1.sample(80, random_state=3)
jam_t = pd.Timestamp("2026-11-03 16:00")
jam = res.loc[jam_t]
# an ordinary minute: the sampled point closest to the middle of the cloud
mid = sample[["bottles_per_min", "motor_temp_c"]].median()
dist = ((sample["bottles_per_min"] - mid.iloc[0]) / 2) ** 2 + (sample["motor_temp_c"] - mid.iloc[1]) ** 2
normal_t = dist.idxmin()
pts = pd.concat([sample, res.loc[[jam_t]]])
P = pts[["bottles_per_min", "motor_temp_c"]].to_numpy(float)
i_jam = len(P) - 1
i_norm = list(pts.index).index(normal_t)


def isolate(target, rng):
    """Return the list of cuts (feature, value, region) until target is alone."""
    alive = np.arange(len(P))
    region = [10.0, 70.0, 38.0, 52.0]  # xmin, xmax, ymin, ymax (drawing area)
    cuts = []
    while len(alive) > 1 and len(cuts) < 30:
        f = rng.integers(2)
        lo, hi = P[alive, f].min(), P[alive, f].max()
        if lo == hi:
            f = 1 - f
            lo, hi = P[alive, f].min(), P[alive, f].max()
            if lo == hi:
                break
        v = rng.uniform(lo, hi)
        cuts.append((f, v, region.copy()))
        keep_low = P[target, f] < v
        alive = alive[(P[alive, f] < v) == keep_low]
        if f == 0:
            region[1 if keep_low else 0] = v
        else:
            region[3 if keep_low else 2] = v
        cuts[-1] = (f, v, cuts[-1][2], alive.copy())
    return cuts


avg = {}
for name, t in (("jam", i_jam), ("normal", i_norm)):
    rng = np.random.default_rng(0)
    avg[name] = np.mean([len(isolate(t, rng)) for _ in range(1000)])


def pick(target, want):
    """A seed whose tree needs about the average number of cuts, to show a typical case."""
    for seed in range(500):
        c = isolate(target, np.random.default_rng(seed))
        if len(c) == round(want):
            return c
    return isolate(target, np.random.default_rng(0))


CASES = [
    ("jam", i_jam, pick(i_jam, avg["jam"]), RED, f"jam minute, day 2 16:00 ({jam['motor_temp_c']:.1f} °C, {jam['bottles_per_min']:.0f}/min)"),
    ("normal", i_norm, pick(i_norm, avg["normal"]), GREEN,
     f"ordinary minute, day 1 {normal_t:%H:%M} ({P[i_norm, 1]:.1f} °C, {P[i_norm, 0]:.0f}/min)"),
]
ax = Axes((70, 112, 640, 420), (10, 70), (38, 52))
CUT_F = 9


def base(d, sub):
    title(d, "Isolation Forest: count the random cuts", sub)
    ax.frame(d, xticks=range(10, 71, 10), yticks=range(38, 53, 2), yfmt=lambda v: f"{v}°",
             xlabel="bottles per minute", ylabel="motor °C")


def draw_case(case, k, sub_t, alive_prev, alive_now, shown_cuts):
    name, target, cuts, col, label = case
    img, d = new_frame()
    base(d, label)
    for j in range(len(P)):
        if j == target:
            continue
        on = j in alive_now
        faded = j in alive_prev and not on
        c = STEEL if on else (mix(GREY, PANEL, 0.5 + 0.5 * sub_t) if faded else GREY_SOFT)
        ax.dot(d, P[j, 0], P[j, 1], 4, c)
    for f, v, reg, _ in shown_cuts:
        if f == 0:
            a, b = ax.px(v, reg[2]), ax.px(v, reg[3])
        else:
            a, b = ax.px(reg[0], v), ax.px(reg[1], v)
        d.line([a, b], fill=BLUE, width=3)
    tx, ty = ax.px(P[target, 0], P[target, 1])
    d.ellipse((tx - 12, ty - 12, tx + 12, ty + 12), outline=col, width=4)
    ax.dot(d, P[target, 0], P[target, 1], 6, col)
    box(d, (670, 112, 930, 420), fill=PANEL, outline=LINE)
    text(d, (690, 138), "cuts so far", 18, MUTED)
    text(d, (800, 200), str(len(shown_cuts)), 56, col, bold=True, anchor="mm")
    text(d, (690, 262), f"points still with it: {len(alive_now) - 1}", 17)
    text(d, (690, 300), "each cut: random signal,", 16, MUTED)
    text(d, (690, 322), "random value between the", 16, MUTED)
    text(d, (690, 344), "min and max still in play", 16, MUTED)
    return img, d


def frames():
    out = []
    for case in CASES:
        name, target, cuts, col, label = case
        alive = list(range(len(P)))
        shown = []
        img, d = draw_case(case, 0, 0, alive, alive, shown)
        caption(d, f"Target: the {name} minute (ring). Cut randomly until it stands alone.", col)
        out += [img] * 10
        for c in cuts:
            prev = alive
            shown = shown + [c]
            alive = list(c[3])
            for s in range(CUT_F):
                img, d = draw_case(case, len(shown), s / (CUT_F - 1), prev, alive, shown)
                axis = "bottles/min" if c[0] == 0 else "temperature"
                caption(d, f"Cut {len(shown)} on {axis} at {c[1]:.1f}: keep only the side with the target.")
                out.append(img)
        img, d = draw_case(case, len(shown), 1, alive, alive, shown)
        caption(d, f"Isolated after {len(shown)} cuts. "
                   + ("Few cuts: it sits far from the crowd." if name == "jam" else "Many cuts: it sits inside the crowd."), col)
        out += [img] * 22
    # summary
    img, d = new_frame()
    title(d, "Isolation Forest: average over many random trees", "Same two minutes, 1000 random trees each")
    for i, (name, t, _, col, label) in enumerate(CASES):
        y = 140 + i * 150
        box(d, (60, y, 900, y + 120), fill=PANEL, outline=col)
        text(d, (84, y + 30), label, 18, col, bold=True)
        text(d, (84, y + 72), f"average cuts to isolate: {avg[name]:.1f}", 20)
        sc = res.loc[jam_t if name == "jam" else normal_t, "if_score"]
        text(d, (560, y + 72), f"score_samples = {sc:.3f}", 20, mono=True)
    text(d, (60, 448), "Fewer cuts → lower score → more likely an anomaly. predict() returns -1 below the threshold.", 17, MUTED)
    caption(d, "The forest averages path length over its trees, so one lucky cut does not decide.")
    out += [img] * 40
    return out


if __name__ == "__main__":
    print(f"avg cuts jam {avg['jam']:.2f}, normal {avg['normal']:.2f}; normal minute {normal_t}")
    save_gif(frames(), OUT, ms=90)
