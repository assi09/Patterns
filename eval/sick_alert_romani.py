"""Dr. Romani's version of the sick-style alert on the 51 LifeSnaps people. An experiment: no
product code is changed. Free, no model. Follows eval/sick_alert_romani_plan_2026-12-03.md,
committed before this script was written.

Run from the repository root: `PYTHONPATH=backend:eval python eval/sick_alert_romani.py`.
Writes counts, shares and bounds only (eval/results/sick_alert_romani_<date>.json): no person's
values, no ids.
"""

import json
import random
from collections import Counter
from datetime import date

import numpy as np
import pandas as pd
import real_data
from sick_alert_real import (
    BASELINE,
    DIRECTION,
    HERE,
    MIN_BASELINE,
    MIN_SIGNALS,
    RULES,
    SIGNALS,
    SIZES,
    Person,
    cross_check,
    false_alarms,
    git,
    rate,
    temperature_by_key,
)

PLAN = "eval/sick_alert_romani_plan_2026-12-03.md"
FLOORS = {"resting_hr": 8.0, "respiratory_rate": 3.0, "skin_temp_variation_c": 0.7}
HRV_OPTIONS = ("25%", "2SD", "max(25%,2SD)")
FORMS = ("median", "edge")
FORMULATIONS = [(form, hrv) for form in FORMS for hrv in HRV_OPTIONS]
CHOOSE_ON = "large"
CHECKS = 300


def name(f) -> str:
    return f"{f[0]} / HRV {f[1]}"


class Night(Person):
    """#302's person, with the median and SD of the previous 28 nights as well."""

    def __init__(self, frame: pd.DataFrame):
        super().__init__(frame)
        self.median, self.sd = {}, {}
        for m in SIGNALS:
            series = pd.Series(self.values[m], index=self.days)
            past = series.shift(1).rolling(BASELINE, min_periods=MIN_BASELINE)
            self.median[m] = past.median().to_numpy(float)
            self.sd[m] = past.std(ddof=1).to_numpy(float)

    def hrv_floor(self, option: str, i=slice(None)) -> np.ndarray:
        share = 0.25 * self.median["hrv_ms"][i]
        sds = 2.0 * self.sd["hrv_ms"][i]
        return {"25%": share, "2SD": sds, "max(25%,2SD)": np.maximum(share, sds)}[option]

    def line(self, m: str, f, i=slice(None)) -> np.ndarray:
        form, option = f
        floor = self.hrv_floor(option, i) if m == "hrv_ms" else FLOORS[m]
        down = DIRECTION[m] == "down"
        if form == "median":
            return self.median[m][i] - floor if down else self.median[m][i] + floor
        width = self.high[m][i] - self.low[m][i]
        margin = np.maximum(width, floor)
        return self.low[m][i] - margin if down else self.high[m][i] + margin

    def abnormal(self, f, plant: dict | None = None) -> np.ndarray:
        """At least 3 of 4 signals far that night (plant on that night only)."""
        count = np.zeros(len(self.days), dtype=int)
        for m in SIGNALS:
            value = self.values[m] + (plant or {}).get(m, 0.0)
            line = self.line(m, f)
            with np.errstate(invalid="ignore"):
                far = value <= line if DIRECTION[m] == "down" else value >= line
            count += (far & self.readable[m]).astype(int)
        return self.eligible & (count >= MIN_SIGNALS)

    def second_night(self, t: int, f, plant: dict) -> bool:
        """Night t planted, against a 28-night baseline that holds the planted night t-1."""
        count = 0
        for m in SIGNALS:
            if not self.readable[m][t]:
                continue
            past = self.values[m][max(0, t - BASELINE) : t].copy()
            if not np.isnan(past[-1]):
                past[-1] += plant.get(m, 0.0)
            past = past[~np.isnan(past)]
            if len(past) < MIN_BASELINE:
                continue
            med, sd = float(np.median(past)), float(np.std(past, ddof=1))
            low, high = np.percentile(past, 25), np.percentile(past, 75)
            if m == "hrv_ms":
                floor = {"25%": 0.25 * med, "2SD": 2 * sd, "max(25%,2SD)": max(0.25 * med, 2 * sd)}[
                    f[1]
                ]
            else:
                floor = FLOORS[m]
            down = DIRECTION[m] == "down"
            if f[0] == "median":
                line = med - floor if down else med + floor
            else:
                margin = max(high - low, floor)
                line = low - margin if down else high + margin
            value = self.values[m][t] + plant.get(m, 0.0)
            count += bool(value <= line if down else value >= line)
        return count >= MIN_SIGNALS


def one_night(people: list[Night], f) -> dict:
    nights = fired = 0
    per_person = []
    found = {size: [0, 0] for size in SIZES}
    for p in people:
        fire = p.abnormal(f)
        n = int(p.eligible.sum())
        nights += n
        fired += int(fire.sum())
        if n:
            per_person.append(1000 * fire.sum() / n)
        calm = p.eligible & ~fire
        for size, plant in SIZES.items():
            found[size][0] += int((p.abnormal(f, plant) & calm).sum())
            found[size][1] += int(calm.sum())
    return {
        "a_ordinary": false_alarms(fired, nights, per_person),
        "planted_found": {size: rate(*v) for size, v in found.items()},
    }


def two_nights(people: list[Night], f) -> dict:
    nights = fired = 0
    per_person = []
    found = {size: [0, 0] for size in SIZES}
    for p in people:
        one = p.abnormal(f)
        pair = p.eligible[1:] & p.eligible[:-1]
        fire = pair & one[1:] & one[:-1]
        n = int(pair.sum())
        nights += n
        fired += int(fire.sum())
        if n:
            per_person.append(1000 * fire.sum() / n)
        calm = np.flatnonzero(pair & ~fire) + 1
        for size, plant in SIZES.items():
            first = p.abnormal(f, plant)
            for t in calm:
                found[size][0] += bool(first[t - 1]) and p.second_night(t, f, plant)
                found[size][1] += 1
    return {
        "a_ordinary": false_alarms(fired, nights, per_person),
        "planted_found": {size: rate(*v) for size, v in found.items()},
    }


def check_median_lines(people: list[Night]) -> int:
    """The median-form lines recomputed directly from each raw 28-night window."""
    pick = random.Random(20261203)
    nights = [(p, i) for p in people for i in np.flatnonzero(p.eligible)]
    checked = 0
    for p, i in pick.sample(nights, min(CHECKS, len(nights))):
        for m in SIGNALS:
            if not p.readable[m][i]:
                continue
            past = p.values[m][max(0, i - BASELINE) : i]
            past = past[~np.isnan(past)]
            med, sd = float(np.median(past)), float(np.std(past, ddof=1))
            for option in HRV_OPTIONS:
                if m == "hrv_ms":
                    floor = {"25%": 0.25 * med, "2SD": 2 * sd}.get(option)
                    floor = max(0.25 * med, 2 * sd) if floor is None else floor
                    expected = med - floor
                else:
                    expected = med + FLOORS[m]
                got = float(p.line(m, ("median", option), i))
                assert abs(got - expected) < 1e-9, (m, option)
        checked += 1
    return checked


def coverage(people: list[Night]) -> dict:
    missing = Counter()
    for p in people:
        for i in np.flatnonzero(p.eligible):
            gone = [m for m in SIGNALS if not p.readable[m][i]]
            missing["all_four" if not gone else f"missing_{gone[0]}"] += 1
    pairs = sum(int((p.eligible[1:] & p.eligible[:-1]).sum()) for p in people)
    return {
        "people": len(people),
        "people_with_an_eligible_night": sum(bool(p.eligible.any()) for p in people),
        "eligible_nights": sum(int(p.eligible.sum()) for p in people),
        "eligible_two_night_pairs": pairs,
        "eligible_nights_by_readable_signals": dict(missing),
    }


def against_live(people: list[Night], f) -> dict:
    """The chosen two-night rule against the live one-night message, on the same nights."""
    table = Counter()
    for p in people:
        live = p.fires(RULES["current"])
        one = p.abnormal(f)
        two = np.zeros(len(p.days), bool)
        two[1:] = p.eligible[1:] & p.eligible[:-1] & one[1:] & one[:-1]
        for i in np.flatnonzero(p.eligible):
            table[("two_nights" if two[i] else "") + ("+live" if live[i] else "")] += 1
    return {
        "both": table["two_nights+live"],
        "two_nights_only": table["two_nights"],
        "live_one_night_only": table["+live"],
        "neither": table[""],
    }


def main() -> None:
    loaded = temperature_by_key(real_data.load_lifesnaps())
    thirty = set(real_data.choose_lifesnaps(loaded))
    groups = {
        "tuning_30": [Night(fr) for k, fr in loaded.items() if k in thirty],
        "reported_apart_21": [Night(fr) for k, fr in loaded.items() if k not in thirty],
    }
    everyone = groups["tuning_30"] + groups["reported_apart_21"]
    module_nights = cross_check(everyone)
    lines_checked = check_median_lines(everyone)

    results = {}
    for f in FORMULATIONS:
        results[name(f)] = {
            g: {"two_nights": two_nights(people, f), "one_night_reference": one_night(people, f)}
            for g, people in groups.items()
        }
        print("done", name(f), flush=True)

    def tuning(f):
        return results[name(f)]["tuning_30"]["two_nights"]

    admissible = [f for f in FORMULATIONS if tuning(f)["a_ordinary"]["met_as_observed"]]
    chosen = max(
        admissible,
        key=lambda f: (
            tuning(f)["planted_found"][CHOOSE_ON]["found"],
            -tuning(f)["a_ordinary"]["fires"],
            f[0] == "median",
            f[1] == "25%",
        ),
        default=None,
    )
    passes = bool(
        chosen
        and results[name(chosen)]["reported_apart_21"]["two_nights"]["a_ordinary"][
            "met_as_observed"
        ]
    )
    out = {
        "ran": date.today().isoformat(),
        "experiment_only": True,
        "plan": PLAN,
        "plan_commit": git(
            "log", "-1", "--format=%h", "--", "sick_alert_romani_plan_2026-12-03.md"
        ),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "script_uncommitted_changes": bool(
            git("status", "--porcelain", "--", "sick_alert_romani.py")
        ),
        "command": "PYTHONPATH=backend:eval python eval/sick_alert_romani.py (repository root)",
        "data": "LifeSnaps (Fitbit Sense, 2021), temperature joined on the loader key",
        "floors": FLOORS,
        "hrv_options": list(HRV_OPTIONS),
        "planted_sizes": SIZES,
        "target": "fewer than 1 fire per 1,000 eligible two-night pairs, met as observed",
        "integrity": {
            "nights_agreeing_with_unusual_night_module": module_nights,
            "nights_with_median_lines_recomputed": lines_checked,
        },
        "coverage": {g: coverage(people) for g, people in groups.items()},
        "formulations": results,
        "admissible_on_tuning": [name(f) for f in admissible],
        "chosen": name(chosen) if chosen else None,
        "passes_on_the_21": passes,
        "chosen_against_live_one_night_message": {
            g: against_live(people, chosen) for g, people in groups.items()
        }
        if chosen
        else None,
    }
    path = HERE / "results" / f"sick_alert_romani_{out['ran']}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print("admissible:", out["admissible_on_tuning"])
    print("chosen:", out["chosen"], "passes on the 21:", passes)
    print("integrity:", out["integrity"])


if __name__ == "__main__":
    main()
