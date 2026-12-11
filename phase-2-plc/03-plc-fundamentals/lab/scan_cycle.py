"""A tiny PLC scan cycle for the bottle-filling line, in plain Python.

It runs in simulated time (no sleeping), so the output is the same on every
machine. The scan repeats every 50 ms, like an OpenPLC task with
INTERVAL := T#50ms, and each scan does three things in order:

  1. read inputs   copy the field signals into the input image
  2. run logic     evaluate the rungs top to bottom, using only the images
  3. write outputs copy the output image to the field

The program (written as Python, but each block maps to one ladder rung):

  rung 1  run_request := (start OR run_request) AND NOT stop      seal-in
  rung 2  warn_timer(IN := run_request, PT := 3 s)                TON
          conveyor := warn_timer.Q
          horn     := run_request AND NOT warn_timer.Q
  rung 3  box_counter(CU := bottle_sensor AND conveyor,
                      R  := box_full, PV := 24)                   CTU
          box_full := box_counter.Q
  rung 4  bottle_count := bottle_count + 1 on each rising edge of the
          sensor while the conveyor runs (this is holding register 0)

Run it with:  python3 scan_cycle.py
"""

SCAN_MS = 50          # task interval
TICK_MS = 5           # resolution of the simulated "real world"
END_MS = 13_500


# --- the real world: what the wires are doing at time t (ms) ---------------

def field_inputs(t: int) -> dict[str, bool]:
    start = 200 <= t < 500                       # operator presses START for 0.3 s
    stop = 12_000 <= t < 12_300                  # operator presses STOP
    # one bottle every 250 ms from t = 3.3 s; each blocks the beam for 120 ms
    bottle = 3_300 <= t < 9_800 and (t - 3_300) % 250 < 120
    # a 20 ms glitch at 10.515 s: the beam is blocked between two scans
    glitch = 10_515 <= t < 10_535
    return {"start": start, "stop": stop, "bottle_sensor": bottle or glitch}


# --- standard function blocks, same rules as IEC 61131-3 TON and CTU ---------

class TON:
    """On-delay timer: Q turns TRUE after IN has been TRUE for PT ms."""

    def __init__(self, pt_ms: int):
        self.pt, self.et, self.q, self._start = pt_ms, 0, False, None

    def __call__(self, inp: bool, now: int) -> bool:
        if not inp:
            self.et, self.q, self._start = 0, False, None
        else:
            if self._start is None:
                self._start = now
            self.et = min(now - self._start, self.pt)
            self.q = self.et >= self.pt
        return self.q


class CTU:
    """Up counter: CV += 1 on each rising edge of CU, Q = CV >= PV, R resets CV."""

    def __init__(self, pv: int):
        self.pv, self.cv, self.q, self._prev = pv, 0, False, False

    def __call__(self, cu: bool, r: bool) -> bool:
        if r:
            self.cv = 0
        elif cu and not self._prev and self.cv < self.pv:
            self.cv += 1
        self._prev = cu
        self.q = self.cv >= self.pv
        return self.q


# --- the PLC ------------------------------------------------------------------

inputs = {"start": False, "stop": False, "bottle_sensor": False}   # input image
outputs = {"horn": False, "conveyor": False, "box_full": False}    # output image
memory = {"run_request": False, "bottle_count": 120, "prev_sensor": False}
warn_timer = TON(3_000)
box_counter = CTU(24)


def run_logic(now: int) -> None:
    i, o, m = inputs, outputs, memory
    # rung 1: start/stop seal-in
    m["run_request"] = (i["start"] or m["run_request"]) and not i["stop"]
    # rung 2: warning horn for 3 s, then the conveyor runs
    o["conveyor"] = warn_timer(m["run_request"], now)
    o["horn"] = m["run_request"] and not o["conveyor"]
    # rung 3: count bottles into a box of 24, reset when full
    o["box_full"] = box_counter(i["bottle_sensor"] and o["conveyor"], o["box_full"])
    # rung 4: total bottle count (holding register 0 in lesson 02)
    if i["bottle_sensor"] and not m["prev_sensor"] and o["conveyor"]:
        m["bottle_count"] += 1
    m["prev_sensor"] = i["bottle_sensor"]


def log(t: int, msg: str) -> None:
    print(f"t={t / 1000:6.3f}s  {msg}")


field_outputs = dict(outputs)
glitch_seen = False
glitch_read = False                    # did any scan read the input during the glitch?
scans = 0
for t in range(0, END_MS, TICK_MS):
    world = field_inputs(t)
    if 10_515 <= t < 10_535 and t % SCAN_MS != 0 and not glitch_seen:
        log(t, "field: 20 ms glitch on the bottle sensor (no scan is reading right now)")
        glitch_seen = True
    if t % SCAN_MS:
        continue                       # between scans the PLC does not look at inputs

    scans += 1
    before = dict(inputs)
    inputs.update(world)               # 1. read inputs
    if 10_515 <= t < 10_535:
        glitch_read = True
    for name in ("start", "stop"):
        if inputs[name] and not before[name]:
            log(t, f"input  {name} pressed")
    run_logic(t)                       # 2. run logic
    for name, value in outputs.items():
        if field_outputs[name] != value:
            log(t, f"output {name:<9} -> {'ON' if value else 'OFF'}"
                   + (f"   (box counter CV = {box_counter.cv})" if name == "box_full" and value else ""))
    field_outputs.update(outputs)      # 3. write outputs

print(f"\n{scans} scans in {END_MS / 1000:.1f} s of simulated time")
print(f"bottle_count (holding register 0) = {memory['bottle_count']}")
print(f"bottles in the current box (CTU CV) = {box_counter.cv}")
print("the 20 ms glitch was", "seen by a scan" if glitch_read else "NOT seen: it started and ended between two scans")
