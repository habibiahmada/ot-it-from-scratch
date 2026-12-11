"""Retained messages and the Last Will: a late dashboard still gets the
current state, and the broker announces 'offline' when the gateway dies."""

from anim import *

OUT = lesson_images("phase-3-data-flow/06-mqtt-and-node-red") / "retained-and-last-will.gif"

GW = (20, 150, 190, 250)
BR = (395, 130, 565, 230)
ST = (330, 262, 630, 420)      # broker's retained store
DB = (770, 150, 940, 250)
SEG = 48                       # frames per move
SCENES = 5
FR = SCENES * (SEG + 34)


def store_rows(scene):
    rows = []
    if scene >= 0:
        rows.append(["status", "online"])
    if scene >= 1:
        rows.append(["bottle_count", "124"])
    if scene >= 4:
        rows[0][1] = "offline"
    return rows


def draw(f):
    img, d = new_frame()
    title(d, "Retained messages and the Last Will",
          "The broker keeps the LAST retained message per topic and hands it to new subscribers")
    scene = min(f // (SEG + 34), SCENES - 1)
    t = ease(min(1.0, (f % (SEG + 34)) / SEG))
    done = (f % (SEG + 34)) >= SEG

    gw_dead = scene >= 4 or (scene == 3 and done)
    dash_on = scene >= 2
    box(d, GW, "Gateway", fill=RED_SOFT if gw_dead else PANEL, outline=RED if gw_dead else STEEL,
        sub="connection lost" if gw_dead else "publisher")
    box(d, BR, "Broker", fill=BLUE_SOFT, outline=BLUE)
    box(d, DB, "Dashboard", fill=PANEL if dash_on else GREY_SOFT, outline=STEEL if dash_on else LINE,
        sub="subscribed filler/#" if dash_on else "not running yet")

    # retained store
    d.rounded_rectangle(ST, radius=10, fill=PANEL, outline=BLUE, width=2)
    text(d, ((ST[0] + ST[2]) / 2, ST[1] + 22), "retained store", 17, BLUE, bold=True, anchor="mm")
    rows = store_rows(scene if done or scene in (2, 3) else scene - 1)
    for i, (k, v) in enumerate(rows):
        y = ST[1] + 52 + i * 44
        d.rounded_rectangle((ST[0] + 14, y, ST[2] - 14, y + 34), radius=6, fill=BLUE_SOFT, outline=LINE)
        text(d, (ST[0] + 26, y + 17), k, 17, INK, mono=True, anchor="lm")
        red = v == "offline"
        text(d, (ST[2] - 26, y + 17), v, 17, RED if red else INK, bold=True, mono=True, anchor="rm")

    gwR = (GW[2], 190)
    brL = (BR[0], 190)
    brR = (BR[2], 190)
    dbL = (DB[0], 190)
    arrow(d, gwR, brL, color=LINE)
    arrow(d, brR, dbL, color=LINE if not dash_on else BLUE_SOFT)

    def move(a, b, label, fill=BLUE, dy=0):
        p0 = (a[0] + 62, a[1] + dy)
        p1 = (b[0] - 62, b[1] + dy)
        packet(d, lerp_pt(p0, p1, t), label, fill=fill)

    if scene == 0:
        move(gwR, brL, "online")
        text(d, ((GW[2] + BR[0]) / 2, 140), "retain = 1", 16, BLUE, bold=True, anchor="mm")
        caption(d, "The gateway publishes status 'online' with the retain flag set. The broker stores it.")
    elif scene == 1:
        move(gwR, brL, "124")
        text(d, ((GW[2] + BR[0]) / 2, 140), "retain = 1", 16, BLUE, bold=True, anchor="mm")
        caption(d, "Each new retained bottle_count replaces the old one: one value per topic.")
    elif scene == 2:
        move(brR, dbL, "online", fill=GREEN, dy=-20)
        move(brR, dbL, "124", fill=GREEN, dy=24)
        text(d, ((BR[2] + DB[0]) / 2, 120), "sent with retain = 1", 16, GREEN, bold=True, anchor="mm")
        caption(d, "A dashboard starts later and subscribes. It gets the stored values at once.", GREEN)
    elif scene == 3:
        x = lerp(GW[2], BR[0], 0.5)
        d.line((x - 14, 176, x + 14, 204), fill=RED, width=6)
        d.line((x - 14, 204, x + 14, 176), fill=RED, width=6)
        caption(d, "The gateway's power fails. It cannot say goodbye...", RED)
    else:
        move(brR, dbL, "offline", fill=RED)
        text(d, ((BR[2] + DB[0]) / 2, 140), "the Last Will", 16, RED, bold=True, anchor="mm")
        caption(d, "...so the broker publishes the Will the gateway registered when it connected.", RED)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FR)], OUT, ms=60, hold_last=20)
