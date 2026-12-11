"""Static figure: the four test pictures the lesson 15 model got wrong.

Labels and confidences are the real output of lab/inspect_line.py.
"""

from anim import *

LESSON = "phase-5-ai-on-plant-data/15-computer-vision-qc"
OUT = lesson_images(LESSON) / "wrong-predictions.png"
TEST = REPO / LESSON / "lab" / "dataset" / "test"

CASES = [  # (file, truth, model label, confidence, verdict, note)
    ("ng/ng_tilted_018.png", "NG (tilted)", "ok", 0.92, "PASS", "escape: bad cap shipped"),
    ("ok/ok_ok_011.png", "OK", "ok", 0.59, "REJECT", "false reject: dark + blur"),
    ("ok/ok_ok_034.png", "OK", "ok", 0.63, "REJECT", "false reject: dark"),
    ("ok/ok_ok_043.png", "OK", "ok", 0.64, "REJECT", "false reject: dark"),
]


def main():
    img, d = new_frame()
    title(d, "The 4 test bottles the line got wrong (out of 100)",
          "Decision rule: PASS only if the model says OK with confidence ≥ 0.80")
    for i, (path, truth, label, conf, verdict, note) in enumerate(CASES):
        x0 = 40 + i * 226
        pic = Image.open(TEST / path).convert("RGB").resize((196, 196))
        img.paste(pic, (x0, 104))
        col = RED if i == 0 else AMBER
        d.rectangle((x0 - 2, 102, x0 + 197, 301), outline=col, width=3)
        text(d, (x0, 318), f"truth: {truth}", 16, INK, bold=True)
        text(d, (x0, 344), f"model: {label.upper()} {conf:.2f}", 16, INK, mono=True)
        text(d, (x0, 370), f"verdict: {verdict}", 16, col, bold=True)
        text(d, (x0, 400), note, 15, MUTED)
    caption(d, "One small tilt slipped through; three dark OK bottles were rejected to be safe.")
    save_png(img, OUT)


if __name__ == "__main__":
    main()
