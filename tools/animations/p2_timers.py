"""TON and TOF timing with PT = 3 s, drawn as a timing diagram over 13 s.

The same IN signal drives both timers, so the difference is easy to compare.
Rules (IEC 61131-3 standard function blocks):
  TON: Q goes TRUE when IN has been TRUE for PT; IN FALSE resets Q and ET.
  TOF: Q is TRUE while IN is TRUE; after IN falls, Q stays TRUE for PT.
"""

from anim import *

OUT = lesson_images("phase-2-plc/03-plc-fundamentals") / "ton-tof-timing.gif"

PT = 3.0
T_END = 13.0
FRAMES = 130
IN_ON = [(1.0, 2.5), (4.0, 9.0)]

X0, X1 = 150, 900


def tx(t):
    return X0 + (X1 - X0) * t / T_END


def inp(t):
    return any(a <= t < b for a, b in IN_ON)


def simulate(dt=0.01):
    """Return lists of (t, in, ton_q, ton_et, tof_q, tof_et)."""
    out = []
    ton_start = None
    tof_start = None
    tof_q = False
    t = 0.0
    while t <= T_END + 1e-9:
        i = inp(t)
        # TON
        if i:
            ton_start = t if ton_start is None else ton_start
            ton_et = min(t - ton_start, PT)
        else:
            ton_start, ton_et = None, 0.0
        ton_q = i and ton_et >= PT
        # TOF
        if i:
            tof_start, tof_q, tof_et = None, True, 0.0
        else:
            if tof_q and tof_start is None:
                tof_start = t
            tof_et = min(t - tof_start, PT) if tof_start is not None else 0.0
            if tof_start is not None and tof_et >= PT:
                tof_q = False
        out.append((t, i, ton_q, ton_et, tof_q, tof_et))
        t = round(t + dt, 2)
    return out


SIM = simulate()


def trace(d, y_hi, y_lo, idx, upto, color, analog=False):
    pts = []
    for row in SIM:
        if row[0] > upto:
            break
        v = row[idx]
        if analog:
            y = y_lo - (y_lo - y_hi) * (v / PT)
        else:
            y = y_hi if v else y_lo
        pts.append((tx(row[0]), y))
    if len(pts) > 1:
        d.line(pts, fill=color, width=4 if not analog else 3)


def chart(d, top, name, use, q_idx, et_idx, upto):
    text(d, (32, top + 4), name, 20, BLUE, bold=True, anchor="lm")
    text(d, (32, top + 28), use, 15, MUTED, anchor="lm")
    rows = [("IN", 1, GREEN, False), ("Q", q_idx, GREEN, False), ("ET", et_idx, AMBER, True)]
    for k, (lab, idx, col, analog) in enumerate(rows):
        y_hi = top + 42 + k * 42
        y_lo = y_hi + 26
        text(d, (X0 - 14, (y_hi + y_lo) / 2), lab, 16, INK, bold=True, mono=True, anchor="rm")
        d.line((X0, y_lo, X1, y_lo), fill=GREY_SOFT, width=2)
        trace(d, y_hi, y_lo, idx, upto, col, analog)


def draw(f):
    t = T_END * f / (FRAMES - 1)
    img, d = new_frame()
    title(d, "Timers: TON and TOF (PT = 3 s)", "Same input, two behaviours. ET is the elapsed time, Q is the output")
    # time grid
    for s in range(0, 14):
        x = tx(s)
        d.line((x, 104, x, 440), fill=GREY_SOFT, width=1)
        text(d, (x, 446), str(s), 15, MUTED, anchor="mt")
    chart(d, 96, "TON", "on delay: horn 3 s, then belt", 2, 3, t)
    chart(d, 272, "TOF", "off delay: belt runs on 3 s", 4, 5, t)
    # cursor
    x = tx(t)
    d.line((x, 104, x, 440), fill=BLUE, width=2)
    row = SIM[min(int(round(t / 0.01)), len(SIM) - 1)]
    _, i, ton_q, ton_et, tof_q, tof_et = row
    text(d, (X1, 470), f"t = {t:4.1f} s", 15, BLUE, bold=True, mono=True, anchor="rm")
    text(d, (X0, 470), "seconds", 15, MUTED, anchor="lm")

    if 1.0 <= t < 2.5:
        msg, col = "IN is ON for only 1.5 s: TON's ET climbs but never reaches 3 s.", AMBER
    elif 2.5 <= t < 4.0:
        msg, col = "IN dropped: TON resets to 0. TOF keeps Q ON and starts counting.", INK
    elif 4.0 <= t < 7.0:
        msg, col = "IN is ON again. TON counts towards 3 s; TOF's Q is simply ON.", INK
    elif 7.0 <= t < 9.0:
        msg, col = "IN has been ON for 3 s: TON's Q turns ON.", GREEN
    elif 9.0 <= t < 12.0:
        msg, col = "IN OFF: TON's Q drops at once. TOF holds Q ON for 3 more seconds.", INK
    elif t >= 12.0:
        msg, col = "3 s after IN fell, TOF's Q finally turns OFF.", RED
    else:
        msg, col = "IN is OFF: both outputs are OFF.", INK
    caption(d, msg, col)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=80, hold_last=25)
