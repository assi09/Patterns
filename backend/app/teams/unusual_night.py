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

**Delivery** (`after_sync`): to the person's own inbox only, never a supervisor or HR, and no
email; off until they turn it on; at most once per `GAP`; checked after a successful sync, about
the night just ended. The wording says the readings look unusual for them and which ones moved,
never an illness, a diagnosis or advice to seek care.

Every cut-off here is a design choice, measured on our own data, not validated. Studies of these
signals found many healthy nights flagged (the best multimodal model: 82% sensitivity, 63%
specificity), which is why the message goes to the person and never to a supervisor or HR.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.daily import load_daily
from app.db.models import Notification, UnusualNightSetting, User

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

SOURCE = "google_health"  # one source per history: never mixed with an export
KIND = "unusual_night"
GAP = timedelta(days=3)
TITLE = "Your readings last night look unusual for you"
MOVED = {
    "resting_hr": "resting heart rate higher",
    "hrv_ms": "heart rate variability lower",
    "respiratory_rate": "breathing rate higher",
    "skin_temp_variation_c": "skin temperature higher",
}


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


# --- delivery --------------------------------------------------------------------------------


def message(found: list[Signal]) -> str:
    moved = [MOVED[s.metric] for s in found]
    listed = ", ".join(moved[:-1]) + " and " + moved[-1] if len(moved) > 1 else moved[0]
    return (
        f"Your readings last night look unusual for you: {listed} than your usual range over "
        "the 28 nights before. It describes your own readings only, and no one else gets it."
    )


def setting(db: Session, user_id: uuid.UUID) -> UnusualNightSetting:
    """The person's setting; off (and not stored) until they turn it on."""
    return db.get(UnusualNightSetting, user_id) or UnusualNightSetting(
        user_id=user_id, enabled=False
    )


def set_enabled(db: Session, user_id: uuid.UUID, enabled: bool, now: datetime):
    row = db.get(UnusualNightSetting, user_id)
    if row is None:
        row = UnusualNightSetting(user_id=user_id)
        db.add(row)
    row.enabled, row.updated_at = enabled, now
    db.flush()
    return row


def _local_today(db: Session, user_id: uuid.UUID, now: datetime) -> date:
    """Sleep is dated by the morning it ended, in the person's own time zone."""
    user = db.get(User, user_id)
    try:
        zone = ZoneInfo((user.timezone if user else None) or "UTC")
    except (ValueError, KeyError):
        zone = ZoneInfo("UTC")
    return now.astimezone(zone).date()


def after_sync(db: Session, user_id: uuid.UUID, now: datetime) -> bool:
    """Run after each successful health sync. Sends the person one inbox message when last night
    qualifies, they turned it on, and none went out in the last GAP; returns whether it did."""
    # Locks the person's row on Postgres, so two overlapping syncs send at most one message.
    row = db.scalar(
        select(UnusualNightSetting).where(UnusualNightSetting.user_id == user_id).with_for_update()
    )
    if row is None or not row.enabled:
        return False
    last = row.last_sent_at
    if last is not None and now - (last if last.tzinfo else last.replace(tzinfo=UTC)) < GAP:
        return False  # SQLite hands the time back without its zone; it was stored in UTC
    today = _local_today(db, user_id, now)
    start = today - timedelta(days=BASELINE_NIGHTS)
    frame = load_daily(db, user_id, SOURCE, start, today + timedelta(days=1))
    if frame.empty or last_night(frame, today) is None:
        return False
    found = detect(frame, today)
    if not found:
        return False
    db.add(
        Notification(
            user_id=user_id,  # the person, and no one else, in every path
            kind=KIND,
            title=TITLE[:80],
            body=message(found)[:400],
            link=None,
            created_at=now,
        )
    )
    row.last_sent_at = now
    db.flush()
    return True
