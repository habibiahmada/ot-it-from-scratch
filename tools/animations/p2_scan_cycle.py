"""The PLC scan cycle: read inputs -> run logic -> write outputs, every 50 ms.

A long bottle pulse is caught by a scan; a 20 ms glitch that starts and ends
between two scans is never seen by the program.
"""

from anim import *

OUT = lesson_images("phase-2-plc/03-plc-fundamentals") / "scan-cycle.gif"

SCAN = 50            # ms per scan
T_END = 400          # ms shown on the timeline
MS_PER_FRAME = 4
FRAMES = T_END // MS_PER_FRAME

LONG = (110, 230)    # bottle blocks the beam
SHORT = (265, 285)   # glitch between the 250 and 300 ms scans

# timeline geometry
TX0, TX1 = 80, 900
TY_SENSOR = 400      # baseline of the sensor trace
TY_TICKS = 330


def tx(ms):
    return TX0 + (TX1 - TX0) * ms / T_END


def sensor(ms):
    return LONG[0] <= ms < LONG[1] or SHORT[0] <= ms < SHORT[1]


def state_at(ms):
    """Input image and count as the PLC sees them at time ms."""
    image, count, prev = False, 120, False
    for s in range(0, int(ms) + 1, SCAN):
        image = sensor(s)
        if image and not prev:
            count += 1
        prev = image
    return image, count


STEPS = [("1  Read inputs", "copy every input\ninto the input image"),
         ("2  Run logic", "rungs top to bottom,\nusing only the image"),
         ("3  Write outputs", "copy the output image\nto the output terminals")]


def draw(f):
    ms = f * MS_PER_FRAME
    img, d = new_frame()
    title(d, "The scan cycle", "One loop every 50 ms: read inputs, run logic, write outputs")

    # the three steps, highlighted by where we are inside the current scan
    within = ms % SCAN
    step = 0 if within < 12 else (1 if within < 40 else 2)
    for k, (name, sub) in enumerate(STEPS):
        x0 = 40 + k * 215
        active = k == step
        d.rounded_rectangle((x0, 100, x0 + 190, 196), radius=12,
                            fill=BLUE_SOFT if active else PANEL,
                            outline=BLUE if active else LINE, width=3 if active else 2)
        text(d, (x0 + 95, 124), name, 18, BLUE if active else INK, bold=True, anchor="mm")
        for j, line in enumerate(sub.split("\n")):
            text(d, (x0 + 95, 154 + j * 20), line, 15, MUTED, anchor="mm")
        if k < 2:
            arrow(d, (x0 + 192, 148), (x0 + 213, 148), color=MUTED, width=3, head=9)
    # loop-back arrow under the boxes
    d.line((655, 206, 655, 222, 135, 222, 135, 206), fill=MUTED, width=3)
    d.polygon([(135, 198), (128, 210), (142, 210)], fill=MUTED)
    text(d, (395, 236), "repeat forever", 16, MUTED, anchor="mm")

    # PLC memory panel
    image, count = state_at(ms)
    box(d, (690, 96, 930, 246), fill=PANEL, outline=STEEL)
    text(d, (810, 116), "inside the PLC", 16, MUTED, anchor="mm")
    text(d, (706, 150), "input image", 16, anchor="lm")
    text(d, (706, 170), "bottle_sensor", 15, MUTED, mono=True, anchor="lm")
    led(d, (904, 160), image)
    register_cell(d, (706, 192, 914, 234), "count", str(count), highlight=image)

    # timeline: scan ticks
    text(d, (TX0, 276), "time (ms)", 16, MUTED, anchor="lm")
    for s in range(0, T_END + 1, SCAN):
        x = tx(s)
        done = s <= ms
        d.line((x, TY_TICKS - 18, x, TY_SENSOR + 30), fill=BLUE if done else GREY_SOFT, width=2)
        d.ellipse((x - 7, TY_TICKS - 25, x + 7, TY_TICKS - 11),
                  fill=BLUE if done else PANEL, outline=BLUE if done else GREY, width=2)
        text(d, (x, TY_SENSOR + 44), str(s), 15, MUTED, anchor="mm")
    text(d, (TX0 - 14, TY_TICKS - 18), "scan", 15, BLUE, anchor="rm")

    # sensor trace drawn up to the cursor
    text(d, (TX0 - 8, TY_SENSOR - 20), "sensor", 15, MUTED, anchor="rm")
    pts = []
    for m in range(0, ms + 1):
        y = TY_SENSOR - 40 if sensor(m) else TY_SENSOR
        pts.append((tx(m), y))
    if len(pts) > 1:
        d.line(pts, fill=GREEN, width=4)

    # marks for the two pulses once they are complete
    if ms >= 150:
        text(d, (tx(170), TY_SENSOR - 58), "caught at 150 ms", 15, GREEN, bold=True, anchor="mm")
    if ms >= SHORT[1]:
        text(d, (tx(275), TY_SENSOR - 58), "missed", 15, RED, bold=True, anchor="mm")
        d.rounded_rectangle((tx(SHORT[0]) - 6, TY_SENSOR - 46, tx(SHORT[1]) + 6, TY_SENSOR + 6),
                            radius=4, outline=RED, width=2)

    # cursor
    x = tx(ms)
    d.line((x, TY_TICKS - 4, x, TY_SENSOR + 30), fill=AMBER, width=2)

    if LONG[0] <= ms < 150:
        caption(d, "The bottle is in the beam, but no scan has read the input yet.", AMBER)
    elif 150 <= ms < 200:
        caption(d, "The 150 ms scan copies the input: the program sees the bottle, count + 1.", GREEN)
    elif SHORT[0] <= ms < 300:
        caption(d, "A 20 ms glitch starts and ends between two scans...", AMBER)
    elif ms >= 300:
        caption(d, "...so no scan ever saw it. Signals shorter than one scan can be missed.", RED)
    else:
        caption(d, "Each blue dot is one scan. Inputs are only read at the start of a scan.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=60, hold_last=30)
