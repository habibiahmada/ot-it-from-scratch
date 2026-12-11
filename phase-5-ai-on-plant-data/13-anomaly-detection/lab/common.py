"""Shared helpers: load the CSV and score a detector against the ground truth."""

from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent / "data" / "line_minute.csv"
TRAIN_END = "2026-11-03 06:00"  # day 1 (Monday 06:00 to Tuesday 06:00) is the clean baseline


def load() -> pd.DataFrame:
    df = pd.read_csv(DATA, parse_dates=["ts"]).set_index("ts")
    # "warming up": the line was stopped at some point in the last 30 minutes,
    # so the motor is still cooling down or heating back up. Not a fault.
    stopped = df["bottles_per_min"].eq(0)
    df["settled"] = stopped.astype(int).rolling(30, min_periods=1).max().eq(0)
    return df


def split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Day 1 to learn what normal looks like, days 2 and 3 to test on."""
    return df[df.index < TRAIN_END], df[df.index >= TRAIN_END]


def report(name: str, test: pd.DataFrame, flag: pd.Series) -> dict:
    """Print, per injected event, how fast it was caught, and count false alarms.

    A false alarm "episode" is a run of consecutive flagged minutes outside any
    event: that is what an operator would see as one alarm popping up.
    """
    flag = flag.reindex(test.index).fillna(False).astype(bool)
    row = {"method": name}
    print(f"\n== {name}")
    for ev in ["spike", "jam", "overheat"]:
        in_ev = test["event"].eq(ev)
        hits = flag & in_ev
        if hits.any():
            delay = int((hits.idxmax() - in_ev.idxmax()) / pd.Timedelta(minutes=1))
            print(f"  {ev:9s} caught after {delay:3d} min, {int(hits.sum()):3d} of {int(in_ev.sum()):3d} minutes flagged")
            row[ev] = f"{delay} min"
        else:
            print(f"  {ev:9s} MISSED")
            row[ev] = "missed"
    fa = flag & test["event"].eq("none")
    episodes = int((fa & ~fa.shift(1, fill_value=False)).sum())
    print(f"  false alarms: {int(fa.sum())} minutes in {episodes} episodes")
    row["false alarm minutes"] = int(fa.sum())
    row["false alarm episodes"] = episodes
    return row
