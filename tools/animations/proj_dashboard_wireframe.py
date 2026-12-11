"""Project 12: wireframe of the dashboard's main page (static).

Numbers are placeholders that show the layout, not measured values.

    uv run --with pillow python tools/animations/proj_dashboard_wireframe.py
"""

from anim import *

OUT = lesson_images("project/12-mini-line-monitor") / "dashboard-wireframe.png"


def tile(d, xy, label, value, sub, color=INK, fill=PANEL, outline=LINE):
    x0, y0, x1, y1 = xy
    d.rounded_rectangle(xy, radius=10, fill=fill, outline=outline, width=2)
    text(d, (x0 + 14, y0 + 14), label, 16, MUTED)
    text(d, (x0 + 14, y0 + 40), value, 28, color, bold=True)
    text(d, (x0 + 14, y1 - 26), sub, 16, MUTED)


def draw():
    img, d = new_frame()
    d.rectangle((0, 0, W, 54), fill=INK)
    text(d, (24, 27), "Mini Line Monitor", 20, PANEL, bold=True, anchor="lm")
    for i, (name, active) in enumerate((("Live", True), ("OEE", False), ("Downtime", False))):
        x = 300 + i * 120
        text(d, (x, 27), name, 18, PANEL if active else GREY, bold=active, anchor="lm")
        if active:
            d.line((x, 48, x + 40, 48), fill=GREEN, width=3)
    text(d, (936, 27), "● live", 16, GREEN, bold=True, anchor="rm")

    tile(d, (24, 72, 246, 182), "Machine", "RUNNING", "since 14:02", GREEN, GREEN_SOFT, GREEN)
    tile(d, (258, 72, 480, 182), "Bottles this shift", "4 812", "target 5 400")
    tile(d, (492, 72, 714, 182), "Motor temperature", "45.2 °C", "alarm at 80 °C")
    tile(d, (726, 72, 936, 182), "OEE this shift", "78 %", "A 94 · P 86 · Q 97")

    d.rounded_rectangle((24, 196, 620, 470), radius=10, fill=PANEL, outline=LINE, width=2)
    text(d, (40, 212), "Bottles per minute, last 60 minutes", 16, MUTED)
    pts = []
    for i in range(60):
        v = 60 if not 22 <= i < 30 else 0
        v += ((i * 37) % 7) - 3 if v else 0
        pts.append((50 + i * 9.4, 440 - v * 3.2))
    d.line(pts, fill=BLUE, width=3)
    d.rectangle((50 + 22 * 9.4, 240, 50 + 30 * 9.4, 440), outline=AMBER, width=2)
    text(d, (50 + 26 * 9.4, 252), "stop", 16, AMBER, bold=True, anchor="mm")

    d.rounded_rectangle((634, 196, 936, 470), radius=10, fill=PANEL, outline=LINE, width=2)
    text(d, (650, 212), "Recent events", 16, MUTED)
    rows = [("14:02", "line started", GREEN), ("13:54", "jam at infeed, 8 min", AMBER),
            ("11:30", "break, planned", MUTED), ("09:12", "PLC offline 40 s", RED)]
    for i, (t, s, c) in enumerate(rows):
        y = 250 + i * 50
        d.ellipse((650, y - 6, 662, y + 6), fill=c)
        text(d, (674, y), t, 16, INK, mono=True, anchor="lm")
        text(d, (736, y), s, 16, INK, anchor="lm")
    caption(d, "Wireframe: the four numbers a supervisor checks first, then the trend and the events.")
    return img


if __name__ == "__main__":
    save_png(draw(), OUT)
