"""A CTU counter counts bottles into a box of 24, then resets.

Each bottle that breaks the beam is a rising edge on CU, so CV goes up by 1.
At CV = PV = 24 the Q output turns ON (box full); the next scan resets CV.
The total bottle count (holding register 0) keeps going up.
"""

from anim import *

OUT = lesson_images("phase-2-plc/03-plc-fundamentals") / "counter-box-of-24.gif"

BELT_Y = 250
SENSOR_X = 330
SPACING = 96
SPEED = 16                     # px per frame -> one bottle every 6 frames
PER_BOTTLE = SPACING // SPEED
N = 24
FULL_HOLD = 14                 # frames showing "box full" before the reset
FRAMES = PER_BOTTLE * N + FULL_HOLD + 10


def bottle(d, x, y):
    d.rounded_rectangle((x - 13, y - 52, x + 13, y), radius=6, fill=(186, 230, 253), outline=STEEL, width=2)
    d.rectangle((x - 6, y - 64, x + 6, y - 52), fill=(186, 230, 253), outline=STEEL, width=2)
    d.rectangle((x - 8, y - 70, x + 8, y - 64), fill=RED, outline=STEEL, width=2)


def state(f):
    """(cv, total, q, beam_blocked, phase) for frame f."""
    counting_frames = PER_BOTTLE * N
    if f < counting_frames:
        n = f // PER_BOTTLE + 1
        blocked = (f % PER_BOTTLE) < 3   # the bottle is in the beam
        return n, 120 + n, n >= N, blocked, "count"
    if f < counting_frames + FULL_HOLD:
        return N, 120 + N, True, False, "full"
    return 0, 120 + N, False, False, "reset"


def draw(f):
    cv, total, q, blocked, ph = state(f)
    img, d = new_frame()
    title(d, "Counter (CTU): bottles into a box of 24", "CU counts rising edges, Q turns ON at PV, R resets CV to 0")

    # belt
    d.rounded_rectangle((30, BELT_Y, 530, BELT_Y + 22), radius=11, fill=STEEL)
    off = (f * SPEED) % 32
    for x in range(30 - off, 530, 32):
        if 34 < x < 516:
            d.line((x, BELT_Y + 4, x + 10, BELT_Y + 18), fill=GREY, width=3)
    step = f % PER_BOTTLE if ph == "count" else PER_BOTTLE - 1
    for k in range(-3, 6):
        x = SENSOR_X - 20 + step * SPEED - k * SPACING
        if 40 < x < 520:
            bottle(d, x, BELT_Y)

    # sensor
    d.rounded_rectangle((SENSOR_X - 18, 108, SENSOR_X + 18, 146), radius=6, fill=(250, 204, 21), outline=INK, width=2)
    text(d, (SENSOR_X, 96), "%IX0.0 bottle sensor", 15, MUTED, anchor="mm")
    d.line((SENSOR_X, 146, SENSOR_X, BELT_Y - 72 if blocked else BELT_Y - 2), fill=RED, width=3)

    # CTU block
    bx0, by0, bx1, by1 = 600, 96, 780, 282
    box(d, (bx0, by0, bx1, by1), fill=PANEL, outline=STEEL)
    text(d, ((bx0 + bx1) / 2, by0 + 20), "CTU", 20, bold=True, anchor="mm")
    pins_in = [("CU", blocked and ph == "count"), ("R", ph == "reset" and f == PER_BOTTLE * N + FULL_HOLD), ("PV", None)]
    for k, (name, on) in enumerate(pins_in):
        y = by0 + 64 + k * 50
        d.line((bx0 - 30, y, bx0, y), fill=GREEN if on else GREY, width=4)
        text(d, (bx0 + 10, y), name, 16, INK, bold=True, mono=True, anchor="lm")
    text(d, (bx0 - 36, by0 + 164), "24", 16, INK, bold=True, mono=True, anchor="rm")
    outs = [("Q", q), ("CV", None)]
    for k, (name, on) in enumerate(outs):
        y = by0 + 64 + k * 50
        d.line((bx1, y, bx1 + 30, y), fill=GREEN if on else GREY, width=4)
        text(d, (bx1 - 10, y), name, 16, INK, bold=True, mono=True, anchor="rm")
    register_cell(d, (bx1 + 36, by0 + 94, 940, by0 + 134), "CV", str(cv), highlight=blocked)
    led(d, (bx1 + 52, by0 + 64), q)
    text(d, (bx1 + 72, by0 + 64), "box full", 16, GREEN if q else MUTED, bold=q, anchor="lm")

    # box of 24 slots
    gx0, gy0 = 60, 320
    text(d, (gx0, gy0 - 14), "the box being filled", 16, MUTED, anchor="lm")
    for k in range(N):
        r, c = divmod(k, 12)
        x = gx0 + c * 40
        y = gy0 + r * 44
        filled = k < cv
        d.rounded_rectangle((x, y, x + 32, y + 36), radius=6,
                            fill=GREEN_SOFT if filled else PANEL, outline=GREEN if filled else LINE, width=2)
        if filled:
            d.ellipse((x + 9, y + 11, x + 23, y + 25), fill=GREEN)

    # total count register
    text(d, (620, 320), "total bottles", 16, MUTED, anchor="lm")
    text(d, (620, 342), "holding register 0", 15, MUTED, anchor="lm")
    register_cell(d, (620, 362, 900, 404), "hr[0]", str(total), highlight=blocked)

    if ph == "count" and cv < N:
        caption(d, f"Bottle {cv} breaks the beam: a rising edge on CU, so CV = {cv}.", INK if not blocked else BLUE)
    elif ph == "count" or ph == "full":
        caption(d, "CV reached PV = 24: Q turns ON. The box is full and can be closed.", GREEN)
    else:
        caption(d, "Q drives R on the next scan: CV goes back to 0. The total keeps counting.", AMBER)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=70, hold_last=10)
