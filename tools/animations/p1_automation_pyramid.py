"""The automation pyramid: levels appear bottom-up, then data rises and commands fall."""

from anim import *

OUT = lesson_images("phase-1-data-and-protocols/01-factory-basics") / "automation-pyramid.gif"

LEVELS = [  # (name, example, fill)
    ("Sensors & actuators", "light sensor, motor, valve", GREY_SOFT),
    ("PLC", "runs the machine logic, ms timing", AMBER_SOFT),
    ("SCADA / HMI", "operators watch and control", GREEN_SOFT),
    ("MES", "orders, batches, OEE per shift", BLUE_SOFT),
    ("ERP", "finance, stock", (237, 233, 254)),
]
BASE_Y, ROW_H, CX = 470, 66, 370
BUILD = 14          # frames per level
FLOW = 120          # frames of data/command flow


def level_rect(i):
    half_bottom = 340 - i * 50
    half_top = 340 - (i + 1) * 50
    y1 = BASE_Y - i * ROW_H
    y0 = y1 - ROW_H + 6
    return [(CX - half_bottom, y1), (CX + half_bottom, y1), (CX + half_top, y0), (CX - half_top, y0)], y0, y1


def draw(f):
    img, d = new_frame()
    title(d, "The automation pyramid", "Each level talks to the one next to it. This course climbs from the bottom.")
    shown = min(len(LEVELS), f // BUILD + 1)
    for i in range(shown):
        poly, y0, y1 = level_rect(i)
        t = ease(phase(f, i * BUILD, BUILD))
        d.polygon(poly, fill=mix(BG, LEVELS[i][2], t), outline=mix(BG, STEEL, t))
        name, example, _ = LEVELS[i]
        text(d, (CX, (y0 + y1) / 2 - 10), name, 19, mix(BG, INK, t), bold=True, anchor="mm")
        text(d, (CX, (y0 + y1) / 2 + 14), example, 15, mix(BG, MUTED, t), anchor="mm")

    flow_start = len(LEVELS) * BUILD
    if f >= flow_start:
        k = f - flow_start
        # data going up on the right, commands going down on the left
        top, bottom = BASE_Y - len(LEVELS) * ROW_H + 30, BASE_Y - 30
        arrow(d, (760, bottom), (760, top), color=BLUE, width=4)
        text(d, (760, top - 20), "data up", 17, BLUE, bold=True, anchor="mm")
        arrow(d, (880, top), (880, bottom), color=AMBER, width=4)
        text(d, (880, top - 20), "orders down", 17, AMBER, bold=True, anchor="mm")
        for j in range(3):
            t = ((k + j * 40) % 120) / 120
            packet(d, (760, lerp(bottom, top, t)), "121", fill=BLUE, size=14)
            packet(d, (880, lerp(top, bottom, t)), "ON", fill=AMBER, size=14)
        caption(d, "Sensor data climbs up to reports. Orders come back down to the machines.")
    else:
        i = min(len(LEVELS) - 1, f // BUILD)
        caption(d, f"Level {i}: {LEVELS[i][0]} — {LEVELS[i][1]}.")
    return img


if __name__ == "__main__":
    total = len(LEVELS) * BUILD + FLOW
    save_gif([draw(f) for f in range(total)], OUT, ms=50, hold_last=0)
