"""A hypertable is one table to SQL but many time chunks on disk:
new rows go to the newest chunk, a time filter skips old chunks, and the
retention policy drops whole old chunks."""

from anim import *

OUT = lesson_images("phase-3-data-flow/07-time-series-and-reliability") / "hypertable-chunks.gif"

DAYS = ["Dec 05", "Dec 06", "Dec 07", "Dec 08", "Dec 09", "Dec 10", "Dec 11"]
X0, Y0, CW, CH, GAP = 40, 200, 116, 190, 8
P1, P2, P3 = 70, 70, 90


def chunk(d, i, label, state, fill_level=1.0, x_shift=0.0):
    x = X0 + i * (CW + GAP) + x_shift
    colors = {
        "normal": (PANEL, STEEL),
        "hot": (BLUE_SOFT, BLUE),
        "skip": (GREY_SOFT, LINE),
        "scan": (GREEN_SOFT, GREEN),
        "drop": (RED_SOFT, RED),
    }
    fill, out = colors[state]
    d.rounded_rectangle((x, Y0, x + CW, Y0 + CH), radius=10, fill=fill, outline=out, width=3)
    # rows inside the chunk
    n = int(10 * fill_level)
    for r in range(n):
        y = Y0 + CH - 16 - r * 15
        d.line((x + 14, y, x + CW - 14, y), fill=mix(out, fill, 0.35), width=6)
    text(d, (x + CW / 2, Y0 + CH + 22), label, 17, INK if state != "skip" else MUTED, bold=True, anchor="mm")
    text(d, (x + CW / 2, Y0 + CH + 44), "chunk", 16, MUTED, anchor="mm")


def frame(f):
    img, d = new_frame()
    title(d, "A hypertable: one table for SQL, many chunks on disk",
          "TimescaleDB splits rows by time (default chunk interval: 7 days; here 1 day to keep it small)")
    d.rounded_rectangle((X0 - 14, 112, X0 + 7 * (CW + GAP) + 6, 170), radius=10, fill=PANEL, outline=BLUE, width=2)
    text(d, (X0, 141), "readings", 20, BLUE, bold=True, mono=True, anchor="lm")
    text(d, (X0 + 140, 141), "← what your SELECT and INSERT see", 17, MUTED, anchor="lm")

    if f < P1:
        t = f / P1
        for i, day in enumerate(DAYS):
            chunk(d, i, day, "hot" if i == 6 else "normal", fill_level=0.3 + 0.7 * t if i == 6 else 1.0)
        if (f // 6) % 2 == 0:
            packet(d, (X0 + 6 * (CW + GAP) + CW / 2, Y0 - 12), "INSERT", size=16)
        caption(d, "New rows always go into the newest chunk, so inserts stay fast.", BLUE)
    elif f < P1 + P2:
        for i, day in enumerate(DAYS):
            chunk(d, i, day, "scan" if i == 6 else "skip")
        text(d, (X0, 462), "WHERE ts > now() - interval '1 hour'", 18, GREEN, bold=True, mono=True, anchor="lm")
        caption(d, "A time filter lets Postgres skip every chunk that cannot match.", GREEN)
    else:
        t = ease((f - P1 - P2) / (P3 - 30))
        shift = -(CW + GAP) * t
        for i, day in enumerate(DAYS):
            if i == 0:
                if t < 1:
                    chunk(d, 0, day, "drop", x_shift=0)
                    x = X0
                    d.line((x + 10, Y0 + 10, x + CW - 10, Y0 + CH - 10), fill=RED, width=5)
                    d.line((x + 10, Y0 + CH - 10, x + CW - 10, Y0 + 10), fill=RED, width=5)
                continue
            chunk(d, i, day, "normal")
        text(d, (X0, 462), "add_retention_policy('readings', drop_after => INTERVAL '5 days')", 17, RED, bold=True, mono=True, anchor="lm")
        caption(d, "Retention drops whole chunks that are entirely too old: no row-by-row DELETE.", RED)
    return img


if __name__ == "__main__":
    save_gif([frame(f) for f in range(P1 + P2 + P3)], OUT, ms=60)
