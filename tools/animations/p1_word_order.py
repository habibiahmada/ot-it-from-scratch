"""Two 16-bit registers make one 32-bit number, if you join them in the right order."""

from anim import *

OUT = lesson_images("phase-1-data-and-protocols/02-modbus-tcp") / "word-order.gif"

HI, LO = 0x0012, 0xD687           # 1 234 567 written high word first
RIGHT = (HI << 16) | LO
WRONG = (LO << 16) | HI
STEP = 70
TOTAL = STEP * 4


def reg(d, x, y, idx, val, color):
    d.rounded_rectangle((x, y, x + 200, y + 64), radius=10, fill=PANEL, outline=color, width=3)
    text(d, (x + 14, y + 18), f"hr[{idx}]", 15, MUTED, mono=True)
    text(d, (x + 186, y + 32), f"0x{val:04X}", 22, INK, bold=True, mono=True, anchor="rm")
    text(d, (x + 186, y + 54), f"{val}", 14, MUTED, mono=True, anchor="rm")


def draw(f):
    img, d = new_frame()
    title(d, "32-bit values live in two registers", "Total bottles made = 1,234,567 → too big for one 16-bit register (max 65,535).")
    reg(d, 260, 120, 1, HI, BLUE)
    reg(d, 500, 120, 2, LO, AMBER)
    stage = f // STEP
    k = (f % STEP) / STEP

    def joined(row_stage, y, first, second, c1, c2, value, ok):
        t = ease(min(1, k * 1.6)) if stage == row_stage else 1
        x_first = lerp(260 if first == HI else 500, 300, t)
        x_second = lerp(500 if second == LO else 260, 480, t)
        d.rounded_rectangle((x_first, y, x_first + 180, y + 56), radius=10, fill=PANEL, outline=c1, width=3)
        text(d, (x_first + 90, y + 28), f"{first:04X}", 22, INK, bold=True, mono=True, anchor="mm")
        d.rounded_rectangle((x_second, y, x_second + 180, y + 56), radius=10, fill=PANEL, outline=c2, width=3)
        text(d, (x_second + 90, y + 28), f"{second:04X}", 22, INK, bold=True, mono=True, anchor="mm")
        if t >= 1:
            text(d, (690, y + 28), f"= {value:,}", 24, GREEN if ok else RED, bold=True, mono=True, anchor="lm")

    if stage >= 1:
        text(d, (60, 258), "high word first", 17, INK, bold=True, anchor="lm")
        joined(1, 240, HI, LO, BLUE, AMBER, RIGHT, True)
    if stage >= 2:
        text(d, (60, 358), "low word first", 17, INK, bold=True, anchor="lm")
        joined(2, 340, LO, HI, AMBER, BLUE, WRONG, False)

    if stage == 0:
        caption(d, "The PLC stores the number as two words: 0x0012 and 0xD687.")
    elif stage == 1:
        caption(d, "Join them high word first and you get the real total.", GREEN)
    else:
        caption(d, "Guess the order wrong and the number is nonsense. Check the device manual.", RED)
    return img


if __name__ == "__main__":
    print(f"right = {RIGHT:,}  wrong = {WRONG:,}")
    save_gif([draw(f) for f in range(TOTAL)], OUT, ms=50)
