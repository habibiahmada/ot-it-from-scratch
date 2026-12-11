"""A monitored item with an absolute deadband of 0.5 on MotorTemperature.

The server samples the value every second (the values written by lesson 10's
lab/server.py). It only queues a notification when the new value differs from
the last reported one by more than 0.5. Those notifications go to the client
in the next publish; the rest never leave the server.
"""

from anim import *

OUT = lesson_images("phase-4-scada-and-standards/10-opc-ua") / "subscription-deadband.gif"

START = 45.2
SAMPLES = [45.3, 45.2, 45.4, 45.3, 45.9, 46.6, 47.5, 47.6, 47.4, 48.8, 50.1, 45.2]
DB = 0.5
PER = 14
FRAMES = PER * len(SAMPLES) + 24

GX0, GX1, GY0, GY1 = 96, 600, 132, 400
VMIN, VMAX = 44.5, 50.5


def plan():
    last, out = START, []
    for v in SAMPLES:
        send = abs(v - last) > DB
        out.append((v, last, send))
        if send:
            last = v
    return out


PLAN = plan()


def gx(i):
    return GX0 + 30 + (GX1 - GX0 - 50) * i / (len(SAMPLES) - 1)


def gy(v):
    return GY1 - (GY1 - GY0) * (v - VMIN) / (VMAX - VMIN)


def draw(f: int):
    img, d = new_frame()
    title(d, "Subscription with a deadband", "MotorTemperature, sampled every 1 s, absolute deadband 0.5 °C")
    n = min(len(SAMPLES), f // PER + 1)
    k = f % PER
    done = f >= PER * len(SAMPLES)

    box(d, (32, 96, 620, 470), fill=PANEL, outline=STEEL)
    text(d, (52, 116), "Server: monitored item", 16, MUTED, bold=True, anchor="lm")
    for v in (45, 46, 47, 48, 49, 50):
        y = gy(v)
        d.line((GX0, y, GX1, y), fill=GREY_SOFT, width=1)
        text(d, (GX0 - 10, y), f"{v}", 15, MUTED, anchor="rm")
    for i in range(len(SAMPLES)):
        text(d, (gx(i), GY1 + 16), f"{i + 1}s", 15, MUTED, anchor="mt")

    # deadband band around the last reported value, drawn sample by sample
    for i in range(n):
        v, last, send = PLAN[i]
        x0 = gx(i) - 18
        x1 = gx(i) + 18
        d.rectangle((x0, gy(last + DB), x1, gy(last - DB)), fill=AMBER_SOFT)
        d.line((x0, gy(last), x1, gy(last)), fill=AMBER, width=2)
    for i in range(n):
        v, last, send = PLAN[i]
        x, y = gx(i), gy(v)
        if send:
            d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=BLUE)
        else:
            d.ellipse((x - 7, y - 7, x + 7, y + 7), fill=PANEL, outline=GREY, width=2)
        if i == n - 1 and not done:
            text(d, (x, y - 14), f"{v}", 15, INK, bold=True, anchor="mb")
    # legend
    d.rectangle((52, 446, 72, 458), fill=AMBER_SOFT)
    d.line((52, 452, 72, 452), fill=AMBER, width=2)
    text(d, (80, 452), "last reported ± 0.5", 15, INK, anchor="lm")
    d.ellipse((268, 445, 282, 459), fill=BLUE)
    text(d, (290, 452), "sent", 15, INK, anchor="lm")
    d.ellipse((350, 445, 364, 459), fill=PANEL, outline=GREY, width=2)
    text(d, (372, 452), "filtered out", 15, INK, anchor="lm")

    # client
    box(d, (680, 96, 930, 470), fill=PANEL, outline=STEEL)
    text(d, (700, 116), "Client: notifications", 16, MUTED, bold=True, anchor="lm")
    got = [(i, PLAN[i][0]) for i in range(n) if PLAN[i][2] and (i < n - 1 or k >= 10 or done)]
    for j, (i, v) in enumerate(got[-8:]):
        y = 156 + j * 36
        d.rounded_rectangle((696, y - 14, 914, y + 14), radius=6,
                            fill=BLUE_SOFT if (i == n - 1 and not done) else PANEL, outline=LINE)
        text(d, (708, y), f"{i + 1:>2}s", 15, MUTED, mono=True, anchor="lm")
        text(d, (902, y), f"{v:.1f} °C", 16, INK, bold=True, mono=True, anchor="rm")

    v, last, send = PLAN[n - 1]
    if done:
        caption(d, f"12 samples on the server, {sum(p[2] for p in PLAN)} notifications on the wire.", BLUE)
    elif send:
        if 4 <= k < 10:
            packet(d, lerp_pt((620, gy(v)), (680, 200), ease(phase(k, 4, 6))), f"{v}", size=15)
        caption(d, f"{v} differs from {last} by {abs(v - last):.1f} > 0.5: queued and sent in the next publish.", BLUE)
    else:
        caption(d, f"{v} differs from {last} by only {abs(v - last):.1f}: the filter drops it on the server.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=80)
