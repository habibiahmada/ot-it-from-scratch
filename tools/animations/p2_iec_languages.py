"""The same start/stop logic in the IEC 61131-3 languages (static diagram)."""

from anim import *

OUT = lesson_images("phase-2-plc/03-plc-fundamentals") / "iec-61131-3-languages.png"


def panel(d, x0, y0, x1, y1, name, sub):
    d.rounded_rectangle((x0, y0, x1, y1), radius=12, fill=PANEL, outline=LINE, width=2)
    text(d, (x0 + 14, y0 + 18), name, 18, BLUE, bold=True, anchor="lm")
    text(d, (x1 - 14, y0 + 18), sub, 15, MUTED, anchor="rm")


def nc_contact(d, x, y, label, nc=False):
    d.line((x - 10, y - 14, x - 10, y + 14), fill=INK, width=4)
    d.line((x + 10, y - 14, x + 10, y + 14), fill=INK, width=4)
    if nc:
        d.line((x - 14, y + 12, x + 14, y - 12), fill=INK, width=3)
    text(d, (x, y - 26), label, 15, INK, bold=True, anchor="mm")


def draw():
    img, d = new_frame()
    title(d, "IEC 61131-3: one logic, several languages",
          "run := (start OR run) AND NOT stop, written four ways")

    # LD
    x0, y0, x1, y1 = 24, 96, 472, 282
    panel(d, x0, y0, x1, y1, "LD  Ladder Diagram", "contacts and coils")
    L, R, ya, yb = x0 + 24, x1 - 24, y0 + 90, y0 + 150
    d.line((L, y0 + 50, L, y1 - 14), fill=INK, width=4)
    d.line((R, y0 + 50, R, y1 - 14), fill=INK, width=4)
    d.line((L, ya, 110, ya), fill=INK, width=3)
    nc_contact(d, 120, ya, "start")
    d.line((130, ya, 210, ya), fill=INK, width=3)
    d.line((L, ya, L, yb), fill=INK, width=3)
    d.line((L, yb, 110, yb), fill=INK, width=3)
    nc_contact(d, 120, yb, "run")
    d.line((130, yb, 190, yb, 190, ya), fill=INK, width=3)
    nc_contact(d, 220, ya, "stop", nc=True)
    d.line((230, ya, 330, ya), fill=INK, width=3)
    d.arc((330, ya - 16, 350, ya + 16), 120, 240, fill=INK, width=3)
    d.arc((346, ya - 16, 366, ya + 16), -60, 60, fill=INK, width=3)
    text(d, (348, ya - 28), "run", 15, INK, bold=True, anchor="mm")
    d.line((366, ya, R, ya), fill=INK, width=3)

    # FBD
    x0, y0, x1, y1 = 488, 96, 936, 282
    panel(d, x0, y0, x1, y1, "FBD  Function Block Diagram", "")
    box(d, (590, 150, 660, 230), "OR", size=18)
    box(d, (730, 150, 800, 250), "AND", size=18)
    for y, lab in ((168, "start"), (212, "run")):
        d.line((530, y, 590, y), fill=INK, width=3)
        text(d, (526, y), lab, 15, INK, mono=True, anchor="rm")
    d.line((660, 190, 730, 170), fill=INK, width=3)
    d.line((690, 232, 730, 232), fill=INK, width=3)
    d.ellipse((722, 226, 734, 238), fill=PANEL, outline=INK, width=2)
    text(d, (686, 232), "stop", 15, INK, mono=True, anchor="rm")
    d.line((800, 200, 860, 200), fill=INK, width=3)
    text(d, (866, 200), "run", 15, INK, mono=True, anchor="lm")
    text(d, (712, 262), "the circle means NOT", 14, MUTED, anchor="mm")

    # ST
    x0, y0, x1, y1 = 24, 298, 472, 474
    panel(d, x0, y0, x1, y1, "ST  Structured Text", "Pascal-like code")
    code = ["(* seal-in, same as the rung *)", "run := (start OR run) AND NOT stop;", "", "(* drive the output *)", "conveyor := run;"]
    for k, line in enumerate(code):
        text(d, (x0 + 20, y0 + 52 + k * 24), line, 16, INK, mono=True, anchor="lm")

    # SFC
    x0, y0, x1, y1 = 488, 298, 936, 474
    panel(d, x0, y0, x1, y1, "SFC  Sequential Function Chart", "")
    steps = [("Idle", 540), ("Horn", 680), ("Run", 820)]
    for k, (name, cx) in enumerate(steps):
        d.rectangle((cx - 44, 370, cx + 44, 410), fill=PANEL, outline=INK, width=3 if k else 5)
        text(d, (cx, 390), name, 16, INK, bold=True, anchor="mm")
    for (a, ax), (b, bx), tr in zip(steps, steps[1:], ["start", "T > 3 s"]):
        d.line((ax + 44, 390, bx - 44, 390), fill=INK, width=3)
        mx = (ax + bx) / 2
        d.line((mx, 378, mx, 402), fill=INK, width=4)
        text(d, (mx, 426), tr, 14, MUTED, anchor="mm")
    d.line((820, 410, 820, 452, 540, 452, 540, 410), fill=INK, width=3)
    d.line((668, 444, 692, 444), fill=INK, width=4)
    text(d, (680, 464), "stop", 14, MUTED, anchor="mm")

    caption(d, "Instruction List (IL) was deprecated in 2013 and is not in the 2025 edition.", AMBER)
    return img


if __name__ == "__main__":
    save_png(draw(), OUT)
