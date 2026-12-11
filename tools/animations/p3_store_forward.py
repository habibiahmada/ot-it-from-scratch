"""Store and forward: every reading goes to a local outbox first; a forwarder
sends the oldest rows to PostgreSQL. During an outage rows pile up, after it
they drain in their original order."""

from anim import *

OUT = lesson_images("phase-3-data-flow/07-time-series-and-reliability") / "store-and-forward.gif"

COL = (24, 200, 194, 300)
OBX = (270, 110, 520, 470)
PG = (690, 110, 936, 470)
N_OK1, N_DOWN = 3, 7          # rows before the outage, rows made during it
SEG = 18                      # frames per produced row
DRAIN = 10                    # frames per forwarded row during recovery


def label(i):
    return f"#{i:<2} 19:{40 + i:02d}  count={120 + i}"


def timeline():
    """Yield (phase, produced, sent, moving) per frame."""
    produced = sent = 0
    # normal: produce then forward immediately
    for _ in range(N_OK1):
        produced += 1
        for f in range(SEG):
            half = SEG // 2
            yield ("up", produced, sent, None if f < half else (produced, (f - half) / half))
        sent += 1
    # outage: produce, nothing sent
    for _ in range(N_DOWN):
        produced += 1
        for f in range(SEG):
            yield ("down", produced, sent, None)
    for f in range(12):
        yield ("down", produced, sent, None)
    # recovery: drain the backlog oldest first
    while sent < produced:
        for f in range(DRAIN):
            yield ("drain", produced, sent, (sent + 1, f / DRAIN))
        sent += 1
    for f in range(30):
        yield ("done", produced, sent, None)


def draw(phase_, produced, sent, moving):
    img, d = new_frame()
    title(d, "Store and forward", "Write locally first. Forward the oldest row. Delete it only after Postgres commits.")
    down = phase_ == "down"

    box(d, COL, "Collector", outline=STEEL, sub="1 reading / s")
    arrow(d, (COL[2], 250), (OBX[0], 250), color=BLUE, width=3)

    # outbox
    box(d, OBX, fill=PANEL, outline=AMBER if produced - sent > 1 else LINE)
    text(d, ((OBX[0] + OBX[2]) / 2, OBX[1] + 22), "outbox  (SQLite file)", 17, INK, bold=True, anchor="mm")
    queue = [i for i in range(sent + 1, produced + 1)]
    if moving:
        queue = [i for i in queue if i != moving[0]]
    for k, i in enumerate(queue[:9]):
        y = OBX[1] + 48 + k * 34
        d.rounded_rectangle((OBX[0] + 12, y, OBX[2] - 12, y + 28), radius=6, fill=AMBER_SOFT, outline=AMBER)
        text(d, (OBX[0] + 24, y + 14), label(i), 16, INK, mono=True, anchor="lm")
    text(d, ((OBX[0] + OBX[2]) / 2, OBX[3] - 18), f"waiting: {len(queue)}", 17,
         AMBER if len(queue) else MUTED, bold=True, anchor="mm")

    # link
    link_col = RED if down else GREEN
    arrow(d, (OBX[2], 250), (PG[0], 250), color=link_col, width=3, dashed=down)
    if down:
        x = (OBX[2] + PG[0]) / 2
        d.line((x - 12, 238, x + 12, 262), fill=RED, width=5)
        d.line((x - 12, 262, x + 12, 238), fill=RED, width=5)

    # postgres
    box(d, PG, fill=RED_SOFT if down else PANEL, outline=RED if down else GREEN)
    text(d, ((PG[0] + PG[2]) / 2, PG[1] + 22), "PostgreSQL", 17, INK, bold=True, anchor="mm")
    text(d, ((PG[0] + PG[2]) / 2, PG[1] + 46), "DOWN" if down else "up", 16, RED if down else GREEN, bold=True, anchor="mm")
    got = list(range(1, sent + 1))
    for k, i in enumerate(got[-8:]):
        y = PG[1] + 66 + k * 34
        d.rounded_rectangle((PG[0] + 12, y, PG[2] - 12, y + 28), radius=6, fill=GREEN_SOFT, outline=GREEN)
        text(d, (PG[0] + 24, y + 14), label(i), 16, INK, mono=True, anchor="lm")

    if moving:
        i, t = moving
        p = lerp_pt((OBX[2] + 34, 250), (PG[0] - 34, 250), ease(t))
        packet(d, p, f"#{i}", fill=GREEN)

    if phase_ == "up":
        caption(d, "Normal: each reading lands in the outbox and is forwarded within a second.")
    elif phase_ == "down":
        caption(d, "Postgres is down. Readings keep arriving and wait safely in the outbox.", RED)
    elif phase_ == "drain":
        caption(d, "Postgres is back. The backlog is sent oldest first, so the order is kept.", GREEN)
    else:
        caption(d, f"Done: {sent} readings in Postgres, none lost, none out of order.", GREEN)
    return img


if __name__ == "__main__":
    save_gif([draw(*s) for s in timeline()], OUT, ms=70)
