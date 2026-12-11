"""One Modbus TCP read and one write, with the real bytes on the wire."""

from anim import *

OUT = lesson_images("phase-1-data-and-protocols/02-modbus-tcp") / "request-response.gif"

CLIENT = (40, 130, 300, 330)
SERVER = (660, 130, 920, 330)
WIRE_Y = 230
L, R = CLIENT[2] + 14, SERVER[0] - 14

# (start frame, length, direction, label, bytes, caption)
STEPS = [
    (10, 50, +1, "03 read hr 0", "00 01 00 00 00 06 01 03 00 00 00 01",
     "Request: function 3 (read holding registers), start address 0, quantity 1."),
    (70, 50, -1, "03 → 120", "00 01 00 00 00 05 01 03 02 00 78",
     "Response: 2 data bytes, 0x0078 = 120 bottles."),
    (140, 50, +1, "06 write hr 0 = 121", "00 02 00 00 00 06 01 06 00 00 00 79",
     "Request: function 6 (write single register), address 0, value 0x0079 = 121."),
    (200, 50, -1, "06 ok", "00 02 00 00 00 06 01 06 00 00 00 79",
     "Response: the PLC echoes the request back to confirm the write."),
]
TOTAL = 280


def draw(f):
    img, d = new_frame()
    title(d, "Modbus TCP: ask, then answer", "The client always speaks first. The server only replies.")

    box(d, CLIENT, fill=PANEL, outline=BLUE)
    text(d, (170, 158), "Go backend", 21, bold=True, anchor="mm")
    text(d, (170, 184), "client", 16, MUTED, anchor="mm")
    box(d, SERVER, fill=PANEL, outline=STEEL)
    text(d, (790, 158), "PLC", 21, bold=True, anchor="mm")
    text(d, (790, 184), "server · port 502 (5020 here)", 15, MUTED, anchor="mm")

    d.line((L, WIRE_Y, R, WIRE_Y), fill=LINE, width=4)
    text(d, (480, WIRE_Y + 22), "TCP connection", 15, MUTED, anchor="mm")

    value = 121 if f >= 200 else 120
    client_view = "count = ?"
    if f >= 120:
        client_view = "count = 120"
    if f >= 250:
        client_view = "write confirmed"
    register_cell(d, (690, 230, 890, 282), "hr[0]", str(value), highlight=(70 <= f < 80) or (190 <= f < 205))
    text(d, (790, 306), "holding register 0", 14, MUTED, anchor="mm")
    text(d, (170, 256), client_view, 20, BLUE if f >= 120 else MUTED, bold=True, mono=True, anchor="mm")

    current = None
    for start, length, direction, label, raw, cap in STEPS:
        if start <= f < start + length + 10:
            current = (label, raw, cap)
        if start <= f < start + length:
            t = ease(phase(f, start, length))
            x = lerp(L, R, t) if direction > 0 else lerp(R, L, t)
            packet(d, (x, WIRE_Y - 34), label, fill=BLUE if direction > 0 else GREEN)

    d.rounded_rectangle((40, 372, 920, 462), radius=10, fill=PANEL, outline=LINE, width=2)
    text(d, (60, 392), "bytes on the wire (hex)", 15, MUTED)
    if current:
        text(d, (60, 428), current[1], 21, INK, mono=True, bold=True)
        caption(d, current[2])
    else:
        caption(d, "Two exchanges: read the bottle count, then write a new value.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(TOTAL)], OUT, ms=50)
