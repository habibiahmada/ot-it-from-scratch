"""Inspect bottles with the trained model and report each result to the PLC.

Every test image plays the part of one camera frame. For each frame:
  1. the model returns OK or NG with a confidence (probability 0..1);
  2. the decision rule turns that into PASS or REJECT (fail-safe: an OK with
     low confidence is rejected too);
  3. the result goes to the PLC over Modbus TCP.

Offline (no PLC):
    uv run --with ultralytics --with torch --with torchvision \
        --index https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match \
        python inspect_line.py

Against the bottle-line simulator from lesson 02 (start it first in another terminal):
    ... python inspect_line.py --plc 127.0.0.1:5020

Register map used here (lesson 02 simulator, addresses start at 0):
  coil 1              reject request  (1 = push this bottle off)
  holding register 5  reject counter
  holding register 6  good counter
On a real line the PLC owns both counters and fires the pusher when the bottle
reaches it. The simulator has no reject logic, so this script also updates the
counters to show the values moving.
"""

from __future__ import annotations

import sys
import time
from collections import Counter
from pathlib import Path

from ultralytics import YOLO

HERE = Path(__file__).parent
MODEL = HERE / "runs" / "classify" / "caps" / "weights" / "best.pt"
MIN_OK_CONF = 0.80   # an OK below this confidence is treated as NG (fail-safe)
COIL_REJECT, HR_REJECTS, HR_GOOD = 1, 5, 6


def decide(name: str, conf: float) -> str:
    if name == "ok" and conf >= MIN_OK_CONF:
        return "PASS"
    return "REJECT"


def connect_plc():
    if "--plc" not in sys.argv:
        return None
    from pymodbus.client import ModbusTcpClient
    host, port = sys.argv[sys.argv.index("--plc") + 1].split(":")
    client = ModbusTcpClient(host, port=int(port))
    if not client.connect():
        sys.exit(f"cannot reach PLC at {host}:{port}")
    client.write_registers(HR_REJECTS, [0, 0])      # reset both counters for the demo
    return client


def report(plc, verdict: str, totals: Counter) -> None:
    if plc is None:
        return
    plc.write_coil(COIL_REJECT, verdict == "REJECT")
    plc.write_registers(HR_REJECTS, [totals["REJECT"], totals["PASS"]])


def main() -> None:
    model = YOLO(str(MODEL))
    plc = connect_plc()
    frames = sorted((HERE / "dataset" / "test").glob("*/*.png"))
    totals, confusion, latencies = Counter(), Counter(), []
    shown = 0
    for path in frames:
        truth = path.parent.name                       # folder name is the true class
        t0 = time.perf_counter()
        r = model(str(path), imgsz=64, device="cpu", verbose=False)[0]
        latencies.append((time.perf_counter() - t0) * 1000)
        name, conf = r.names[r.probs.top1], float(r.probs.top1conf)
        verdict = decide(name, conf)
        totals[verdict] += 1
        confusion[(truth, verdict)] += 1
        report(plc, verdict, totals)
        if shown < 6 or (truth == "ok") != (verdict == "PASS"):
            print(f"{path.name:22s} model={name} conf={conf:.2f} -> {verdict}"
                  + ("" if (truth == "ok") == (verdict == "PASS") else "   <-- wrong"))
            shown += 1

    print(f"\n{len(frames)} bottles: {totals['PASS']} PASS, {totals['REJECT']} REJECT")
    print("                 PASS  REJECT")
    for truth in ("ok", "ng"):
        print(f"  truly {truth:3s}    {confusion[(truth, 'PASS')]:5d}  {confusion[(truth, 'REJECT')]:6d}")
    lat = sorted(latencies[1:])                        # first call includes warm-up
    print(f"latency per frame: median {lat[len(lat) // 2]:.1f} ms, worst {lat[-1]:.1f} ms")
    if plc is not None:
        regs = plc.read_holding_registers(HR_REJECTS, count=2).registers
        print(f"PLC holding registers 5-6 (rejects, good) = {regs}")
        plc.close()


if __name__ == "__main__":
    main()
