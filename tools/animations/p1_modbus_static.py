"""Static diagrams for lesson 02: the four data areas, legacy addresses, the RS-485 bus."""

from anim import *

DIR = lesson_images("phase-1-data-and-protocols/02-modbus-tcp")


def four_areas():
    img, d = new_frame(960, 520)
    title(d, "Four data areas inside a Modbus device", "Two questions pick the area: ON/OFF or a number? Who may change it?")
    # column headers
    text(d, (410, 118), "Read-only: comes from the field", 16, MUTED, bold=True, anchor="mm")
    text(d, (730, 118), "Read-write: software may change it", 16, MUTED, bold=True, anchor="mm")
    text(d, (130, 225), "1 bit", 20, INK, bold=True, anchor="mm")
    text(d, (130, 250), "ON / OFF", 16, MUTED, anchor="mm")
    text(d, (130, 385), "16-bit word", 20, INK, bold=True, anchor="mm")
    text(d, (130, 410), "0 – 65535", 16, MUTED, anchor="mm")
    cells = [
        ((260, 145, 560, 315), "Discrete input", "bottle sensor: ON = bottle in beam", "read: FC 2", GREEN_SOFT),
        ((580, 145, 880, 315), "Coil", "conveyor run command", "read: FC 1 · write: FC 5, 15", AMBER_SOFT),
        ((260, 330, 560, 500), "Input register", "motor temperature 452 = 45.2 °C", "read: FC 4", BLUE_SOFT),
        ((580, 330, 880, 500), "Holding register", "bottle count 120, target 500/h", "read: FC 3 · write: FC 6, 16", (237, 233, 254)),
    ]
    for xy, name, example, fc, fill in cells:
        d.rounded_rectangle(xy, radius=14, fill=fill, outline=STEEL, width=2)
        x0, y0, x1, y1 = xy
        text(d, ((x0 + x1) / 2, y0 + 40), name, 23, INK, bold=True, anchor="mm")
        text(d, ((x0 + x1) / 2, y0 + 85), example, 16, INK, anchor="mm")
        text(d, ((x0 + x1) / 2, y0 + 130), fc, 16, MUTED, mono=True, anchor="mm")
    save_png(img, DIR / "four-data-areas.png")


def legacy_addresses():
    img, d = new_frame(960, 470)
    title(d, "Manual address vs. protocol address", "Old documents number from 1 and put the area in the first digit.")
    rows = [
        ("00001", "coil", "0"),
        ("10001", "discrete input", "0"),
        ("30001", "input register", "0"),
        ("30005", "input register", "4"),
        ("40001", "holding register", "0"),
        ("40010", "holding register", "9"),
    ]
    text(d, (180, 118), "in the machine manual", 17, MUTED, bold=True, anchor="mm")
    text(d, (640, 118), "what your code sends", 17, MUTED, bold=True, anchor="mm")
    for i, (legacy, area, addr) in enumerate(rows):
        y = 160 + i * 48
        box(d, (90, y - 20, 270, y + 20), legacy, fill=PANEL, outline=STEEL, size=20)
        arrow(d, (285, y), (420, y), color=BLUE, width=3)
        box(d, (435, y - 20, 845, y + 20), None, fill=BLUE_SOFT, outline=BLUE)
        text(d, (455, y), area, 18, INK, anchor="lm")
        text(d, (825, y), f"address {addr}", 18, INK, bold=True, mono=True, anchor="rm")
    text(d, (480, 450), "first digit = area,  remaining digits − 1 = address", 18, INK, bold=True, anchor="mm")
    save_png(img, DIR / "legacy-addresses.png")


def rs485_bus():
    img, d = new_frame(960, 450)
    title(d, "Modbus RTU on an RS-485 bus behind a TCP gateway",
          "One twisted pair, many devices in a line, each with its own unit ID.")
    box(d, (30, 180, 200, 270), "Go backend", fill=PANEL, outline=BLUE, sub="Modbus TCP client")
    arrow(d, (205, 225), (285, 225), color=BLUE, width=3)
    text(d, (245, 205), "Ethernet", 14, MUTED, anchor="mm")
    box(d, (290, 170, 450, 280), "Gateway", fill=AMBER_SOFT, outline=STEEL, sub="TCP ⇄ RTU")
    # bus line
    y = 360
    d.line((450, y, 925, y), fill=STEEL, width=5)
    d.line((450, y - 8, 925, y - 8), fill=STEEL, width=5)
    d.line((370, 280, 370, y - 4), fill=STEEL, width=5)
    d.line((370, y - 4, 450, y - 4), fill=STEEL, width=5)
    for i, (name, uid) in enumerate([("Power meter", 1), ("Inverter", 2), ("Temp. control", 3)]):
        x = 540 + i * 140
        d.line((x, y - 8, x, 290), fill=STEEL, width=4)
        box(d, (x - 64, 190, x + 64, 290), name, fill=PANEL, outline=STEEL, size=14, sub=f"unit ID {uid}")
    for x in (452, 922):
        d.rectangle((x - 6, y - 20, x + 6, y + 12), fill=RED)
    text(d, (925, y + 34), "red: 120 Ω terminator at each end", 15, RED, anchor="rm")
    text(d, (925, y + 60), "RS-485 twisted pair (A/B), up to about 1200 m", 15, MUTED, anchor="rm")
    save_png(img, DIR / "rs485-bus.png")


if __name__ == "__main__":
    four_areas()
    legacy_addresses()
    rs485_bus()
