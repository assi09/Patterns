"""Why does the check-in rule miss a big planted change on real people, and how do the two
candidate rules compare where they were not yet measured? Free, no model.

Run from the repository root: `PYTHONPATH=backend:eval python eval/checkin_why.py`.
Writes counts only to eval/results/checkin_why_<date>.json.

Three rules, all from `eval/checkin_variants.py` (family A, recovery not a separate signal for the
two candidates):
- `checkin-v1`: production today (the bar: a full usual-range width past its worse edge, 5 of 7
  worn days, recovery counted);
- `safe`: half the width, 5 of 7 days;
- `full v2`: half the width, 4 of 7 days.

1. **Held out, the safe option.** The 21 LifeSnaps people held out by `checkin_variants.py`,
   the same weeks and plants: ordinary weeks fired, and plants found in observable weeks.
2. **Three bad days, made-up people.** The guard in `tests/test_checkin.py` (time asleep -180 min
   and HRV -30 ms on the last 3 days only), over 200 made-up people instead of 30: how often
   each rule fires. The consent promises that a short spell does not raise one.
3. **Why a planted week is missed** (2 h less sleep and 10 more resting beats on all 7 days),
   over every person and eligible week of PMData and LifeSnaps:
   - not observable: time asleep or resting heart rate has fewer than 5 readings on the week's
     worn days, so missing readings alone can explain a miss;
   - in observable weeks the rule missed, which signal fell short; for time asleep, whether the
     person's own bar is beyond reach of the plant: a typical night (the median of the 28 days)
     less 120 min is still above the bar (the lower quartile less the margin), so the plant
     clears it only on nights that were already short. The bar is wide when a person's sleep
     varies a lot from night to night (the margin is the spread of their middle half).
"""

import json
from collections import Counter
from datetime import date, timedelta

import checkin_variants as cv
import pandas as pd
import real_data
from checkin_real import FIRST_CHECK, eligible, observable, planted

from app.analysis.day import with_scores
from app.synthetic import Step, generate
from app.teams import checkin

HERE = __import__("pathlib").Path(__file__).parent
RULES = {
    "checkin-v1": (1.0, 5, True),
    "safe": (0.5, 5, False),
    "full v2": (0.5, 4, False),
}


def held_out_safe() -> dict:
    lifesnaps = real_data.load_lifesnaps()
    chosen = real_data.choose_lifesnaps(lifesnaps)
    held = {k: v for k, v in lifesnaps.items() if k not in chosen}
    cv.CANDIDATES = {name: cv.days_far(*args) for name, args in RULES.items()}
    tally = cv.run(held)
    return {
        name: {"fired": f"{t['fired']}/{t['weeks']}"}
        | {p: f"{t[p][0]}/{t[p][1]}" for p in cv.PLANTS}
        for name, t in tally.items()
    }


def three_bad_days(people: int = 200) -> dict:
    today = date(2026, 10, 26)
    start = today - timedelta(days=2)
    effects = (Step("sleep_minutes", start, -180.0), Step("hrv_ms", start, -30.0))
    out = {}
    for name, args in RULES.items():
        rule = cv.days_far(*args)
        fired = 0
        for seed in range(people):
            frame = with_scores(generate(today - timedelta(days=89), 90, effects, seed=seed).frame)
            fired += bool(rule(frame, today))
        out[name] = f"{fired}/{people}"
    return out


def _signal_days(frame: pd.DataFrame, today: date, metric: str, far: float) -> tuple[int, float]:
    """Worn days of the week past the bar, and the drop a typical night needs to reach it."""
    days, start, end = cv._windows(today)
    worn = checkin._worn(frame, days)
    direction, floor = checkin.SIGNALS[metric]
    before = frame[metric].loc[start:end].dropna()
    if len(before) < checkin.MIN_BASELINE:
        return 0, float("inf")
    low, high = float(before.quantile(0.25)), float(before.quantile(0.75))
    margin = max(far * (high - low), floor)
    values = frame[metric].reindex(days)[worn]
    if direction == "down":
        hit = values <= low - margin
        needed = float(before.median()) - (low - margin)
    else:
        hit = values >= high + margin
        needed = (high + margin) - float(before.median())
    return int(hit.sum()), needed


def why_missed() -> dict:
    people = {**real_data.load_pmdata(), **real_data.load_lifesnaps()}
    out = {name: Counter() for name in RULES}
    for raw in people.values():
        scored = with_scores(raw)
        today = raw.index.min().date() + timedelta(days=FIRST_CHECK)
        last = raw.index.max().date()
        while today <= last:
            cut = scored.loc[: pd.Timestamp(today)]
            if eligible(cut, today):
                for name, (far, need, recovery) in RULES.items():
                    rule = cv.days_far(far, need, recovery)
                    if rule(cut, today):
                        out[name]["already fired"] += 1
                        continue
                    t = out[name]
                    t["weeks"] += 1
                    if not observable(cut, today):
                        t["not observable (missing readings)"] += 1
                        continue
                    t["observable"] += 1
                    frame = planted(raw.loc[: pd.Timestamp(today)], today, 120, 10)
                    if rule(frame, today):
                        t["found"] += 1
                        continue
                    t["missed"] += 1
                    sleep_days, sleep_needed = _signal_days(frame, today, "sleep_minutes", far)
                    hr_days, _ = _signal_days(frame, today, "resting_hr", far)
                    sleep_ok, hr_ok = sleep_days >= need, hr_days >= need
                    if not sleep_ok:
                        # The plant moved every night by 120 min; measure the person's bar on
                        # their own usual nights, before the plant.
                        _, usual_needed = _signal_days(cut, today, "sleep_minutes", far)
                        reach = "beyond 2 h" if usual_needed > 120 else "within 2 h"
                        t[f"sleep short: bar for a typical night {reach}"] += 1
                    if not hr_ok:
                        t["resting HR short"] += 1
                    if sleep_ok and hr_ok:
                        t["both signals met, other rule part"] += 1
                    t["missed: sleep short only"] += (not sleep_ok) and hr_ok
                    t["missed: resting HR short only"] += sleep_ok and not hr_ok
                    t["missed: both short"] += (not sleep_ok) and (not hr_ok)
            today += timedelta(days=7)
    return {name: dict(c) for name, c in out.items()}


def main() -> None:
    out = {
        "ran": date.today().isoformat(),
        "held_out_lifesnaps_21": held_out_safe(),
        "three_bad_days_200_made_up_people": three_bad_days(),
        "why_planted_2h_10bpm_is_missed": why_missed(),
    }
    path = HERE / "results" / f"checkin_why_{date.today().isoformat()}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
