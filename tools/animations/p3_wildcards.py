"""Topic filters with + and #: matching topics light up one by one.
The match logic below follows the MQTT 3.1.1 rules (section 4.7)."""

from anim import *

OUT = lesson_images("phase-3-data-flow/06-mqtt-and-node-red") / "wildcard-matching.gif"

TOPICS = [
    "plant1/line1/filler/bottle_count",
    "plant1/line1/filler/motor_temp",
    "plant1/line1/filler/status",
    "plant1/line1/capper/motor_temp",
    "plant1/line2/filler/motor_temp",
    "plant1/line2/filler/bottle_count",
    "plant2/line1/filler/motor_temp",
]

FILTERS = [
    ("plant1/line1/filler/motor_temp", "No wildcard: exactly one topic matches."),
    ("plant1/+/filler/motor_temp", "+ replaces exactly one level: any line, filler only."),
    ("plant1/line1/+/motor_temp", "+ in the machine level: filler AND capper on line 1."),
    ("plant1/line1/#", "# at the end: everything below plant1/line1."),
    ("+/+/filler/motor_temp", "Two + levels: the filler temperature in every plant and line."),
    ("plant1/#/motor_temp", "Invalid: # must be the LAST level, so this filter is rejected."),
]
PER = 75  # frames per filter


def valid(flt: str) -> bool:
    lv = flt.split("/")
    for i, l in enumerate(lv):
        if "#" in l and (l != "#" or i != len(lv) - 1):
            return False
        if "+" in l and l != "+":
            return False
    return True


def matches(flt: str, topic: str) -> bool:
    f, t = flt.split("/"), topic.split("/")
    for i, part in enumerate(f):
        if part == "#":
            return True  # also matches the parent level
        if i >= len(t):
            return False
        if part != "+" and part != t[i]:
            return False
    return len(f) == len(t)


def draw(f):
    img, d = new_frame()
    k = min(f // PER, len(FILTERS) - 1)
    local = f - k * PER
    flt, note = FILTERS[k]
    ok = valid(flt)
    title(d, "Topic filters and wildcards", "+ = exactly one level     # = this level and everything below (last only)")

    # the filter
    text(d, (32, 112), "subscribe to:", 18, MUTED, anchor="lm")
    fill = BLUE_SOFT if ok else RED_SOFT
    col = BLUE if ok else RED
    w = d.textlength(flt, font=font(22, True, True)) + 32
    d.rounded_rectangle((170, 92, 170 + w, 132), radius=10, fill=fill, outline=col, width=2)
    text(d, (186, 112), flt, 22, col, bold=True, mono=True, anchor="lm")

    # topics, scanned top to bottom
    hits = 0
    for i, tp in enumerate(TOPICS):
        y = 160 + i * 44
        scanned = local >= 8 + i * 4
        hit = ok and scanned and matches(flt, tp)
        hits += hit
        fillr = GREEN_SOFT if hit else PANEL
        outl = GREEN if hit else LINE
        d.rounded_rectangle((60, y, 640, y + 36), radius=8, fill=fillr, outline=outl, width=2)
        text(d, (78, y + 18), tp, 18, INK if (hit or not scanned) else MUTED, mono=True, anchor="lm")
        if scanned and ok:
            text(d, (624, y + 18), "match" if hit else "-", 17, GREEN if hit else MUTED,
                 bold=hit, anchor="rm")

    # counter panel
    box(d, (690, 160, 920, 300), fill=PANEL, outline=LINE)
    text(d, (805, 196), "topics matched", 17, MUTED, anchor="mm")
    text(d, (805, 250), str(hits) if ok else "0", 48, GREEN if ok else RED, bold=True, anchor="mm")
    if not ok:
        box(d, (690, 320, 920, 420), fill=RED_SOFT, outline=RED)
        text(d, (805, 352), "invalid filter", 18, RED, bold=True, anchor="mm")
        text(d, (805, 386), "rejected, no messages", 17, RED, anchor="mm")

    caption(d, note, INK if ok else RED)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(PER * len(FILTERS))], OUT, ms=60)
