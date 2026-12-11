"""Project 12: the build order, one milestone at a time.

Left: the milestone list. Right: the parts of the system that exist after
each milestone, with the check that proves it works.

    uv run --with pillow python tools/animations/proj_milestones.py
"""

from anim import *

OUT = lesson_images("project/12-mini-line-monitor") / "milestones.gif"

MILESTONES = [
    ("M1", "Machine logic in OpenPLC", "start/stop, count, temp alarm work in the runtime"),
    ("M2", "Go collector → PostgreSQL", "one row per second, timestamps in UTC"),
    ("M3", "Store and forward", "stop PostgreSQL 60 s: zero rows lost"),
    ("M4", "Next.js dashboard", "live status, OEE per shift, downtime list"),
    ("M5", "Docker Compose", "fresh clone + one command = running demo"),
    ("M6", "README and demo video", "a stranger understands it in 3 minutes"),
]
# which parts of the diagram exist after each milestone
PARTS = {
    "plc": (560, 110, 700, 190, "OpenPLC", 0),
    "go": (560, 230, 700, 300, "Go backend", 1),
    "pg": (760, 230, 920, 300, "PostgreSQL", 1),
    "buf": (560, 330, 700, 380, "buffer", 2),
    "ui": (760, 110, 920, 190, "Next.js", 3),
}
STEP = 26


def draw(f):
    m = min(len(MILESTONES) - 1, f // STEP)
    t = ease(phase(f % STEP, 0, 10))
    img, d = new_frame()
    title(d, "Build it in six milestones", "Each one ends with something you can show")
    for i, (code, name, check) in enumerate(MILESTONES):
        y = 104 + i * 58
        done, now = i < m, i == m
        col = GREEN if done else (BLUE if now else GREY)
        d.ellipse((32, y + 4, 60, y + 32), fill=col if (done or now) else PANEL, outline=col, width=3)
        text(d, (46, y + 18), "✓" if done else code[1], 16, PANEL if (done or now) else MUTED, bold=True, anchor="mm")
        text(d, (74, y + 8), f"{code}  {name}", 18, INK if (done or now) else MUTED, bold=now)
        if now:
            text(d, (74, y + 32), check, 16, BLUE)
    shown = lambda need: m > need or (m == need and t > 0.5)
    # system diagram
    if m >= 4:
        d.rounded_rectangle((540, 96, 940, 400), radius=14, outline=BLUE, width=2)
        text(d, (552, 410), "docker compose up", 17, BLUE, bold=True, mono=True)
    for key, (x0, y0, x1, y1, label, need) in PARTS.items():
        if shown(need):
            fresh = m == need
            box(d, (x0, y0, x1, y1), label, fill=BLUE_SOFT if fresh else PANEL, outline=BLUE if fresh else STEEL,
                size=18)
        else:
            d.rounded_rectangle((x0, y0, x1, y1), radius=12, outline=GREY_SOFT, width=2)
    if shown(1):
        arrow(d, (630, 192), (630, 228), BLUE, 3)
        arrow(d, (702, 265), (758, 265), BLUE, 3)
    if shown(2):
        arrow(d, (630, 302), (630, 328), AMBER, 3, head=9)
    if shown(3):
        arrow(d, (840, 228), (840, 192), GREEN, 3)  # dashboard reads through the API
    if m >= 5:
        box(d, (560, 430, 920, 476), "README · diagram · 3-min video", fill=GREEN_SOFT, outline=GREEN,
            size=17, color=GREEN)
    caption(d, f"{MILESTONES[m][0]} done when: {MILESTONES[m][2]}.", BLUE if m < 5 else GREEN)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(STEP * len(MILESTONES))], OUT, ms=80, hold_last=30)
