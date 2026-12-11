"""A mock operator screen for the bottle line, in high-performance HMI style.

Grey everywhere; colour appears only where something is abnormal. Numbered
blue circles are callouts explained in the lesson README.
"""

from anim import *

OUT = lesson_images("phase-4-scada-and-standards/09-scada-and-hmi") / "operator-screen-bottle-line.png"

SW, SH = 1200, 675
BGS = (222, 224, 227)        # screen background
PNL = (236, 237, 239)        # panels
EDGE = (190, 194, 200)
TXT = (45, 52, 62)
DIM = (105, 112, 122)
EQUIP = (150, 156, 165)
RUN = (95, 102, 112)


def callout(d, xy, n: int) -> None:
    x, y = xy
    d.ellipse((x - 13, y - 13, x + 13, y + 13), fill=BLUE, outline=(255, 255, 255), width=2)
    text(d, (x, y), str(n), 15, (255, 255, 255), bold=True, anchor="mm")


def alarm_marker(d, xy, letter="H", color=RED, r=15) -> None:
    x, y = xy
    d.polygon([(x, y - r), (x + r, y), (x, y + r), (x - r, y)], fill=color)
    text(d, (x, y + 1), letter, 15, (255, 255, 255), bold=True, anchor="mm")


def analog(d, x, y, w, label, value, unit, lo, hi, norm, limit=None, alarm=False):
    """Moving analog indicator: shaded normal band, limit tick, value pointer."""
    text(d, (x, y), label, 15, DIM, anchor="lm")
    vcol = RED if alarm else TXT
    text(d, (x + w, y), f"{value:g} {unit}", 17, vcol, bold=True, anchor="rm")
    by = y + 24
    d.rectangle((x, by - 7, x + w, by + 7), fill=(208, 211, 216))
    n0 = x + w * (norm[0] - lo) / (hi - lo)
    n1 = x + w * (norm[1] - lo) / (hi - lo)
    d.rectangle((n0, by - 7, n1, by + 7), fill=(180, 185, 192))
    if limit is not None:
        lx = x + w * (limit - lo) / (hi - lo)
        d.line((lx, by - 11, lx, by + 11), fill=TXT, width=2)
    vx = x + w * (min(max(value, lo), hi) - lo) / (hi - lo)
    d.polygon([(vx, by - 2), (vx - 7, by - 14), (vx + 7, by - 14)], fill=RED if alarm else TXT)
    d.line((vx, by - 7, vx, by + 7), fill=RED if alarm else TXT, width=3)


def station(d, xy, name, running=True, alarm=False, stopped_label=False):
    x0, y0, x1, y1 = xy
    d.rounded_rectangle(xy, radius=6, fill=RUN if running else PNL, outline=EQUIP, width=2)
    col = (240, 241, 243) if running else TXT
    text(d, ((x0 + x1) / 2, (y0 + y1) / 2 - (9 if stopped_label else 0)), name, 16, col, bold=True, anchor="mm")
    if stopped_label:
        text(d, ((x0 + x1) / 2, (y0 + y1) / 2 + 12), "STOPPED", 15, TXT, anchor="mm")
    if alarm:
        alarm_marker(d, (x1 - 2, y0 + 2))


def main():
    img = Image.new("RGB", (SW, SH), BGS)
    d = ImageDraw.Draw(img)

    # header bar
    d.rectangle((0, 0, SW, 52), fill=(200, 203, 208))
    text(d, (20, 26), "LINE 1  ·  BOTTLE FILLING", 20, TXT, bold=True, anchor="lm")
    for i, tab in enumerate(["Overview", "Filler", "Capper", "Trends", "Alarms"]):
        x = 360 + i * 112
        sel = tab == "Overview"
        d.rounded_rectangle((x, 10, x + 102, 42), radius=6, fill=PNL if sel else (200, 203, 208),
                            outline=EDGE if sel else (200, 203, 208))
        text(d, (x + 51, 26), tab, 15, TXT if sel else DIM, bold=sel, anchor="mm")
    text(d, (SW - 20, 26), "Shift B  ·  14:32:08", 16, DIM, anchor="rm")
    callout(d, (346, 26), 1)

    # process overview
    d.rounded_rectangle((16, 66, 792, 330), radius=8, fill=PNL, outline=EDGE)
    text(d, (32, 88), "Process overview", 16, DIM, bold=True, anchor="lm")
    belt_y = 232
    d.line((40, belt_y, 768, belt_y), fill=EQUIP, width=6)
    for x in range(52, 768, 28):
        d.line((x, belt_y - 3, x + 10, belt_y + 3), fill=(205, 208, 212), width=2)
    station(d, (40, 150, 170, 214), "Infeed")
    station(d, (196, 150, 326, 214), "Filler")
    station(d, (352, 150, 482, 214), "Capper", alarm=True)
    station(d, (508, 150, 638, 214), "Labeler", running=False, stopped_label=True)
    station(d, (664, 150, 768, 214), "Outfeed")
    callout(d, (500, 128), 2)
    text(d, (196, 262), "Conveyor  RUNNING  ·  speed 0.42 m/s", 15, TXT, anchor="lm")
    text(d, (508, 262), "Labeler stopped by operator", 15, DIM, anchor="lm")
    text(d, (196, 296), "Fill level  330 ml (target 330)", 15, TXT, anchor="lm")
    text(d, (508, 296), "Air  6.1 bar", 15, TXT, anchor="lm")

    # KPI strip
    d.rounded_rectangle((808, 66, 1184, 330), radius=8, fill=PNL, outline=EDGE)
    text(d, (824, 88), "This shift", 16, DIM, bold=True, anchor="lm")
    text(d, (824, 130), "Good bottles", 15, DIM, anchor="lm")
    text(d, (1168, 130), "12 840", 26, TXT, bold=True, anchor="rm")
    text(d, (824, 176), "Rate", 15, DIM, anchor="lm")
    text(d, (1168, 176), "58 / min", 22, TXT, bold=True, anchor="rm")
    # rate vs target bar
    d.rectangle((824, 198, 1168, 208), fill=(208, 211, 216))
    d.rectangle((824, 198, 824 + 344 * 58 / 70, 208), fill=RUN)
    tx = 824 + 344 * 60 / 70
    d.line((tx, 192, tx, 214), fill=TXT, width=2)
    text(d, (tx, 218), "target 60", 15, DIM, anchor="mt")
    text(d, (824, 268), "OEE", 15, DIM, anchor="lm")
    text(d, (1168, 268), "81 %", 22, TXT, bold=True, anchor="rm")
    text(d, (824, 300), "A 94 %   P 89 %   Q 97 %", 15, DIM, anchor="lm")
    callout(d, (1170, 92), 3)

    # analog indicators
    d.rounded_rectangle((16, 344, 460, 560), radius=8, fill=PNL, outline=EDGE)
    text(d, (32, 366), "Capper motor", 16, DIM, bold=True, anchor="lm")
    analog(d, 32, 404, 404, "Motor temperature", 82.4, "°C", 0, 100, (30, 75), limit=80, alarm=True)
    analog(d, 32, 462, 404, "Motor current", 6.8, "A", 0, 12, (4, 8), limit=10)
    analog(d, 32, 520, 404, "Vibration", 2.1, "mm/s", 0, 10, (0, 4.5), limit=7.1)
    callout(d, (448, 344), 4)

    # mini trend
    d.rounded_rectangle((476, 344, 1184, 560), radius=8, fill=PNL, outline=EDGE)
    text(d, (492, 366), "Capper motor temperature, last 30 min", 16, DIM, bold=True, anchor="lm")
    gx0, gx1, gy0, gy1 = 530, 1168, 388, 540
    for v in (40, 60, 80, 100):
        y = gy1 - (gy1 - gy0) * (v - 40) / 60
        d.line((gx0, y, gx1, y), fill=(214, 216, 220), width=1)
        text(d, (gx0 - 8, y), str(v), 15, DIM, anchor="rm")
    ylim = gy1 - (gy1 - gy0) * (80 - 40) / 60
    d.line((gx0, ylim, gx1, ylim), fill=TXT, width=2)
    text(d, (gx0 + 6, ylim - 4), "HI 80", 15, TXT, anchor="lb")
    import math
    pts = []
    for i in range(120):
        t = i / 119
        v = 61 + 3 * math.sin(i / 7) + (24.3 * ((t - 0.72) / 0.28) ** 1.6 if t > 0.72 else 0)
        pts.append((gx0 + (gx1 - gx0) * t, gy1 - (gy1 - gy0) * (v - 40) / 60))
    d.line(pts, fill=RUN, width=3)
    over = [p for p in pts if p[1] < ylim]
    if len(over) > 1:
        d.line(over, fill=RED, width=3)
    text(d, (gx0, gy1 + 10), "-30 min", 15, DIM, anchor="lt")
    text(d, (gx1, gy1 + 10), "now", 15, DIM, anchor="rt")
    callout(d, (1170, 366), 5)

    # alarm banner
    d.rounded_rectangle((16, 574, 1184, 659), radius=8, fill=PNL, outline=EDGE)
    text(d, (32, 594), "Alarms  (1 active, 1 unacknowledged)", 16, DIM, bold=True, anchor="lm")
    d.rounded_rectangle((28, 610, 1000, 648), radius=6, fill=(254, 226, 226), outline=RED, width=2)
    alarm_marker(d, (50, 629), r=13)
    text(d, (74, 629), "14:31:52", 15, TXT, mono=True, anchor="lm")
    text(d, (164, 629), "HIGH", 15, RED, bold=True, anchor="lm")
    text(d, (220, 629), "Capper motor temperature high: 82.4 °C > 80.0 °C. Check cooling fan.", 15, TXT, anchor="lm")
    text(d, (988, 629), "UNACK", 15, RED, bold=True, anchor="rm")
    d.rounded_rectangle((1014, 610, 1172, 648), radius=6, fill=(249, 250, 251), outline=RUN, width=2)
    text(d, (1093, 629), "ACK", 16, TXT, bold=True, anchor="mm")
    callout(d, (1170, 584), 6)

    save_png(img, OUT)


if __name__ == "__main__":
    main()
