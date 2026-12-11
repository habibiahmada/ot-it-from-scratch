"""Project 12: data flow from sensor to dashboard, with a database outage.

Each second the Go backend polls the PLC (bottle count in holding register 0)
and writes the reading to PostgreSQL. While the database is down, readings go
to a local buffer. When it comes back, the buffer is replayed oldest first,
with the original timestamps, before new readings are written.

    uv run --with pillow python tools/animations/proj_data_flow.py
"""

from collections import deque

from anim import *

OUT = lesson_images("project/12-mini-line-monitor") / "data-flow.gif"

N = 16            # readings in the animation
EVERY = 14        # frames between polls (one poll = one second of plant time)
HOP = 10          # frames for a packet to travel one hop
DB_DOWN, DB_UP = 66, 150
REPLAY_EVERY = 6
FRAMES = 290

PLC = (180, 180, 310, 290)
BE = (360, 180, 510, 290)
BUF = (360, 360, 510, 450)
DB = (570, 180, 710, 290)
UI = (760, 150, 932, 320)


def mid(b):
    return ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2)


def ts(i):
    return f"10:00:{i:02d}"


# --- simulate once, record what moves where on each frame -----------------
moves = []          # (start_frame, frames, from_xy, to_xy, reading)
committed = {}      # reading -> frame it lands in the database
buffered_at = {}    # reading -> frame it lands in the buffer
left_buffer = {}    # reading -> frame it leaves the buffer
queue = deque()
replay_next = DB_UP
for f in range(FRAMES):
    for i in range(N):
        t = 8 + EVERY * i
        if f == t:
            moves.append((t, HOP, (PLC[2], mid(PLC)[1]), (BE[0], mid(BE)[1]), i))
        if f == t + HOP:
            db_ok = DB_UP <= f or f < DB_DOWN
            if db_ok and not queue:  # write straight through only when nothing is waiting
                moves.append((f, HOP, (BE[2], mid(BE)[1]), (DB[0], mid(DB)[1]), i))
                committed[i] = f + HOP
            else:
                moves.append((f, 8, (mid(BE)[0], BE[3]), (mid(BUF)[0], BUF[1] + 12), i))
                buffered_at[i] = f + 8
                queue.append(i)
    if f >= DB_UP and f >= replay_next and queue and buffered_at[queue[0]] <= f:
        i = queue.popleft()
        left_buffer[i] = f
        moves.append((f, 12, (BUF[2], mid(BUF)[1]), (mid(DB)[0], DB[3]), i))
        committed[i] = f + 12
        replay_next = f + REPLAY_EVERY


def bottle(d, x, y):
    d.rounded_rectangle((x - 9, y - 34, x + 9, y), radius=4, fill=(186, 230, 253), outline=STEEL, width=2)
    d.rectangle((x - 5, y - 44, x + 5, y - 34), fill=RED, outline=STEEL, width=1)


def draw(f):
    img, d = new_frame()
    title(d, "Sensor → PLC → backend → database → dashboard",
          "One reading per second; watch what happens when PostgreSQL goes away")
    db_up = f < DB_DOWN or f >= DB_UP
    in_db = sorted(i for i, c in committed.items() if c <= f)
    in_buf = [i for i, b in buffered_at.items() if b <= f and left_buffer.get(i, 10 ** 9) > f]

    # belt, bottle and sensor
    d.rectangle((24, 300, 160, 312), fill=STEEL)
    bx = 24 + ((f - 8) * (136 / EVERY) + 70) % 136  # a bottle is in the beam exactly when the PLC counts
    bottle(d, bx, 300)
    d.rounded_rectangle((80, 190, 108, 214), radius=4, fill=(250, 204, 21), outline=INK, width=2)
    beam = abs(bx - 94) < 12
    d.line((94, 214, 94, 254), fill=RED if beam else (239, 68, 68), width=4 if beam else 2)
    text(d, (94, 172), "sensor", 16, MUTED, anchor="mm")
    arrow(d, (108, 202), (PLC[0] - 2, 202), GREEN if beam else LINE, 3)

    produced = sum(1 for i in range(N) if 8 + EVERY * i <= f)
    box(d, PLC, fill=PANEL, outline=STEEL)
    text(d, (mid(PLC)[0], PLC[1] + 22), "OpenPLC", 19, bold=True, anchor="mm")
    register_cell(d, (PLC[0] + 12, PLC[1] + 50, PLC[2] - 12, PLC[1] + 90), "hr[0]", str(120 + produced))

    box(d, BE, fill=PANEL, outline=BLUE)
    text(d, (mid(BE)[0], BE[1] + 22), "Go backend", 19, bold=True, anchor="mm")
    text(d, (mid(BE)[0], BE[1] + 60), "poll every 1 s", 16, MUTED, anchor="mm")
    text(d, (mid(BE)[0], BE[1] + 84), "DB OK" if db_up and not in_buf else ("replaying" if db_up else "DB down → buffer"),
         16, GREEN if db_up and not in_buf else AMBER, bold=True, anchor="mm")

    # buffer
    box(d, BUF, fill=AMBER_SOFT if in_buf else PANEL, outline=AMBER)
    text(d, (BUF[0], BUF[1] - 14), f"local buffer: {len(in_buf)} waiting", 16, AMBER, bold=True, anchor="lm")
    for k, i in enumerate(in_buf[:6]):
        x = BUF[0] + 14 + k * 23
        d.rounded_rectangle((x, BUF[1] + 18, x + 18, BUF[3] - 14), radius=4, fill=AMBER)

    # database
    box(d, DB, fill=PANEL if db_up else RED_SOFT, outline=STEEL if db_up else RED)
    text(d, (mid(DB)[0], DB[1] + 22), "PostgreSQL", 18, bold=True, anchor="mm")
    text(d, (mid(DB)[0], DB[1] + 60), f"{len(in_db)} rows", 18, INK, mono=True, bold=True, anchor="mm")
    if not db_up:
        cx, cy = mid(DB)
        d.line((cx - 22, cy + 22, cx + 22, cy + 50), fill=RED, width=5)
        d.line((cx + 22, cy + 22, cx - 22, cy + 50), fill=RED, width=5)
    arrow(d, (UI[0] - 2, mid(DB)[1]), (DB[2] + 2, mid(DB)[1]), GREEN if db_up else LINE, 3)
    text(d, ((DB[2] + UI[0]) / 2, mid(DB)[1] - 16), "API", 16, MUTED, anchor="mm")

    # dashboard
    box(d, UI, fill=PANEL, outline=GREEN if db_up else AMBER)
    text(d, (mid(UI)[0], UI[1] + 22), "Next.js", 18, bold=True, anchor="mm")
    last = in_db[-1] if in_db else None
    text(d, (UI[0] + 14, UI[1] + 56), "bottles", 16, MUTED)
    text(d, (UI[2] - 14, UI[1] + 92), str(121 + last) if last is not None else "-", 34, INK, bold=True, anchor="rm")
    text(d, (UI[0] + 14, UI[1] + 122), f"last row {ts(last)}" if last is not None else "", 16, MUTED)
    text(d, (UI[0] + 14, UI[1] + 146), "live" if db_up and not in_buf else ("catching up" if db_up else "stale"),
         16, GREEN if db_up and not in_buf else AMBER, bold=True)

    # timeline of rows in the database, in timestamp order
    text(d, (560, 352), "rows in the database, by timestamp", 16, MUTED)
    for i in range(N):
        x, y = 560 + (i % 8) * 46, 372 + (i // 8) * 36
        if i in in_db:
            was_buf = i in buffered_at
            d.rounded_rectangle((x, y, x + 40, y + 28), radius=5, fill=AMBER if was_buf else BLUE)
            text(d, (x + 20, y + 14), f":{i:02d}", 16, PANEL, bold=True, mono=True, anchor="mm")
        else:
            d.rounded_rectangle((x, y, x + 40, y + 28), radius=5, outline=LINE, width=2)

    for (s, n, a, b, i) in moves:
        if s <= f < s + n:
            packet(d, lerp_pt(a, b, ease((f - s) / n)), ts(i), fill=AMBER if i in buffered_at else BLUE, size=16)

    text(d, (mid(BUF)[0], BUF[3] + 16), "a file on the backend's disk", 16, MUTED, anchor="mm")
    if f < DB_DOWN:
        cap, col = "Normal: every reading goes PLC → backend → PostgreSQL, and the dashboard shows it.", INK
    elif f < DB_UP:
        cap, col = f"PostgreSQL is down. Readings wait in the local buffer: {len(in_buf)} so far, none lost.", AMBER
    elif in_buf or any(s <= f < s + n and i in buffered_at for (s, n, a, b, i) in moves):
        cap, col = "Database back. The buffer is replayed oldest first, with the original timestamps.", BLUE
    else:
        cap, col = f"All {len(in_db)} readings stored in order. The gap on the dashboard is filled.", GREEN
    caption(d, cap, col)
    return img


if __name__ == "__main__":
    save_gif([draw(f) for f in range(FRAMES)], OUT, ms=70, hold_last=30)
    print("buffered:", sorted(buffered_at), "commit order:", sorted(committed, key=committed.get))
