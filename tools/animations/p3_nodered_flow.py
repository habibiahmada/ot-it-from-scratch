"""Static diagram of the lab's Node-RED flow (lab/nodered/flows.json)."""

from anim import *

OUT = lesson_images("phase-3-data-flow/06-mqtt-and-node-red") / "node-red-lab-flow.png"

MQTT = (216, 191, 216)      # Node-RED's purple-ish MQTT node colour
FUNC = (253, 208, 162)      # function node colour
DEBUG = (135, 169, 128)     # debug node colour


def node(d, x, y, w, label, col, sub=None):
    d.rounded_rectangle((x, y, x + w, y + 48), radius=8, fill=col, outline=STEEL, width=2)
    d.rectangle((x + 2, y + 2, x + 30, y + 46), fill=mix(col, INK, 0.12))
    text(d, (x + 44, y + 24), label, 17, INK, bold=True, anchor="lm")
    if sub:
        text(d, (x + w / 2, y + 70), sub, 16, MUTED, mono=True, anchor="mm")
    return (x, y + 24), (x + w, y + 24)


def wire(d, a, b):
    mx = (a[0] + b[0]) / 2
    pts = []
    for i in range(21):
        t = i / 20
        # cubic bezier like Node-RED's wires
        x = (1 - t) ** 3 * a[0] + 3 * (1 - t) ** 2 * t * mx + 3 * (1 - t) * t ** 2 * mx + t ** 3 * b[0]
        y = (1 - t) ** 3 * a[1] + 3 * (1 - t) ** 2 * t * a[1] + 3 * (1 - t) * t ** 2 * b[1] + t ** 3 * b[1]
        pts.append((x, y))
    d.line(pts, fill=STEEL, width=3)


def main():
    img, d = new_frame()
    title(d, "The lab flow in Node-RED", "Three boxes and some wires replace a small alarm service")
    i1, o1 = node(d, 40, 150, 250, "mqtt in", MQTT, "plant1/+/filler/motor_temp")
    i2, o2 = node(d, 350, 150, 230, "over 46.0 °C?", FUNC, "function (JavaScript)")
    i3, o3 = node(d, 660, 110, 250, "mqtt out", MQTT, "plant1/line1/filler/alarm")
    i4, _ = node(d, 350, 300, 230, "temp in", DEBUG, "debug: every reading")
    i5, _ = node(d, 660, 300, 250, "alarm out", DEBUG, "debug: alarms only")
    wire(d, o1, i2)
    wire(d, o1, i4)
    wire(d, o2, i3)
    wire(d, o2, i5)
    text(d, (40, 420), "msg.payload in:  {\"value\": 46.2, \"ts\": \"...\"}", 17, INK, mono=True, anchor="lm")
    text(d, (40, 450), "msg.payload out: {\"alarm\": \"motor_hot\", \"value\": 46.2, \"limit\": 46, ...}", 17, INK, mono=True, anchor="lm")
    caption(d, "Below the limit the function returns null, so nothing travels past it.")
    save_png(img, OUT)


if __name__ == "__main__":
    main()
