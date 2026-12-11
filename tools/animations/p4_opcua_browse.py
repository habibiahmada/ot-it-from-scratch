"""Browsing an OPC UA address space one Browse request at a time.

The tree on the left is what the client knows so far. Each step sends a
Browse request for one node; the server answers with its references.
The card on the right shows the attributes of the node just found.
Node names and NodeIds match lesson 10's lab/server.py.
"""

from anim import *

OUT = lesson_images("phase-4-scada-and-standards/10-opc-ua") / "opcua-browse.gif"

# (depth, label, nodeid, node class)
NODES = [
    (0, "Objects", "i=85", "Object"),
    (1, "Server", "i=2253", "Object"),
    (1, "Line1", "ns=2;s=Line1", "Object"),
    (2, "Filler", "ns=2;s=Line1.Filler", "Object"),
    (3, "BottleCount", "ns=2;s=Line1.Filler.BottleCount", "Variable"),
    (3, "MotorTemperature", "ns=2;s=Line1.Filler.MotorTemperature", "Variable"),
    (4, "EngineeringUnit", "ns=2;s=Line1.Filler.MotorTemperature.EngineeringUnit", "Variable"),
    (3, "ConveyorRunning", "ns=2;s=Line1.Filler.ConveyorRunning", "Variable"),
]
# each step: (browsed node index, nodes revealed after the reply, node shown on the card, caption)
STEPS = [
    (0, [1, 2], 2, "Browse(Objects): Organizes refs to Server and Line1 (2 standard nodes hidden)."),
    (2, [3], 3, "Browse(Line1): one HasComponent reference, to Filler."),
    (3, [4, 5, 7], 5, "Browse(Filler): three Variables. No register map needed to find them."),
    (5, [6], 6, "Browse(MotorTemperature): a HasProperty reference to its unit, degC."),
]
STEP = 34
FRAMES = STEP * len(STEPS) + 30

CARDS = {
    2: [("NodeClass", "Object"), ("BrowseName", "2:Line1"), ("DisplayName", "Line1")],
    3: [("NodeClass", "Object"), ("BrowseName", "2:Filler"), ("References", "3 variables")],
    5: [("NodeClass", "Variable"), ("DataType", "Double"), ("Value", "45.2"),
        ("AccessLevel", "CurrentRead"), ("Status", "Good")],
    6: [("NodeClass", "Variable (Property)"), ("DataType", "String"), ("Value", "\"degC\"")],
}


def icon(d, x, y, cls):
    if cls == "Object":
        d.rounded_rectangle((x, y - 8, x + 18, y + 8), radius=3, fill=AMBER_SOFT, outline=AMBER, width=2)
    else:
        d.ellipse((x + 1, y - 8, x + 17, y + 8), fill=BLUE_SOFT, outline=BLUE, width=2)


def draw(f: int):
    img, d = new_frame()
    title(d, "Browsing the address space", "The client discovers the tree by asking the server, one node at a time")
    s = min(len(STEPS) - 1, f // STEP)
    k = f % STEP if f < STEP * len(STEPS) else STEP
    done = f >= STEP * len(STEPS)

    visible = {0}
    for i in range(s):
        visible.update(STEPS[i][1])
    if k >= 24 or done:
        visible.update(STEPS[s][1])
    browsed = STEPS[s][0]
    newest = set(STEPS[s][1]) if (k >= 24 or done) else set()

    # tree panel
    box(d, (32, 96, 500, 470), fill=PANEL, outline=LINE)
    text(d, (52, 120), "Client view", 16, MUTED, bold=True, anchor="lm")
    y = 150
    for i, (depth, label, nid, cls) in enumerate(NODES):
        if i not in visible:
            continue
        x = 52 + depth * 30
        if i == browsed and not done:
            d.rounded_rectangle((x - 8, y - 13, 488, y + 30), radius=6, fill=BLUE_SOFT)
        elif i in newest:
            d.rounded_rectangle((x - 8, y - 13, 488, y + 30), radius=6, fill=GREEN_SOFT)
        if depth:
            d.line((x - 18, y - 22, x - 18, y), fill=LINE, width=2)
            d.line((x - 18, y, x - 4, y), fill=LINE, width=2)
        icon(d, x, y, cls)
        text(d, (x + 26, y), label, 17, INK, bold=True, anchor="lm")
        text(d, (x + 26, y + 20), nid if len(nid) < 34 else "…" + nid[-31:], 15, MUTED, mono=True, anchor="lm")
        y += 42

    # wire with request and reply
    box(d, (530, 96, 630, 150), "Client", fill=PANEL, outline=STEEL, size=17)
    box(d, (830, 96, 930, 150), "Server", fill=PANEL, outline=STEEL, size=17)
    d.line((632, 123, 828, 123), fill=LINE, width=3)
    if not done and k < 12:
        packet(d, lerp_pt((660, 123), (800, 123), ease(phase(k, 0, 12))), "Browse", size=15)
    elif not done and 12 <= k < 24:
        n = len(STEPS[s][1])
        packet(d, lerp_pt((800, 123), (660, 123), ease(phase(k, 12, 12))), f"{n} ref{'s' if n > 1 else ''}",
               fill=GREEN, size=15)
    target = NODES[browsed]
    text(d, (730, 166), f"Browse {target[2] if len(target[2]) < 26 else '…' + target[2][-24:]}", 15,
         MUTED, mono=True, anchor="mm")

    # attribute card
    card = STEPS[s][2] if (k >= 24 or done) else (STEPS[s - 1][2] if s > 0 else None)
    box(d, (530, 190, 930, 470), fill=PANEL, outline=LINE)
    text(d, (550, 214), "Attributes", 16, MUTED, bold=True, anchor="lm")
    if card is not None:
        text(d, (550, 246), NODES[card][1], 19, INK, bold=True, anchor="lm")
        for j, (kname, val) in enumerate(CARDS[card]):
            yy = 288 + j * 34
            text(d, (550, yy), kname, 16, MUTED, anchor="lm")
            text(d, (910, yy), val, 16, INK, bold=True, mono=True, anchor="rm")
            d.line((550, yy + 17, 910, yy + 17), fill=GREY_SOFT, width=1)

    if done:
        caption(d, "Every node has a NodeId, a NodeClass and attributes. The tree documents itself.", GREEN)
    else:
        caption(d, STEPS[s][3], BLUE if k < 24 else GREEN)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=100)
