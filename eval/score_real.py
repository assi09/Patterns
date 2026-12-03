"""The experimental weekly score (`app.analysis.weekly_score`) on the 51 LifeSnaps people. Free, no
model. Follows eval/score_plan_2026-12-02.md, committed before this script was written.

Run from the repository root: `PYTHONPATH=backend:eval python eval/score_real.py`.
Writes counts and shares only (eval/results/score_real_<date>.json): no person's values, no ids.
"""

import json
import random
import subprocess
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import real_data
from app.analysis.evidence import Window
from app.analysis.weekly_score import DEFAULT_WEEKLY_SCORE, WeeklyScoreConfig, weekly_score

HERE = Path(__file__).parent
PLAN = "eval/score_plan_2026-12-02.md"
FIRST_CHECK = 35  # days after the person's first day: 28 for the baseline, 7 for the week
WEEK_DAYS, BASELINE_DAYS = 7, 28
MIN_WEEK_VALUES, MIN_BASELINE_VALUES = 4, 14
CLASSES = ("worse", "steady", "better")
SIZES = {
    "small": {"sleep_minutes": -30, "hrv_ms": -5, "resting_hr": 3},
    "medium": {"sleep_minutes": -60, "hrv_ms": -10, "resting_hr": 5},
    "large": {"sleep_minutes": -120, "hrv_ms": -15, "resting_hr": 10},
}
CLIP_AT_ZERO = ("sleep_minutes", "hrv_ms")
UNITS = {"sleep_minutes": "min", "hrv_ms": "ms", "resting_hr": "bpm"}
LABELS = {"sleep_minutes": "time asleep", "hrv_ms": "HRV", "resting_hr": "resting heart rate"}


def planted_changes() -> dict:
    """The planted changes as the plan states them, written into the results."""
    return {
        "sizes": {
            size: ", ".join(f"{LABELS[m]} {d:+g} {UNITS[m]}" for m, d in plant.items())
            for size, plant in SIZES.items()
        },
        "sizes_raw": SIZES,
        "applied_to": "every eligible person-week whose class with the main config is not worse",
        "days_changed": "all 7 days of the week, each day that has a value; the 28-day baseline "
        "is untouched",
        "metrics_changed": "time asleep, HRV and resting heart rate together, each in its worse "
        "direction; breathing rate and steps unchanged",
        "clipping": "time asleep and HRV clipped at 0 after the change",
        "found_means": "the week's class with the main config becomes worse",
        "source": "eval/score_plan_2026-12-02.md, check e; sizes as in eval/checkin_real.py "
        "(sleep, resting heart rate) and eval/unusual_night.py (HRV)",
    }


STEP = 0.10
BAND_TARGET = 0.80
SENSITIVITY_TARGET = 0.05
CHECKS = 200
MAIN = DEFAULT_WEEKLY_SCORE
NAMES = [name for name, _, _ in MAIN.metrics]


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], capture_output=True, text=True, check=False, cwd=HERE)
    return out.stdout.strip()


def summaries(frame: pd.DataFrame, day: date, plant: dict[str, float] | None = None):
    """Week means, baseline means and baseline daily SDs of the metrics available that week."""
    week = pd.date_range(day - timedelta(days=WEEK_DAYS - 1), day)
    base = pd.date_range(week[0] - timedelta(days=BASELINE_DAYS), week[0] - timedelta(days=1))
    means, usual, sds = {}, {}, {}
    for metric in NAMES:
        if metric not in frame.columns:
            continue
        values = frame[metric].reindex(week)
        if plant and metric in plant:
            values = values + plant[metric]  # only days with a value move; NaN stays NaN
            if metric in CLIP_AT_ZERO:
                values = values.clip(lower=0)
        before = frame[metric].reindex(base).dropna()
        if values.notna().sum() < MIN_WEEK_VALUES or len(before) < MIN_BASELINE_VALUES:
            continue
        sd = float(before.std(ddof=1))
        if not sd > 0:
            continue
        means[metric], usual[metric], sds[metric] = float(values.mean()), float(before.mean()), sd
    windows = (
        Window(start=week[0].date(), end=day),
        Window(start=base[0].date(), end=base[-1].date()),
    )
    return (means, usual, sds), windows


def score(parts, windows, config: WeeklyScoreConfig = MAIN):
    names = {name for name, _, _ in config.metrics}
    means, usual, sds = ({k: v for k, v in d.items() if k in names} for d in parts)
    week, base = windows
    return weekly_score(means, usual, sds, week, base, config).stats


def config_with(weights: dict[str, float]) -> WeeklyScoreConfig:
    """MAIN's directions, band, cap and minimum with new weights; a zero weight drops the metric."""
    rows = tuple((n, weights[n], s) for n, _, s in MAIN.metrics if weights.get(n, 0) > 1e-12)
    return WeeklyScoreConfig(metrics=rows, cap=MAIN.cap, band=MAIN.band, minimum_metrics=3)


def moved(metric: str, delta: float) -> dict[str, float]:
    """The plan's rescaling: metric's weight + delta, the others scaled to keep the sum at 1."""
    old = {n: w for n, w, _ in MAIN.metrics}
    new = max(0.0, round(old[metric] + delta, 10))
    scale = (1 - new) / (1 - old[metric])
    out = {n: (new if n == metric else w * scale) for n, w in old.items()}
    total = sum(out.values())
    return {n: w / total for n, w in out.items()}  # removes float drift only


def dropped(metric: str) -> dict[str, float]:
    rest = {n: w for n, w, _ in MAIN.metrics if n != metric}
    total = sum(rest.values())
    return {n: w / total for n, w in rest.items()}


def compare(weeks: list, config: WeeklyScoreConfig) -> dict:
    table = Counter()
    unclassifiable = 0
    for parts, windows, main in weeks:
        other = score(parts, windows, config)["class"]
        unclassifiable += other is None
        table[(main, other)] += 1
    n = len(weeks)
    changed = sum(c for (a, b), c in table.items() if a != b)
    return {
        "weights": {name: round(w, 4) for name, w, _ in config.metrics},
        "changed": changed,
        "of": n,
        "changed_share": round(changed / n, 4) if n else None,
        "became_unclassifiable": unclassifiable,
        "table_main_to_variant": {
            f"{a}->{b}": c for (a, b), c in sorted(table.items(), key=lambda kv: str(kv[0]))
        },
    }


def by_hand(stats: dict) -> str | None:
    parts = stats["parts"]
    if len(parts) < MAIN.minimum_metrics:
        return None
    total = sum(p["weight"] for p in parts.values())
    value = sum(p["weight"] * max(-MAIN.cap, min(MAIN.cap, p["z"])) for p in parts.values()) / total
    return "worse" if value <= -MAIN.band else "better" if value >= MAIN.band else "steady"


def main() -> None:
    people = real_data.load_lifesnaps()
    checked = 0
    available = Counter()
    metric_counts = Counter()
    weeks = []  # (summaries, windows, main class) of eligible weeks; in memory only
    values = []
    people_eligible = set()
    planted = {size: [0, 0, 0] for size in SIZES}  # found among not-worse, of, already worse
    for pid, frame in people.items():
        day = frame.index.min().date() + timedelta(days=FIRST_CHECK)
        last = frame.index.max().date()
        while day <= last:
            checked += 1
            parts, windows = summaries(frame, day)
            for metric in parts[0]:
                available[metric] += 1
            stats = score(parts, windows)
            if stats["class"] is not None:
                people_eligible.add(pid)
                weeks.append((parts, windows, stats["class"]))
                values.append(stats["weighted_change"])
                metric_counts[len(parts[0])] += 1
                for size, plant in SIZES.items():
                    if stats["class"] == "worse":
                        planted[size][2] += 1
                        continue
                    after = score(*summaries(frame, day, plant))["class"]
                    planted[size][0] += after == "worse"
                    planted[size][1] += 1
            day += timedelta(days=7)

    n = len(weeks)
    shares = Counter(main for _, _, main in weeks)
    arr = np.array(values)
    steady_share = shares["steady"] / n
    sensitivity = {}
    for metric in NAMES:
        for sign, label in ((1, "+10"), (-1, "-10")):
            result = compare(weeks, config_with(moved(metric, sign * STEP)))
            result["removes_the_metric"] = metric not in result["weights"]
            result["meets_target"] = result["changed_share"] < SENSITIVITY_TARGET
            sensitivity[f"{metric} {label}"] = result
    equal = compare(weeks, config_with({name: 0.2 for name in NAMES}))
    equal["agreement_share"] = round(1 - equal["changed_share"], 4)
    leave_out = {metric: compare(weeks, config_with(dropped(metric))) for metric in NAMES}

    pick = random.Random(20261202)
    sample = pick.sample(weeks, min(CHECKS, n))
    for parts, windows, main_class in sample:
        stats = score(parts, windows)
        assert by_hand(stats) == stats["class"] == main_class

    out = {
        "ran": date.today().isoformat(),
        "plan": PLAN,
        "plan_commit": git("log", "-1", "--format=%h", "--", "score_plan_2026-12-02.md"),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "script_uncommitted_changes": bool(git("status", "--porcelain", "--", "score_real.py")),
        "command": "PYTHONPATH=backend:eval python eval/score_real.py (from the repository root)",
        "config": {
            "weights": {name: w for name, w, _ in MAIN.metrics},
            "directions": {name: s for name, _, s in MAIN.metrics},
            "cap": MAIN.cap,
            "band": MAIN.band,
            "minimum_metrics": MAIN.minimum_metrics,
        },
        "data": "LifeSnaps (Fitbit Sense, 2021), every person real_data.load_lifesnaps() returns",
        "people": len(people),
        "planted_changes": planted_changes(),
        "recomputed_by_hand": len(sample),
        "a_band": {
            "eligible_person_weeks": n,
            "people_with_an_eligible_week": len(people_eligible),
            "counts": {c: shares[c] for c in CLASSES},
            "shares": {c: round(shares[c] / n, 4) for c in CLASSES},
            "target": "at least 80% steady",
            "met": steady_share >= BAND_TARGET,
            "weighted_change": {
                "p5": round(float(np.percentile(arr, 5)), 3),
                "median": round(float(np.median(arr)), 3),
                "p95": round(float(np.percentile(arr, 95)), 3),
                "share_at_or_beyond_0.5": round(float(np.mean(np.abs(arr) >= 0.5)), 4),
                "share_at_or_beyond_1.0": round(float(np.mean(np.abs(arr) >= 1.0)), 4),
            },
        },
        "b_weight_sensitivity": {
            "target": "under 5% class changes for each perturbation",
            "met_for_all": all(r["meets_target"] for r in sensitivity.values()),
            "perturbations": sensitivity,
        },
        "c_equal_weights": equal,
        "d_leave_one_out": leave_out,
        "e_planted": {
            "sizes": SIZES,
            "found_worse_among_not_already_worse": {
                size: {
                    "found": f,
                    "of": o,
                    "share": round(f / o, 4) if o else None,
                }
                for size, (f, o, _) in planted.items()
            },
            "worse_over_all_eligible_counting_already_worse": {
                size: round((f + w) / n, 4) for size, (f, _, w) in planted.items()
            },
        },
        "f_too_little_data": {
            "person_weeks_checked": checked,
            "eligible_person_weeks": n,
            "not_classifiable": checked - n,
            "people_with_no_eligible_week": len(people) - len(people_eligible),
            "metric_available_share_of_checked_weeks": {
                m: round(available[m] / checked, 4) for m in NAMES
            },
            "eligible_weeks_by_metric_count": {str(k): metric_counts[k] for k in (3, 4, 5)},
        },
    }
    path = HERE / "results" / f"score_real_{out['ran']}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
