"""Why the backend must not count bottles by polling a sensor.

The sensor is ON for 0.3 s once per second. Polling once per second samples the
same moment of every cycle, so the backend sees either "always ON" or
"always OFF" depending on when it started. The PLC scans every few ms and
counts every pulse.
"""

from anim import *

OUT = lesson_images("phase-1-data-and-protocols/02-modbus-tcp") / "polling-misses-pulses.gif"

SECONDS = 6
FPS = 20
X0, X1 = 150, 920


def sx(t):
    return X0 + (X1 - X0) * t / SECONDS


def sensor(t):
    return (t % 1.0) < 0.3


def wave(d, y, color):
    pts = []
    steps = 600
    for i in range(steps + 1):
        t = SECONDS * i / steps
        pts.append((sx(t), y - (34 if sensor(t) else 0)))
    d.line(pts, fill=color, width=3)


def draw(f):
    img, d = new_frame()
    title(d, "Polling can miss short signals", "Bottle sensor: ON for 0.3 s once per second.")
    now = f / FPS
    rows = [(190, "sensor", None), (290, "poll at .5 s", 0.5), (390, "poll at .1 s", 0.1)]
    for y, label, offset in rows:
        text(d, (X0 - 14, y - 14), label, 16, INK, bold=True, anchor="rm")
        d.line((X0, y, X1, y), fill=LINE, width=1)
        wave(d, y, GREEN if offset is None else GREY_SOFT)
        if offset is not None:
            seen = []
            t = offset
            while t <= now and t <= SECONDS:
                on = sensor(t)
                seen.append(on)
                d.ellipse((sx(t) - 8, y - (34 if on else 0) - 8, sx(t) + 8, y - (34 if on else 0) + 8),
                          fill=GREEN if on else RED, outline=INK)
                t += 1.0
            text(d, (X1, y + 22), f"backend saw ON {sum(seen)} of {len(seen)} times", 15,
                 GREEN if seen and all(seen) else RED if seen else MUTED, anchor="rm")
    pulses = int(now) + (1 if now % 1 >= 0 else 0)
    text(d, (X1, 190 + 22), f"real bottles so far: {min(SECONDS, pulses)}", 15, INK, anchor="rm")
    d.line((sx(min(now, SECONDS)), 130, sx(min(now, SECONDS)), 410), fill=INK, width=1)
    caption(d, "Same sensor, two backends: one never sees a bottle, one never sees a gap. Count in the PLC.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(SECONDS * FPS + 1)], OUT, ms=1000 // FPS, hold_last=40)
