"""Static diagram: the classify dataset folder layout, with real sample pictures.

Pictures come from lesson 15's lab/dataset (run lab/make_dataset.py first).
"""

from anim import *

LESSON = "phase-5-ai-on-plant-data/15-computer-vision-qc"
OUT = lesson_images(LESSON) / "dataset-layout.png"
DS = REPO / LESSON / "lab" / "dataset"

SAMPLES = {
    "ok": ["ok_ok_000.png", "ok_ok_005.png", "ok_ok_010.png", "ok_ok_017.png"],
    "ng": ["ng_tilted_000.png", "ng_high_001.png", "ng_missing_002.png", "ng_tilted_009.png"],
}
NG_LABEL = ["tilted", "too high", "missing", "tilted"]


def main():
    img, d = new_frame()
    title(d, "One folder per class, split into train / val / test",
          "Ultralytics reads the class names from the folder names: ok and ng")

    # folder tree on the left
    tree = [
        ("dataset/", 0, INK), ("train/", 1, INK), ("ok/   200 pictures", 2, GREEN),
        ("ng/   200 pictures", 2, RED), ("val/", 1, INK), ("ok/   50", 2, GREEN), ("ng/   50", 2, RED),
        ("test/", 1, INK), ("ok/   50", 2, GREEN), ("ng/   50", 2, RED),
    ]
    for i, (name, depth, col) in enumerate(tree):
        y = 118 + i * 34
        x = 44 + depth * 28
        if depth:
            d.line((x - 18, y - 22, x - 18, y), fill=LINE, width=2)
            d.line((x - 18, y, x - 6, y), fill=LINE, width=2)
        text(d, (x, y), name, 18, col, bold=depth < 2, mono=True, anchor="lm")

    # sample pictures on the right
    for row, cls in enumerate(("ok", "ng")):
        y0 = 104 + row * 200
        col = GREEN if cls == "ok" else RED
        text(d, (360, y0 + 6), f"train/{cls}/", 18, col, bold=True, mono=True, anchor="lm")
        for i, name in enumerate(SAMPLES[cls]):
            x0 = 360 + i * 146
            pic = Image.open(DS / "train" / cls / name).convert("RGB").resize((132, 132))
            img.paste(pic, (x0, y0 + 24))
            d.rectangle((x0 - 1, y0 + 23, x0 + 132, y0 + 156), outline=col, width=2)
            label = "cap on, straight" if cls == "ok" else NG_LABEL[i]
            text(d, (x0 + 66, y0 + 172), label, 15, MUTED, anchor="mm")

    caption(d, "Same product, different light, position and blur: the model must learn the cap, not the lighting.")
    save_png(img, OUT)


if __name__ == "__main__":
    main()
