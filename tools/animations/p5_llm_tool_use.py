"""Tool use loop: Claude picks a tool, the backend runs a read-only query, Claude explains.

Tool names, arguments and result numbers are the real output of lesson 16's
lab/tools.py on the sample database. The final answer is an illustrative
example written by hand from those results; no model was called.
"""

from anim import *

OUT = lesson_images("phase-5-ai-on-plant-data/16-llm-production-assistant") / "tool-use-loop.gif"

LANES = {"op": (40, 190, "Operator", "dashboard chat"),
         "be": (270, 450, "Your backend", "runs the tools"),
         "ai": (530, 710, "Claude API", "decides"),
         "db": (760, 940, "Read-only data", "SQL + manual")}
LANE_Y = (96, 156)

# (from, to, packet label, colour, log lines, caption, round trip?)
STEPS = [
    ("op", "be", "question", BLUE,
     ['"Why did shift 2\'s OEE drop yesterday?"'],
     "The operator types a question in plain language.", False),
    ("be", "ai", "messages + 3 tools", BLUE,
     ['tools: get_oee_per_shift, list_downtime,', '       search_manual   (name, description,',
      '       input_schema)'],
     "The backend sends the question and the list of tools Claude may use.", False),
    ("ai", "be", "tool_use", AMBER,
     ['stop_reason: "tool_use"', '{"type": "tool_use", "name": "get_oee_per_shift",',
      ' "input": {"date_from": "2026-12-09",', '           "date_to": "2026-12-10"}}'],
     "Claude does not answer yet: it asks for OEE per shift to compare.", False),
    ("be", "db", "SELECT ...", GREEN,
     ['2026-12-10 shift 2: A=0.816 P=0.899 Q=0.965 OEE=0.707',
      'other 5 shifts:     OEE 0.854 to 0.868', 'shift 2: 83 min downtime, 700 rejects'],
     "The backend runs a fixed, read-only SQL query and gets 6 rows.", True),
    ("be", "ai", "tool_result", BLUE,
     ['{"type": "tool_result",', ' "tool_use_id": "toolu_...",', ' "content": "[{...\\"oee\\": 0.707...}]"}'],
     "The rows go back to Claude as a tool_result with the same id.", False),
    ("ai", "be", "tool_use", AMBER,
     ['{"name": "list_downtime",', ' "input": {"day": "2026-12-10", "shift": 2}}'],
     "Availability dropped most, so Claude asks for the list of stops.", False),
    ("be", "db", "SELECT ...", GREEN,
     ['CHANGEOVER         1 stop   42 min', 'CAPPER_TORQUE A21  6 stops  38 min',
      'JAM           A30  1 stop    3 min'],
     "Two causes stand out: a long changeover and six A21 faults.", True),
    ("be", "ai", "tool_result", BLUE, ['{"type": "tool_result", ...}'],
     "Result returned. Claude now wants to know what A21 means.", False),
    ("ai", "be", "tool_use", AMBER,
     ['{"name": "search_manual",', ' "input": {"query": "repeated A21 capper torque fault"}}'],
     "Claude calls the RAG tool to look in the FX-200 manual.", False),
    ("be", "db", "search", GREEN,
     ['FX-200 manual §5  score 0.309', '"Repeated A21 alarms within one shift usually',
      ' mean the inserts are worn out"'],
     "The best manual section comes back with its source reference.", True),
    ("be", "ai", "tool_result", BLUE, ['{"type": "tool_result", ...}'],
     "Third result returned. Claude has numbers and a documented cause.", False),
    ("ai", "be", "answer", GREEN,
     ['stop_reason: "end_turn"', '(text block with the answer)'],
     "No more tools needed: Claude writes the answer.", False),
    ("be", "op", "answer", GREEN,
     ['Shift 2 OEE was 0.71 vs about 0.86. 83 min of stops:',
      'a 42 min changeover (limit 40) and six A21 torque',
      'faults (38 min). 700 rejects. Repeated A21 usually',
      'means worn gripper inserts (FX-200 manual §5).'],
     "The answer cites the data and the manual. (Answer text is an illustrative example.)", False),
]
STEP = 34
TRAVEL = 16
FRAMES = STEP * len(STEPS)


def lane_x(key):
    x0, x1, *_ = LANES[key]
    return (x0 + x1) / 2


def draw(f):
    img, d = new_frame()
    title(d, "Tool use: Claude asks, your code reads the database")
    s = min(f // STEP, len(STEPS) - 1)
    local = f - s * STEP
    src, dst, label, col, log, cap, round_trip = STEPS[s]

    for key, (x0, x1, name, sub) in LANES.items():
        active = key in (src, dst)
        box(d, (x0, LANE_Y[0], x1, LANE_Y[1]), name, sub=sub,
            fill=BLUE_SOFT if active else PANEL, outline=BLUE if active else LINE, size=18)
        d.line((lane_x(key), LANE_Y[1], lane_x(key), 184), fill=LINE, width=2)

    # packet travelling between lanes
    y = 214
    a, b = lane_x(src), lane_x(dst)
    if round_trip:
        arrow(d, (a, 246), (b - 8, 246), color=LINE)
        arrow(d, (b, 260), (a + 8, 260), color=LINE)
        text(d, ((a + b) / 2, 276), "backend talks to the data directly; Claude never touches it", 14, MUTED, anchor="mm")
        half = TRAVEL // 2
        if local < half:
            x, lbl = lerp(a, b, ease(local / half)), label
        else:
            x, lbl = lerp(b, a, ease((local - half) / half)), "result"
    else:
        arrow(d, (a, 252), (b + (-8 if b > a else 8), 252), color=LINE)
        x, lbl = lerp(a, b, ease(local / TRAVEL)), label
    packet(d, (x, y), lbl, fill=col, size=15)

    # step counter
    text(d, (930, 40), f"step {s + 1} / {len(STEPS)}", 16, MUTED, anchor="rm")

    # log panel shows the message content once the packet has arrived
    box(d, (40, 296, 930, 470), fill=PANEL, outline=LINE)
    head = "answer (illustrative example)" if s == len(STEPS) - 1 else "what is in this message"
    text(d, (56, 310), head, 15, MUTED)
    if local >= TRAVEL - 2:
        for i, line in enumerate(log):
            text(d, (56, 340 + i * 30), line, 18 if s == len(STEPS) - 1 else 17,
                 INK, mono=s != len(STEPS) - 1)
    caption(d, cap, GREEN if s == len(STEPS) - 1 else INK)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=90, hold_last=40)
