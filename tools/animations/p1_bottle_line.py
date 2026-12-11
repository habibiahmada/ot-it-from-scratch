"""Bottles pass a light sensor; the PLC counts them into a register."""

from anim import *

OUT = lesson_images("phase-1-data-and-protocols/01-factory-basics") / "bottle-line-counting.gif"

BELT_Y = 330
SENSOR_X = 430
SPACING = 190
SPEED = 4  # px per frame
FRAMES = SPACING * 4 // SPEED  # four bottles pass, then the loop repeats seamlessly


def bottle(d, x, y):
    d.rounded_rectangle((x - 18, y - 70, x + 18, y), radius=8, fill=(186, 230, 253), outline=STEEL, width=2)
    d.rectangle((x - 8, y - 86, x + 8, y - 70), fill=(186, 230, 253), outline=STEEL, width=2)
    d.rectangle((x - 10, y - 94, x + 10, y - 86), fill=RED, outline=STEEL, width=2)


def draw(f):
    img, d = new_frame()
    title(d, "Sensor → PLC → register", "Each bottle that breaks the light beam adds 1 to the count")

    # conveyor belt
    d.rounded_rectangle((40, BELT_Y, 640, BELT_Y + 26), radius=13, fill=STEEL)
    off = (f * SPEED) % 40
    for x in range(40 - off, 640, 40):
        d.line((x, BELT_Y + 4, x + 14, BELT_Y + 22), fill=GREY, width=3)
    for x in (60, 620):
        d.ellipse((x - 16, BELT_Y - 3, x + 16, BELT_Y + 29), outline=INK, width=2)

    # bottles
    xs = []
    shift = f * SPEED
    for i in range(-1, 5):
        x = 40 + i * SPACING + shift % SPACING
        if 20 < x < 660:
            bottle(d, x, BELT_Y)
            xs.append(x)

    # +1 at the exact frame a bottle front enters the beam (abs(x - SENSOR_X) < 20)
    passed = (f * SPEED + (40 - SENSOR_X + 19) % SPACING) // SPACING
    count = 120 + passed
    beam_blocked = any(abs(x - SENSOR_X) < 20 for x in xs)

    # light sensor and beam
    d.rounded_rectangle((SENSOR_X - 22, 150, SENSOR_X + 22, 196), radius=6, fill=(250, 204, 21), outline=INK, width=2)
    text(d, (SENSOR_X, 128), "light sensor", 16, MUTED, anchor="mm")
    if beam_blocked:
        d.line((SENSOR_X, 196, SENSOR_X, BELT_Y - 96), fill=RED, width=4)
    else:
        d.line((SENSOR_X, 196, SENSOR_X, BELT_Y - 2), fill=(239, 68, 68), width=3)

    # wire to PLC
    arrow(d, (SENSOR_X + 22, 172), (700, 172), color=GREEN if beam_blocked else LINE, width=3)

    # PLC with register view
    box(d, (700, 110, 930, 440), fill=PANEL, outline=STEEL)
    text(d, (815, 136), "PLC", 22, bold=True, anchor="mm")
    text(d, (722, 172), "input 0", 17, anchor="lm")
    led(d, (900, 172), beam_blocked)
    text(d, (722, 214), "discrete input 0", 15, MUTED, anchor="lm")
    text(d, (900, 214), "ON" if beam_blocked else "OFF", 15, GREEN if beam_blocked else MUTED, bold=True, mono=True, anchor="rm")
    d.line((716, 240, 914, 240), fill=LINE, width=2)
    text(d, (722, 268), "holding register 0", 15, MUTED, anchor="lm")
    register_cell(d, (722, 288, 908, 340), "hr[0]", str(count), highlight=beam_blocked)
    text(d, (815, 378), "count += 1 when", 15, MUTED, anchor="mm")
    text(d, (815, 400), "input goes OFF → ON", 15, MUTED, anchor="mm")

    if beam_blocked:
        caption(d, "Bottle blocks the beam: the input turns ON and the PLC adds 1 to the counter.", GREEN)
    else:
        caption(d, "No bottle in the beam: the input is OFF and the count stays the same.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=40)
