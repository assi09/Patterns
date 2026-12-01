"""The one-night rule (`app.teams.unusual_night`) on real people. Free, no model.

Run from the repository root: `PYTHONPATH=backend:eval python eval/unusual_night.py`.
Follows the plan frozen before this script was written (eval/plan_alerts_2026-12-01.md, section B):

- Data: PMData and LifeSnaps from the git-ignored `data/eval/`. LifeSnaps' temperature column
  (`daily_temperature_variation`) is read here as the skin temperature variation; its definition
  is not the Google API's (it is not centred on zero), but each night is compared with the
  person's own nights, so a constant offset does not matter.
- Tuning set: PMData and the 30 LifeSnaps people of `real_data.choose_lifesnaps`. Held out: the
  other LifeSnaps people, run once after the choice.
- Candidates: FAR in `unusual_night.CANDIDATES`; floors and 2 signals fixed.
- Per candidate, on eligible nights: firing on ordinary nights; planted changes of three sizes on
  nights that did not fire; resting heart rate +8 alone.
- Admissible: at most 1 firing in 30 eligible ordinary nights, and resting heart rate alone firing
  on at most 1 in 100 (the plan: "one signal must not be enough"). Chosen: the most medium plants
  found; ties to the fewer firings. No admissible candidate: no rule ships.

Prints and writes counts only (eval/results/unusual_night_<date>.json); no person's values.
"""

import json
import random
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import real_data
from app.teams import unusual_night as rule

HERE = Path(__file__).parent
SIZES = {
    "small": {"resting_hr": 3, "hrv_ms": -5, "respiratory_rate": 0.5, "skin_temp_variation_c": 0.3},
    "medium": {"resting_hr": 5, "hrv_ms": -10, "respiratory_rate": 1.0, "skin_temp_variation_c": 0.5},
    "large": {"resting_hr": 8, "hrv_ms": -15, "respiratory_rate": 2.0, "skin_temp_variation_c": 1.0},
}
ALONE = {"resting_hr": 8}
BUDGET = 1 / 30
ALONE_BUDGET = 1 / 100
CHECKS = 300  # nights checked against the module, per run


def with_temperature(people: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    raw = pd.read_csv(
        real_data.LIFESNAPS / "daily_fitbit_sema_df_unprocessed.csv",
        usecols=["id", "date", "daily_temperature_variation"],
        low_memory=False,
    )
    raw["date"] = pd.to_datetime(raw["date"])
    raw["value"] = pd.to_numeric(raw["daily_temperature_variation"], errors="coerce")
    out = {}
    for pid, frame in people.items():
        rows = raw[raw["id"] == pid].drop_duplicates("date").set_index("date")["value"]
        out[pid] = frame.assign(skin_temp_variation_c=rows.reindex(frame.index))
    return out


def usual(frame: pd.DataFrame) -> dict[str, tuple[pd.Series, pd.Series, pd.Series]]:
    """Per signal and night: the value, and the 25th and 75th percentiles of the 28 nights before
    (NaN with fewer than MIN_BASELINE of them). The frame is put on a full daily index first, so a
    28-row window is 28 nights."""
    days = pd.date_range(frame.index.min(), frame.index.max(), freq="D")
    full = frame.reindex(days)
    out = {}
    for metric in rule.SIGNALS:
        if metric not in full.columns:
            continue
        past = full[metric].shift(1).rolling(rule.BASELINE_NIGHTS, min_periods=rule.MIN_BASELINE)
        out[metric] = (full[metric], past.quantile(0.25), past.quantile(0.75))
    return out


def far_matrix(ranges: dict, far: float, plant: dict[str, float] | None = None) -> pd.DataFrame:
    """True where a signal is far that night (after adding `plant` to it), NaN where unreadable."""
    cols = {}
    for metric, (value, low, high) in ranges.items():
        direction, floor = rule.SIGNALS[metric]
        moved = value + (plant or {}).get(metric, 0.0)
        margin = np.maximum(far * (high - low), floor)
        hit = moved <= low - margin if direction == "down" else moved >= high + margin
        readable = value.notna() & low.notna()
        cols[metric] = hit.where(readable)
    return pd.DataFrame(cols)


def tally(people: dict[str, pd.DataFrame], far: float) -> dict:
    nights = fired = 0
    found = {size: [0, 0] for size in SIZES}
    alone = [0, 0]
    per_person = []
    for frame in people.values():
        ranges = usual(frame)
        if len(ranges) < rule.MIN_SIGNALS:
            continue
        base = far_matrix(ranges, far)
        readable = base.notna().sum(axis=1) >= rule.MIN_SIGNALS
        fire = (base.fillna(False).astype(bool).sum(axis=1) >= rule.MIN_SIGNALS) & readable
        nights += int(readable.sum())
        fired += int(fire.sum())
        if readable.sum():
            per_person.append(30 * fire.sum() / readable.sum())
        calm = readable & ~fire
        for size, plant in SIZES.items():
            moved = far_matrix(ranges, far, plant)
            hit = moved.fillna(False).astype(bool).sum(axis=1) >= rule.MIN_SIGNALS
            found[size][0] += int((hit & calm).sum())
            found[size][1] += int(calm.sum())
        if "resting_hr" in ranges:
            moved = far_matrix(ranges, far, ALONE)
            hit = moved.fillna(False).astype(bool).sum(axis=1) >= rule.MIN_SIGNALS
            had = calm & base["resting_hr"].notna()
            alone[0] += int((hit & had).sum())
            alone[1] += int(had.sum())
    return {
        "eligible_nights": nights,
        "fired": fired,
        "fired_rate": round(fired / nights, 4) if nights else None,
        "per_person_per_30_nights_max": round(float(max(per_person)), 2) if per_person else None,
        "per_person_per_30_nights_median": round(float(np.median(per_person)), 2)
        if per_person
        else None,
        "people_eligible": len(per_person),
        "planted_found": {size: f"{hit}/{of}" for size, (hit, of) in found.items()},
        "resting_hr_alone": f"{alone[0]}/{alone[1]}",
        "_alone": alone,
        "_medium": found["medium"],
    }


def check_against_module(people: dict[str, pd.DataFrame], far: float) -> int:
    """The fast tally must agree with the module night by night: sample nights, compare."""
    pick = random.Random(20261201)
    checked = 0
    names = sorted(people)
    while checked < CHECKS:
        frame = people[pick.choice(names)]
        night = pick.choice(list(frame.index)).date()
        expected = bool(rule.detect(frame, night, far))
        ranges = usual(frame)
        if len(ranges) < rule.MIN_SIGNALS:
            continue
        base = far_matrix(ranges, far)
        stamp = pd.Timestamp(night)
        row = base.loc[stamp]
        fast = bool(row.notna().sum() >= rule.MIN_SIGNALS and row.fillna(False).sum() >= 2)
        assert fast == expected, (night, far)
        assert rule.eligible(frame, night) == bool(row.notna().sum() >= rule.MIN_SIGNALS)
        checked += 1
    return checked


def admissible(result: dict) -> bool:
    alone_hit, alone_of = result["_alone"]
    return (
        result["eligible_nights"] > 0
        and result["fired"] / result["eligible_nights"] <= BUDGET
        and (alone_of == 0 or alone_hit / alone_of <= ALONE_BUDGET)
    )


def public(result: dict) -> dict:
    return {k: v for k, v in result.items() if not k.startswith("_")}


def main() -> None:
    lifesnaps = with_temperature(real_data.load_lifesnaps())
    chosen30 = real_data.choose_lifesnaps(lifesnaps)
    tuning = {**real_data.load_pmdata(), **chosen30}
    held_out = {k: v for k, v in lifesnaps.items() if k not in chosen30}

    checked = sum(check_against_module(tuning, far) for far in rule.CANDIDATES)
    results = {far: tally(tuning, far) for far in rule.CANDIDATES}
    ok = [far for far in rule.CANDIDATES if admissible(results[far])]
    choice = (
        max(ok, key=lambda far: (results[far]["_medium"][0], -results[far]["fired"]))
        if ok
        else None
    )
    out = {
        "ran": date.today().isoformat(),
        "plan": "eval/plan_alerts_2026-12-01.md (section B)",
        "rule": rule.RULE,
        "people": {"tuning": len(tuning), "held_out": len(held_out)},
        "checked_against_module": checked,
        "tuning": {str(far): public(r) for far, r in results.items()},
        "admissible": [str(far) for far in ok],
        "chosen": None if choice is None else str(choice),
        "held_out": None,
    }
    if "--tuning-only" in sys.argv:  # the held-out people are not looked at
        out["held_out"] = "not run (--tuning-only)"
        path = HERE / "results" / f"unusual_night_{out['rule']}_tuning_{out['ran']}.json"
        path.write_text(json.dumps(out, indent=1) + "\n")
        print(json.dumps(out, indent=1))
        return
    out["held_out"] = None if choice is None else public(tally(held_out, choice))
    path = HERE / "results" / f"unusual_night_{out['ran']}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
