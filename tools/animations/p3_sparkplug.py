"""Static diagram: anatomy of a Sparkplug B topic and an edge node's session."""

from anim import *

OUT = lesson_images("phase-3-data-flow/06-mqtt-and-node-red") / "sparkplug-topic.png"

PARTS = [
    ("spBv1.0", "namespace", "fixed value"),
    ("bottling", "group_id", "line or cell"),
    ("DDATA", "message_type", "type of message"),
    ("gateway-01", "edge_node_id", "gateway or PLC"),
    ("filler", "device_id", "machine behind it"),
]

LIFE = [
    ("CONNECT", "Will=NDEATH", STEEL),
    ("NBIRTH", "node metrics", GREEN),
    ("DBIRTH", "filler metrics", GREEN),
    ("DDATA", "changes only", BLUE),
    ("DDATA", "changes only", BLUE),
    ("NDEATH", "from broker", RED),
]


def main():
    img, d = new_frame()
    title(d, "Sparkplug B: a fixed topic layout and a session story",
          "namespace/group_id/message_type/edge_node_id/[device_id]")

    # topic anatomy
    f = font(24, True, True)
    x = 40
    y = 128
    for i, (val, name, note) in enumerate(PARTS):
        w = max(d.textlength(val, font=f) + 28, 150)
        col = [STEEL, BLUE, AMBER, GREEN, BLUE][i]
        d.rounded_rectangle((x, y, x + w, y + 46), radius=8, fill=PANEL, outline=col, width=3)
        text(d, (x + w / 2, y + 23), val, 24, col, bold=True, mono=True, anchor="mm")
        text(d, (x + w / 2, y + 70), name, 16, INK, bold=True, anchor="mm")
        text(d, (x + w / 2, y + 92), note, 16, MUTED, anchor="mm")
        x += w
        if i < len(PARTS) - 1:
            text(d, (x + 12, y + 23), "/", 26, MUTED, bold=True, mono=True, anchor="mm")
            x += 24

    # lifecycle
    text(d, (40, 282), "One edge node session, left to right:", 18, INK, bold=True, anchor="lm")
    x0, step = 24, 146
    for i, (name, sub, col) in enumerate(LIFE):
        bx = x0 + i * step + (36 if i == 5 else 0)
        box(d, (bx, 306, bx + 130, 382), name, fill=PANEL, outline=col, color=col, size=19, sub=sub)
        if i < 4:
            arrow(d, (bx + 130, 344), (bx + step, 344), color=MUTED, width=2, head=9)
    # connection lost marker between DDATA and NDEATH
    lx = x0 + 4 * step + 130 + 26
    d.line((lx - 12, 330, lx + 12, 358), fill=RED, width=5)
    d.line((lx - 12, 358, lx + 12, 330), fill=RED, width=5)
    text(d, (lx, 398), "link lost", 16, RED, bold=True, anchor="mm")

    text(d, (40, 430), "Data messages (NBIRTH, DBIRTH, NDATA, DDATA) use QoS 0, retain false.", 17, MUTED, anchor="lm")
    text(d, (40, 456), "Payloads are Protocol Buffers with a seq number 0-255, so a gap shows a lost message.", 17, MUTED, anchor="lm")
    caption(d, "The birth message lists every metric; afterwards only changes are sent.")
    save_png(img, OUT)


if __name__ == "__main__":
    main()
