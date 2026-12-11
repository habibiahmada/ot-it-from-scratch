"""The PLC scans 20 times per second; the backend polls once per second.

A one-scan pulse (box_full) happens between two polls and is never seen,
but the counter it increments (boxes_filled, %MW0) still tells the story.
"""

from anim import *

OUT = lesson_images("phase-2-plc/04-plc-to-software") / "poll-vs-scan.gif"

T_END = 3.0
FRAMES = 150
PULSE = (1.35, 1.40)        # box_full is ON for exactly one 50 ms scan
X0, X1 = 200, 920


def tx(t):
    return X0 + (X1 - X0) * t / T_END


def box_full(t):
    return PULSE[0] <= t < PULSE[1]


def boxes(t):
    return 1 if t >= PULSE[0] else 0


def draw(f):
    t = T_END * f / (FRAMES - 1)
    img, d = new_frame()
    title(d, "Polling is slower than the scan", "OpenPLC scans every 50 ms; the Go backend polls every 1 s")

    lanes = [("PLC scans", 120), ("box_full", 190), ("%QX0.1 coil 1", 212), ("boxes_filled", 270),
             ("%MW0 HR 1024", 292), ("backend polls", 350)]
    text(d, (24, 120), "PLC scans", 17, INK, bold=True, anchor="lm")
    text(d, (24, 186), "box_full", 17, INK, bold=True, anchor="lm")
    text(d, (24, 208), "%QX0.1 / coil 1", 14, MUTED, mono=True, anchor="lm")
    text(d, (24, 266), "boxes_filled", 17, INK, bold=True, anchor="lm")
    text(d, (24, 288), "%MW0 / HR 1024", 14, MUTED, mono=True, anchor="lm")
    text(d, (24, 350), "backend polls", 17, INK, bold=True, anchor="lm")

    # scan ticks
    n = int(T_END / 0.05)
    for k in range(n + 1):
        s = k * 0.05
        x = tx(s)
        d.line((x, 108, x, 132), fill=BLUE if s <= t else GREY_SOFT, width=2)

    # box_full trace and boxes_filled step, up to the cursor
    pts, pts2 = [], []
    for i in range(0, int(t * 1000) + 1, 5):
        s = i / 1000
        pts.append((tx(s), 180 if box_full(s) else 214))
        pts2.append((tx(s), 262 if boxes(s) else 296))
    if len(pts) > 1:
        d.line(pts, fill=GREEN, width=4)
        d.line(pts2, fill=AMBER, width=4)
    if t >= PULSE[1]:
        text(d, (tx(PULSE[0]), 164), "ON for one scan (50 ms)", 15, GREEN, bold=True, anchor="mm")
        text(d, (tx(PULSE[0]) + 40, 250), "0 -> 1", 15, AMBER, bold=True, anchor="lm")

    # polls
    results = []
    for k in range(int(T_END) + 1):
        s = float(k)
        x = tx(s)
        done = s <= t
        d.line((x, 140, x, 372), fill=BLUE if done else GREY_SOFT, width=2)
        d.ellipse((x - 10, 340, x + 10, 360), fill=BLUE if done else PANEL, outline=BLUE, width=2)
        text(d, (x, 384), f"{k} s", 15, MUTED, anchor="mt")
        if done:
            results.append((k, int(box_full(s)), boxes(s)))

    # cursor
    x = tx(t)
    d.line((x, 104, x, 372), fill=AMBER, width=2)

    # what the backend saw
    d.rounded_rectangle((200, 412, 920, 476), radius=10, fill=PANEL, outline=LINE, width=2)
    text(d, (214, 430), "what the backend received:", 15, MUTED, anchor="lm")
    for j, (k, bf, bx) in enumerate(results):
        text(d, (214 + j * 176, 456), f"{k}s full={bf} boxes={bx}", 15,
             GREEN if bx else INK, bold=bx == 1, mono=True, anchor="lm")

    if t < PULSE[0]:
        caption(d, "Between two polls the PLC runs about 20 scans.")
    elif t < 2.0:
        caption(d, "box_full was ON for one scan, between two polls. No poll saw it.", AMBER)
    else:
        caption(d, "But boxes_filled went 0 -> 1, so the 2 s poll knows a box was filled.", GREEN)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=60, hold_last=30)
