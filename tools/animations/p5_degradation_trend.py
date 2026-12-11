"""Lesson 14: a bearing slowly wearing out, seen through noisy sensor data.

Hourly readings (faint), daily means (dots) and the 7-day rolling mean (line)
for vibration and bearing temperature, revealed day by day. Data comes from
the lesson's lab (generate_data.py, then trend.py). Then:
    uv run --with pillow --with pandas python tools/animations/p5_degradation_trend.py
"""

import pandas as pd

from anim import *
from p5_chart import Axes, legend

LESSON = "phase-5-ai-on-plant-data/14-predictive-maintenance"
OUT = lesson_images(LESSON) / "degradation-trend.gif"
LAB = REPO / LESSON / "lab" / "data"
hourly = pd.read_csv(LAB / "bearing_hourly.csv", parse_dates=["ts"])
hourly["day"] = (hourly["ts"] - hourly["ts"].iloc[0]) / pd.Timedelta(days=1)
hourly = hourly.iloc[::3]  # every third hour keeps the GIF light
daily = pd.read_csv(LAB / "bearing_daily.csv", parse_dates=["ts"])
LIMIT = 4.5

vib = Axes((90, 110, 900, 270), (0, 190), (0, 7))
tmp = Axes((90, 300, 900, 420), (0, 190), (44, 62))
STEP = 2


def draw(day):
    img, d = new_frame()
    title(d, "Degradation trend: conveyor motor bearing", "Hourly readings are noisy. Daily means and a 7-day average show the trend.")
    vib.frame(d, yticks=range(0, 8, 2), ylabel="vibration mm/s")
    tmp.frame(d, xticks=range(0, 181, 30), yticks=range(44, 63, 6), xfmt=lambda v: f"day {v}",
              ylabel="bearing °C")
    vib.hline(d, LIMIT, RED, 2, label="replacement limit 4.5 mm/s", label_side="l")
    h = hourly[hourly["day"] <= day]
    dd = daily[daily["day"] <= day]
    for x, y in zip(h["day"], h["vibration_mm_s"]):
        vib.dot(d, x, y, 1, GREY)
    for x, y in zip(h["day"], h["bearing_temp_c"]):
        tmp.dot(d, x, y, 1, GREY)
    for x, y in zip(dd["day"], dd["vibration_mm_s"]):
        vib.dot(d, x, y, 2, STEEL)
    for x, y in zip(dd["day"], dd["bearing_temp_c"]):
        tmp.dot(d, x, y, 2, STEEL)
    vib.line(d, dd["day"], dd["vib_7d"], BLUE, 3)
    tmp.line(d, dd["day"], dd["temp_7d"], AMBER, 3)
    legend(d, 96, 466, [(GREY, "hourly reading", "dot"), (STEEL, "daily mean", "dot"),
                        (BLUE, "7-day mean, vibration", "line"), (AMBER, "7-day mean, temperature", "line")])
    last = dd.iloc[-1]
    if day < 95:
        cap, col = f"Day {day}: healthy. Readings jump around, but the 7-day mean is flat near 1.1 mm/s.", GREEN
    elif day < 125:
        cap, col = f"Day {day}: a tiny defect has started. Hard to see yet: 7-day mean {last['vib_7d']:.2f} mm/s.", INK
    elif last["vibration_mm_s"] < LIMIT:
        cap, col = f"Day {day}: the trend is clear and speeding up: {last['vib_7d']:.2f} mm/s, {last['temp_7d']:.1f} °C.", AMBER
    else:
        cap, col = f"Day {day}: daily mean {last['vibration_mm_s']:.2f} mm/s is past the limit. Replace the bearing.", RED
    caption(d, cap, col)
    return img


if __name__ == "__main__":
    frames = [draw(day) for day in range(1, 184, STEP)]  # the bearing is replaced soon after the limit
    save_gif(frames, OUT, ms=80, hold_last=30)
