"""An alarm going through the ISA-18.2 core states on a mock operator screen.

Two runs: first the operator acknowledges while the alarm is still active
(NORMAL -> UNACK -> ACKED -> NORMAL), then the temperature drops before
anyone acknowledges (NORMAL -> UNACK -> RTN UNACK -> NORMAL).
"""

from anim import *

OUT = lesson_images("phase-4-scada-and-standards/09-scada-and-hmi") / "alarm-lifecycle.gif"

LIMIT, CLEAR = 80.0, 78.0
KEYS = [(0, 45.2), (14, 79.0), (22, 84.0), (34, 86.0), (52, 86.5), (64, 77.0), (74, 60.0),
        (80, 55.0), (88, 81.5), (96, 84.0), (108, 80.0), (112, 76.0), (126, 60.0), (140, 45.2)]
FRAMES = 140
ACK_CLICKS = (40, 128)

HMI_BG = (229, 231, 235)
HMI_PANEL = (243, 244, 246)
HMI_INK = (55, 65, 81)


def temp_at(f: float) -> float:
    for (f0, v0), (f1, v1) in zip(KEYS, KEYS[1:]):
        if f0 <= f <= f1:
            return lerp(v0, v1, (f - f0) / (f1 - f0))
    return KEYS[-1][1]


def state_at(f: int) -> str:
    if f < 20:
        return "NORMAL"
    if f < 40:
        return "UNACK"
    if f < 64:
        return "ACKED"
    if f < 91:
        return "NORMAL"
    if f < 111:
        return "UNACK"
    if f < 128:
        return "RTN"
    return "NORMAL"


CAPTIONS = {
    "NORMAL": ("Normal: the value is inside its limit. Grey screen, nothing asks for attention.", INK),
    "UNACK": ("Active, unacknowledged: over 80.0 C. The marker blinks and the horn sounds.", RED),
    "ACKED": ("Active, acknowledged: the operator pressed ACK. Still red, but steady and silent.", RED),
    "RTN": ("Returned to normal, unacknowledged: it cleared before anyone saw it. Still listed.", AMBER),
}


def hmi(d, f: int, st: str, temp: float) -> None:
    x0, y0, x1, y1 = 32, 96, 556, 474
    d.rounded_rectangle((x0, y0, x1, y1), radius=10, fill=HMI_BG, outline=STEEL, width=2)
    d.rectangle((x0 + 2, y0 + 2, x1 - 2, y0 + 40), fill=(209, 213, 219))
    text(d, (x0 + 16, y0 + 21), "LINE 1  ·  FILLER", 17, HMI_INK, bold=True, anchor="lm")
    blink = (f // 3) % 2 == 0
    unacked = st in ("UNACK", "RTN")
    active = st in ("UNACK", "ACKED")
    # alarm count summary in the header
    label = "1 ALARM" if (active or unacked) else "NO ALARMS"
    col = RED if active else (AMBER if st == "RTN" else MUTED)
    text(d, (x1 - 16, y0 + 21), label, 16, col, bold=True, anchor="rm")
    if st == "UNACK":
        # horn symbol: a small speaker drawn with polygons
        hx, hy = x1 - 130, y0 + 21
        d.polygon([(hx - 8, hy - 5), (hx - 2, hy - 5), (hx + 6, hy - 11), (hx + 6, hy + 11),
                   (hx - 2, hy + 5), (hx - 8, hy + 5)], fill=RED if blink else (252, 165, 165))

    # motor temperature faceplate
    fx0, fy0, fx1, fy1 = x0 + 24, y0 + 64, x0 + 300, y0 + 196
    d.rounded_rectangle((fx0, fy0, fx1, fy1), radius=8, fill=HMI_PANEL, outline=(203, 207, 214), width=2)
    text(d, (fx0 + 14, fy0 + 20), "Motor temperature", 16, MUTED, anchor="lm")
    vcol = RED if active else HMI_INK
    text(d, (fx0 + 14, fy0 + 64), f"{temp:5.1f}", 40, vcol, bold=True, anchor="lm")
    text(d, (fx0 + 160, fy0 + 72), "°C", 20, MUTED, anchor="lm")
    # range bar 0..100 with limit tick
    bx0, bx1, by = fx0 + 14, fx1 - 14, fy0 + 98
    d.rounded_rectangle((bx0, by - 6, bx1, by + 6), radius=6, fill=(209, 213, 219))
    fill_to = bx0 + (bx1 - bx0) * min(temp, 100) / 100
    d.rounded_rectangle((bx0, by - 6, max(bx0 + 12, fill_to), by + 6), radius=6,
                        fill=RED if active else (107, 114, 128))
    lx = bx0 + (bx1 - bx0) * LIMIT / 100
    d.line((lx, by - 12, lx, by + 12), fill=HMI_INK, width=3)
    text(d, (lx, by + 13), "HI 80", 15, MUTED, anchor="mt")
    # alarm marker: shape + colour + letter so it also works for colour-blind operators
    if active or unacked:
        show = blink if unacked else True
        mx, my = fx1 - 34, fy0 + 52
        if show:
            colm = RED if active else AMBER
            d.polygon([(mx, my - 20), (mx + 20, my), (mx, my + 20), (mx - 20, my)], fill=colm)
            text(d, (mx, my), "H", 18, (255, 255, 255), bold=True, anchor="mm")
        else:
            d.polygon([(mx, my - 20), (mx + 20, my), (mx, my + 20), (mx - 20, my)],
                      outline=RED if active else AMBER, width=2)

    # conveyor status, deliberately boring
    sx0 = x0 + 324
    d.rounded_rectangle((sx0, fy0, x1 - 24, fy1), radius=8, fill=HMI_PANEL, outline=(203, 207, 214), width=2)
    text(d, (sx0 + 14, fy0 + 20), "Conveyor", 16, MUTED, anchor="lm")
    text(d, (sx0 + 14, fy0 + 60), "RUNNING", 22, HMI_INK, bold=True, anchor="lm")
    text(d, (sx0 + 14, fy0 + 92), "Bottles", 16, MUTED, anchor="lm")
    text(d, (sx0 + 14, fy0 + 114), f"{120 + f // 4}", 22, HMI_INK, bold=True, anchor="lm")

    # alarm list
    ly = y0 + 214
    text(d, (x0 + 24, ly), "Alarm list", 16, MUTED, bold=True, anchor="lm")
    d.line((x0 + 24, ly + 16, x1 - 24, ly + 16), fill=(203, 207, 214), width=2)
    if st != "NORMAL":
        ry = ly + 44
        rowfill = (254, 226, 226) if active else (254, 243, 199)
        if unacked and not blink:
            rowfill = HMI_PANEL
        d.rounded_rectangle((x0 + 24, ry - 20, x1 - 24, ry + 20), radius=6, fill=rowfill,
                            outline=RED if active else AMBER, width=2)
        text(d, (x0 + 36, ry), "HIGH", 15, RED if active else AMBER, bold=True, anchor="lm")
        text(d, (x0 + 94, ry), "MotorTemp.HI  > 80.0 C", 15, HMI_INK, anchor="lm")
        text(d, (x1 - 36, ry), {"UNACK": "ACTIVE · UNACK", "ACKED": "ACTIVE · ACKED",
                                "RTN": "CLEARED · UNACK"}[st], 15, HMI_INK, bold=True, anchor="rm")
    else:
        text(d, (x0 + 36, ly + 44), "No active or unacknowledged alarms", 15, MUTED, anchor="lm")

    # ACK button
    bxa, bya = x1 - 150, y1 - 70
    pressed = any(c - 3 <= f <= c for c in ACK_CLICKS)
    enabled = unacked
    d.rounded_rectangle((bxa, bya, bxa + 126, bya + 46), radius=8,
                        fill=(156, 163, 175) if pressed else ((249, 250, 251) if enabled else (229, 231, 235)),
                        outline=STEEL if enabled else (203, 207, 214), width=2)
    text(d, (bxa + 63, bya + 23), "ACK", 18, HMI_INK if enabled else GREY, bold=True, anchor="mm")
    # pointer moving to the button before each click
    for c in ACK_CLICKS:
        if c - 12 <= f <= c + 2:
            t = ease(phase(f, c - 12, 9))
            px, py = lerp(x0 + 200, bxa + 70, t), lerp(y1 - 20, bya + 28, t)
            d.polygon([(px, py), (px, py + 22), (px + 6, py + 16), (px + 12, py + 26),
                       (px + 16, py + 24), (px + 10, py + 14), (px + 18, py + 14)],
                      fill=(255, 255, 255), outline=INK)


def diagram(d, st: str) -> None:
    text(d, (760, 108), "ISA-18.2 core states", 17, MUTED, bold=True, anchor="mm")
    boxes = {
        "ACKED": (690, 130, 830, 194),
        "NORMAL": (580, 262, 700, 326),
        "UNACK": (820, 262, 940, 326),
        "RTN": (690, 394, 830, 458),
    }
    labels = {"NORMAL": ("A Normal", "inactive"), "UNACK": ("B Unack", "active"),
              "ACKED": ("C Acked", "active"), "RTN": ("D RTN unack", "cleared")}
    hl = {"NORMAL": GREEN, "UNACK": RED, "ACKED": RED, "RTN": AMBER}
    soft = {"NORMAL": GREEN_SOFT, "UNACK": RED_SOFT, "ACKED": RED_SOFT, "RTN": AMBER_SOFT}
    for k, b in boxes.items():
        on = k == st
        d.rounded_rectangle(b, radius=10, fill=soft[k] if on else PANEL,
                            outline=hl[k] if on else LINE, width=3 if on else 2)
        x0, y0, x1, y1 = b
        text(d, ((x0 + x1) / 2, y0 + 21), labels[k][0], 17, INK, bold=True, anchor="mm")
        text(d, ((x0 + x1) / 2, y0 + 45), labels[k][1], 15, MUTED, anchor="mm")
    arrow(d, (702, 294), (818, 294), color=STEEL)
    text(d, (760, 278), "> HI", 15, MUTED, anchor="mm")
    arrow(d, (850, 260), (800, 196), color=STEEL)
    text(d, (846, 216), "ACK", 15, INK, bold=True, anchor="lm")
    arrow(d, (700, 196), (650, 260), color=STEEL)
    text(d, (668, 216), "cleared", 15, MUTED, anchor="rm")
    arrow(d, (850, 328), (800, 392), color=STEEL)
    text(d, (846, 372), "cleared", 15, MUTED, anchor="lm")
    arrow(d, (700, 392), (650, 328), color=STEEL)
    text(d, (668, 372), "ACK", 15, INK, bold=True, anchor="rm")


def draw(f: int):
    img, d = new_frame()
    title(d, "Alarm lifecycle on an operator screen", "Motor temperature alarm: HI limit 80.0 °C, deadband 2.0 °C")
    st = state_at(f)
    hmi(d, f, st, temp_at(f))
    diagram(d, st)
    msg, col = CAPTIONS[st]
    if st == "NORMAL" and 64 <= f < 91:
        msg = "Back below 78.0 C after the ACK: the alarm leaves the list. Normal again."
    caption(d, msg, col)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=110)
