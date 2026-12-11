"""The Go backend polls the PLC, loses the link, backs off, and reconnects.

Timeline (seconds): polls every 1 s until the cable is pulled at 5 s.
Reconnect attempts at 6, 8, 12 and 20 s (waits of 1, 2, 4, 8 s, capped at 8).
The cable comes back at 14 s, so the attempt at 20 s succeeds.
"""

from anim import *

OUT = lesson_images("phase-2-plc/04-plc-to-software") / "backend-reconnect.gif"

T_END = 24.0
FPS = 6
FRAMES = int(T_END * FPS)
CUT, BACK = 5.0, 14.0
FAILED = [5.0, 6.0, 8.0, 12.0]     # 5.0 is the poll that times out
RECONNECT = 20.0
GOOD = [float(s) for s in range(0, 5)] + [20.0, 21.0, 22.0, 23.0]

X0, X1, TL_Y = 60, 900, 420


def tx(t):
    return X0 + (X1 - X0) * t / T_END


def count_at(t):
    return 120 + int(min(t, CUT) * 2.5) + (int((t - RECONNECT) * 2.5) if t >= RECONNECT else 0)


def draw(f):
    t = f / FPS
    img, d = new_frame()
    title(d, "Losing the PLC and getting it back", "Poll every 1 s; on failure wait 1, 2, 4, 8 s between attempts")

    cable_ok = not (CUT <= t < BACK)
    online = t < CUT or t >= RECONNECT

    # backend and PLC
    box(d, (40, 110, 230, 200), "Go backend", sub="poller", fill=BLUE_SOFT, outline=BLUE)
    box(d, (450, 110, 640, 200), "OpenPLC", sub="Modbus TCP :502", fill=PANEL, outline=STEEL)
    wy = 155
    d.line((230, wy, 450, wy), fill=GREEN if cable_ok else RED, width=4)
    if not cable_ok:
        cx = 340
        d.rectangle((cx - 16, wy - 16, cx + 16, wy + 16), fill=BG)
        d.line((cx - 12, wy - 12, cx + 12, wy + 12), fill=RED, width=5)
        d.line((cx - 12, wy + 12, cx + 12, wy - 12), fill=RED, width=5)
        text(d, (cx, wy + 34), "cable pulled", 15, RED, bold=True, anchor="mm")

    # request packet in flight (first 0.5 s after an attempt)
    attempts = sorted(GOOD + FAILED)
    last = max([a for a in attempts if a <= t], default=None)
    if last is not None and t - last < 0.5:
        p = (t - last) / 0.5
        ok = last in GOOD
        if ok:
            x = lerp(240, 440, p * 2) if p < 0.5 else lerp(440, 240, (p - 0.5) * 2)
            packet(d, (x, wy - 24), "read" if p < 0.5 else "data", fill=BLUE if p < 0.5 else GREEN, size=15)
        else:
            x = lerp(240, 330, min(1, p * 2))
            packet(d, (x, wy - 24), "read", fill=RED, size=15)

    # dashboard card
    d.rounded_rectangle((680, 96, 936, 250), radius=12, fill=PANEL, outline=STEEL, width=2)
    text(d, (700, 118), "dashboard", 16, MUTED, anchor="lm")
    if online:
        text(d, (700, 156), "RUNNING", 24, GREEN, bold=True, anchor="lm")
        text(d, (700, 192), f"count = {count_at(t)}", 18, INK, mono=True, anchor="lm")
        text(d, (700, 222), "live", 16, GREEN, anchor="lm")
    else:
        text(d, (700, 156), "UNKNOWN", 24, AMBER, bold=True, anchor="lm")
        text(d, (700, 192), "count = --", 18, MUTED, mono=True, anchor="lm")
        text(d, (700, 222), f"offline for {int(t - CUT)} s", 16, AMBER, anchor="lm")

    # log lines
    logs = []
    for a in attempts:
        if a > t:
            break
        if a in GOOD:
            logs.append((f"{a:4.0f}s  RECONNECTED after 15 s offline" if a == RECONNECT else f"{a:4.0f}s  poll ok", GREEN))
        elif a == CUT:
            logs.append((f"{a:4.0f}s  CONNECTION LOST: request timed out", RED))
            logs.append((f"{a:4.0f}s  connect failed (retry in 1s)", AMBER))
        else:
            wait = {6.0: 2, 8.0: 4, 12.0: 8}[a]
            logs.append((f"{a:4.0f}s  connect failed (retry in {wait}s)", AMBER))
    for k, (line, col) in enumerate(logs[-5:]):
        text(d, (40, 240 + k * 24), line, 15, col, mono=True, anchor="lm")

    # timeline
    d.line((X0, TL_Y, X1, TL_Y), fill=LINE, width=3)
    d.rectangle((tx(CUT), TL_Y - 6, tx(BACK), TL_Y + 6), fill=RED_SOFT)
    text(d, ((tx(CUT) + tx(BACK)) / 2, TL_Y + 26), "cable out", 15, RED, anchor="mm")
    for s in range(0, 25, 4):
        text(d, (tx(s), TL_Y + 46), f"{s}s", 14, MUTED, anchor="mm")
    for k, (a, b, lab) in enumerate([(5, 6, "1"), (6, 8, "2"), (8, 12, "4"), (12, 20, "8")]):
        if t >= b:
            mx = (tx(a) + tx(b)) / 2
            y = TL_Y - 22 - (20 if k % 2 == 0 else 0)
            d.line((tx(a) + 2, y, tx(b) - 2, y), fill=AMBER, width=2)
            text(d, (mx, y - 12), f"wait {lab}s", 14, AMBER, bold=True, anchor="mm")
    for a in attempts:
        if a <= t:
            col = GREEN if a in GOOD else RED
            d.ellipse((tx(a) - 7, TL_Y - 7, tx(a) + 7, TL_Y + 7), fill=col, outline=INK, width=1)
    d.line((tx(t), TL_Y - 66, tx(t), TL_Y + 14), fill=BLUE, width=2)

    if t < CUT:
        caption(d, "Healthy: one read per second, values shown as live.", GREEN)
    elif t < 6:
        caption(d, "The read times out. Show UNKNOWN, not the old number.", RED)
    elif t < BACK:
        caption(d, "Each failed attempt doubles the wait, so a dead PLC is not flooded.", AMBER)
    elif t < RECONNECT:
        caption(d, "The cable is back, but the backend is still waiting out its 8 s backoff.", AMBER)
    else:
        caption(d, "Reconnected: reset the wait to 1 s, log the outage, show live data again.", GREEN)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=1000 // FPS, hold_last=12)
