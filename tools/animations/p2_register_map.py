"""OpenPLC's default mapping from IEC located variables to Modbus (static)."""

from anim import *

OUT = lesson_images("phase-2-plc/04-plc-to-software") / "openplc-register-map.png"

ROWS = [
    # IEC, meaning, Modbus area, address rule, bottle-line example, colour
    ("%IX0.0 .. ", "digital inputs", "discrete inputs", "8 x byte + bit", "bottle_sensor: DI 0", GREEN),
    ("%QX0.0 .. ", "digital outputs", "coils", "8 x byte + bit", "conveyor_run: coil 0", GREEN),
    ("%IW0 .. ", "analog inputs", "input registers", "0 + n", "motor_temp_x10: IR 0", BLUE),
    ("%QW0 .. ", "analog outputs", "holding registers", "0 + n", "bottle_count: HR 0", BLUE),
    ("%MW0 .. ", "16-bit memory", "holding registers", "1024 + n", "boxes_filled: HR 1024", AMBER),
    ("%MD0 .. ", "32-bit memory", "holding registers", "2048 + 2n", "%MD0 = HR 2048-2049", AMBER),
    ("%ML0 .. ", "64-bit memory", "holding registers", "4096 + 4n", "%ML0 = HR 4096-4099", AMBER),
]


def draw():
    img, d = new_frame()
    title(d, "The OpenPLC register map (defaults)", "Each IEC address in the program has a fixed Modbus address")
    cols = [(32, "IEC address"), (176, "what it is"), (330, "Modbus area"), (510, "Modbus address"), (690, "bottle line")]
    for x, h in cols:
        text(d, (x, 104), h, 16, MUTED, bold=True, anchor="lm")
    d.line((24, 120, 936, 120), fill=LINE, width=2)
    for k, (iec, what, area, rule, ex, col) in enumerate(ROWS):
        y = 146 + k * 46
        d.rounded_rectangle((24, y - 20, 936, y + 20), radius=8, fill=PANEL, outline=LINE, width=1)
        d.rectangle((24, y - 20, 30, y + 20), fill=col)
        text(d, (40, y), iec, 17, INK, bold=True, mono=True, anchor="lm")
        text(d, (176, y), what, 16, INK, anchor="lm")
        text(d, (330, y), area, 16, col, bold=True, anchor="lm")
        text(d, (510, y), rule, 15, INK, mono=True, anchor="lm")
        text(d, (690, y), ex, 15, MUTED, mono=True, anchor="lm")
    caption(d, "Addresses start at 0. %IX5.3 is discrete input 5 x 8 + 3 = 43.")
    return img


if __name__ == "__main__":
    save_png(draw(), OUT)
