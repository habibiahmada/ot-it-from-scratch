"""Project 12: architecture of the Mini Line Monitor (static diagram).

    uv run --with pillow python tools/animations/proj_architecture.py
"""

from anim import *

OUT = lesson_images("project/12-mini-line-monitor") / "architecture.png"


def dashed_rect(d, xy, color, dash=12, width=2):
    x0, y0, x1, y1 = xy
    for (a, b) in [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]:
        n = int(math.dist(a, b) // dash)
        for i in range(0, n, 2):
            d.line([lerp_pt(a, b, i / n), lerp_pt(a, b, (i + 1) / n)], fill=color, width=width)


def label(d, xy, s, color=MUTED, anchor="mm", size=16, bold=False):
    f = font(size, bold)
    x, y = xy
    w = d.textlength(s, font=f)
    if anchor == "mm":
        d.rectangle((x - w / 2 - 4, y - 11, x + w / 2 + 4, y + 11), fill=BG)
    text(d, xy, s, size, color, bold, anchor=anchor)


def draw():
    img, d = new_frame()
    title(d, "Mini Line Monitor: architecture", "From a light sensor on the line to a chart in the browser")

    # OT zone
    d.rounded_rectangle((20, 92, 300, 470), radius=14, fill=GREY_SOFT, outline=STEEL, width=2)
    text(d, (36, 104), "OT: plant floor", 17, STEEL, bold=True)
    box(d, (44, 136, 280, 186), "light sensor", sub="discrete input 0", size=18)
    box(d, (44, 200, 280, 250), "conveyor motor", sub="coil 0 · input register 0", size=18)
    box(d, (44, 300, 280, 420), "OpenPLC runtime", fill=PANEL, outline=STEEL, size=19,
        sub="ladder logic, Modbus server")
    text(d, (162, 400), "count → holding register 0", 16, MUTED, anchor="mm")
    # wires: sensor down the left edge into the PLC, motor <-> PLC both ways
    d.line([(44, 161), (30, 161), (30, 330)], fill=GREEN, width=3)
    arrow(d, (30, 330), (42, 330), GREEN, 3, head=9)
    arrow(d, (162, 262), (162, 298), GREEN, 3, head=10)
    arrow(d, (162, 290), (162, 252), GREEN, 3, head=10)
    text(d, (176, 275), "wired I/O", 16, MUTED, anchor="lm")
    text(d, (36, 446), "simulated in this project", 16, MUTED)

    # docker compose boundary
    dashed_rect(d, (318, 92, 942, 470), BLUE)
    text(d, (334, 104), "docker compose up", 17, BLUE, bold=True, mono=True)

    box(d, (340, 136, 580, 236), "Go backend", fill=PANEL, outline=BLUE, size=20,
        sub="poll 1 s · REST API")
    box(d, (340, 352, 580, 440), "PostgreSQL", fill=PANEL, outline=STEEL, size=20, sub="+ TimescaleDB")
    box(d, (452, 262, 600, 326), "local buffer", fill=AMBER_SOFT, outline=AMBER, size=17, color=AMBER,
        sub="if DB is down")
    box(d, (690, 136, 922, 236), "Next.js dashboard", fill=PANEL, outline=GREEN, size=19,
        sub="status · OEE · downtime")
    box(d, (690, 352, 922, 440), "MQTT broker", fill=PANEL, outline=GREY, size=19, color=MUTED,
        sub="bonus: HMI screen")

    # flows
    arrow(d, (282, 340), (338, 190), BLUE, 3)
    label(d, (300, 300), "Modbus TCP", BLUE, size=16, bold=True)
    label(d, (300, 322), "read-only", BLUE, size=16)
    arrow(d, (390, 238), (390, 350), BLUE, 3)
    label(d, (390, 294), "INSERT", BLUE, size=16, bold=True)
    arrow(d, (500, 238), (500, 260), AMBER, 3, head=9)
    arrow(d, (540, 328), (540, 350), AMBER, 3, head=9)
    label(d, (575, 339), "replay", AMBER, size=16, anchor="lm")
    arrow(d, (688, 186), (582, 186), GREEN, 3)
    label(d, (635, 166), "GET /api", GREEN, size=16, bold=True)
    d.line([(582, 216), (650, 216)], fill=GREY, width=2)
    d.line([(650, 216), (650, 396)], fill=GREY, width=2)
    arrow(d, (650, 396), (688, 396), GREY, 2, head=9)
    label(d, (650, 300), "publish", MUTED, size=16)
    caption(d, "One command starts every service. The backend only reads from the PLC.")
    return img


if __name__ == "__main__":
    save_png(draw(), OUT)
