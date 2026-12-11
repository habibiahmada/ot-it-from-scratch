"""Publish/subscribe: the gateway publishes once, the broker fans out copies
only to the subscribers whose topic filter matches."""

from anim import *

OUT = lesson_images("phase-3-data-flow/06-mqtt-and-node-red") / "pubsub-broker.gif"

PUB = (40, 200, 230, 320)
BRK = (380, 170, 580, 350)
SUBS = [
    ((720, 100, 930, 180), "Dashboard", "plant1/#"),
    ((720, 220, 930, 300), "Historian DB", "plant1/+/filler/#"),
    ((720, 340, 930, 420), "Alarm flow", "+/+/+/motor_temp"),
]

# (topic, short label, payload, which subscribers match)
MSGS = [
    ("plant1/line1/filler/bottle_count", "count 121", [0, 1]),
    ("plant1/line1/filler/motor_temp", "temp 45.6", [0, 1, 2]),
]
STEP = 70  # frames per message


def mid_left(b):
    return (b[0], (b[1] + b[3]) / 2)


def mid_right(b):
    return (b[2], (b[1] + b[3]) / 2)


def draw(f):
    img, d = new_frame()
    title(d, "Publish once, deliver to every matching subscriber",
          "The gateway only knows the broker. Subscribers only know topic filters.")

    m = min(f // STEP, len(MSGS) - 1)
    local = f - m * STEP
    topic, label, targets = MSGS[m]

    # wires
    arrow(d, mid_right(PUB), mid_left(BRK), color=LINE, width=3)
    for i, (b, _, _) in enumerate(SUBS):
        lit = i in targets and local > 30
        arrow(d, mid_right(BRK), mid_left(b), color=BLUE if lit else LINE, width=3)

    box(d, PUB, "Gateway", outline=STEEL, sub="publisher")
    box(d, BRK, "Broker", fill=BLUE_SOFT, outline=BLUE, sub="port 1883")
    text(d, ((BRK[0] + BRK[2]) / 2, BRK[3] + 26), "matches topic", 16, MUTED, anchor="mm")
    text(d, ((BRK[0] + BRK[2]) / 2, BRK[3] + 48), "against filters", 16, MUTED, anchor="mm")

    for i, (b, name, flt) in enumerate(SUBS):
        hit = i in targets and local >= 58
        box(d, b, fill=GREEN_SOFT if hit else PANEL, outline=GREEN if hit else LINE)
        text(d, (b[0] + 14, b[1] + 24), name, 19, bold=True, anchor="lm")
        text(d, (b[0] + 14, b[1] + 54), flt, 16, MUTED, mono=True, anchor="lm")
        if not (i in targets) and local >= 40:
            cy = (b[1] + b[3]) / 2
            text(d, (b[0] - 14, cy + 26), "no match", 16, RED, bold=True, anchor="rm")

    # topic being published
    text(d, (40, 150), "topic:", 16, MUTED, anchor="lm")
    text(d, (100, 150), topic, 17, BLUE, bold=True, mono=True, anchor="lm")

    # moving packets
    if local < 30:
        t = ease(local / 30)
        end = mid_left(BRK)
        packet(d, lerp_pt(mid_right(PUB), (end[0] - 62, end[1]), t), label)
        caption(d, "1. The gateway publishes ONE message to the broker. It does not know who listens.")
    elif local < 58:
        t = ease((local - 30) / 28)
        for i in targets:
            end = mid_left(SUBS[i][0])
            packet(d, lerp_pt(mid_right(BRK), (end[0] - 62, end[1]), t), label)
        n = len(targets)
        caption(d, f"2. The broker sends a copy to the {n} subscriber{'s' if n > 1 else ''} whose filter matches.", BLUE)
    else:
        if len(targets) == 3:
            caption(d, "3. motor_temp matches all three filters, so all three get a copy.", GREEN)
        else:
            caption(d, "3. bottle_count does not match +/+/+/motor_temp, so the alarm flow gets nothing.", GREEN)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(STEP * len(MSGS))], OUT, ms=50, hold_last=0)
