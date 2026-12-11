"""IEC 62443 zones and conduits drawn for the bottle-filling plant.

Zones group assets with the same security needs; conduits are the only
paths between zones. The target security levels (SL-T) are example values
an asset owner might pick after a risk assessment, not values from the standard.
"""

from anim import *

OUT = lesson_images("phase-4-scada-and-standards/11-ot-security") / "zones-and-conduits.png"


def zone(d, xy, name, slt, fill, outline, assets):
    x0, y0, x1, y1 = xy
    d.rounded_rectangle(xy, radius=14, fill=fill, outline=outline, width=3)
    text(d, (x0 + 14, y0 + 20), name, 17, INK, bold=True, anchor="lm")
    d.rounded_rectangle((x1 - 92, y0 + 8, x1 - 10, y0 + 32), radius=8, fill=PANEL, outline=outline, width=2)
    text(d, (x1 - 51, y0 + 20), slt, 15, INK, bold=True, anchor="mm")
    for i, a in enumerate(assets):
        ax = x0 + 14 + i * ((x1 - x0 - 28) / len(assets))
        w = (x1 - x0 - 28) / len(assets) - 10
        d.rounded_rectangle((ax, y0 + 46, ax + w, y0 + 84), radius=6, fill=PANEL, outline=STEEL)
        text(d, (ax + w / 2, y0 + 65), a, 15, INK, anchor="mm")


def conduit(d, p, q, label, side="r"):
    d.line((p, q), fill=STEEL, width=12)
    d.line((p, q), fill=GREY_SOFT, width=6)
    mx, my = (p[0] + q[0]) / 2, (p[1] + q[1]) / 2
    text(d, (mx + 16 if side == "r" else mx - 16, my), label, 15, INK, anchor="lm" if side == "r" else "rm")


def main():
    img, d = new_frame()
    title(d, "Zones and conduits for the bottle plant", "IEC 62443-3-2: group assets into zones, connect zones only through conduits")
    zone(d, (40, 92, 560, 192), "Enterprise zone", "SL-T 1", BLUE_SOFT, BLUE, ["ERP", "Office PCs", "Email"])
    zone(d, (40, 238, 560, 338), "Plant DMZ zone", "SL-T 2", AMBER_SOFT, AMBER,
         ["Historian mirror", "Jump host", "Patch server"])
    zone(d, (40, 384, 470, 476), "Line 1 control zone", "SL-T 2", GREEN_SOFT, GREEN, ["SCADA/HMI", "PLC", "Historian"])
    zone(d, (500, 384, 920, 476), "Safety zone", "SL-T 3", RED_SOFT, RED, ["Safety PLC", "E-stop circuit"])
    conduit(d, (300, 194), (300, 236), "C1: HTTPS, IT → DMZ only")
    conduit(d, (250, 340), (250, 382), "C2: replication OT → DMZ, remote access via jump host")
    conduit(d, (472, 430), (498, 430), "")
    text(d, (485, 458), "C3", 15, INK, bold=True, anchor="mm")
    text(d, (620, 120), "SL-T = target security level,", 15, MUTED, anchor="lm")
    text(d, (620, 142), "chosen per zone and conduit", 15, MUTED, anchor="lm")
    text(d, (620, 164), "after a risk assessment.", 15, MUTED, anchor="lm")
    text(d, (620, 260), "Values here are examples.", 15, MUTED, bold=True, anchor="lm")
    text(d, (620, 296), "C3 (between control and", 15, MUTED, anchor="lm")
    text(d, (620, 318), "safety): status signals only.", 15, MUTED, anchor="lm")
    caption(d, "An attacker in the office zone must cross two conduits before reaching a PLC.")
    save_png(img, OUT)


if __name__ == "__main__":
    main()
