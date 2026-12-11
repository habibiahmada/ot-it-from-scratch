"""OEE for the morning shift, built from the lab's event log
(phase-3-data-flow/08-oee-and-production-context/lab/events.csv)."""

from anim import *

OUT = lesson_images("phase-3-data-flow/08-oee-and-production-context") / "oee-shift.gif"

START, END = 6 * 60, 14 * 60                     # minutes since midnight
# (from, to, kind, label) in minutes; kind: stop, minor, break
EVENTS = [
    (7 * 60 + 42, 8 * 60 + 5, "stop", "Bottle jam"),
    (9 * 60 + 12, 9 * 60 + 13 + 10 / 60, "minor", ""),
    (10 * 60, 10 * 60 + 30, "break", "Meal break"),
    (11 * 60 + 15, 11 * 60 + 40, "stop", "No caps"),
]
TOTAL, GOOD, IDEAL_S = 10850, 10690, 2.0

X0, X1, TY = 60, 900, 150
SWEEP, BARS, HOLD = 120, 90, 50


def mx(m):
    return X0 + (m - START) / (END - START) * (X1 - X0)


def kind_at(m):
    for a, b, k, _ in EVENTS:
        if a <= m < b:
            return k
    return "run"


def tallies(now):
    planned = down = 0.0
    for m10 in range(START * 10, int(now * 10)):
        m = m10 / 10
        k = kind_at(m)
        if k != "break":
            planned += 0.1
        if k == "stop":
            down += 0.1
    return planned, down


def timeline(d, now):
    d.rounded_rectangle((X0, TY, X1, TY + 46), radius=6, fill=GREY_SOFT, outline=LINE)
    if now > START:
        d.rectangle((X0, TY, mx(now), TY + 46), fill=GREEN)
    for a, b, k, lab in EVENTS:
        if a >= now:
            continue
        b2 = min(b, now)
        col = {"stop": RED, "minor": AMBER, "break": GREY}[k]
        xa, xb = mx(a), max(mx(b2), mx(a) + 4)
        d.rectangle((xa, TY, xb, TY + 46), fill=col)
        if lab and b <= now:
            text(d, ((xa + xb) / 2, TY - 16), lab, 16, col if k != "break" else MUTED, bold=True, anchor="mm")
        if k == "minor" and b <= now:
            text(d, (xa, TY + 64), "70 s minor stop", 16, AMBER, bold=True, anchor="mm")
    for h in range(6, 15):
        x = mx(h * 60)
        d.line((x, TY + 46, x, TY + 52), fill=MUTED, width=2)
        text(d, (x, TY + 88), f"{h:02d}:00", 16, MUTED, anchor="mm")
    if START < now < END:
        d.line((mx(now), TY - 6, mx(now), TY + 52), fill=INK, width=3)


def bar(d, y, name, value, t, col, note):
    text(d, (60, y + 16), name, 18, INK, bold=True, anchor="lm")
    d.rounded_rectangle((200, y, 500, y + 32), radius=6, fill=GREY_SOFT)
    w = 300 * value * t
    if w > 4:
        d.rounded_rectangle((200, y, 200 + w, y + 32), radius=6, fill=col)
    text(d, (512, y + 16), f"{value * t * 100:5.1f}%", 18, INK, bold=True, mono=True, anchor="lm")
    text(d, (600, y + 16), note, 16, MUTED, anchor="lm")


def draw(f):
    img, d = new_frame()
    title(d, "OEE of the morning shift, 06:00-14:00", "green running · red downtime · amber minor stop · grey planned break")
    if f < SWEEP:
        now = START + (END - START) * ease(f / SWEEP)
    else:
        now = END
    timeline(d, now)
    planned, down = tallies(now)
    run = planned - down
    text(d, (60, 280), f"planned {planned:5.0f} min    downtime {down:4.0f} min    run time {run:5.0f} min",
         18, INK, mono=True, anchor="lm")
    if f < SWEEP:
        caption(d, "The PLC's running bit and the operator's stop reason build the timeline.")
        return img

    A = 402 / 450
    P = IDEAL_S * TOTAL / (402 * 60)
    Q = GOOD / TOTAL
    t = ease(min(1.0, (f - SWEEP) / (BARS * 0.7)))
    bar(d, 318, "Availability", A, t, BLUE, "402 / 450 min")
    bar(d, 360, "Performance", P, t, BLUE, "2 s x 10850 / 402 min")
    bar(d, 402, "Quality", Q, t, BLUE, "10690 / 10850")
    if f >= SWEEP + BARS:
        oee = A * P * Q
        d.rounded_rectangle((790, 312, 940, 440), radius=12, fill=GREEN_SOFT, outline=GREEN, width=3)
        text(d, (865, 340), "OEE", 18, GREEN, bold=True, anchor="mm")
        text(d, (865, 395), f"{oee * 100:.1f}%", 36, GREEN, bold=True, anchor="mm")
        caption(d, "89.3% x 90.0% x 98.5% = 79.2%: about a fifth of the shift was lost.", GREEN)
    else:
        caption(d, "Each factor is a ratio between 0 and 100%. Watch which one is lowest.", BLUE)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(SWEEP + BARS + HOLD)], OUT, ms=60)
