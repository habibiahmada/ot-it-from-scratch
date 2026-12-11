"""Go backend writes coil 0 over Wi-Fi; the ESP32 drives a relay that switches a lamp."""

from anim import *

OUT = lesson_images("phase-2-plc/05-real-hardware-optional") / "esp32-relay-modbus.gif"

# phases (frame ranges)
P_IDLE, P_SEND_ON, P_GPIO_ON, P_HOLD_ON, P_SEND_OFF, P_GPIO_OFF, P_END = 0, 16, 40, 52, 84, 108, 120
FRAMES = 140


def relay(d, x, y, on):
    """A relay drawn as a coil plus a switch contact."""
    d.rounded_rectangle((x, y, x + 170, y + 170), radius=10, fill=(191, 219, 254), outline=STEEL, width=2)
    text(d, (x + 85, y + 18), "relay module", 15, INK, bold=True, anchor="mm")
    # coil
    for k in range(4):
        d.arc((x + 22, y + 44 + k * 18, x + 52, y + 62 + k * 18), 270, 90, fill=GREEN if on else STEEL, width=3)
    text(d, (x + 37, y + 132), "coil", 14, MUTED, anchor="mm")
    # contact
    cx = x + 110
    d.ellipse((cx - 5, y + 60, cx + 5, y + 70), fill=INK)
    d.ellipse((cx + 35, y + 60, cx + 45, y + 70), fill=INK)
    d.ellipse((cx - 5, y + 120, cx + 5, y + 130), fill=INK)
    if on:
        d.line((cx, y + 125, cx + 40, y + 65), fill=GREEN, width=5)   # NO contact closed
    else:
        d.line((cx, y + 125, cx, y + 65), fill=STEEL, width=5)        # resting on NC
    text(d, (cx, y + 52), "NC", 13, MUTED, anchor="mm")
    text(d, (cx + 40, y + 52), "NO", 13, MUTED, anchor="mm")
    text(d, (cx, y + 146), "COM", 13, MUTED, anchor="mm")


def draw(f):
    img, d = new_frame()
    title(d, "ESP32 + relay as a tiny Modbus device", "Your Go code writes coil 0; a real contact closes")

    sending_on = P_SEND_ON <= f < P_GPIO_ON
    sending_off = P_SEND_OFF <= f < P_GPIO_OFF
    gpio = P_GPIO_ON <= f < P_GPIO_OFF
    coil0 = P_GPIO_ON - 4 <= f < P_GPIO_OFF - 4

    # laptop
    box(d, (30, 140, 230, 260), "Go backend", sub="laptop", fill=BLUE_SOFT, outline=BLUE)
    # wifi path
    d.line((230, 200, 380, 200), fill=BLUE_SOFT, width=6)
    text(d, (305, 228), "Wi-Fi", 14, BLUE, bold=True, anchor="mm")
    text(d, (305, 248), "Modbus TCP 502", 14, BLUE, anchor="mm")
    if sending_on or sending_off:
        start = P_SEND_ON if sending_on else P_SEND_OFF
        p = ease((f - start) / (P_GPIO_ON - P_SEND_ON - 4))
        packet(d, (lerp(250, 360, p), 172), "coil 0 = 1" if sending_on else "coil 0 = 0",
               fill=BLUE, size=14)

    # ESP32 board
    d.rounded_rectangle((380, 130, 560, 280), radius=10, fill=(30, 41, 59), outline=INK, width=2)
    d.rounded_rectangle((405, 150, 495, 220), radius=6, fill=GREY, outline=STEEL, width=2)
    text(d, (450, 185), "ESP32", 16, (255, 255, 255), bold=True, anchor="mm")
    text(d, (470, 246), "coil 0", 14, (226, 232, 240), mono=True, anchor="mm")
    led(d, (530, 246), coil0, r=7)
    text(d, (470, 266), "GPIO 26", 13, (226, 232, 240), mono=True, anchor="mm")

    # signal wire to relay
    d.line((560, 200, 620, 200), fill=GREEN if gpio else GREY, width=4)
    text(d, (590, 182), "3.3 V" if gpio else "0 V", 14, GREEN if gpio else MUTED, bold=True, anchor="mm")
    relay(d, 620, 120, gpio)

    # load circuit
    d.line((730, 300, 730, 360, 860, 360), fill=AMBER if gpio else GREY, width=4)
    d.line((770, 120, 770, 90, 900, 90, 900, 330), fill=AMBER if gpio else GREY, width=4)
    lx, ly = 860, 360
    if gpio:
        d.ellipse((lx - 2, ly - 34, lx + 82, ly + 34), fill=AMBER_SOFT)
    d.ellipse((lx + 14, ly - 20, lx + 54, ly + 20), fill=(253, 224, 71) if gpio else PANEL, outline=INK, width=3)
    d.line((900, 330, 900, 340), fill=AMBER if gpio else GREY, width=4)
    text(d, (lx + 34, ly + 46), "12 V lamp", 15, INK, anchor="mm")
    text(d, (820, 74), "separate 12 V supply", 14, MUTED, anchor="mm")

    if f < P_SEND_ON:
        caption(d, "Idle: coil 0 is 0, the GPIO pin is LOW, the relay rests on NC, the lamp is off.")
    elif sending_on:
        caption(d, "The backend sends Write Single Coil (function 05): coil 0 = ON.", BLUE)
    elif P_GPIO_ON <= f < P_SEND_OFF:
        caption(d, "The ESP32 copies coil 0 to GPIO 26. The relay clicks, COM moves to NO.", GREEN)
    elif sending_off:
        caption(d, "The backend writes coil 0 = OFF.", BLUE)
    else:
        caption(d, "GPIO 26 goes LOW, the relay releases, and the lamp goes out.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=70)
