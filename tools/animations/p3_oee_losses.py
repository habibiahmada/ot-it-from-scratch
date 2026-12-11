"""Static diagrams for lesson 08: the three OEE losses as time, and the
downtime Pareto from the lab output."""

from anim import *

IMG = lesson_images("phase-3-data-flow/08-oee-and-production-context")

PLANNED = 450.0
RUN = 402.0
NET = 2 * 10850 / 60      # ideal cycle x total count, in minutes
FULL = 2 * 10690 / 60     # ideal cycle x good count, in minutes


def losses():
    img, d = new_frame()
    title(d, "OEE as time: what is left after each loss", "Morning shift from the lab, 2 s ideal cycle")
    X0, SCALE = 300, 560 / PLANNED
    rows = [
        ("Planned production time", PLANNED, None, None, ""),
        ("Run time", RUN, PLANNED - RUN, RED, "downtime: jam, no caps"),
        ("Net run time", NET, RUN - NET, AMBER, "minor stops, slow cycles"),
        ("Fully productive time", FULL, NET - FULL, BLUE, "160 rejected bottles"),
    ]
    for i, (name, keep, lost, col, why) in enumerate(rows):
        y = 112 + i * 84
        text(d, (32, y + 20), name, 18, INK, bold=True, anchor="lm")
        text(d, (32, y + 44), f"{keep:.1f} min", 16, MUTED, mono=True, anchor="lm")
        d.rectangle((X0, y + 4, X0 + keep * SCALE, y + 40), fill=GREEN)
        if lost:
            x = X0 + keep * SCALE
            d.rectangle((x, y + 4, x + lost * SCALE, y + 40), fill=col)
            text(d, (x + lost * SCALE + 10, y + 22), f"-{lost:.1f}", 16, col, bold=True, mono=True, anchor="lm")
            text(d, (X0, y + 58), why, 16, col, anchor="lm")
    text(d, (32, 452), f"Availability {RUN / PLANNED:.1%}   Performance {NET / RUN:.1%}   Quality {FULL / NET:.1%}",
         18, INK, mono=True, anchor="lm")
    caption(d, f"OEE = fully productive time / planned time = {FULL:.1f} / {PLANNED:.0f} = {FULL / PLANNED:.1%}", GREEN)
    save_png(img, IMG / "oee-losses.png")


def pareto():
    data = [("No caps (material)", 55), ("Motor overheat", 40), ("Bottle jam", 38), ("Changeover", 12)]
    total = sum(v for _, v in data)
    img, d = new_frame()
    title(d, "Downtime by reason, production day Dec 10", "Pareto chart: biggest cause first, line = running total")
    BX0, BY0, BY1 = 110, 150, 410
    BW = 170
    ymax = 60
    d.line((BX0, BY1, BX0 + BW * len(data) + 20, BY1), fill=MUTED, width=2)
    for v in (0, 20, 40, 60):
        y = BY1 - v / ymax * (BY1 - BY0)
        text(d, (BX0 - 12, y), f"{v}", 16, MUTED, anchor="rm")
        d.line((BX0, y, BX0 + BW * len(data) + 20, y), fill=GREY_SOFT, width=1)
    text(d, (BX0 - 60, BY0 - 26), "minutes", 16, MUTED, anchor="lm")
    cum = 0
    pts = []
    for i, (name, v) in enumerate(data):
        x = BX0 + 20 + i * BW
        y = BY1 - v / ymax * (BY1 - BY0)
        d.rectangle((x, y, x + BW - 40, BY1), fill=RED if i == 0 else mix(RED, BG, 0.45))
        text(d, (x + (BW - 40) / 2, y - 14), f"{v} min", 16, INK, bold=True, anchor="mm")
        text(d, (x + (BW - 40) / 2, BY1 + 20), name, 16, INK, anchor="mm")
        cum += v
        cy = BY1 - cum / total * (BY1 - BY0)
        pts.append((x + (BW - 40) / 2, cy))
    d.line(pts, fill=BLUE, width=3)
    for (px, py), (_, v) in zip(pts, data):
        d.ellipse((px - 6, py - 6, px + 6, py + 6), fill=BLUE)
    cum = 0
    for (px, py), (_, v) in zip(pts, data):
        cum += v
        lab = f"{cum / total:.0%}"
        w = d.textlength(lab, font=font(16, True)) + 14
        d.rounded_rectangle((px + 10, py + 8, px + 10 + w, py + 30), radius=6, fill=PANEL, outline=BLUE)
        text(d, (px + 17, py + 19), lab, 16, BLUE, bold=True, anchor="lm")
    # right axis for the running total
    RX = BX0 + BW * len(data) + 20
    for pct in (0, 50, 100):
        y = BY1 - pct / 100 * (BY1 - BY0)
        text(d, (RX + 10, y), f"{pct}%", 16, BLUE, anchor="lm")
    text(d, (RX - 70, BY0 - 26), "running total", 16, BLUE, anchor="lm")
    caption(d, "Fixing cap supply and motor cooling would remove about two thirds of the downtime.")
    save_png(img, IMG / "downtime-pareto.png")


if __name__ == "__main__":
    losses()
    pareto()
