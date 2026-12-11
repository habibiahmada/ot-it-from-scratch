"""Static diagram: transfer learning keeps the pretrained layers and swaps the last one.

Numbers come from the lesson 15 training log: "Overriding model.yaml nc=1000
with nc=2" and "Transferred 234/236 items from pretrained weights".
"""

from anim import *

OUT = lesson_images("phase-5-ai-on-plant-data/15-computer-vision-qc") / "transfer-learning.png"

LAYERS = [("early layers", "edges, colours"), ("middle layers", "shapes, textures"),
          ("late layers", "object parts")]


def column(d, x0, heading, sub, head_label, head_sub, head_fill, head_outline, layer_fill):
    text(d, (x0 + 170, 104), heading, 20, bold=True, anchor="mm")
    text(d, (x0 + 170, 130), sub, 16, MUTED, anchor="mm")
    box(d, (x0 + 40, 152, x0 + 300, 196), "picture in", fill=GREY_SOFT, outline=STEEL, size=17,
        sub=None)
    y = 214
    for name, what in LAYERS:
        box(d, (x0 + 40, y, x0 + 300, y + 54), name, fill=layer_fill, outline=BLUE, size=17, sub=what)
        y += 66
    box(d, (x0 + 40, y + 6, x0 + 300, y + 66), head_label, fill=head_fill, outline=head_outline,
        size=17, sub=head_sub)


def main():
    img, d = new_frame()
    title(d, "Transfer learning: reuse what the model already sees")
    column(d, 40, "yolo26n-cls.pt", "pretrained on ImageNet", "classifier head",
           "1000 classes (dog, bus, ...)", GREY_SOFT, STEEL, BLUE_SOFT)
    column(d, 580, "your cap model", "fine-tuned on 400 pictures", "new classifier head",
           "2 classes: ng, ok", GREEN_SOFT, GREEN, BLUE_SOFT)
    # copy arrow between the columns
    arrow(d, (350, 296), (610, 296), color=BLUE, width=4, head=16)
    text(d, (480, 268), "copy the weights", 17, BLUE, bold=True, anchor="mm")
    text(d, (480, 324), "234 of 236 tensors", 16, MUTED, anchor="mm")
    arrow(d, (350, 446), (610, 446), color=RED, width=3, dashed=True)
    text(d, (480, 420), "replaced, not copied", 16, RED, bold=True, anchor="mm")
    caption(d, "Only the new head starts from random values; then all layers are fine-tuned together.")
    save_png(img, OUT)


if __name__ == "__main__":
    main()
