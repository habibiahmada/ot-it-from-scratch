"""Static diagram: where the production assistant sits in the Mini Line Monitor."""

from anim import *

OUT = lesson_images("phase-5-ai-on-plant-data/16-llm-production-assistant") / "assistant-architecture.png"


def main():
    img, d = new_frame()
    title(d, "The assistant only reads", "Mini Line Monitor plus one new endpoint and two read-only sources")

    # top row: data collection (existing system)
    box(d, (40, 110, 220, 180), "PLC", sub="bottle line", fill=GREY_SOFT, outline=STEEL)
    box(d, (300, 110, 520, 180), "Go collector", sub="Modbus polling", fill=PANEL, outline=STEEL)
    box(d, (600, 110, 920, 180), "PostgreSQL", sub="counts, OEE, downtime", fill=BLUE_SOFT, outline=BLUE)
    arrow(d, (220, 145), (300, 145), color=BLUE)
    arrow(d, (520, 145), (600, 145), color=BLUE)
    text(d, (410, 96), "writes (lesson 12)", 14, MUTED, anchor="mm")

    # middle: assistant backend
    box(d, (300, 260, 520, 340), "assistant API", sub="Go or Python backend", fill=PANEL,
        outline=INK)
    box(d, (40, 260, 220, 340), "Operator", sub="chat in dashboard", fill=PANEL, outline=STEEL)
    arrow(d, (220, 292), (300, 292), color=BLUE)
    arrow(d, (300, 312), (220, 312), color=GREEN)
    text(d, (260, 356), "question / answer", 14, MUTED, anchor="mm")

    # read-only SQL role
    arrow(d, (480, 260), (680, 180), color=GREEN, width=3)
    d.rounded_rectangle((536, 196, 776, 226), radius=8, fill=GREEN_SOFT, outline=GREEN)
    text(d, (656, 211), "role assistant_ro: SELECT", 14, GREEN, bold=True, anchor="mm")

    # manual index
    box(d, (600, 380, 920, 450), "manual index", sub="FX-200 chunks + vectors", fill=AMBER_SOFT,
        outline=AMBER)
    arrow(d, (420, 340), (640, 400), color=AMBER)

    # Claude API
    box(d, (600, 270, 920, 340), "Claude API", sub="picks tools, writes the answer", fill=PANEL,
        outline=BLUE)
    arrow(d, (520, 292), (600, 292), color=BLUE)
    arrow(d, (600, 318), (520, 318), color=AMBER)
    text(d, (560, 262), "tool_use", 14, AMBER, anchor="mm")

    # no write path back to the PLC
    arrow(d, (320, 258), (214, 184), color=RED, width=2, dashed=True)
    mx, my = 267, 221
    d.line((mx - 10, my - 10, mx + 10, my + 10), fill=RED, width=4)
    d.line((mx - 10, my + 10, mx + 10, my - 10), fill=RED, width=4)
    text(d, (40, 206), "no tool writes", 14, RED, anchor="lm")
    text(d, (40, 226), "to the PLC", 14, RED, anchor="lm")

    caption(d, "Claude never connects to the database. Your backend runs fixed queries with a SELECT-only role.")
    save_png(img, OUT)


if __name__ == "__main__":
    main()
