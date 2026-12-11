"""One-second rows stream into the raw table; every full minute is rolled up
into one row (avg/min/max/samples); then retention removes old raw rows while
the rollup stays."""

import math as _m

from anim import *

OUT = lesson_images("phase-3-data-flow/07-time-series-and-reliability") / "downsample-and-retention.gif"

MINUTES = 3
RATE = 2                     # raw rows added per frame
STREAM = 60 // RATE          # frames to stream one minute
ROLL = 26                    # frames for the rollup animation
RET = 70                     # frames for the retention scene
SHOWN = 8                    # raw rows visible


def temp(i):
    return round(45 + 0.4 * _m.sin(i / 9) + 0.1 * (i % 3), 1)


def ts(i):
    return f"13:{i // 60:02d}:{i % 60:02d}"


def rollup(m):
    vals = [temp(i) for i in range(m * 60, m * 60 + 60)]
    return (f"13:{m:02d}", round(sum(vals) / 60, 2), min(vals), max(vals), 60)


RAW = (30, 130, 430, 470)
RUP = (520, 130, 930, 380)


def raw_table(d, upto, fade=0.0):
    box(d, RAW, fill=PANEL, outline=STEEL)
    text(d, (RAW[0] + 16, RAW[1] + 22), "readings  (raw, 1 row / second)", 17, INK, bold=True, anchor="lm")
    text(d, (RAW[0] + 16, RAW[1] + 54), "ts", 16, MUTED, mono=True, anchor="lm")
    text(d, (RAW[2] - 16, RAW[1] + 54), "motor_temp", 16, MUTED, mono=True, anchor="rm")
    rows = list(range(max(0, upto - SHOWN), upto))
    for k, i in enumerate(rows):
        y = RAW[1] + 74 + k * 30
        new = i == upto - 1 and fade == 0
        col = mix(INK, BG, fade) if fade else INK
        if new:
            d.rounded_rectangle((RAW[0] + 8, y, RAW[2] - 8, y + 26), radius=5, fill=BLUE_SOFT)
        text(d, (RAW[0] + 16, y + 13), ts(i), 17, col, mono=True, anchor="lm")
        text(d, (RAW[2] - 16, y + 13), f"{temp(i):.1f}", 17, col, mono=True, anchor="rm")


def rup_table(d, n, highlight=-1):
    box(d, RUP, fill=PANEL, outline=GREEN)
    text(d, (RUP[0] + 16, RUP[1] + 22), "readings_1m  (1 row / minute)", 17, INK, bold=True, anchor="lm")
    hdr = ["bucket", "avg", "min", "max", "n"]
    xs = [RUP[0] + 16, RUP[0] + 130, RUP[0] + 215, RUP[0] + 290, RUP[0] + 362]
    for x, h in zip(xs, hdr):
        text(d, (x, RUP[1] + 54), h, 16, MUTED, mono=True, anchor="lm")
    for m in range(n):
        y = RUP[1] + 74 + m * 34
        if m == highlight:
            d.rounded_rectangle((RUP[0] + 8, y - 2, RUP[2] - 8, y + 28), radius=5, fill=GREEN_SOFT)
        b, a, lo, hi, c = rollup(m)
        for x, v in zip(xs, [b, f"{a:.2f}", f"{lo:.1f}", f"{hi:.1f}", str(c)]):
            text(d, (x, y + 13), v, 17, INK, mono=True, anchor="lm")


def draw_stream(m, f):
    img, d = new_frame()
    title(d, "Downsampling: 60 raw rows become 1 summary row",
          "GROUP BY date_bin('1 minute', ts): keep avg, min, max and the sample count")
    if f < STREAM:
        upto = m * 60 + (f + 1) * RATE
        raw_table(d, upto)
        rup_table(d, m)
        n = upto - m * 60
        text(d, (RUP[0], 420), f"rows in minute 13:{m:02d} so far: {n}/60", 18, BLUE, bold=True, anchor="lm")
        caption(d, "Every second the gateway adds one row. Raw data is precise but grows fast.", BLUE)
    else:
        t = ease((f - STREAM) / (ROLL - 6))
        upto = m * 60 + 60
        raw_table(d, upto)
        rup_table(d, m + (1 if t >= 1 else 0), highlight=m if t >= 1 else -1)
        if t < 1:
            p = lerp_pt((RAW[2] - 40, 300), (RUP[0] + 200, RUP[1] + 74 + m * 34 + 13), t)
            packet(d, p, f"13:{m:02d} → 1 row", fill=GREEN)
        caption(d, f"Minute 13:{m:02d} is complete: one row with avg, min, max and n = 60.", GREEN)
    return img


def draw_retention(f):
    img, d = new_frame()
    title(d, "Retention: drop old raw rows, keep the summary",
          "Example policy: raw rows kept 7 days, minute rows kept for years.")
    fade = ease(min(1.0, f / 40))
    raw_table(d, MINUTES * 60, fade=fade)
    if fade > 0.5:
        x0, y0, x1, y1 = RAW
        d.line((x0 + 20, y0 + 80, x1 - 20, y1 - 20), fill=RED, width=5)
        d.line((x0 + 20, y1 - 20, x1 - 20, y0 + 80), fill=RED, width=5)
    rup_table(d, MINUTES)
    text(d, (RUP[0], 420), f"{MINUTES * 60} raw rows  →  {MINUTES} rollup rows", 18, GREEN, bold=True, anchor="lm")
    caption(d, "When raw data passes its age limit it is deleted. The minute summary survives.", RED if fade > 0.5 else INK)
    return img


if __name__ == "__main__":
    frames = []
    for m in range(MINUTES):
        for f in range(STREAM + ROLL):
            frames.append(draw_stream(m, f))
    for f in range(RET):
        frames.append(draw_retention(f))
    save_gif(frames, OUT, ms=70)
