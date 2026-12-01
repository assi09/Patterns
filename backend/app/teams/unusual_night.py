"""The one-night rule: a person's own readings last night look unusual for them. To the person only.

D4b of docs/decisions-2026-12-01.md; the plan, its budget and its candidates were frozen before
this was measured (eval/plan_alerts_2026-12-01.md, section B). Code only, and never against a
population cut-off: each signal is compared with the person's own previous 28 nights.

- **Signals** (`SIGNALS`), each in its worse direction: resting heart rate up, HRV down, breathing
  rate up, skin temperature variation up. Fitbit gives one value of each per night, so the
  earliest a message can come is the morning after.
- **Far:** the night sits past the worse edge of the person's usual range (the middle half of the
  28 nights before, at least `MIN_BASELINE` of them) by `FAR` widths of it, or by the signal's
  floor when the range is narrow.
- **Fires** when at least `MIN_SIGNALS` signals are far on that one night.

The first plan (2 of 4 signals) failed on the tuning set: a resting heart rate jump alone fired on
2-6% of nights. A second plan, written after that and frozen before it ran
(eval/plan_alerts_v2_2026-12-01.md), asked for 3 of 4 and passed all three of its conditions,
held out included (eval/results/unusual_night_unusual-night-v2_2026-12-01.json).

Every cut-off here is a design choice, measured on our own data, not validated. Studies of these
signals found many healthy nights flagged (the best multimodal model: 82% sensitivity, 63%
specificity), which is why the message goes to the person and never to a supervisor or HR.
"""

from dataclasses import dataclass
from datetime import date

import pandas as pd

RULE = "unusual-night-v2"
BASELINE_NIGHTS = 28
MIN_BASELINE = 14  # nights with a reading in the 28 before
MIN_SIGNALS = 3  # v1 needed 2 and failed its frozen plan (eval/plan_alerts_v2_2026-12-01.md)
# signal -> (the worse direction, the smallest gap that counts when the usual range is narrow)
SIGNALS = {
    "resting_hr": ("up", 3.0),
    "hrv_ms": ("down", 8.0),
    "respiratory_rate": ("up", 1.0),
    "skin_temp_variation_c": ("up", 0.5),
}
CANDIDATES = (0.5, 1.0, 1.5, 2.0)  # widths of the usual range, compared in the frozen plan
FAR: float | None = 0.5  # the second plan's choice on the tuning set, then held out once


@dataclass(frozen=True)
class Signal:
    metric: str
    direction: str
    value: float
    usual_low: float
    usual_high: float
    margin: float
    far: bool


def signals(frame: pd.DataFrame, night: date, far: float) -> list[Signal]:
    """Each signal with a reading on `night` and a usual range from the nights before it."""
    stamp = pd.Timestamp(night)
    start = stamp - pd.Timedelta(days=BASELINE_NIGHTS)
    end = stamp - pd.Timedelta(days=1)
    out = []
    for metric, (direction, floor) in SIGNALS.items():
        if metric not in frame.columns or stamp not in frame.index:
            continue
        value = frame.at[stamp, metric]
        before = frame[metric].loc[start:end].dropna()
        if pd.isna(value) or len(before) < MIN_BASELINE:
            continue
        low, high = float(before.quantile(0.25)), float(before.quantile(0.75))
        margin = max(far * (high - low), floor)
        hit = value <= low - margin if direction == "down" else value >= high + margin
        out.append(Signal(metric, direction, float(value), low, high, margin, bool(hit)))
    return out


def eligible(frame: pd.DataFrame, night: date) -> bool:
    """At least MIN_SIGNALS signals can be read that night: otherwise the rule cannot fire."""
    return len(signals(frame, night, 0.0)) >= MIN_SIGNALS


def detect(frame: pd.DataFrame, night: date, far: float | None = None) -> list[Signal]:
    """The far signals of `night` when at least MIN_SIGNALS are far; empty otherwise."""
    width = FAR if far is None else far
    if width is None:
        raise RuntimeError("unusual-night: FAR has not been chosen")
    found = [s for s in signals(frame, night, width) if s.far]
    return found if len(found) >= MIN_SIGNALS else []


def last_night(frame: pd.DataFrame, today: date) -> date | None:
    """The night just ended: today's row (sleep is dated by the day it ended), if it has any
    signal; never an older night, so a late sync of an old week raises nothing."""
    stamp = pd.Timestamp(today)
    if stamp not in frame.index:
        return None
    row = frame.loc[stamp, [m for m in SIGNALS if m in frame.columns]]
    return today if row.notna().any() else None
