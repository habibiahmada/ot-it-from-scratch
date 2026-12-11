"""Lesson 13: rolling mean with a ±3σ band, on the lab's real detector output.

Scene 1 (day 2, jam): the rolling band is narrow, the sudden rise breaks out
of it and is flagged; then the band widens and swallows the new level.
Scene 2 (day 3, clogged fan): the rolling z-score flags a few minutes when the
rise starts, then the slow rise drags the band along and it goes quiet; the
fixed running-only limit stays on for the whole problem.

Run the lab's generate_data.py and zscore_detect.py first, then:
    uv run --with pillow --with pandas python tools/animations/p5_rolling_band.py
"""

import pandas as pd

from anim import *
from p5_chart import Axes, legend

LESSON = "phase-5-ai-on-plant-data/13-anomaly-detection"
OUT = lesson_images(LESSON) / "rolling-zscore.gif"
z = pd.read_csv(REPO / LESSON / "lab" / "data" / "zscore_result.csv", parse_dates=["ts"]).set_index("ts")
FIXED_HI = 48.3  # upper ±3σ limit of the running-only baseline, printed by zscore_detect.py

SCENES = [
    dict(start="2026-11-03 15:00", end="2026-11-03 16:30", step=1, name="Day 2, 15:00-16:30: conveyor jam",
         fixed=False),
    dict(start="2026-11-04 12:00", end="2026-11-04 15:40", step=2, name="Day 3, 12:00-15:40: cooling fan clogs, then is cleaned",
         fixed=True),
]


def scene_frames(sc):
    seg = z.loc[sc["start"]:sc["end"]]
    t0 = seg.index[0]
    mins = ((seg.index - t0) / pd.Timedelta(minutes=1)).to_numpy()
    total = mins[-1]
    ax = Axes((80, 118, 900, 408), (0, total), (40, 58))
    ticks = list(range(0, int(total) + 1, 30))
    hhmm = lambda m: (t0 + pd.Timedelta(minutes=m)).strftime("%H:%M")
    frames = []
    n_steps = len(seg) // sc["step"]
    for k in range(n_steps + 12):
        upto = min(len(seg), (k + 1) * sc["step"])
        s = seg.iloc[:upto]
        m = mins[:upto]
        img, d = new_frame()
        title(d, "Rolling mean ± 3σ vs a fixed limit" if sc["fixed"] else "Rolling mean ± 3σ on motor temperature",
              sc["name"])
        ax.frame(d, xticks=ticks, yticks=range(40, 59, 4), xfmt=hhmm, yfmt=lambda v: f"{v}°",
                 xlabel="time", ylabel="°C")
        lo = s["roll_mean"] - 3 * s["roll_std"]
        hi = s["roll_mean"] + 3 * s["roll_std"]
        ax.band(d, m, lo.to_numpy(), hi.to_numpy())
        if sc["fixed"]:
            ax.hline(d, FIXED_HI, AMBER, 3)
            text(d, (900, 108), "dashed line: fixed limit 48.3 °C (day 1, running only)", 16, AMBER,
                 bold=True, anchor="rd")
        ax.line(d, m, s["roll_mean"].to_numpy(), BLUE, 3)
        ax.line(d, m, s["motor_temp_c"].to_numpy(), STEEL, 2)
        roll_flag = (s["z_roll"].abs() > 3) & s["settled"]
        fixed_flag = (s["z_fixed_run"].abs() > 3) & s["settled"]
        for x, y in zip(m[roll_flag.to_numpy()], s["motor_temp_c"][roll_flag]):
            ax.dot(d, x, y, 7, RED, INK)
        if sc["fixed"]:
            for x, y in zip(m[fixed_flag.to_numpy()], s["motor_temp_c"][fixed_flag]):
                ax.dot(d, x, y, 4, AMBER)
        ax.dot(d, m[-1], s["motor_temp_c"].iloc[-1], 6, INK)
        items = [(STEEL, "temperature", "line"), (BLUE, "60-min rolling mean", "line"),
                 (BLUE_SOFT, "mean ± 3σ", "band"), (RED, "rolling z flag", "dot")]
        if sc["fixed"]:
            items[-1:] = [(RED, "rolling flag", "dot"), (AMBER, "fixed flag", "dot")]
        legend(d, 84, 466, items)

        now = s.index[-1]
        last = s.iloc[-1]
        zr = last["z_roll"]
        if not sc["fixed"]:
            if now < pd.Timestamp("2026-11-03 15:40"):
                cap, col = f"{now:%H:%M} steady running: the band is narrow (σ = {last['roll_std']:.2f} °C).", INK
            elif roll_flag.loc["2026-11-03 15:40":].any() and now <= pd.Timestamp("2026-11-03 15:52"):
                cap, col = f"{now:%H:%M} jam: temperature jumps out of the band. Rolling z = {zr:+.1f}, flagged.", RED
            else:
                cap, col = f"{now:%H:%M} the band widens and catches up: rolling z = {zr:+.1f}, no flag.", AMBER
        else:
            if now < pd.Timestamp("2026-11-04 12:40"):
                cap, col = f"{now:%H:%M} normal running, narrow band (σ = {last['roll_std']:.2f} °C).", INK
            elif now < pd.Timestamp("2026-11-04 13:08"):
                cap, col = f"{now:%H:%M} the rise starts: rolling z flags a few minutes (now {zr:+.1f}).", RED
            elif now <= pd.Timestamp("2026-11-04 15:05"):
                cap, col = f"{now:%H:%M} {last['motor_temp_c']:.1f} °C, above the fixed limit. Rolling z only {zr:+.1f}.", AMBER
            else:
                cap, col = f"{now:%H:%M} fan cleaned, cooling down. The band followed the drift all along.", INK
        caption(d, cap, col)
        frames.append(img)
    return frames


if __name__ == "__main__":
    frames = []
    for sc in SCENES:
        frames += scene_frames(sc)
    save_gif(frames, OUT, ms=90)
