"""A Modbus RTU request and reply on a serial line, e.g. laptop <-> Outseal PLC.

The bytes are real: read 1 holding register at address 0 from device 1,
and the reply carrying the value 120. The CRC is computed below.
"""

from anim import *

OUT = lesson_images("phase-2-plc/05-real-hardware-optional") / "modbus-rtu-serial.gif"


def crc16(data: bytes) -> bytes:
    crc = 0xFFFF
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ 0xA001 if crc & 1 else crc >> 1
    return bytes([crc & 0xFF, crc >> 8])        # low byte first on the wire


REQ = bytes([0x01, 0x03, 0x00, 0x00, 0x00, 0x01])
REQ += crc16(REQ)
RSP = bytes([0x01, 0x03, 0x02, 0x00, 0x78])
RSP += crc16(RSP)

REQ_LABELS = ["id", "fc", "addr", "addr", "qty", "qty", "crc", "crc"]
RSP_LABELS = ["id", "fc", "bytes", "val", "val", "crc", "crc"]

FRAMES = 150
LX, RX, WY = 250, 700, 250


def hexbytes(d, x, y, data, labels, upto, color):
    for k, (b, lab) in enumerate(zip(data, labels)):
        bx = x + k * 54
        on = k < upto
        d.rounded_rectangle((bx, y, bx + 48, y + 36), radius=6, fill=color if on else PANEL,
                            outline=color if on else LINE, width=2)
        text(d, (bx + 24, y + 18), f"{b:02X}", 17, (255, 255, 255) if on else MUTED, bold=True, mono=True, anchor="mm")
        text(d, (bx + 24, y + 50), lab, 13, MUTED, anchor="mm")


def draw(f):
    img, d = new_frame()
    title(d, "Modbus RTU: one question, one answer, on a serial line",
          "Same data model as Modbus TCP, but bytes on RS-485 or USB serial")

    box(d, (30, 200, 250, 300), "Go backend", sub="rtu:///dev/ttyUSB0", fill=BLUE_SOFT, outline=BLUE)
    box(d, (700, 200, 930, 300), "Outseal PLC", sub="device id 1", fill=PANEL, outline=STEEL)
    d.line((LX, WY, RX, WY), fill=STEEL, width=4)
    text(d, ((LX + RX) / 2, WY + 22), "serial link, e.g. 9600 baud", 15, MUTED, anchor="mm")

    req_end, gap_end, rsp_end = 60, 75, 135
    if f < req_end:
        p = f / req_end
        n = min(len(REQ), int(p * (len(REQ) + 1)))
        x = lerp(LX + 30, RX - 30, p)
        packet(d, (x, WY - 26), "request", fill=BLUE, size=15)
        hexbytes(d, 50, 110, REQ, REQ_LABELS, n, BLUE)
        hexbytes(d, 50, 370, RSP, RSP_LABELS, 0, GREEN)
        caption(d, "Master asks: device 1, function 03, start at register 0, read 1 register.", BLUE)
    elif f < gap_end:
        hexbytes(d, 50, 110, REQ, REQ_LABELS, len(REQ), BLUE)
        hexbytes(d, 50, 370, RSP, RSP_LABELS, 0, GREEN)
        caption(d, "Device 1 checks the CRC, then looks up its register. Everyone else stays silent.")
    else:
        p = min(1.0, (f - gap_end) / (rsp_end - gap_end))
        n = min(len(RSP), int(p * (len(RSP) + 1)))
        x = lerp(RX - 30, LX + 30, p)
        if f < rsp_end:
            packet(d, (x, WY - 26), "reply", fill=GREEN, size=15)
        hexbytes(d, 50, 110, REQ, REQ_LABELS, len(REQ), BLUE)
        hexbytes(d, 50, 370, RSP, RSP_LABELS, n, GREEN)
        if f >= rsp_end:
            text(d, (520, 388), "0x0078 = 120 bottles", 18, GREEN, bold=True, anchor="lm")
        caption(d, "Reply: 2 data bytes, 00 78 = 120. Only then may the master ask again.", GREEN)
    text(d, (50, 96), "request bytes", 15, BLUE, bold=True, anchor="lm")
    text(d, (50, 356), "reply bytes", 15, GREEN, bold=True, anchor="lm")
    return img


if __name__ == "__main__":
    print("request", REQ.hex(" "), "| reply", RSP.hex(" "))
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=60, hold_last=20)
