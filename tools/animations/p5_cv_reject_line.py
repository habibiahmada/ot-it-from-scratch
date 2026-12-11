"""Camera classifies each bottle OK or NG; NG bottles are pushed off and counted.

Top view of the conveyor on the left, the camera's side-view picture on the
right. The camera pictures are real test images from lesson 15's dataset and
the labels and confidences are the real outputs of the model trained in that
lesson's lab (yolo26n-cls fine-tuned for 10 epochs, see inspect_line.py).
"""

from anim import *

LESSON = "phase-5-ai-on-plant-data/15-computer-vision-qc"
OUT = lesson_images(LESSON) / "camera-reject-line.gif"
TEST = REPO / LESSON / "lab" / "dataset" / "test"

# (image, model label, confidence, verdict) -- real predictions, threshold 0.80
SEQ = [
    ("ok/ok_ok_000.png", "ok", 0.999, "PASS"),
    ("ng/ng_tilted_000.png", "ng", 1.000, "REJECT"),
    ("ok/ok_ok_001.png", "ok", 0.995, "PASS"),
    ("ng/ng_missing_002.png", "ng", 1.000, "REJECT"),
    ("ok/ok_ok_011.png", "ok", 0.587, "REJECT"),   # OK but unsure -> fail-safe reject
    ("ng/ng_high_001.png", "ng", 1.000, "REJECT"),
]
KIND = ["ok", "tilted", "ok", "missing", "ok", "high"]
THUMBS = [Image.open(TEST / p).convert("RGB").resize((150, 150)) for p, *_ in SEQ]

SPACING, SPEED = 30, 5            # a new bottle every 30 frames, 5 px per frame
X0, BELT_Y0, BELT_Y1 = 30, 176, 248
CAM_X, PUSH_X = 170, 430
T_CAM = (CAM_X - X0) // SPEED     # 28 frames after entering, the bottle is under the camera
T_PUSH = (PUSH_X - X0) // SPEED   # 80
PUSH_LEN = 14
FRAMES = SPACING * len(SEQ)       # 180: after six bottles the picture repeats exactly
BASE_T = FRAMES                   # start with the belt already full


def bottle_top(d, x, y, kind):
    d.ellipse((x - 20, y - 20, x + 20, y + 20), fill=(186, 230, 253), outline=STEEL, width=2)
    if kind == "missing":
        d.ellipse((x - 8, y - 8, x + 8, y + 8), fill=(147, 197, 253), outline=STEEL, width=2)
    elif kind == "tilted":
        d.ellipse((x - 6, y - 17, x + 18, y + 7), fill=RED, outline=(120, 20, 20), width=2)
    else:
        d.ellipse((x - 12, y - 12, x + 12, y + 12), fill=RED, outline=(120, 20, 20), width=2)


def plate_top(p):
    """Top edge of the pusher plate: 160 at rest, 287 fully out (bottle in the bin)."""
    return 160 + 127 * p


def state(t):
    """Positions of every bottle on screen and the counters at time t."""
    bottles, rejects, good, last_seen, coil = [], 0, 0, None, False
    for n in range(0, t // SPACING + 1):
        age = t - n * SPACING
        k = n % len(SEQ)
        verdict = SEQ[k][3]
        if age >= T_CAM:
            last_seen = (n, k)
        if verdict == "REJECT":
            if T_CAM <= age < T_PUSH + PUSH_LEN:
                coil = True
            if age >= T_PUSH + PUSH_LEN:
                rejects += 1
                continue
            if age >= T_PUSH:
                p = ease((age - T_PUSH) / PUSH_LEN)
                bottles.append((PUSH_X, max(212, plate_top(p) + 30), k, p))
                continue
        else:
            if X0 + age * SPEED > 640:
                good += 1
                continue
        bottles.append((X0 + age * SPEED, 212, k, 0.0))
    return bottles, rejects, good, last_seen, coil


def draw(f):
    t = BASE_T + f
    img, d = new_frame()
    title(d, "Camera inspection → reject pusher → PLC counters",
          "Top view of the conveyor; the camera picture on the right is what the model sees")
    bottles, rejects, good, last_seen, coil = state(t)
    _, rej0, good0, _, _ = state(BASE_T)

    # reject bin below the belt, under the pusher
    d.rounded_rectangle((PUSH_X - 46, 300, PUSH_X + 46, 372), radius=8, fill=RED_SOFT, outline=RED, width=2)
    text(d, (PUSH_X, 392), "reject bin", 16, RED, anchor="mm")

    # belt
    d.rectangle((X0 - 10, BELT_Y0, 640, BELT_Y1), fill=GREY_SOFT, outline=STEEL, width=2)
    off = (t * SPEED) % 40
    for x in range(X0 - 10 + off, 640, 40):
        d.line((x, BELT_Y0 + 2, x, BELT_Y1 - 2), fill=LINE, width=2)
    text(d, (620, 270), "to packing →", 16, MUTED, anchor="rm")

    # pusher above the belt; rod extends while an NG bottle is being pushed
    pushing = [p for (_, _, _, p) in bottles if p > 0]
    top = plate_top(max(pushing) if pushing else 0)
    d.rounded_rectangle((PUSH_X - 26, 96, PUSH_X + 26, 150), radius=6, fill=STEEL)
    text(d, (PUSH_X + 34, 112), "reject pusher", 16, MUTED)
    d.rectangle((PUSH_X - 5, 150, PUSH_X + 5, top), fill=GREY)
    d.rectangle((PUSH_X - 24, top, PUSH_X + 24, top + 10), fill=STEEL)

    # camera above the belt
    flash = last_seen is not None and (t - last_seen[0] * SPACING) < T_CAM + 4
    d.rounded_rectangle((CAM_X - 30, 100, CAM_X + 30, 140), radius=6, fill=INK)
    d.ellipse((CAM_X - 10, 130, CAM_X + 10, 150), fill=AMBER if flash else STEEL)
    text(d, (CAM_X + 38, 112), "camera", 16, MUTED)
    if flash:
        d.polygon([(CAM_X - 8, 150), (CAM_X + 8, 150), (CAM_X + 34, BELT_Y0), (CAM_X - 34, BELT_Y0)],
                  fill=AMBER_SOFT)

    for x, y, k, _ in bottles:
        if -30 < x < 660:
            bottle_top(d, x, y, KIND[k])

    # right panel: last camera picture and the model's answer
    box(d, (660, 92, 940, 310), fill=PANEL, outline=LINE)
    text(d, (672, 106), "camera picture", 16, MUTED)
    if last_seen is not None:
        k = last_seen[1]
        _, label, conf, verdict = SEQ[k]
        img.paste(THUMBS[k], (676, 130))
        col = GREEN if verdict == "PASS" else RED
        text(d, (838, 140), "model says", 15, MUTED)
        text(d, (838, 162), label.upper(), 24, INK, bold=True)
        text(d, (838, 200), "confidence", 15, MUTED)
        text(d, (838, 222), f"{conf:.2f}", 22, INK, bold=True, mono=True)
        d.rounded_rectangle((836, 256, 930, 292), radius=8, fill=col)
        text(d, (883, 274), verdict, 18, (255, 255, 255), bold=True, anchor="mm")

    # PLC panel
    box(d, (660, 322, 940, 474), fill=PANEL, outline=STEEL)
    text(d, (672, 336), "PLC", 18, bold=True)
    text(d, (672, 372), "coil 1  reject request", 15, MUTED, anchor="lm")
    led(d, (918, 372), coil, color=RED)
    text(d, (672, 408), "holding reg 5  rejects", 15, MUTED, anchor="lm")
    register_cell(d, (852, 392, 930, 424), "", str(40 + rejects - rej0), highlight=False)
    text(d, (672, 446), "holding reg 6  good", 15, MUTED, anchor="lm")
    register_cell(d, (852, 430, 930, 462), "", str(1210 + good - good0))

    # caption follows the most recent event
    age_last = t - last_seen[0] * SPACING if last_seen else 0
    k = last_seen[1] if last_seen else 0
    any_push = bool(pushing)
    if any_push:
        caption(d, "Pusher fires as the NG bottle arrives; the PLC adds 1 to the reject counter.", RED)
    elif age_last < T_CAM + 18:
        _, label, conf, verdict = SEQ[k]
        if verdict == "PASS":
            caption(d, f"Model: OK with confidence {conf:.2f} → PASS, bottle goes on to packing.", GREEN)
        elif label == "ok":
            caption(d, f"Model says OK but only {conf:.2f} sure (< 0.80) → rejected to be safe.", AMBER)
        else:
            caption(d, f"Model: NG with confidence {conf:.2f} → coil 1 ON, reject this bottle.", RED)
    else:
        caption(d, "Bottles travel from the camera to the pusher while the PLC tracks them.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=50)
