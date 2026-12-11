"""Polling once per second, the PLC disappears, backoff, reconnect.

The timeline follows the real run of lab/poller recorded in the lesson:
connected, 3 good reads, read failed (EOF), retries after 1 s, 2 s, 4 s, connected.
"""

from anim import *

OUT = lesson_images("phase-1-data-and-protocols/02-modbus-tcp") / "polling-outage.gif"

# events in seconds: (time, kind, label)
EVENTS = [
    (0, "ok", "120"), (1, "ok", "121"), (2, "ok", "122"),
    (3, "fail", "EOF"), (4, "retry", "1s"), (5, "retry", "2s"), (7, "retry", "4s"),
    (11, "ok", "122"), (12, "ok", "123"), (13, "ok", "124"),
]
PLC_DOWN = (2.6, 10.4)
SECONDS = 14
FPS = 16
X0, X1 = 110, 920
Y_CLIENT, Y_PLC = 200, 360


def sx(t):
    return X0 + (X1 - X0) * t / SECONDS


def draw(f):
    img, d = new_frame()
    title(d, "Polling every second, surviving an outage", "Real timeline from the lab: the simulator is stopped, then started again.")
    now = f / FPS
    text(d, (X0 - 10, Y_CLIENT), "backend", 17, bold=True, anchor="rm")
    text(d, (X0 - 10, Y_PLC), "PLC", 17, bold=True, anchor="rm")
    d.line((X0, Y_CLIENT, X1, Y_CLIENT), fill=LINE, width=3)
    # PLC lifeline: green when up, red dashed when down
    d.line((X0, Y_PLC, sx(PLC_DOWN[0]), Y_PLC), fill=GREEN, width=6)
    d.line((sx(PLC_DOWN[1]), Y_PLC, X1, Y_PLC), fill=GREEN, width=6)
    arrow(d, (sx(PLC_DOWN[0]), Y_PLC), (sx(PLC_DOWN[1]), Y_PLC), color=RED, width=4, head=1, dashed=True)
    text(d, ((sx(PLC_DOWN[0]) + sx(PLC_DOWN[1])) / 2, Y_PLC + 26), "simulator stopped", 15, RED, anchor="mm")
    text(d, (sx(PLC_DOWN[1]) + 6, Y_PLC + 26), "restarted, count reset", 15, MUTED, anchor="lm")
    for s in range(SECONDS + 1):
        d.line((sx(s), Y_CLIENT - 6, sx(s), Y_CLIENT + 6), fill=MUTED, width=2)
        text(d, (sx(s), Y_CLIENT - 22), f"{s}s", 13, MUTED, anchor="mm")

    for t, kind, label in EVENTS:
        if now < t:
            continue
        x = sx(t)
        travel = min(1.0, (now - t) / 0.35)
        color = {"ok": BLUE, "fail": RED, "retry": AMBER}[kind]
        y = lerp(Y_CLIENT, Y_PLC, ease(travel)) if kind != "retry" else Y_CLIENT + 40
        if kind == "retry":
            packet(d, (x, Y_CLIENT + 40), label, fill=AMBER, size=13)
            continue
        d.line((x, Y_CLIENT, x, y), fill=color, width=3)
        if travel >= 1:
            if kind == "ok":
                packet(d, (x, Y_CLIENT + 80), label, fill=GREEN, size=14)
            else:
                packet(d, (x, Y_CLIENT + 80), label, fill=RED, size=14)

    text(d, (X1, 120), "green = value read · red = connection lost · amber = retry failed, wait this long", 14, MUTED, anchor="rm")
    d.line((sx(now), 110, sx(now), 410), fill=INK, width=1)
    if now < 3:
        caption(d, "Every second the backend reads the PLC and gets the current bottle count.")
    elif now < 4:
        caption(d, "The PLC vanished mid-read: the connection closes (EOF).", RED)
    elif now < 11:
        caption(d, "The backend keeps trying, waiting longer each time: 1 s, 2 s, 4 s.", AMBER)
    else:
        caption(d, "PLC is back: reconnect and keep polling. The count restarted at 122.", GREEN)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(SECONDS * FPS + 1)], OUT, ms=1000 // FPS, hold_last=30)
