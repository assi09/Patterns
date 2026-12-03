"""checkin-v4: every formulation of Dr. Romani's weekly check-in numbers against checkin-v3, on the
same real people and the same synthetic cases. Free, no model.

Run from the repository root (needs the git-ignored research data under data/eval/, as
eval/checkin_real.py):

    FA_SENTRY_DSN= PYTHONPATH=backend:eval:backend/tests python eval/checkin_v4_compare.py

Writes eval/results/checkin_v4_compare_<date>.json: counts only, no person's id or value.

Why this exists. Dr. Romani's review (2026-12-03, docs/expert-feedback.md) amended the check-in
rule: sleep -60 min or 1 SD below; HRV -15 to -20% from baseline or -1 SD of the 28 days; resting
heart rate +6 or +7; "2 of 3 signals off on at least 4 of 7 days" kept. Her numbers are drops from
the person's baseline; v1-v3 measured past the edge of the usual range (25th/75th percentile) by
max(half its width, a floor), a stricter bar than it reads. This script compares, under identical
conditions:

1. **Grid** (per-signal counting, as v1-v3: each signal far on 4 of 7 days, 2 signals): sleep
   {edge 45, edge 60, 60, 1 SD, max(60, 1 SD)} x HRV {edge 8 ms, edge 15%, 15%, 20%, 1 SD,
   max(15%, 1 SD), max(20%, 1 SD)} x resting HR {edge 5, edge 6, +6, +7, max(6, 1 SD),
   max(7, 1 SD)}, edge forms only with edge forms: 68 formulations.
2. **Day logic**: per-signal counting against simultaneous counting (a day counts only when at
   least 2 signals are abnormal on that same day; 4 such days of 7), for v3 and the two leading
   formulations of her numbers.
3. **Misses**: every planted week the formulation did not find, by one cause each.

**Acceptance criteria, unchanged and fixed before this comparison:** from eval/checkin_variants.py
(2026-11-26), on the tuning set (PMData 16 + the 30 LifeSnaps people of the evaluation): fires on at
most 1 in 200 eligible ordinary weeks; "sleep alone" (120 min less sleep, nothing else) at most 1
in 100; the choice among admissible formulations is the one finding the most planted changes of
90 min less sleep and 8 more resting beats. From backend/tests/test_checkin.py: calm synthetic
people under 0.5% of windows; a planted extreme week found at least 95/100; one signal alone and
one bad night at most 1/30; three bad days at most 15/200. The other 21 LifeSnaps people are
reported apart and were not used to choose. They are not untouched: they were the held-out set of
the 2026-11-26 comparison and were reported in the 2026-11-28 and 2026-12-01 runs.

**Weeks** are those of eval/checkin_real.py: a check every 7 days from 35 days after a person's
first day, the data cut as a sync would leave it, eligible as there. A planted change is measured
only on eligible weeks the formulation did not already fire on, so its denominator is the eligible
weeks minus the ordinary alerts (for example 402 eligible tuning weeks, 1 fired, 401 planted).
"Complete" weeks have all 7 days worn and time asleep and resting heart rate read on all 7; the
others are "partial". The planted change (eval/checkin_real.py) moves time asleep and resting heart
rate only; HRV keeps its recorded values and can still qualify on its own.

Three different things are measured here, and none is clinical validity: **rule correctness** (the
rule fires exactly when its conditions hold: deterministic tests in backend/tests/test_checkin.py,
and this script's own implementation agrees with `app.teams.checkin.detect` on every week, checked
below); **detection of planted changes** (an empirical rate on real recordings with a known change
added); and **firing on ordinary weeks** (unlabelled weeks, so a firing rate, not a false-alarm
rate). Whether an alert means someone needed a check-in is not measured by any of them.
"""

import itertools
import json
import subprocess
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import real_data
from app.analysis.day import with_scores
from app.synthetic import Step
from app.teams import checkin
from checkin_real import FIRST_CHECK, SIZES, SLEEP_ONLY, eligible, observable, planted

sys.path.insert(0, str(Path(__file__).parents[1] / "backend" / "tests"))
import test_checkin as unit

HERE = Path(__file__).parent
SIGNALS = ("sleep_minutes", "hrv_ms", "resting_hr")
WORSE = {"sleep_minutes": "down", "hrv_ms": "down", "resting_hr": "up"}
PLANTS = [(f"{s}min_{r}bpm", s, r) for s, r in SIZES] + [("sleep_only", SLEEP_ONLY, 0)]
BUDGET, SLEEP_ALONE_MAX = 1 / 200, 1 / 100  # eval/checkin_variants.py

# Option -> (form, fixed amount, share of the median, standard deviations). "edge": past the 25th
# or 75th percentile by max(half the range width, fixed + share); "base": from the median by
# max(fixed + share, sds x SD).
OPTIONS = {
    "sleep_minutes": {
        "edge45": ("edge", 45, 0, 0),
        "edge60": ("edge", 60, 0, 0),
        "60": ("base", 60, 0, 0),
        "1SD": ("base", 0, 0, 1),
        "max(60,1SD)": ("base", 60, 0, 1),
    },
    "hrv_ms": {
        "edge8": ("edge", 8, 0, 0),
        "edge15%": ("edge", 0, 0.15, 0),
        "15%": ("base", 0, 0.15, 0),
        "20%": ("base", 0, 0.20, 0),
        "1SD": ("base", 0, 0, 1),
        "max(15%,1SD)": ("base", 0, 0.15, 1),
        "max(20%,1SD)": ("base", 0, 0.20, 1),
    },
    "resting_hr": {
        "edge5": ("edge", 5, 0, 0),
        "edge6": ("edge", 6, 0, 0),
        "+6": ("base", 6, 0, 0),
        "+7": ("base", 7, 0, 0),
        "max(6,1SD)": ("base", 6, 0, 1),
        "max(7,1SD)": ("base", 7, 0, 1),
    },
}
GRID = [
    v
    for v in itertools.product(*(OPTIONS[m] for m in SIGNALS))
    if len({o.startswith("edge") for o in v}) == 1
]
V3 = ("edge45", "edge8", "edge5")
LEADING = [V3, ("60", "20%", "+7"), ("60", "max(20%,1SD)", "+7")]
CHOSEN = ("60", "20%", "+7")  # checkin-v4, simultaneous


def flags(frame: pd.DataFrame, today: date):
    """Per signal and option, which worn days of the week are abnormal; with the readings and
    whether a baseline exists. None when the rule cannot be applied (`checkin.checkable`)."""
    if checkin.checkable(frame, today) is not None:
        return None
    last = frame.index.max().date()
    start = last - timedelta(days=checkin.WINDOW_DAYS - 1)
    usual = (start - timedelta(days=checkin.BASELINE_DAYS), start - timedelta(days=1))
    days = pd.date_range(start, last)
    worn = checkin._worn(frame, days)
    n = int(worn.sum())
    out = {"worn": n}
    for m in SIGNALS:
        options = OPTIONS[m]
        info = {
            "base": False,
            "readings": 0,
            "by_option": {k: np.zeros(n, bool) for k in options},
        }
        if m in frame.columns:
            values = frame[m].reindex(days)[worn].to_numpy(dtype=float)
            info["readings"] = int(np.isfinite(values).sum())
            before = (
                frame[m].loc[pd.Timestamp(usual[0]) : pd.Timestamp(usual[1])].dropna()
            )
            if len(before) >= checkin.MIN_BASELINE:
                info["base"] = True
                med, sd = float(before.median()), float(before.std(ddof=1))
                low, high = float(before.quantile(0.25)), float(before.quantile(0.75))
                for k, (form, fixed, share, sds) in options.items():
                    amount = fixed + share * med
                    if form == "edge":
                        margin = max(0.5 * (high - low), amount)
                        line = low - margin if WORSE[m] == "down" else high + margin
                        reach = (med - line) if WORSE[m] == "down" else (line - med)
                    else:
                        margin = max(amount, sds * sd)
                        line = med - margin if WORSE[m] == "down" else med + margin
                        reach = margin
                    with np.errstate(invalid="ignore"):
                        hit = values <= line if WORSE[m] == "down" else values >= line
                    info["by_option"][k] = np.nan_to_num(hit).astype(bool)
                    info.setdefault("reach", {})[k] = reach
        out[m] = info
    return out


def matrix(f, variant) -> np.ndarray:
    return np.stack([f[m]["by_option"][o] for m, o in zip(SIGNALS, variant)], axis=1)


def per_signal(f, variant) -> bool:
    if f is None:
        return False
    far_days = matrix(f, variant).sum(axis=0)
    return int((far_days >= checkin.DAYS_FAR).sum()) >= checkin.MIN_SIGNALS


def simultaneous(f, variant) -> bool:
    if f is None:
        return False
    together = matrix(f, variant).sum(axis=1) >= checkin.MIN_SIGNALS
    return int(together.sum()) >= checkin.DAYS_FAR


LOGIC = {"per-signal": per_signal, "simultaneous": simultaneous}


def complete(f) -> bool:
    return (
        f is not None
        and f["worn"] == checkin.WINDOW_DAYS
        and f["sleep_minutes"]["readings"] == checkin.WINDOW_DAYS
        and f["resting_hr"]["readings"] == checkin.WINDOW_DAYS
    )


def miss_cause(f, variant, logic: str) -> str:
    """One cause per missed planted week, the first that applies."""
    if f is None:
        return "missing data: the rule could not be applied"
    usable = [
        m for m in SIGNALS if f[m]["base"] and f[m]["readings"] >= checkin.DAYS_FAR
    ]
    if len(usable) < checkin.MIN_SIGNALS:
        return "missing data: fewer than 2 signals readable on 4 worn days"
    M = matrix(f, variant)
    far_days = dict(zip(SIGNALS, M.sum(axis=0)))
    qualifying = [m for m in usable if far_days[m] >= checkin.DAYS_FAR]
    if logic == "simultaneous":
        together = int((M.sum(axis=1) >= checkin.MIN_SIGNALS).sum())
        if len(qualifying) >= checkin.MIN_SIGNALS:
            return (
                "same-day requirement: 2 signals far on 4+ days each, but not together"
            )
        if together == checkin.DAYS_FAR - 1:
            return "4-of-7 requirement: 3 days with 2 signals together"
    else:
        near = [m for m in usable if far_days[m] >= checkin.DAYS_FAR - 1]
        if len(near) >= checkin.MIN_SIGNALS and not qualifying:
            return "4-of-7 requirement: 2 signals far on 3 days"
    if len(qualifying) == 1:
        other = [m for m in ("sleep_minutes", "resting_hr") if m not in qualifying]
        m = other[0] if other else "hrv_ms"
        reach = f[m].get("reach", {}).get(dict(zip(SIGNALS, variant))[m])
        planted_size = {"sleep_minutes": 120, "resting_hr": 10}.get(m, 0)
        if f[m]["readings"] < checkin.DAYS_FAR:
            why = "too few readings"
        elif reach is not None and reach > planted_size:
            why = "its line is further from the median than the planted change"
        else:
            why = "line within reach of the change; the person's own day-to-day swings kept days short"
        return f"2-of-3 requirement: only one signal qualified; {m} did not ({why})"
    return "threshold: neither planted signal reached its line on enough days"


def real_runs(people: dict[str, dict[str, pd.DataFrame]]) -> dict:
    """Every week once; every formulation and logic counted from the same flags."""
    keys = [(v, "per-signal") for v in GRID] + [(v, "simultaneous") for v in LEADING]
    out = {g: {k: Counter() for k in keys} for g in people}
    misses = {g: {k: Counter() for k in keys if k[0] in LEADING} for g in people}
    coverage = {g: Counter() for g in people}
    for group, members in people.items():
        for raw in members.values():
            scored = with_scores(raw)
            today = raw.index.min().date() + timedelta(days=FIRST_CHECK)
            while today <= raw.index.max().date():
                cut = scored.loc[: pd.Timestamp(today)]
                if eligible(cut, today):
                    base = flags(cut, today)
                    raw_cut = raw.loc[: pd.Timestamp(today)]
                    plant = {
                        p: flags(planted(raw_cut, today, s, r), today)
                        for p, s, r in PLANTS
                    }
                    full = complete(base)
                    seen = observable(cut, today)
                    coverage[group]["eligible"] += 1
                    coverage[group]["complete"] += full
                    coverage[group]["observable"] += seen
                    coverage[group]["hrv_readable"] += bool(
                        base
                        and base["hrv_ms"]["base"]
                        and base["hrv_ms"]["readings"] >= 4
                    )
                    for v, logic in keys:
                        fires = LOGIC[logic]
                        tally = out[group][(v, logic)]
                        tally["eligible"] += 1
                        if fires(base, v):
                            tally["ordinary_fired"] += 1
                            continue
                        for p, f in plant.items():
                            hit = fires(f, v)
                            for part in ("all", "complete" if full else "partial") + (
                                ("observable",) if seen else ()
                            ):
                                tally[f"{p}|{part}"] += hit
                                tally[f"{p}|{part}_n"] += 1
                        strong = plant[PLANTS[-2][0]]
                        if (v, logic) in misses[group] and not fires(strong, v):
                            misses[group][(v, logic)][miss_cause(strong, v, logic)] += 1
                            if strong and any(
                                strong[m]["readings"] < checkin.WINDOW_DAYS
                                for m in ("sleep_minutes", "resting_hr")
                            ):
                                misses[group][(v, logic)][
                                    "(overlap) a planted day had no reading"
                                ] += 1
                        if fires(strong, v) and strong is not None:
                            M = matrix(strong, v)
                            hrv = M[:, 1]
                            counted = (
                                hrv.sum() >= checkin.DAYS_FAR
                                if logic == "per-signal"
                                else bool((hrv & (M.sum(axis=1) >= 2)).any())
                            )
                            tally["strong_found_with_hrv_counting"] += bool(counted)
                today += timedelta(days=7)
        print("real data:", group, flush=True)
    return {"counts": out, "misses": misses, "coverage": coverage}


def synthetic_runs() -> dict:
    """The unit tests' cases, for every formulation and logic."""
    start3 = unit.TODAY - timedelta(days=2)
    cases = {
        "three_bad_days": [
            Step("sleep_minutes", start3, -180.0),
            Step("hrv_ms", start3, -30.0),
        ],
        "extreme": list(unit.EXTREME),
        "one_signal_alone": [Step("sleep_minutes", unit.WEEK_START, -180.0)],
        "one_bad_night": [
            Step("sleep_minutes", unit.TODAY, -300.0),
            Step("hrv_ms", unit.TODAY, -40.0),
        ],
    }
    seeds = {
        "three_bad_days": 200,
        "extreme": 100,
        "one_signal_alone": 30,
        "one_bad_night": 30,
    }
    made = {
        c: [flags(unit.frame(tuple(e), s), unit.TODAY) for s in range(seeds[c])]
        for c, e in cases.items()
    }
    calm = []
    for seed in range(100):
        data = unit.frame(seed=seed, days=400)
        for end in range(60, 400, 3):
            cut = data.iloc[: end + 1]
            calm.append(flags(cut, cut.index.max().date()))
    keys = [(v, "per-signal") for v in GRID] + [(v, "simultaneous") for v in LEADING]
    out = {}
    for v, logic in keys:
        fires = LOGIC[logic]
        row = {c: [sum(fires(f, v) for f in fs), len(fs)] for c, fs in made.items()}
        row["calm_windows"] = [sum(fires(f, v) for f in calm), len(calm)]
        out[(v, logic)] = row
    print("synthetic: done", flush=True)
    return out


def verdict(tune: Counter, synth: dict) -> list[str]:
    """Which unchanged acceptance criteria a formulation fails."""
    fails = []
    if tune["ordinary_fired"] / tune["eligible"] > BUDGET:
        fails.append("ordinary weeks over 1/200")
    if (
        tune["sleep_only|all_n"]
        and tune["sleep_only|all"] / tune["sleep_only|all_n"] > SLEEP_ALONE_MAX
    ):
        fails.append("sleep alone over 1/100")
    if synth["calm_windows"][0] / synth["calm_windows"][1] >= 0.005:
        fails.append("calm windows 0.5% or more")
    if synth["extreme"][0] < 95:
        fails.append("extreme under 95/100")
    if synth["one_signal_alone"][0] > 1 or synth["one_bad_night"][0] > 1:
        fails.append("one signal or one night over 1/30")
    if synth["three_bad_days"][0] > 15:
        fails.append("three bad days over 15/200")
    return fails


def check_against_the_app(people: dict[str, pd.DataFrame]) -> dict:
    """Rule correctness, cross-checked: this script's chosen formulation and `checkin.detect`
    agree on every eligible ordinary and planted week."""
    agree = total = 0
    for raw in people.values():
        scored = with_scores(raw)
        today = raw.index.min().date() + timedelta(days=FIRST_CHECK)
        while today <= raw.index.max().date():
            cut = scored.loc[: pd.Timestamp(today)]
            if eligible(cut, today):
                frames = [cut] + [
                    planted(raw.loc[: pd.Timestamp(today)], today, s, r)
                    for _, s, r in PLANTS
                ]
                for fr in frames:
                    total += 1
                    agree += simultaneous(flags(fr, today), CHOSEN) == bool(
                        checkin.detect(fr, today)
                    )
            today += timedelta(days=7)
    return {"rule": checkin.RULE, "agree": agree, "of": total}


def main() -> None:
    lifesnaps = real_data.load_lifesnaps()
    chosen = real_data.choose_lifesnaps(lifesnaps)
    pmdata = real_data.load_pmdata()
    people = {
        "tuning": {**{f"pm_{k}": v for k, v in pmdata.items()}, **chosen},
        "lifesnaps_21_reported_apart": {
            k: v for k, v in lifesnaps.items() if k not in chosen
        },
    }
    real = real_runs(people)
    synth = synthetic_runs()
    name = lambda v, logic: f"{' / '.join(v)} | {logic}"
    rows = []
    for (v, logic), tune in real["counts"]["tuning"].items():
        apart = real["counts"]["lifesnaps_21_reported_apart"][(v, logic)]
        rows.append(
            {
                "formulation": name(v, logic),
                "sleep": v[0],
                "hrv": v[1],
                "resting_hr": v[2],
                "logic": logic,
                "tuning": dict(tune),
                "lifesnaps_21": dict(apart),
                "synthetic": synth[(v, logic)],
                "fails": verdict(tune, synth[(v, logic)]),
            }
        )
    admissible = [r for r in rows if not r["fails"]]
    pick = max(
        admissible,
        key=lambda r: (
            r["tuning"].get("90min_8bpm|all", 0),
            -r["tuning"].get("ordinary_fired", 0),
        ),
        default=None,
    )
    out = {
        "script": "eval/checkin_v4_compare.py",
        "commit": subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            cwd=HERE,
        ).stdout.strip(),
        "ran": date.today().isoformat(),
        "command": "FA_SENTRY_DSN= PYTHONPATH=backend:eval:backend/tests "
        "python eval/checkin_v4_compare.py (from the repository root)",
        "wear": "PMData: a day with activity minutes; LifeSnaps: every day (no wear time recorded)",
        "coverage": {g: dict(c) for g, c in real["coverage"].items()},
        "rows": rows,
        "admissible": [r["formulation"] for r in admissible],
        "chosen_by_the_frozen_rule": pick["formulation"] if pick else None,
        "misses_of_the_strong_plant": {
            g: {name(*k): dict(c) for k, c in m.items()}
            for g, m in real["misses"].items()
        },
        "rule_correctness": check_against_the_app(
            {**people["tuning"], **people["lifesnaps_21_reported_apart"]}
        ),
    }
    path = HERE / "results" / f"checkin_v4_compare_{date.today().isoformat()}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print("admissible:", out["admissible"])
    print("chosen by the frozen rule:", out["chosen_by_the_frozen_rule"])
    print("rule correctness:", out["rule_correctness"])
    print("wrote", path)


if __name__ == "__main__":
    main()
