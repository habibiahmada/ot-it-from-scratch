"""A start/stop seal-in rung: power flows through closed contacts to the coil."""

from anim import *

OUT = lesson_images("phase-2-plc/03-plc-fundamentals") / "ladder-seal-in.gif"

LX, RX = 70, 640          # left and right power rails
Y1, Y2 = 210, 320         # main rung and parallel branch
JX = 330                  # where the branch joins the rung
STOP_X = 420              # STOP contact centre
START_X = 200             # START contact centre
SEAL_X = 200              # seal-in contact centre on the branch
COIL_X = 560

# (start pressed, stop pressed, conveyor coil, seal contact, caption, colour)
STATES = [
    (False, False, False, False, "Idle. START is open, so no power reaches the CONVEYOR coil.", INK),
    (True, False, True, False, "START pressed: power flows through START and STOP to the coil.", GREEN),
    (True, False, True, True, "The coil is ON, so its own contact on the branch closes too.", GREEN),
    (False, False, True, True, "START released: power still flows through the branch. It is sealed in.", GREEN),
    (False, True, False, True, "STOP pressed: the normally closed contact opens and the coil drops out.", RED),
    (False, False, False, False, "STOP released: START and the seal contact are open, so it stays OFF.", INK),
]
HOLD = 34  # frames per state


def contact(d, x, y, closed, nc=False, label=""):
    """|  | contact, green when it passes power. nc adds the diagonal bar."""
    col = GREEN if closed else STEEL
    d.line((x - 40, y, x - 14, y), fill=GREEN if closed else GREY, width=4)
    d.line((x - 14, y - 22, x - 14, y + 22), fill=col, width=5)
    d.line((x + 14, y - 22, x + 14, y + 22), fill=col, width=5)
    if nc:
        d.line((x - 20, y + 20, x + 20, y - 20), fill=col, width=4)
    text(d, (x, y - 40), label, 16, INK, bold=True, anchor="mm")


def wire(d, pts, on):
    d.line(pts, fill=GREEN if on else GREY, width=4)


def dots(d, pts, f):
    """Small moving dots along a powered polyline, to show current flowing."""
    segs = list(zip(pts, pts[1:]))
    lengths = [math.dist(a, b) for a, b in segs]
    total = sum(lengths)
    for k in range(int(total // 40) + 1):
        s = (k * 40 + f * 4) % total
        for (a, b), L in zip(segs, lengths):
            if s <= L:
                p = lerp_pt(a, b, s / L if L else 0)
                d.ellipse((p[0] - 4, p[1] - 4, p[0] + 4, p[1] + 4), fill=GREEN)
                break
            s -= L


def draw(f):
    st = min(f // HOLD, len(STATES) - 1)
    start, stop, coil, seal, cap, capcol = STATES[st]
    img, d = new_frame()
    title(d, "Ladder logic: start/stop seal-in", "Read left to right: contacts are conditions, the coil is the result")

    # rails
    d.line((LX, 110, LX, 400), fill=GREEN, width=6)
    d.line((RX, 110, RX, 400), fill=STEEL, width=6)
    text(d, (LX, 100), "L+", 16, MUTED, anchor="mm")
    text(d, (RX, 100), "0 V", 16, MUTED, anchor="mm")

    via_start = start
    via_seal = seal
    joined = via_start or via_seal
    after_stop = joined and not stop

    # main rung: rail -> START -> join -> STOP -> coil -> rail
    wire(d, [(LX, Y1), (START_X - 40, Y1)], True)
    contact(d, START_X, Y1, start, label="START")
    wire(d, [(START_X + 14, Y1), (JX, Y1)], via_start)
    # branch: rail -> SEAL -> up to join
    wire(d, [(LX, Y1), (LX, Y2), (SEAL_X - 40, Y2)], True)
    contact(d, SEAL_X, Y2, seal, label="")
    text(d, (SEAL_X, Y2 + 42), "CONVEYOR", 16, INK, bold=True, anchor="mm")
    text(d, (SEAL_X, Y2 + 62), "(seal-in contact)", 15, MUTED, anchor="mm")
    wire(d, [(SEAL_X + 14, Y2), (JX, Y2), (JX, Y1)], via_seal)
    wire(d, [(JX, Y1), (STOP_X - 40, Y1)], joined)
    contact(d, STOP_X, Y1, not stop, nc=True, label="STOP")
    text(d, (STOP_X, Y1 + 40), "normally closed", 15, MUTED, anchor="mm")
    wire(d, [(STOP_X + 14, Y1), (COIL_X - 24, Y1)], after_stop)
    # coil ( )
    col = GREEN if coil else STEEL
    d.arc((COIL_X - 30, Y1 - 26, COIL_X + 2, Y1 + 26), 120, 240, fill=col, width=5)
    d.arc((COIL_X - 2, Y1 - 26, COIL_X + 30, Y1 + 26), -60, 60, fill=col, width=5)
    text(d, (COIL_X, Y1 - 40), "CONVEYOR", 16, INK, bold=True, anchor="mm")
    wire(d, [(COIL_X + 24, Y1), (RX, Y1)], after_stop)

    # current dots on the live path
    if via_start:
        dots(d, [(LX, Y1), (JX, Y1)], f)
    if via_seal:
        dots(d, [(LX, Y1), (LX, Y2), (JX, Y2), (JX, Y1)], f)
    if after_stop:
        dots(d, [(JX, Y1), (RX, Y1)], f)

    # field panel
    box(d, (690, 110, 930, 400), fill=PANEL, outline=STEEL)
    text(d, (810, 134), "the real world", 16, MUTED, anchor="mm")
    rows = [("START button", start, GREEN), ("STOP button", stop, RED), ("conveyor motor", coil, GREEN)]
    for k, (name, on, c) in enumerate(rows):
        y = 180 + k * 64
        text(d, (712, y), name, 17, anchor="lm")
        led(d, (900, y), on, color=c)
        text(d, (712, y + 24), ("pressed" if on else "released") if k < 2 else ("running" if on else "stopped"),
             15, c if on else MUTED, anchor="lm")
    caption(d, cap, capcol)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(HOLD * len(STATES))], OUT, ms=60)
