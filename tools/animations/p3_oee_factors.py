"""Static diagrams for the Performance and Quality sections of lesson 08,
using the morning shift numbers from the lab."""

from anim import *

IMG = lesson_images("phase-3-data-flow/08-oee-and-production-context")

RUN_S = 402 * 60
IDEAL = 2.0
TOTAL, GOOD = 10850, 10690


def bars(path, ttl, sub, rows, cap, cap_col):
    img, d = new_frame()
    title(d, ttl, sub)
    scale = 700 / max(r[1] for r in rows)
    for i, (name, val, col, note) in enumerate(rows):
        y = 130 + i * 122
        text(d, (40, y), name, 18, INK, bold=True, anchor="lm")
        d.rectangle((40, y + 22, 40 + val * scale, y + 66), fill=col)
        text(d, (50 + val * scale, y + 44), f"{val:,}", 18, INK, bold=True, mono=True, anchor="lm")
        text(d, (40, y + 86), note, 16, MUTED, anchor="lm")
    caption(d, cap, cap_col)
    save_png(img, IMG / path)


if __name__ == "__main__":
    possible = int(RUN_S / IDEAL)
    bars("performance-bottles.png", "Performance: bottles made vs bottles possible",
         "Morning shift, 402 minutes of run time, ideal cycle 2 s",
         [("Possible at ideal speed", possible, GREY, "402 min x 60 s / 2 s per bottle"),
          ("Actually made (total count)", TOTAL, BLUE, "lifetime counter at 14:00 minus counter at 06:00")],
         f"Performance = {TOTAL:,} / {possible:,} = {TOTAL / possible:.1%}: small stops and slow cycles", BLUE)
    bars("quality-bottles.png", "Quality: good bottles vs all bottles",
         "Morning shift, from the total and reject counters",
         [("All bottles (total count)", TOTAL, BLUE, "1,245,417 - 1,234,567"),
          ("Good bottles", GOOD, GREEN, "total minus rejects"),
          ("Rejects", TOTAL - GOOD, RED, "20,160 - 20,000 on the reject counter")],
         f"Quality = {GOOD:,} / {TOTAL:,} = {GOOD / TOTAL:.1%}", GREEN)
