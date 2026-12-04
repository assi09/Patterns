"""The proposed extreme one-night ("sick-style") alert on the 51 LifeSnaps people. An experiment:
no product code is changed. Free, no model. Follows eval/sick_alert_plan_2026-12-02.md, committed
before this script was written.

Run from the repository root: `PYTHONPATH=backend:eval python eval/sick_alert_real.py`.
Writes counts, shares and bounds only (eval/results/sick_alert_real_<date>.json): no person's
values, no ids.

One implementation serves both rules; only the parameters differ. With the current rule's
parameters it must agree with `app.teams.unusual_night.detect` and `eligible` on every night.

Two runs are kept, both under the same frozen plan and thresholds. The first, as first executed,
read temperature with `eval/unusual_night.py`'s `with_temperature`, which then matched the raw
LifeSnaps id against the loader's shortened key ("ls_" + its last 6 characters), so no
temperature reached any person; it is replayed as such (`temperature_not_joined`). The second
joins on that same key (`temperature_by_key`).
"""

import json
import subprocess
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import real_data
from app.teams import unusual_night as module
from scipy.stats import beta

HERE = Path(__file__).parent
PLAN = "eval/sick_alert_plan_2026-12-02.md"
SIGNALS = ("resting_hr", "hrv_ms", "respiratory_rate", "skin_temp_variation_c")
DIRECTION = {"resting_hr": "up", "hrv_ms": "down", "respiratory_rate": "up"}
DIRECTION["skin_temp_variation_c"] = "up"
BASELINE, MIN_BASELINE, MIN_SIGNALS = 28, 14, 3
RULES = {
    "proposed": {
        "far": 1.0,
        "floors": {
            "resting_hr": 8.0,
            "hrv_ms": 15.0,
            "respiratory_rate": 3.0,
            "skin_temp_variation_c": 1.0,
        },
    },
    "current": {
        "far": module.FAR,
        "floors": {metric: floor for metric, (_, floor) in module.SIGNALS.items()},
    },
}
SIZES = {
    "medium": {
        "resting_hr": 5,
        "hrv_ms": -10,
        "respiratory_rate": 1.0,
        "skin_temp_variation_c": 0.5,
    },
    "test_large": {
        "resting_hr": 8,
        "hrv_ms": -15,
        "respiratory_rate": 2.0,
        "skin_temp_variation_c": 1.0,
    },
    "large": {
        "resting_hr": 8,
        "hrv_ms": -15,
        "respiratory_rate": 3.0,
        "skin_temp_variation_c": 1.0,
    },
    "double": {
        "resting_hr": 16,
        "hrv_ms": -30,
        "respiratory_rate": 6.0,
        "skin_temp_variation_c": 2.0,
    },
}
TARGET = 1 / 1000
UNITS = {
    "resting_hr": ("resting heart rate", "bpm"),
    "hrv_ms": ("HRV", "ms"),
    "respiratory_rate": ("breathing rate", "/min"),
    "skin_temp_variation_c": ("skin temperature variation", "°C"),
}
WHY = {
    "medium": "the medium size the current rule was chosen on (eval/unusual_night.py)",
    "test_large": "the large change in backend/tests/test_unusual_night.py",
    "large": "the proposed floors exactly",
    "double": "twice the proposed floors",
}


def planted_changes() -> dict:
    """The planted changes as the plan states them, written into the results."""
    return {
        "sizes": {
            size: {
                "change": ", ".join(
                    f"{UNITS[m][0]} {d:+g} {UNITS[m][1]}" for m, d in plant.items()
                ),
                "why": WHY[size],
            }
            for size, plant in SIZES.items()
        },
        "sizes_raw": SIZES,
        "one_night": "added to one eligible night that did not fire under the rule tested, on "
        "every signal with a reading that night; its 28-night baseline as recorded",
        "two_nights": "the same change added to both nights of an eligible pair (t-1, t) that did "
        "not fire; night t's baseline therefore holds the planted night t-1, as in production",
        "not_changed": "signals without a reading that night stay missing; no clipping",
        "found_means": "the rule fires on the planted night (both nights, two-night variant)",
        "source": "eval/sick_alert_plan_2026-12-02.md, check b",
    }


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], capture_output=True, text=True, check=False, cwd=HERE)
    return out.stdout.strip()


def upper_bound(fires: int, nights: int) -> float | None:
    """Exact one-sided 95% upper bound on the firing rate (Clopper-Pearson)."""
    if not nights:
        return None
    return 1.0 if fires >= nights else float(beta.ppf(0.95, fires + 1, nights - fires))


def is_far(metric: str, value, low, high, rule: dict):
    margin = np.maximum(rule["far"] * (high - low), rule["floors"][metric])
    return value <= low - margin if DIRECTION[metric] == "down" else value >= high + margin


class Person:
    """One person's nights on a full daily index, with each night's usual range."""

    def __init__(self, frame: pd.DataFrame):
        days = pd.date_range(frame.index.min(), frame.index.max(), freq="D")
        self.frame = frame.reindex(days)
        self.days = days
        self.values, self.low, self.high = {}, {}, {}
        for metric in SIGNALS:
            series = (
                self.frame[metric]
                if metric in self.frame.columns
                else pd.Series(np.nan, index=days)
            )
            past = series.shift(1).rolling(BASELINE, min_periods=MIN_BASELINE)
            self.values[metric] = series.to_numpy(float)
            self.low[metric] = past.quantile(0.25).to_numpy(float)
            self.high[metric] = past.quantile(0.75).to_numpy(float)
        self.readable = {m: ~np.isnan(self.values[m]) & ~np.isnan(self.low[m]) for m in SIGNALS}
        self.eligible = sum(self.readable[m].astype(int) for m in SIGNALS) >= MIN_SIGNALS

    def hits(self, rule: dict, plant: dict | None = None) -> np.ndarray:
        """Far signals per night (plant added to that night only, baseline as recorded)."""
        count = np.zeros(len(self.days), dtype=int)
        for m in SIGNALS:
            value = self.values[m] + (plant or {}).get(m, 0.0)
            with np.errstate(invalid="ignore"):
                far = is_far(m, value, self.low[m], self.high[m], rule)
            count += (far & self.readable[m]).astype(int)
        return count

    def fires(self, rule: dict, plant: dict | None = None) -> np.ndarray:
        return self.eligible & (self.hits(rule, plant) >= MIN_SIGNALS)

    def second_night_fires(self, t: int, rule: dict, plant: dict) -> bool:
        """Night t with plant added, against a baseline that holds night t-1 planted too."""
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
            low, high = np.percentile(past, 25), np.percentile(past, 75)
            count += bool(is_far(m, self.values[m][t] + plant.get(m, 0.0), low, high, rule))
        return count >= MIN_SIGNALS


def cross_check(people: list[Person]) -> int:
    """The general code with the current rule's numbers against the module, every night."""
    checked = 0
    fires = [p.fires(RULES["current"]) for p in people]
    for person, fired in zip(people, fires, strict=True):
        for i, day in enumerate(person.days):
            night = day.date()
            assert module.eligible(person.frame, night) == bool(person.eligible[i]), night
            assert bool(module.detect(person.frame, night)) == bool(fired[i]), night
            checked += 1
    return checked


def rate(found: int, of: int) -> dict:
    return {"found": found, "of": of, "share": round(found / of, 4) if of else None}


def false_alarms(fired: int, nights: int, per_person: list[float]) -> dict:
    bound = upper_bound(fired, nights)
    observed = fired / nights if nights else None
    return {
        "fires": fired,
        "eligible_nights": nights,
        "rate": round(observed, 6) if observed is not None else None,
        "per_1000_nights": round(1000 * observed, 3) if observed is not None else None,
        "upper_95": round(bound, 6) if bound is not None else None,
        "upper_95_per_1000": round(1000 * bound, 3) if bound is not None else None,
        "per_person_per_1000_max": round(max(per_person), 2) if per_person else None,
        "per_person_per_1000_median": round(float(np.median(per_person)), 2)
        if per_person
        else None,
        "met_as_observed": observed is not None and observed < TARGET,
        "shown_at_95": bound is not None and bound < TARGET,
        "nights_needed_to_show_with_zero_fires": int(np.ceil(np.log(0.05) / np.log(1 - TARGET))),
    }


def one_night(people: list[Person], name: str) -> dict:
    rule = RULES[name]
    nights = fired = 0
    per_person = []
    found = {size: [0, 0] for size in SIZES}
    for p in people:
        fire = p.fires(rule)
        n = int(p.eligible.sum())
        nights += n
        fired += int(fire.sum())
        if n:
            per_person.append(1000 * fire.sum() / n)
        calm = p.eligible & ~fire
        for size, plant in SIZES.items():
            found[size][0] += int((p.fires(rule, plant) & calm).sum())
            found[size][1] += int(calm.sum())
    return {
        "a_false_alarms": false_alarms(fired, nights, per_person),
        "b_planted_found": {size: rate(*v) for size, v in found.items()},
    }


def two_nights(people: list[Person]) -> dict:
    rule = RULES["proposed"]
    nights = fired = 0
    per_person = []
    found = {size: [0, 0] for size in SIZES}
    for p in people:
        one = p.fires(rule)
        pair = p.eligible[1:] & p.eligible[:-1]
        fire = pair & one[1:] & one[:-1]
        n = int(pair.sum())
        nights += n
        fired += int(fire.sum())
        if n:
            per_person.append(1000 * fire.sum() / n)
        calm = np.flatnonzero(pair & ~fire) + 1  # night t of each calm pair (t-1, t)
        for size, plant in SIZES.items():
            first = p.fires(rule, plant)
            for t in calm:
                found[size][0] += bool(first[t - 1]) and p.second_night_fires(t, rule, plant)
                found[size][1] += 1
    return {
        "a_false_alarms": false_alarms(fired, nights, per_person),
        "b_planted_found": {size: rate(*v) for size, v in found.items()},
    }


def coverage(people: list[Person]) -> dict:
    per_signal = {}
    for m in SIGNALS:
        counts = [int((~np.isnan(p.values[m])).sum()) for p in people]
        per_signal[m] = {
            "people_with_a_reading": sum(c > 0 for c in counts),
            "people_with_14_or_more": sum(c >= MIN_BASELINE for c in counts),
            "nights_with_a_reading": sum(counts),
        }
    patterns = Counter()
    for p in people:
        for i in np.flatnonzero(p.eligible):
            missing = [m for m in SIGNALS if not p.readable[m][i]]
            patterns["all_four" if not missing else f"missing_{missing[0]}"] += 1
    total = sum(patterns.values())
    return {
        "people": len(people),
        "days_in_data": sum(len(p.days) for p in people),
        "per_signal": per_signal,
        "people_with_an_eligible_night": sum(bool(p.eligible.any()) for p in people),
        "eligible_nights_by_readable_signals": dict(patterns),
        "share_of_eligible_nights_needing_all_three_others": round(
            (total - patterns["all_four"]) / total, 4
        )
        if total
        else None,
    }


def agreement(people: list[Person]) -> dict:
    table = Counter()
    for p in people:
        new, old = p.fires(RULES["proposed"]), p.fires(RULES["current"])
        for i in np.flatnonzero(p.eligible):
            table[("proposed" if new[i] else "") + ("+current" if old[i] else "")] += 1
    return {
        "both": table["proposed+current"],
        "proposed_only": table["proposed"],
        "current_only": table["+current"],
        "neither": table[""],
    }


def temperature_not_joined(people: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """What the first run read: a temperature column with no reading in it. It used to import
    `unusual_night.with_temperature`, whose join was fixed on 2026-12-02 (f69336e), after which
    this run silently became a copy of the second (found 2026-12-04)."""
    return {key: frame.assign(skin_temp_variation_c=np.nan) for key, frame in people.items()}


def temperature_by_key(people: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """The temperature column, joined on the loader's key ("ls_" + last 6)."""
    raw = pd.read_csv(
        real_data.LIFESNAPS / "daily_fitbit_sema_df_unprocessed.csv",
        usecols=["id", "date", "daily_temperature_variation"],
        low_memory=False,
    )
    ids = raw["id"].astype(str)
    assert ids.str[-6:].nunique() == ids.nunique()  # the shortened key is still one person
    raw["key"] = "ls_" + ids.str[-6:]
    raw["date"] = pd.to_datetime(raw["date"])
    raw["value"] = pd.to_numeric(raw["daily_temperature_variation"], errors="coerce")
    out = {}
    for key, frame in people.items():
        rows = raw[raw["key"] == key].drop_duplicates("date").set_index("date")["value"]
        out[key] = frame.assign(skin_temp_variation_c=rows.reindex(frame.index))
    return out


def evaluate(frames: dict[str, pd.DataFrame]) -> dict:
    people = [Person(frame) for frame in frames.values()]
    return {
        "nights_checked_against_module": cross_check(people),
        "proposed_one_night": one_night(people, "proposed"),
        "c_proposed_two_nights_in_a_row": two_nights(people),
        "d_coverage": coverage(people),
        "e_current_one_night": one_night(people, "current"),
        "e_same_nights": agreement(people),
    }


def main() -> None:
    loaded = real_data.load_lifesnaps()
    out = {
        "ran": date.today().isoformat(),
        "experiment_only": True,
        "plan": PLAN,
        "plan_commit": git("log", "-1", "--format=%h", "--", "sick_alert_plan_2026-12-02.md"),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "script_uncommitted_changes": bool(
            git("status", "--porcelain", "--", "sick_alert_real.py")
        ),
        "command": "PYTHONPATH=backend:eval python eval/sick_alert_real.py (repository root)",
        "data": "LifeSnaps (Fitbit Sense, 2021), every person real_data.load_lifesnaps() returns",
        "rules": {
            name: {"far": r["far"], "floors": r["floors"], "min_signals": MIN_SIGNALS}
            for name, r in RULES.items()
        },
        "planted_changes": planted_changes(),
        "target": "fewer than 1 fire per 1,000 eligible ordinary person-nights",
        "runs": {
            "1_as_first_executed_temperature_not_joined": evaluate(temperature_not_joined(loaded)),
            "2_temperature_joined_on_the_loader_key": evaluate(temperature_by_key(loaded)),
        },
    }
    path = HERE / "results" / f"sick_alert_real_{out['ran']}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
