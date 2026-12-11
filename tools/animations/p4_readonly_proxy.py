"""Read-only by design: a proxy forwards Modbus reads and refuses writes.

Mirrors lesson 11's lab/readonly_proxy.py: function codes 1-4 pass,
everything else gets exception code 01 (ILLEGAL FUNCTION) from the proxy.
"""

from anim import *

OUT = lesson_images("phase-4-scada-and-standards/11-ot-security") / "readonly-proxy.gif"

# packets stop on the wires next to the boxes so they never cover a label or register
B, P, L = (300, 250), (480, 250), (655, 250)
# (request label, reply label, allowed)
REQS = [
    ("FC 03 read hr 0", "hr 0 = 120", True),
    ("FC 04 read ir 0", "ir 0 = 452", True),
    ("FC 05 write coil 0 OFF", "0x85 exc 01", False),
    ("FC 06 write hr 0 = 0", "0x86 exc 01", False),
]
PER = 44
FRAMES = PER * len(REQS) + 20


def draw(f: int):
    img, d = new_frame()
    title(d, "Read-only first", "The backend talks to a proxy that only lets reads reach the PLC")
    n = min(len(REQS) - 1, f // PER)
    k = f % PER if f < PER * len(REQS) else PER
    done = f >= PER * len(REQS)

    box(d, (40, 200, 220, 300), "Backend", fill=PANEL, outline=STEEL, sub="your Go/Node app")
    # label at the top and bottom edges so the packet passing through the middle never covers it
    box(d, (390, 180, 570, 320), fill=AMBER_SOFT, outline=AMBER)
    text(d, (480, 204), "Proxy", 20, INK, bold=True, anchor="mm")
    text(d, (480, 298), "allow FC 1-4", 15, MUTED, anchor="mm")
    box(d, (730, 150, 920, 350), fill=PANEL, outline=STEEL)
    text(d, (825, 174), "PLC", 20, INK, bold=True, anchor="mm")
    register_cell(d, (746, 200, 904, 240), "coil 0", "1")
    register_cell(d, (746, 250, 904, 290), "hr 0", "120")
    register_cell(d, (746, 300, 904, 340), "ir 0", "452")
    d.line((222, 250, 388, 250), fill=LINE, width=3)
    d.line((572, 250, 728, 250), fill=LINE, width=3)
    text(d, (305, 232), "port 5021", 15, MUTED, anchor="mb")
    text(d, (650, 232), "port 5020", 15, MUTED, anchor="mb")

    # log
    for i in range(n + (1 if (k >= 30 or done) else 0)):
        req, rep, ok = REQS[i]
        y = 380 + i * 22
        text(d, (60, y), ("ALLOW  " if ok else "BLOCK  ") + req, 16, GREEN if ok else RED, bold=True,
             mono=True, anchor="lm")
        text(d, (900, y), rep if ok else "refused", 16, INK, mono=True, anchor="rm")

    if not done:
        req, rep, ok = REQS[n]
        short = " ".join(req.split()[:2])
        if ok:
            if k < 10:
                packet(d, lerp_pt(B, P, ease(phase(k, 0, 10))), short, size=15)
            elif k < 20:
                packet(d, lerp_pt(P, L, ease(phase(k, 10, 10))), short, size=15)
            elif k < 30:
                packet(d, lerp_pt(L, P, ease(phase(k, 20, 10))), rep, fill=GREEN, size=15)
            elif k < 40:
                packet(d, lerp_pt(P, B, ease(phase(k, 30, 10))), rep, fill=GREEN, size=15)
            caption(d, f"A read ({req[:5]}) is forwarded to the PLC and the answer comes back.", GREEN)
        else:
            if k < 12:
                packet(d, lerp_pt(B, P, ease(phase(k, 0, 12))), short, size=15)
            elif k < 18:
                packet(d, P, short, fill=RED, size=15)
            elif k < 32:
                packet(d, lerp_pt(P, B, ease(phase(k, 18, 12))), rep, fill=RED, size=15)
            caption(d, f"A write ({req[:5]}) never reaches the PLC. The proxy answers with exception 01.", RED)
    else:
        caption(d, "Two reads served, two writes refused. Coil 0 and hr 0 never changed.", INK)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=90)
