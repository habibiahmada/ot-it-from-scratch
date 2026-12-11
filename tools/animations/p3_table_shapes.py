"""Static diagram: the same second of data stored narrow (long) and wide."""

from anim import *

OUT = lesson_images("phase-3-data-flow/07-time-series-and-reliability") / "narrow-vs-wide.png"


def table(d, x, y, cols, widths, rows, head_col):
    total = sum(widths)
    d.rounded_rectangle((x, y, x + total, y + 36 + 34 * len(rows)), radius=8, fill=PANEL, outline=head_col, width=2)
    d.rectangle((x + 2, y + 2, x + total - 2, y + 34), fill=mix(head_col, PANEL, 0.85))
    cx = x
    for c, w in zip(cols, widths):
        text(d, (cx + 10, y + 18), c, 16, head_col, bold=True, mono=True, anchor="lm")
        cx += w
    for r, row in enumerate(rows):
        cx = x
        yy = y + 36 + r * 34
        for v, w in zip(row, widths):
            text(d, (cx + 10, yy + 17), v, 16, INK, mono=True, anchor="lm")
            cx += w


def main():
    img, d = new_frame()
    title(d, "Two shapes for the same data", "One second of the bottle filler, stored two ways")
    text(d, (32, 118), "Narrow (long): one row per tag", 18, BLUE, bold=True, anchor="lm")
    table(d, 32, 136, ["ts", "machine", "tag", "value"], [100, 100, 150, 70],
          [["13:00:05", "filler", "bottle_count", "1923"],
           ["13:00:05", "filler", "motor_temp", "45.6"],
           ["13:00:05", "filler", "running", "1"]], BLUE)
    text(d, (32, 300), "+ new tag = new rows, no schema change", 16, GREEN, anchor="lm")
    text(d, (32, 324), "- 3x the rows, machine/tag text repeated", 16, RED, anchor="lm")
    text(d, (32, 348), "- every value forced into one type (double)", 16, RED, anchor="lm")

    text(d, (510, 118), "Wide: one row per second", 18, AMBER, bold=True, anchor="lm")
    table(d, 510, 136, ["ts", "bottle_count", "motor_temp", "running"], [95, 130, 115, 84],
          [["13:00:05", "1923", "45.6", "true"]], AMBER)
    text(d, (510, 232), "+ compact: 12 MB vs 69 MB in the lab", 16, GREEN, anchor="lm")
    text(d, (510, 256), "+ real types per column", 16, GREEN, anchor="lm")
    text(d, (510, 280), "- new tag = ALTER TABLE", 16, RED, anchor="lm")
    text(d, (510, 304), "- one table per machine type", 16, RED, anchor="lm")

    text(d, (32, 410), "Both: index (machine, tag, ts) or (ts) and always filter on a time range.", 17, INK, bold=True, anchor="lm")
    caption(d, "Narrow is flexible, wide is compact. The lab builds both and compares them.")
    save_png(img, OUT)


if __name__ == "__main__":
    main()
