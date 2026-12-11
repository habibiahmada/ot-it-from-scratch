"""Training loop: validation accuracy rises and loss falls, epoch by epoch.

The numbers are the real results.csv of the lesson 15 lab run
(yolo26n-cls.pt, 400 training images, 100 validation images, imgsz=64,
10 epochs on CPU, Ultralytics 8.4.233).
"""

from anim import *

OUT = lesson_images("phase-5-ai-on-plant-data/15-computer-vision-qc") / "training-accuracy.gif"

# epoch: (train loss, val top-1 accuracy, val loss) from runs/classify/caps/results.csv
EPOCHS = [
    (0.744, 0.60, 0.520), (0.536, 0.81, 0.298), (0.418, 0.92, 0.151), (0.411, 0.95, 0.116),
    (0.395, 0.91, 0.237), (0.280, 0.96, 0.138), (0.264, 0.97, 0.100), (0.229, 0.98, 0.038),
    (0.198, 0.98, 0.036), (0.198, 0.99, 0.036),
]
STEP = 14                           # frames per epoch
FRAMES = STEP * len(EPOCHS)

CX0, CX1, CY0, CY1 = 90, 600, 110, 430   # chart area


def px(epoch_f, value, vmax=1.0):
    x = lerp(CX0, CX1, (epoch_f - 1) / (len(EPOCHS) - 1))
    y = lerp(CY1, CY0, value / vmax)
    return x, y


def series(d, idx, progress, color, width=4):
    pts = [px(e + 1, EPOCHS[e][idx]) for e in range(len(EPOCHS))]
    whole = int(progress)
    for i in range(min(whole, len(pts) - 1)):
        d.line([pts[i], pts[i + 1]], fill=color, width=width)
    if whole < len(pts) - 1:
        a, b = pts[whole], pts[whole + 1]
        d.line([a, lerp_pt(a, b, progress - whole)], fill=color, width=width)
    for i in range(min(whole + 1, len(pts))):
        x, y = pts[i]
        d.ellipse((x - 5, y - 5, x + 5, y + 5), fill=color)


def draw(f):
    img, d = new_frame()
    title(d, "Training: the model gets better every epoch",
          "Real numbers from the lab run: yolo26n-cls fine-tuned on 400 cap pictures (CPU)")
    # axes and grid
    for v in (0, 0.25, 0.5, 0.75, 1.0):
        _, y = px(1, v)
        d.line((CX0, y, CX1, y), fill=LINE, width=1)
        text(d, (CX0 - 10, y), f"{v:.2f}", 15, MUTED, mono=True, anchor="rm")
    for e in range(1, len(EPOCHS) + 1):
        x, _ = px(e, 0)
        text(d, (x, CY1 + 16), str(e), 15, MUTED, anchor="mm")
    text(d, ((CX0 + CX1) / 2, CY1 + 40), "epoch", 16, MUTED, anchor="mm")

    progress = min(f / STEP, len(EPOCHS) - 1)
    series(d, 0, progress, BLUE)
    series(d, 2, progress, AMBER)
    series(d, 1, progress, GREEN)

    e = min(int(progress + 1e-6), len(EPOCHS) - 1)
    tl, acc, vl = EPOCHS[e]

    # legend and live values
    box(d, (636, 110, 936, 430), fill=PANEL, outline=LINE)
    text(d, (656, 130), f"epoch {e + 1} of {len(EPOCHS)}", 22, bold=True)
    rows = [("val accuracy", f"{acc:.2f}", GREEN), ("train loss", f"{tl:.3f}", BLUE),
            ("val loss", f"{vl:.3f}", AMBER)]
    for i, (name, val, col) in enumerate(rows):
        y = 186 + i * 44
        d.rounded_rectangle((656, y - 8, 672, y + 8), radius=3, fill=col)
        text(d, (684, y), name, 17, anchor="lm")
        text(d, (916, y), val, 19, INK, bold=True, mono=True, anchor="rm")
    d.line((656, 318, 916, 318), fill=LINE, width=2)
    text(d, (656, 340), "one epoch = every training", 15, MUTED)
    text(d, (656, 362), "picture seen once (13 batches", 15, MUTED)
    text(d, (656, 384), "of 32 images)", 15, MUTED)

    if e == 4:
        caption(d, "Epoch 5 dips to 0.91: normal noise with only 100 validation pictures.", AMBER)
    elif e == len(EPOCHS) - 1:
        caption(d, "After 10 epochs (about 20 s on a laptop CPU): 0.99 on validation, 0.98 on test.", GREEN)
    elif e == 0:
        caption(d, "Epoch 1: the new 2-class head starts almost at a coin flip (0.60).")
    else:
        caption(d, "Each epoch the weights move a little to make the loss smaller.")
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES + 1)], OUT, ms=80, hold_last=30)
