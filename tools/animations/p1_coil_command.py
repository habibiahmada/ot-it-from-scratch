"""Writing a coil is a request: the PLC program decides whether the motor runs."""

from anim import *

OUT = lesson_images("phase-1-data-and-protocols/02-modbus-tcp") / "coil-command.gif"

# two scenarios of 150 frames: normal temperature, then too hot
SCEN = 150
TOTAL = SCEN * 2


def draw(f):
    img, d = new_frame()
    title(d, "A coil is a request, not a switch", "The backend writes coil 0. The PLC program still has the last word.")
    hot = f >= SCEN
    k = f % SCEN
    temp = "85.0 °C" if hot else "45.2 °C"

    box(d, (30, 150, 250, 330), fill=PANEL, outline=BLUE)
    text(d, (140, 178), "Go backend", 20, bold=True, anchor="mm")
    text(d, (140, 225), "WriteCoil(0, true)", 15, BLUE, mono=True, anchor="mm")

    # PLC
    box(d, (360, 120, 640, 380), fill=PANEL, outline=STEEL)
    text(d, (500, 146), "PLC program", 20, bold=True, anchor="mm")
    coil_on = k >= 40
    text(d, (380, 190), "coil 0 (run request)", 15, MUTED, anchor="lm")
    led(d, (615, 190), coil_on, color=BLUE)
    text(d, (380, 228), "motor temperature", 15, MUTED, anchor="lm")
    text(d, (620, 228), temp, 16, RED if hot else INK, bold=True, mono=True, anchor="rm")
    d.line((376, 252, 624, 252), fill=LINE, width=2)
    text(d, (500, 276), "run = coil0 AND temp < 80 °C", 15, INK, mono=True, anchor="mm")
    decided = k >= 70
    allowed = decided and not hot
    if decided:
        text(d, (500, 318), "motor output ON" if allowed else "motor output OFF", 18,
             GREEN if allowed else RED, bold=True, anchor="mm")
        if hot:
            text(d, (500, 350), "alarm: motor too hot", 15, RED, anchor="mm")

    # request packet travelling
    if 10 <= k < 40:
        t = ease(phase(k, 10, 30))
        packet(d, (lerp(260, 350, t), 210), "05 coil 0 = ON", fill=BLUE, size=14)

    # motor and conveyor
    box(d, (720, 150, 930, 330), fill=PANEL, outline=STEEL)
    text(d, (825, 176), "conveyor motor", 17, bold=True, anchor="mm")
    cx, cy = 825, 255
    d.ellipse((cx - 45, cy - 45, cx + 45, cy + 45), fill=GREEN_SOFT if allowed else GREY_SOFT, outline=STEEL, width=3)
    import math
    ang = (k * 0.25) if allowed else 0
    for j in range(3):
        a = ang + j * 2 * math.pi / 3
        d.line((cx, cy, cx + 38 * math.cos(a), cy + 38 * math.sin(a)), fill=STEEL, width=5)
    arrow(d, (645, 250), (712, 250), color=GREEN if allowed else LINE, width=3)

    if k < 40:
        caption(d, f"Scenario {'2' if hot else '1'}: the backend asks the conveyor to run.")
    elif k < 70:
        caption(d, "The coil is now ON. On its next scan the PLC checks its own conditions.")
    elif allowed:
        caption(d, "Temperature is fine, so the PLC switches the motor output ON.", GREEN)
    else:
        caption(d, "Too hot: the PLC keeps the motor OFF even though coil 0 is ON.", RED)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(TOTAL)], OUT, ms=50)
