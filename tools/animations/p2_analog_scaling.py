"""Analog scaling: motor temperature -> 4-20 mA -> raw counts -> degrees -> register.

Assumes a transmitter ranged 0-100 C and an input card that reports
0..27648 for 4..20 mA (the Siemens S7-1200/1500 convention). The last part
shows a broken wire: the current drops to 0 mA and the card reports 32767.
"""

from anim import *

OUT = lesson_images("phase-2-plc/03-plc-fundamentals") / "analog-scaling.gif"

RAW_MAX = 27648


def temp_at(f):
    """Temperature profile: 20 -> 45.2 (hold) -> 80 -> 45.2 (hold); then wire break."""
    keys = [(0, 20.0), (30, 45.2), (50, 45.2), (80, 80.0), (100, 80.0), (125, 45.2), (150, 45.2)]
    for (f0, t0), (f1, t1) in zip(keys, keys[1:]):
        if f0 <= f <= f1:
            return lerp(t0, t1, ease((f - f0) / (f1 - f0)))
    return 45.2


WIRE_BREAK = 150
FRAMES = 190


def values(f):
    temp = temp_at(f)
    if f >= WIRE_BREAK:
        return temp, 0.0, 32767, None, None
    ma = 4 + 16 * temp / 100
    raw = round(RAW_MAX * (ma - 4) / 16)
    scaled = raw * 100 / RAW_MAX
    reg = round(scaled * 10)
    return temp, ma, raw, scaled, reg


def stage(d, x0, x1, head, sub, value, unit, color=INK, active=False, bad=False):
    d.rounded_rectangle((x0, 110, x1, 250), radius=12, fill=RED_SOFT if bad else PANEL,
                        outline=RED if bad else (BLUE if active else STEEL), width=2)
    text(d, ((x0 + x1) / 2, 132), head, 17, INK, bold=True, anchor="mm")
    text(d, ((x0 + x1) / 2, 156), sub, 15, MUTED, anchor="mm")
    text(d, ((x0 + x1) / 2, 200), value, 26, RED if bad else color, bold=True, mono=True, anchor="mm")
    text(d, ((x0 + x1) / 2, 232), unit, 15, MUTED, anchor="mm")


def draw(f):
    temp, ma, raw, scaled, reg = values(f)
    broken = f >= WIRE_BREAK
    img, d = new_frame()
    title(d, "Analog input and scaling", "Motor temperature travels as a current, becomes a number, then a unit again")

    xs = [(24, 196), (232, 404), (440, 612), (648, 820)]
    stage(d, *xs[0], "transmitter", "0-100 C range", f"{temp:5.1f}", "C at the motor")
    stage(d, *xs[1], "current loop", "4-20 mA wire", "0.00" if broken else f"{ma:5.2f}", "mA", BLUE, bad=broken)
    stage(d, *xs[2], "analog input", "raw counts", f"{raw}", "0 .. 27648", bad=broken)
    stage(d, *xs[3], "PLC program", "scale to C", "  ???" if broken else f"{scaled:5.1f}", "C", GREEN, bad=broken)
    for (a0, a1), (b0, b1) in zip(xs, xs[1:]):
        arrow(d, (a1 + 4, 180), (b0 - 4, 180), color=RED if broken else BLUE, width=3, head=10)
    # register
    d.rounded_rectangle((848, 110, 936, 250), radius=12, fill=PANEL, outline=STEEL, width=2)
    text(d, (892, 132), "reg", 16, INK, bold=True, anchor="mm")
    text(d, (892, 156), "C x10", 15, MUTED, anchor="mm")
    text(d, (892, 200), "---" if broken else str(reg), 22, RED if broken else INK, bold=True, mono=True, anchor="mm")
    arrow(d, (824, 180), (844, 180), color=RED if broken else BLUE, width=3, head=8)

    # straight-line graph: mA on x, raw on y, with the scaling formula
    gx0, gy0, gx1, gy1 = 110, 290, 520, 460
    d.line((gx0, gy1, gx1, gy1), fill=STEEL, width=2)
    d.line((gx0, gy0, gx0, gy1), fill=STEEL, width=2)
    x_of = lambda m: gx0 + (gx1 - gx0) * m / 22
    y_of = lambda r: gy1 - (gy1 - gy0) * r / 32767
    for m in (0, 4, 12, 20):
        text(d, (x_of(m), gy1 + 8), f"{m} mA", 14, MUTED, anchor="mt")
    for r in (0, 27648):
        text(d, (gx0 - 8, y_of(r)), str(r), 14, MUTED, anchor="rm")
        d.line((gx0, y_of(r), gx1, y_of(r)), fill=GREY_SOFT, width=1)
    d.line((x_of(4), y_of(0), x_of(20), y_of(RAW_MAX)), fill=BLUE, width=3)
    px, py = (x_of(0), y_of(32767)) if broken else (x_of(ma), y_of(raw))
    d.ellipse((px - 8, py - 8, px + 8, py + 8), fill=RED if broken else AMBER, outline=INK, width=2)
    text(d, (gx0, gy0 - 14), "raw", 14, MUTED, anchor="lm")

    # formula panel
    fx = 560
    text(d, (fx, 300), "scaling in the program", 16, MUTED, anchor="lm")
    text(d, (fx, 332), "C = raw x 100 / 27648", 18, INK, bold=True, mono=True, anchor="lm")
    if broken:
        text(d, (fx, 372), "raw = 32767 means overflow", 17, RED, bold=True, anchor="lm")
        text(d, (fx, 398), "or wire break: do not scale it,", 17, RED, anchor="lm")
        text(d, (fx, 424), "raise a sensor fault instead.", 17, RED, anchor="lm")
    else:
        text(d, (fx, 372), f"  = {raw} x 100 / 27648", 17, INK, mono=True, anchor="lm")
        text(d, (fx, 398), f"  = {scaled:.1f} C", 17, GREEN, bold=True, mono=True, anchor="lm")
        text(d, (fx, 430), f"stored x10 as {reg}", 17, INK, anchor="lm")

    if broken:
        caption(d, "Wire broken: 0 mA is below the live zero of 4 mA, so the PLC can tell it is a fault.", RED)
    elif abs(temp - 45.2) < 0.05:
        caption(d, "45.2 C -> 11.23 mA -> raw 12497 -> 45.2 C -> stored as 452 in the register.", GREEN)
    else:
        caption(d, "The current is proportional to temperature: 4 mA = 0 C, 20 mA = 100 C.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=70, hold_last=10)
