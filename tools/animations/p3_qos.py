"""QoS 0, 1 and 2 between the gateway and the broker, including lost packets.

MQTT 3.1.1 only resends unacknowledged packets after a reconnect (section 4.4),
so every loss here is drawn as a dropped connection followed by a resend.
"""

from anim import *

OUT = lesson_images("phase-3-data-flow/06-mqtt-and-node-red") / "qos-levels.gif"

SX, RX = 190, 590          # lifelines: sender, receiver
TOP = 182
GAP = 46
MOVE, HOLD = 24, 22        # frames per arrow, frames to read the caption

# step: (direction, label, lost, caption, delivered item or None)
SCENES = [
    ("QoS 0 · at most once", [
        ("r", "PUBLISH count=121", False, "QoS 0: send once, no reply. It arrived, the broker passes it on.", "count=121"),
        ("r", "PUBLISH count=122", True, "The next one is lost on the way. Nobody notices, nobody resends.", None),
        ("-", "", False, "Result: count=122 is gone. Fine for a temperature sent every second.", None),
    ]),
    ("QoS 1 · at least once", [
        ("r", "PUBLISH id=7 count=121", False, "QoS 1: the broker stores and passes the message on...", "count=121"),
        ("l", "PUBACK id=7", True, "...but the connection drops before the PUBACK reaches the gateway.", None),
        ("r", "PUBLISH id=7 DUP=1", False, "After reconnecting, the gateway resends with DUP=1. Delivered again!", "count=121 (dup)"),
        ("l", "PUBACK id=7", False, "PUBACK arrives. Nothing lost, but subscribers saw a duplicate.", None),
    ]),
    ("QoS 2 · exactly once", [
        ("r", "PUBLISH id=8 count=121", False, "QoS 2: the broker remembers packet id 8 and delivers once.", "count=121"),
        ("l", "PUBREC id=8", True, "PUBREC is lost when the connection drops.", None),
        ("r", "PUBLISH id=8 DUP=1", False, "Resend after reconnect. The broker already knows id 8: no second copy.", None),
        ("l", "PUBREC id=8", False, "PUBREC: 'I have it.'", None),
        ("r", "PUBREL id=8", False, "PUBREL: 'You can forget it now.'", None),
        ("l", "PUBCOMP id=8", False, "PUBCOMP: done. Subscribers got count=121 exactly once.", None),
    ]),
]

STEP = MOVE + HOLD


def frames_for(scene):
    return len(scene[1]) * STEP + 20


def draw_scene(name, steps, local):
    img, d = new_frame()
    title(d, "MQTT quality of service", name)
    # lifelines
    for x, lab in ((SX, "Gateway"), (RX, "Broker")):
        box(d, (x - 80, 96, x + 80, 134), lab, fill=PANEL, outline=STEEL, size=18)
        d.line((x, 134, x, 470), fill=LINE, width=3)
    # delivered panel
    box(d, (690, 96, 930, 470), fill=PANEL, outline=LINE)
    text(d, (810, 120), "subscribers received", 17, MUTED, anchor="mm")

    cur = min(local // STEP, len(steps) - 1)
    t = local - cur * STEP
    delivered = []
    cap, capcol = steps[cur][3], INK
    for i, (dirn, label, lost, c, item) in enumerate(steps[:cur + 1]):
        y = TOP + i * GAP
        prog = 1.0 if i < cur else ease(min(1.0, t / MOVE))
        if dirn == "-":
            continue
        a, b = ((SX, y), (RX, y)) if dirn == "r" else ((RX, y), (SX, y))
        end_t = 0.5 if lost else 1.0
        tip = lerp_pt(a, b, min(prog, end_t) if lost else prog)
        col = RED if lost else (BLUE if dirn == "r" else GREEN)
        if math.dist(a, tip) > 14:
            arrow(d, a, tip, color=col, width=3, head=11)
        text(d, ((SX + RX) / 2, y - 21), label, 16, col, bold=True, mono=True, anchor="mm")
        if lost and prog >= end_t:
            cx, cy = tip
            d.line((cx - 9, cy - 9, cx + 9, cy + 9), fill=RED, width=5)
            d.line((cx - 9, cy + 9, cx + 9, cy - 9), fill=RED, width=5)
            if i == cur:
                capcol = RED
        if item and (i < cur or t >= MOVE):
            delivered.append(item)
    for k, item in enumerate(delivered):
        dup = "dup" in item
        y = 150 + k * 46
        d.rounded_rectangle((706, y, 914, y + 36), radius=8,
                            fill=AMBER_SOFT if dup else GREEN_SOFT,
                            outline=AMBER if dup else GREEN, width=2)
        text(d, (810, y + 18), item, 17, AMBER if dup else GREEN, bold=True, mono=True, anchor="mm")
    caption(d, cap, capcol)
    return img


def all_frames():
    out = []
    for name, steps in SCENES:
        for f in range(frames_for((name, steps))):
            out.append(draw_scene(name, steps, f))
    return out


if __name__ == "__main__":
    save_gif(all_frames(), OUT, ms=60)
