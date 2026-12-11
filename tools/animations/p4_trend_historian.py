"""A trend chart drawing itself while the historian decides what to store.

Values are the motor temperature curve of the lesson 09 simulator
(lab/line_sim.py), one sample every 0.5 s. The historian stores a sample
only when it moved more than 0.5 C from the last stored value.
"""

from anim import *

OUT = lesson_images("phase-4-scada-and-standards/09-scada-and-hmi") / "trend-historian.gif"

CURVE = ([45.2] * 4 + [50.0, 55.0, 60.0, 65.0, 70.0, 75.0]
         + [79.0, 80.3, 79.7, 80.5, 79.9, 80.2, 79.6]
         + [81.5, 83.2, 85.1, 86.4, 87.0, 86.8]
         + [82.0, 76.0, 70.0, 64.0, 58.0, 52.0, 46.0] + [45.2] * 4)
DEADBAND = 0.5
PER = 4                      # frames per sample
FRAMES = len(CURVE) * PER + 16

CX0, CX1, CY0, CY1 = 92, 640, 108, 420       # chart area
VMIN, VMAX = 40.0, 90.0


def stored_flags():
    out, last = [], None
    for v in CURVE:
        keep = last is None or abs(v - last) > DEADBAND
        out.append(keep)
        if keep:
            last = v
    return out


STORED = stored_flags()


def px(i: float) -> float:
    return CX0 + (CX1 - CX0) * i / (len(CURVE) - 1)


def py(v: float) -> float:
    return CY1 - (CY1 - CY0) * (v - VMIN) / (VMAX - VMIN)


def chart(d, n: int, frac: float) -> None:
    d.rounded_rectangle((CX0 - 60, CY0 - 18, CX1 + 20, CY1 + 46), radius=10, fill=PANEL, outline=LINE, width=2)
    for v in range(40, 91, 10):
        y = py(v)
        d.line((CX0, y, CX1, y), fill=GREY_SOFT, width=1)
        text(d, (CX0 - 10, y), f"{v}", 15, MUTED, anchor="rm")
    text(d, (CX0 - 10, CY0 + 24), "°C", 15, MUTED, anchor="rm")
    for s in (0, 5, 10, 15):
        x = px(s * 2)
        text(d, (x, CY1 + 14), f"{s} s", 15, MUTED, anchor="mt")
    # HI limit and clear level
    y80 = py(80)
    d.line((CX0, y80, CX1, y80), fill=RED, width=2)
    text(d, (CX1 - 4, y80 - 4), "HI 80.0", 15, RED, bold=True, anchor="rb")
    y78 = py(78)
    for x in range(CX0, CX1, 12):
        d.line((x, y78, x + 6, y78), fill=AMBER, width=2)
    text(d, (CX1 - 4, y78 + 4), "clears below 78.0", 15, AMBER, anchor="rt")
    # the line so far
    pts = [(px(i), py(CURVE[i])) for i in range(n)]
    if n < len(CURVE) and n > 0:
        a = (px(n - 1), py(CURVE[n - 1]))
        b = (px(n), py(CURVE[n]))
        pts.append(lerp_pt(a, b, frac))
    if len(pts) > 1:
        d.line(pts, fill=BLUE, width=3, joint="curve")
    for i in range(n):
        x, y = px(i), py(CURVE[i])
        if STORED[i]:
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=BLUE)
        else:
            d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=PANEL, outline=GREY, width=2)
    # legend
    lx, ly = CX0, CY1 + 36
    d.ellipse((lx - 5, ly - 5, lx + 5, ly + 5), fill=BLUE)
    text(d, (lx + 12, ly), "stored", 15, INK, anchor="lm")
    d.ellipse((lx + 95, ly - 5, lx + 105, ly + 5), fill=PANEL, outline=GREY, width=2)
    text(d, (lx + 112, ly), "skipped (moved ≤ 0.5)", 15, INK, anchor="lm")


def historian(d, n: int) -> None:
    x0, y0, x1, y1 = 684, 90, 930, 466
    d.rounded_rectangle((x0, y0, x1, y1), radius=10, fill=PANEL, outline=LINE, width=2)
    text(d, ((x0 + x1) / 2, y0 + 22), "Historian table", 17, INK, bold=True, anchor="mm")
    text(d, (x0 + 16, y0 + 54), "time", 15, MUTED, anchor="lm")
    text(d, (x1 - 16, y0 + 54), "value", 15, MUTED, anchor="rm")
    d.line((x0 + 12, y0 + 68, x1 - 12, y0 + 68), fill=LINE, width=2)
    rows = [(i, CURVE[i]) for i in range(n) if STORED[i]]
    last = rows[-9:]
    for k, (i, v) in enumerate(last):
        y = y0 + 88 + k * 26
        newest = (i == n - 1)
        if newest:
            d.rounded_rectangle((x0 + 8, y - 12, x1 - 8, y + 12), radius=6, fill=BLUE_SOFT)
        text(d, (x0 + 16, y), f"{i * 0.5:4.1f} s", 15, INK, mono=True, anchor="lm")
        text(d, (x1 - 16, y), f"{v:.1f}", 15, INK, bold=True, mono=True, anchor="rm")
    polled = n
    stored = len(rows)
    d.line((x0 + 12, y1 - 62, x1 - 12, y1 - 62), fill=LINE, width=2)
    text(d, (x0 + 16, y1 - 42), f"polled  {polled:2d}", 16, INK, mono=True, anchor="lm")
    text(d, (x0 + 16, y1 - 18), f"stored  {stored:2d}", 16, BLUE, bold=True, mono=True, anchor="lm")


def draw(f: int):
    img, d = new_frame()
    title(d, "Trend and historian", "Every 0.5 s a new sample arrives; the historian keeps only real changes")
    n = min(len(CURVE), f // PER + 1)
    frac = (f % PER) / PER
    chart(d, n, 1.0 if n == len(CURVE) else frac)
    historian(d, n)
    i = n - 1
    v = CURVE[i]
    if f >= len(CURVE) * PER:
        caption(d, f"{len(CURVE)} samples polled, {sum(STORED)} stored. The trend still shows every real change.", BLUE)
    elif STORED[i]:
        caption(d, f"t = {i * 0.5:.1f} s: {v:.1f} °C changed by more than 0.5 since the last stored value: stored.", BLUE)
    else:
        caption(d, f"t = {i * 0.5:.1f} s: {v:.1f} °C is within 0.5 of the last stored value: skipped.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=90)
