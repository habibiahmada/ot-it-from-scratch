"""Traffic between Purdue levels, allowed or blocked at the IT/OT DMZ firewalls.

Rules follow NIST SP 800-82r3: only adjacent zones talk, and anything between
the enterprise and operations goes through a service in the DMZ.
"""

from anim import *

OUT = lesson_images("phase-4-scada-and-standards/11-ot-security") / "purdue-dmz-firewall.gif"

LX0, LX1 = 32, 600
# level name, y0, y1, fill, devices (label, x)
LEVELS = [
    ("Level 4-5  Enterprise (IT)", 92, 148, BLUE_SOFT, [("ERP", 300), ("Office PC", 440)]),
    ("Level 3.5  IT/OT DMZ", 168, 220, AMBER_SOFT, [("Historian mirror", 340), ("Jump host", 500)]),
    ("Level 3  Site operations", 240, 290, GREEN_SOFT, [("Historian", 340), ("MES", 480)]),
    ("Level 2  Supervisory", 300, 350, GREEN_SOFT, [("SCADA / HMI", 360)]),
    ("Level 1  Control", 360, 410, GREEN_SOFT, [("PLC", 360)]),
    ("Level 0  Process", 420, 470, GREEN_SOFT, [("Sensor · motor", 360)]),
]
FW = [(158, "IT/DMZ firewall"), (230, "DMZ/OT firewall")]


def dev_pos(name):
    for _, y0, y1, _, devs in LEVELS:
        for label, x in devs:
            if label == name:
                return (x, (y0 + y1) / 2)
    raise KeyError(name)


# (from, to, packet label, allowed, firewall y where it is checked or None, caption)
FLOWS = [
    ("SCADA / HMI", "PLC", "Modbus read", True, None,
     "Level 2 polls Level 1 inside the OT zone. No firewall crossing."),
    ("Historian", "Historian mirror", "replicate", True, 230,
     "OT pushes a copy of the data up into the DMZ. Allowed: adjacent zones."),
    ("ERP", "Historian mirror", "HTTPS query", True, 158,
     "IT reads production data from the DMZ copy, never from the plant."),
    ("Office PC", "PLC", "Modbus write", False, 158,
     "IT straight to a PLC: blocked. Level 4 must not reach Levels 0-2."),
    ("Historian mirror", "SCADA / HMI", "connect", False, 230,
     "The DMZ may not open connections into OT. Blocked."),
]
PER = 40
FRAMES = PER * len(FLOWS) + 24


def draw_levels(d):
    for name, y0, y1, fill, devs in LEVELS:
        d.rounded_rectangle((LX0, y0, LX1, y1), radius=8, fill=fill, outline=LINE)
        text(d, (LX0 + 12, (y0 + y1) / 2), name, 15, INK, bold=True, anchor="lm")
        for label, x in devs:
            w = d.textlength(label, font=font(15, True)) + 20
            cy = (y0 + y1) / 2
            d.rounded_rectangle((x - w / 2 + 40, cy - 15, x + w / 2 + 40, cy + 15), radius=6,
                                fill=PANEL, outline=STEEL)
            text(d, (x + 40, cy), label, 15, INK, bold=True, anchor="mm")
    for y, label in FW:
        for x in range(LX0, LX1, 16):
            d.rectangle((x, y - 4, x + 10, y + 4), fill=RED)
        text(d, (LX1 + 8, y), label, 15, RED, bold=True, anchor="lm")


def draw(f: int):
    img, d = new_frame()
    title(d, "IT, DMZ and OT: who may talk to whom", "Purdue levels with an industrial DMZ between IT and OT")
    draw_levels(d)
    n = min(len(FLOWS) - 1, f // PER)
    k = f % PER if f < PER * len(FLOWS) else PER
    done = f >= PER * len(FLOWS)

    # rule log
    box(d, (756, 196, 940, 470), fill=PANEL, outline=LINE)
    text(d, (770, 216), "Firewall log", 15, MUTED, bold=True, anchor="lm")
    shown = n + 1 if (k >= 22 or done) else n
    for i in range(shown):
        fr, to, lab, ok, fwy, _ = FLOWS[i]
        y = 246 + i * 44
        text(d, (770, y), "ALLOW" if ok else "BLOCK", 15, GREEN if ok else RED, bold=True, anchor="lm")
        text(d, (770, y + 18), lab, 15, INK, anchor="lm")

    if not done:
        fr, to, lab, ok, fwy, cap = FLOWS[n]
        a = dev_pos(fr)
        b = dev_pos(to)
        a = (a[0] + 40, a[1])
        b = (b[0] + 40, b[1])
        if ok:
            p = lerp_pt(a, b, ease(phase(k, 0, 26)))
        else:
            stop = (lerp(a[0], b[0], (fwy - a[1]) / (b[1] - a[1])), fwy)
            p = lerp_pt(a, stop, ease(phase(k, 0, 18)))
        col = BLUE if ok or k < 18 else RED
        d.line((a, p), fill=col, width=3)
        packet(d, p, lab, fill=col, size=15)
        if not ok and k >= 18:
            x, y = p
            d.line((x - 12, y - 12 - 22, x + 12, y + 12 - 22), fill=RED, width=4)
            d.line((x - 12, y + 12 - 22, x + 12, y - 12 - 22), fill=RED, width=4)
        caption(d, cap, GREEN if ok and k >= 26 else (RED if not ok and k >= 18 else BLUE))
    else:
        caption(d, "Each zone talks only to its neighbour. The DMZ is the only meeting point.", INK)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=90)
