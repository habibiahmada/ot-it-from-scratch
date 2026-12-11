"""OpenPLC's two parts and where your backend connects (static diagram)."""

from anim import *

OUT = lesson_images("phase-2-plc/03-plc-fundamentals") / "openplc-editor-runtime.png"


def draw():
    img, d = new_frame()
    title(d, "OpenPLC: Editor and Runtime", "You draw the program on a laptop; the Runtime runs it like a PLC")

    # editor
    box(d, (30, 110, 300, 330), fill=PANEL, outline=STEEL)
    text(d, (165, 136), "OpenPLC Editor", 20, bold=True, anchor="mm")
    text(d, (165, 162), "desktop app (your laptop)", 15, MUTED, anchor="mm")
    for k, line in enumerate(["draw ladder (LD)", "or write ST, FBD, SFC", "set variables: %IX0.0 ...", "save and upload it"]):
        text(d, (52, 204 + k * 28), "- " + line, 16, anchor="lm")

    # runtime
    box(d, (380, 110, 650, 330), fill=PANEL, outline=STEEL)
    text(d, (515, 136), "OpenPLC Runtime", 20, bold=True, anchor="mm")
    text(d, (515, 162), "Linux PC, Raspberry Pi ...", 15, MUTED, anchor="mm")
    for k, line in enumerate(["runs the scan cycle", "reads and drives I/O", "start / stop the PLC", "Modbus TCP server"]):
        text(d, (402, 204 + k * 28), "- " + line, 16, anchor="lm")

    arrow(d, (304, 220), (376, 220), color=BLUE, width=4)
    text(d, (340, 196), "upload", 15, BLUE, bold=True, anchor="mm")

    # clients
    box(d, (730, 110, 930, 200), "Go backend", sub="lessons 02 and 04", fill=BLUE_SOFT, outline=BLUE)
    box(d, (730, 240, 930, 330), "HMI / SCADA", sub="phase 4", fill=PANEL, outline=LINE)
    arrow(d, (654, 290), (726, 160), color=BLUE, width=3)
    arrow(d, (654, 290), (726, 285), color=BLUE, width=3)
    text(d, (690, 330), "Modbus TCP", 15, BLUE, bold=True, anchor="mm")
    text(d, (690, 350), "port 502", 15, BLUE, anchor="mm")

    # field
    box(d, (380, 380, 650, 460), "sensors, buttons, motors", sub="real I/O, or none in simulation", fill=PANEL, outline=LINE, size=17)
    arrow(d, (515, 334), (515, 376), color=GREEN, width=3)
    arrow(d, (530, 376), (530, 334), color=GREEN, width=3)

    # versions note
    text(d, (30, 372), "v3 Runtime (end of life):", 16, INK, bold=True, anchor="lm")
    text(d, (30, 396), "web page on port 8080", 16, MUTED, anchor="lm")
    text(d, (30, 432), "v4 Runtime:", 16, INK, bold=True, anchor="lm")
    text(d, (30, 456), "no web page, Editor connects on 8443", 16, MUTED, anchor="lm")

    caption(d, "Your backend never talks to the Editor. It reads the Runtime over Modbus TCP.")
    return img


if __name__ == "__main__":
    save_png(draw(), OUT)
