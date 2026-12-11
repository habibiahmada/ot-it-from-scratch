"""OPC UA connection with SignAndEncrypt, simplified into a sequence diagram.

HEL/ACK open the TCP-level connection, OPN opens the secure channel (the two
nonces are exchanged and both sides derive the same symmetric keys), then
CreateSession and ActivateSession run as encrypted MSG messages, and only
then does the client read data.
"""

from anim import *

OUT = lesson_images("phase-4-scada-and-standards/10-opc-ua") / "secure-channel-handshake.gif"

CX, SX = 130, 830
# (direction, label, note, colour, phase)
MSGS = [
    (1, "HEL", "hello: endpoint URL, buffer sizes", MUTED, "plain"),
    (-1, "ACK", "acknowledge: buffer sizes", MUTED, "plain"),
    (1, "OPN  OpenSecureChannel", "client certificate + client nonce", AMBER, "asym"),
    (-1, "OPN  response", "server nonce, channel id, token", AMBER, "asym"),
    (1, "MSG  CreateSession", "client nonce + certificate", GREEN, "sym"),
    (-1, "MSG  CreateSession response", "server nonce, signature, endpoints", GREEN, "sym"),
    (1, "MSG  ActivateSession", "client signature + user token", GREEN, "sym"),
    (-1, "MSG  ActivateSession response", "session ready", GREEN, "sym"),
    (1, "MSG  Read  BottleCount", "", BLUE, "sym"),
    (-1, "MSG  Read response  122", "", BLUE, "sym"),
]
CAPS = [
    "HEL/ACK: agree on message sizes. Nothing secret yet.",
    "HEL/ACK: agree on message sizes. Nothing secret yet.",
    "OPN is signed with the client key and encrypted with the server's public key.",
    "Both nonces exchanged: each side derives the same symmetric keys.",
    "From now on every MSG is signed and encrypted with those keys.",
    "The server proves it owns its certificate by signing the client nonce.",
    "ActivateSession carries the user: anonymous, username/password or a certificate.",
    "The session is active and bound to this secure channel.",
    "A normal Read, protected like everything after OPN.",
    "A normal Read, protected like everything after OPN.",
]
STEP = 18
FRAMES = STEP * len(MSGS) + 30
Y0, DY = 140, 33


def lock(d, x, y, color):
    d.arc((x - 7, y - 16, x + 7, y - 2), 180, 360, fill=color, width=3)
    d.rounded_rectangle((x - 10, y - 8, x + 10, y + 8), radius=3, fill=color)


def draw(f: int):
    img, d = new_frame()
    title(d, "Opening a secure OPC UA connection", "Security mode SignAndEncrypt, policy Basic256Sha256 (simplified)")
    s = min(len(MSGS) - 1, f // STEP)
    k = f % STEP if f < STEP * len(MSGS) else STEP
    for x, name in ((CX, "Client"), (SX, "Server")):
        box(d, (x - 70, 92, x + 70, 124), name, fill=PANEL, outline=STEEL, size=17)
        d.line((x, 126, x, 476), fill=LINE, width=2)
    keys = s >= 4 or (s == 3 and k >= 14)
    if keys:
        lock(d, CX - 44, 278, GREEN)
        lock(d, SX + 44, 278, GREEN)
        text(d, (CX - 44, 296), "keys", 15, GREEN, bold=True, anchor="mt")
        text(d, (SX + 44, 296), "keys", 15, GREEN, bold=True, anchor="mt")
    for i, (dr, label, note, col, ph) in enumerate(MSGS):
        if i > s:
            break
        y = Y0 + i * DY + (10 if i >= 4 else 0)
        a, b = (CX + 4, y), (SX - 4, y)
        if dr < 0:
            a, b = (SX - 4, y), (CX + 4, y)
        t = 1.0 if i < s else ease(phase(k, 0, 10))
        end = lerp_pt(a, b, t)
        if t > 0.02:
            arrow(d, a, end, color=col, width=3, head=10 if t > 0.5 else 6)
        if t >= 1.0:
            txt = label + (f"   ({note})" if note else "")
            text(d, ((CX + SX) / 2, y - 3), txt, 15, INK if i == s else MUTED, bold=(i == s), anchor="mb")
    if s >= 4 or (s == 3 and k >= 14):
        d.line((CX + 4, Y0 + 4 * DY - 9, SX - 4, Y0 + 4 * DY - 9), fill=GREEN_SOFT, width=2)
    done = f >= STEP * len(MSGS)
    if done:
        caption(d, "With security policy None the same messages flow, but nothing is signed or encrypted.", GREEN)
    else:
        caption(d, CAPS[s], {"plain": INK, "asym": AMBER, "sym": GREEN}[MSGS[s][4]] if MSGS[s][3] != BLUE else BLUE)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=110)
