"""Tags: SCADA polls raw PLC addresses and turns them into named, scaled values.

Left: the PLC's Modbus memory (raw numbers). Middle: the tag database.
Right: the three things that only ever use tag names (screen, alarm, historian).
"""

from anim import *

OUT = lesson_images("phase-4-scada-and-standards/09-scada-and-hmi") / "tag-polling.gif"

# (raw PLC addresses, tag name, how to show the value)
ROWS = [
    ("coil 0", "Line1.Conveyor.RunCmd", "bool"),
    ("di 0", "Line1.Filler.BottleSensor", "bool"),
    ("ir 0", "Line1.Filler.MotorTemp", "x0.1 °C"),
    ("hr 0", "Line1.Filler.BottleCount", "bottles"),
]
# raw values for three poll cycles
CYCLES = [
    [1, 0, 452, 120],
    [1, 1, 455, 121],
    [1, 0, 461, 122],
]
CYCLE_LEN = 44
FRAMES = CYCLE_LEN * len(CYCLES)
ROW_Y = [176, 248, 320, 392]


def fmt(kind: str, raw: int) -> str:
    if kind == "bool":
        return "ON" if raw else "OFF"
    if kind.startswith("x0.1"):
        return f"{raw / 10:.1f} °C"
    return f"{raw}"


def draw(f: int):
    img, d = new_frame()
    title(d, "Tags: names on top of addresses", "One poll cycle reads every address once; everything else uses the tag name")
    c = f // CYCLE_LEN
    k = f % CYCLE_LEN
    raw = CYCLES[c]
    prev = CYCLES[c - 1] if c > 0 else CYCLES[-1]

    # PLC memory
    box(d, (32, 110, 212, 440), fill=PANEL, outline=STEEL)
    text(d, (122, 134), "PLC memory", 18, INK, bold=True, anchor="mm")
    for i, (addr, _, _) in enumerate(ROWS):
        register_cell(d, (48, ROW_Y[i] - 22, 196, ROW_Y[i] + 22), addr, str(raw[i]),
                      highlight=(k // 6 == i and k < 24))

    # tag database
    box(d, (282, 110, 640, 440), fill=PANEL, outline=STEEL)
    text(d, (461, 134), "Tag database", 18, INK, bold=True, anchor="mm")
    for i, (addr, name, kind) in enumerate(ROWS):
        y = ROW_Y[i]
        updated = k >= i * 6 + 6
        val = fmt(kind, raw[i] if updated else prev[i])
        fresh = updated and k < i * 6 + 14
        d.rounded_rectangle((296, y - 22, 626, y + 22), radius=6, fill=BLUE_SOFT if fresh else PANEL,
                            outline=BLUE if fresh else LINE, width=2)
        text(d, (308, y - 8), name, 15, INK, bold=True, anchor="lm")
        text(d, (308, y + 11), f"{addr} · {kind}", 15, MUTED, anchor="lm")
        text(d, (614, y), val, 17, INK, bold=True, mono=True, anchor="rm")
        # packet travelling from the PLC cell to the tag row
        if i * 6 <= k < i * 6 + 6:
            t = ease(phase(k, i * 6, 6))
            packet(d, lerp_pt((196, y), (296, y), t), str(raw[i]), size=15)

    # consumers
    cons = [("Operator screen", 150), ("Alarm check", 275), ("Historian", 400)]
    for label, y in cons:
        active = k >= 28
        box(d, (726, y - 34, 928, y + 34), label, fill=GREEN_SOFT if active and k < 40 else PANEL,
            outline=GREEN if active and k < 40 else LINE, size=17)
        arrow(d, (642, (y + 275) / 2 + 0), (724, y), color=BLUE if 28 <= k < 40 else LINE, width=3)

    if k < 24:
        i = min(3, k // 6)
        caption(d, f"Poll cycle {c + 1}: read {ROWS[i][0]} and store it in tag {ROWS[i][1]}.", BLUE)
    elif k < 28:
        caption(d, f"Scaling happens once, in the tag: raw {raw[2]} becomes {raw[2] / 10:.1f} °C.", BLUE)
    else:
        caption(d, "Screen, alarm and historian ask for the tag name. None of them knows the address.", GREEN)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=90)
