"""RAG: score every manual chunk against the question, keep the best, build the prompt.

The scores are the real TF-IDF cosine similarities printed by lesson 16's
lab/rag_search.py for the question below. The answer in the last step is an
illustrative example written by hand from the two sources; no LLM was called.
"""

from anim import *

OUT = lesson_images("phase-5-ai-on-plant-data/16-llm-production-assistant") / "rag-retrieval.gif"

QUESTION = "Why does alarm A21 keep coming back?"
TERMS = [("alarm a21", 0.65), ("a21", 0.65), ("alarm", 0.39)]
CHUNKS = [  # (section, short title, score)
    ("§1", "Machine overview", 0.023), ("§2", "Start-up procedure", 0.0),
    ("§3", "A12 low air pressure", 0.037), ("§4", "A17 fill level low", 0.039),
    ("§5", "A21 capper torque fault", 0.221), ("§6", "A30 conveyor jam", 0.041),
    ("§7", "A40 motor over-temp.", 0.046), ("§8", "Changeover", 0.0),
    ("§9", "Capping torque test", 0.0), ("§10", "Daily/weekly maint.", 0.0),
    ("§11", "Cleaning in place", 0.0), ("§12", "Reject station", 0.171),
]
MIN_SCORE = 0.05
TOP = [4, 11]   # indexes of the chunks that pass MIN_SCORE, best first

T_Q, T_SCORE, T_PICK, T_PROMPT, T_ANSWER, T_END = 0, 30, 80, 108, 140, 200
FRAMES = T_END


def wrap(d, s, width, size, mono=False):
    f = font(size, mono=mono)
    lines, line = [], ""
    for word in s.split():
        trial = f"{line} {word}".strip()
        if d.textlength(trial, font=f) > width and line:
            lines.append(line)
            line = word
        else:
            line = trial
    lines.append(line)
    return lines


def draw(f):
    img, d = new_frame()
    title(d, "RAG: find the right manual pages, then ask")

    # question
    box(d, (32, 80, 470, 146), fill=BLUE_SOFT, outline=BLUE)
    text(d, (48, 88), "operator asks", 15, MUTED)
    text(d, (48, 126), QUESTION, 18, INK, bold=True, anchor="lm")
    if f >= T_Q + 12:
        x = 490
        text(d, (x, 92), "question → word weights", 15, MUTED)
        cx = x
        for term, w in TERMS:
            label = f"{term} {w:.2f}"
            half = (d.textlength(label, font=font(14, True, True)) + 24) / 2
            packet(d, (cx + half, 124), label, fill=BLUE, size=14)
            cx += 2 * half + 10

    # chunk list with score bars
    p = ease(phase(f, T_SCORE, 40))
    text(d, (32, 160), "manual chunks (FX-200, 12 sections)", 15, MUTED)
    text(d, (470, 160), "similarity", 15, MUTED, anchor="ra")
    for i, (sec, name, score) in enumerate(CHUNKS):
        y = 196 + i * 23
        picked = i in TOP and f >= T_PICK
        if picked:
            d.rounded_rectangle((28, y - 11, 474, y + 11), radius=5, fill=GREEN_SOFT)
        text(d, (36, y), sec, 14, MUTED, mono=True, anchor="lm")
        text(d, (80, y), name, 15, INK if score > 0 else MUTED, anchor="lm")
        w = 150 * (score / 0.25) * p
        d.rounded_rectangle((276, y - 7, 276 + max(w, 2), y + 7), radius=3,
                            fill=GREEN if picked else (BLUE if score >= MIN_SCORE else GREY))
        if p > 0.95:
            text(d, (470, y), f"{score:.3f}", 14, INK, mono=True, anchor="rm")
    # threshold line
    if p > 0:
        tx = 276 + 150 * (MIN_SCORE / 0.25)
        d.line((tx, 182, tx, 458), fill=AMBER, width=2)
        text(d, (tx + 4, 460), f"min {MIN_SCORE}", 13, AMBER)

    # prompt box
    if f >= T_PICK:
        q = ease(phase(f, T_PICK, 24))
        box(d, (500, 156, 932, 352), fill=PANEL, outline=LINE)
        text(d, (514, 170), "prompt sent to the LLM", 15, MUTED)
        lines = [("Answer using only the sources. Cite [1], [2].", MUTED)]
        if q > 0.3:
            lines.append(('<source id="1" ref="FX-200 manual §5">', GREEN))
            lines.append(("A21 ... worn gripper inserts ...", INK))
        if q > 0.7:
            lines.append(('<source id="2" ref="FX-200 manual §12">', GREEN))
            lines.append(("rejects rise with A21 → capping head", INK))
        if f >= T_PROMPT:
            lines.append((f"Question: {QUESTION}", BLUE))
        for i, (s, col) in enumerate(lines):
            text(d, (514, 198 + i * 24), s, 14, col, mono=True)

    # answer
    if f >= T_ANSWER:
        a = ease(phase(f, T_ANSWER, 14))
        arrow(d, (716, 354), (716, 354 + 18 * a), color=BLUE, width=3, head=8)
        box(d, (500, 374, 932, 478), fill=GREEN_SOFT, outline=GREEN)
        text(d, (514, 388), "answer (illustrative example)", 14, MUTED)
        ans = ("Repeated A21 usually means worn gripper inserts; replace them and run "
               "the torque test [1]. More rejects with A21 also point to the capping head [2].")
        for i, line in enumerate(wrap(d, ans, 404, 15)):
            text(d, (514, 410 + i * 20), line, 15, INK)

    if f < T_SCORE:
        caption(d, "The question becomes a list of weighted words. Common words like 'why' drop out.")
    elif f < T_PICK:
        caption(d, "Every chunk gets a similarity score. Most share no words with the question.")
    elif f < T_PROMPT:
        caption(d, "Chunks above the threshold go into the prompt, each with its source reference.", GREEN)
    elif f < T_ANSWER:
        caption(d, "The question goes last. The model is told to use only these sources.")
    else:
        caption(d, "The answer cites [1] and [2], so the operator can open the manual and check.", GREEN)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=70, hold_last=20)
