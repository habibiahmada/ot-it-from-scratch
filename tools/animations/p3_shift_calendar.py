"""Three shifts and one production day: the night shift crosses midnight,
so the calendar date is the wrong key for grouping."""

from anim import *

OUT = lesson_images("phase-3-data-flow/08-oee-and-production-context") / "shift-calendar.gif"

X0, X1, TY = 50, 910, 170
SHIFTS = [(6, 14, "Morning", BLUE_SOFT, BLUE), (14, 22, "Afternoon", AMBER_SOFT, AMBER),
          (22, 30, "Night", GREY_SOFT, STEEL)]
STOP = (23 + 50 / 60, 24 + 20 / 60)       # 23:50 -> 00:20, "No caps"
FR = 200
HOLD = 40


def hx(h):
    return X0 + (h - 6) / 24 * (X1 - X0)


def clock(h):
    hh = int(h) % 24
    mm = int(round((h - int(h)) * 60)) % 60
    day = 10 if h < 24 else 11
    return f"Dec {day}  {hh:02d}:{mm:02d}", day


def shift_of(h):
    for a, b, name, *_ in SHIFTS:
        if a <= h < b:
            return name
    return "Night"


def draw(f):
    img, d = new_frame()
    title(d, "Shifts and the production day", "Production day Dec 10 runs from 06:00 on Dec 10 to 06:00 on Dec 11")
    for a, b, name, soft, col in SHIFTS:
        d.rectangle((hx(a), TY, hx(b), TY + 70), fill=soft, outline=col, width=2)
        text(d, ((hx(a) + hx(b)) / 2, TY + 22), name, 18, col, bold=True, anchor="mm")
        text(d, ((hx(a) + hx(b)) / 2, TY + 48), f"{a % 24:02d}:00-{b % 24:02d}:00", 16, MUTED, anchor="mm")
    # the night stop that crosses midnight
    d.rectangle((hx(STOP[0]), TY + 58, hx(STOP[1]), TY + 70), fill=RED)
    text(d, (hx(24), TY + 92), "stop 23:50-00:20", 16, RED, bold=True, anchor="mm")
    # midnight
    mxp = hx(24)
    for y in range(TY - 40, TY + 76, 12):
        d.line((mxp, y, mxp, y + 6), fill=RED, width=2)
    text(d, (mxp, TY - 52), "midnight: calendar date changes", 16, RED, anchor="mm")
    for h in range(6, 31, 4):
        text(d, (hx(h), TY + 118), f"{h % 24:02d}:00", 16, MUTED, anchor="mm")

    h = 6 + 24 * ease(min(1.0, f / FR))
    if h >= 30:
        h = 29.99
    x = hx(h)
    d.line((x, TY - 8, x, TY + 78), fill=INK, width=3)
    lab, day = clock(h)

    box(d, (50, 330, 450, 450), fill=PANEL, outline=LINE)
    text(d, (70, 356), "reading at", 16, MUTED, anchor="lm")
    text(d, (70, 392), lab, 26, INK, bold=True, mono=True, anchor="lm")
    text(d, (70, 428), f"shift: {shift_of(h)}", 18, INK, anchor="lm")

    wrong = day == 11
    box(d, (490, 330, 910, 388), fill=RED_SOFT if wrong else PANEL, outline=RED if wrong else LINE)
    text(d, (510, 359), f"GROUP BY date(ts)       → Dec {day}", 18, RED if wrong else INK, mono=True, anchor="lm")
    box(d, (490, 396, 910, 450), fill=GREEN_SOFT, outline=GREEN)
    text(d, (510, 423), "GROUP BY production day → Dec 10", 18, GREEN, mono=True, anchor="lm")

    if wrong:
        caption(d, "After midnight the calendar says Dec 11, but this is still Dec 10's night shift.", RED)
    else:
        caption(d, "Before midnight both groupings agree. Watch what happens after 00:00.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FR + HOLD)], OUT, ms=60)
