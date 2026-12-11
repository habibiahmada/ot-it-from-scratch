"""Generate a small synthetic OK / NG bottle-cap dataset.

Each picture is what a side-mounted camera sees when a bottle stops in front of
it: the neck of the bottle and its cap, against the inspection-station
background. The classes are:

    ok  cap is on, straight and fully screwed down
    ng  cap is tilted, sitting too high (not screwed down) or missing

The variation (brightness, position, cap colour, noise, blur) imitates what
changes on a real line from shift to shift. Run:

    uv run --with pillow python make_dataset.py

and the folder layout Ultralytics expects for classification is written to
./dataset:

    dataset/
      train/ok/*.png  train/ng/*.png
      val/ok/*.png    val/ng/*.png
      test/ok/*.png   test/ng/*.png
"""

from __future__ import annotations

import random
import shutil
from collections import Counter
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

SIZE = 128
OUT = Path(__file__).parent / "dataset"
SPLITS = {"train": 200, "val": 50, "test": 50}  # images per class per split
NG_KINDS = ["tilted", "high", "missing"]


def draw_bottle(rng: random.Random, kind: str) -> Image.Image:
    # background: grey inspection booth with a slight gradient
    base = rng.randint(150, 200)
    img = Image.new("RGB", (SIZE, SIZE), (base, base, base + 5))
    d = ImageDraw.Draw(img)
    for y in range(SIZE):
        shade = int(base - 25 * y / SIZE)
        d.line((0, y, SIZE, y), fill=(shade, shade, shade + 5))

    cx = SIZE // 2 + rng.randint(-6, 6)       # bottle not perfectly centred
    top = 46 + rng.randint(-4, 4)             # neck top (where the cap sits)
    glass = (rng.randint(150, 185), rng.randint(205, 230), 245)

    # shoulder and neck of a clear bottle
    d.polygon([(cx - 14, top + 30), (cx - 34, top + 62), (cx - 34, SIZE),
               (cx + 34, SIZE), (cx + 34, top + 62), (cx + 14, top + 30)],
              fill=glass, outline=(70, 85, 105))
    d.rectangle((cx - 14, top, cx + 14, top + 31), fill=glass, outline=(70, 85, 105))
    d.line((cx - 16, top + 8, cx + 16, top + 8), fill=(70, 85, 105), width=2)  # thread ring

    if kind == "missing":
        return img

    # cap drawn on its own layer so it can be rotated around its hinge point
    cap_rgb = (rng.randint(195, 230), rng.randint(20, 50), rng.randint(20, 50))
    layer = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    lift = rng.randint(7, 12) if kind == "high" else 0
    y1 = top + 12 - lift
    ld.rounded_rectangle((cx - 18, y1 - 22, cx + 18, y1), radius=3, fill=cap_rgb,
                         outline=(90, 15, 15))
    for x in range(cx - 14, cx + 15, 5):       # ridges on the cap
        ld.line((x, y1 - 19, x, y1 - 3), fill=(150, 20, 20))

    if kind == "tilted":
        angle = rng.choice([-1, 1]) * rng.uniform(10, 28)
    else:
        angle = rng.uniform(-2.5, 2.5)         # camera or cap is never perfectly level
    layer = layer.rotate(angle, center=(cx, y1), resample=Image.BICUBIC)
    img.paste(layer, (0, 0), layer)
    return img


def augment(rng: random.Random, img: Image.Image) -> Image.Image:
    img = ImageEnhance.Brightness(img).enhance(rng.uniform(0.7, 1.3))
    img = ImageEnhance.Contrast(img).enhance(rng.uniform(0.8, 1.2))
    if rng.random() < 0.4:
        img = img.filter(ImageFilter.GaussianBlur(rng.uniform(0.3, 1.2)))  # motion / focus
    px = img.load()
    for _ in range(300):                       # sensor noise
        x, y = rng.randrange(SIZE), rng.randrange(SIZE)
        n = rng.randint(-30, 30)
        r, g, b = px[x, y]
        px[x, y] = (max(0, min(255, r + n)), max(0, min(255, g + n)), max(0, min(255, b + n)))
    return img


def main() -> None:
    rng = random.Random(42)                    # same dataset every run
    if OUT.exists():
        shutil.rmtree(OUT)
    kinds = Counter()
    for split, n in SPLITS.items():
        for cls in ("ok", "ng"):
            folder = OUT / split / cls
            folder.mkdir(parents=True)
            for i in range(n):
                kind = "ok" if cls == "ok" else NG_KINDS[i % len(NG_KINDS)]
                kinds[(split, kind)] += 1
                img = augment(rng, draw_bottle(rng, kind))
                img.save(folder / f"{cls}_{kind}_{i:03d}.png")
    for split in SPLITS:
        row = ", ".join(f"{k}={kinds[(split, k)]}" for k in ["ok", *NG_KINDS])
        print(f"{split:5s}: {row}")
    total = sum(kinds.values())
    print(f"wrote {total} images to {OUT.name}/")


if __name__ == "__main__":
    main()
