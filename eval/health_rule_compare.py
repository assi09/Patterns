"""When should the health side of "decrease" fire? Versions A, B and C on the 51 LifeSnaps people.
Free, no model. Follows eval/health_rule_plan_2026-12-02.md, committed before this script.

Run from the repository root: `PYTHONPATH=backend:eval python eval/health_rule_compare.py`.
Writes counts and shares only (eval/results/health_rule_compare_<date>.json): no person's values.
"""

import json
import random
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import real_data
from score_real import CLIP_AT_ZERO, FIRST_CHECK, MAIN, SIZES, git, score, summaries

HERE = Path(__file__).parent
PLAN = "eval/health_rule_plan_2026-12-02.md"
FIRE_CEILING, CATCH_FLOOR = 0.10, 0.70
CUT_C = -1.0
ORDER = ("A", "C", "B")  # simplest first, for the tie-break
TARGET_SIZE = "medium"
CHECKS = 200


def week_stats(frame: pd.DataFrame, day: date) -> tuple[str | None, float | None]:
    stats = score(*summaries(frame, day))
    return stats["class"], stats["weighted_change"]


def fires(version: str, now: tuple, before: tuple | None) -> bool:
    cls, value = now
    if version == "A":
        return cls == "worse"
    if version == "B":
        return cls == "worse" and before is not None and before[0] == "worse"
    return cls is not None and value is not None and value <= CUT_C


def planted(frame: pd.DataFrame, first: date, second: date, plant: dict) -> pd.DataFrame:
    """The recorded days of both weeks, moved by the plant; days without a value stay empty."""
    days = pd.date_range(first - timedelta(days=6), second)
    out = frame.copy()
    for metric, delta in plant.items():
        if metric not in out.columns:
            continue
        rows = out.index.isin(days)
        out.loc[rows, metric] = out.loc[rows, metric] + delta
        if metric in CLIP_AT_ZERO:
            out.loc[rows, metric] = out.loc[rows, metric].clip(lower=0)
    return out


def by_hand(stats: dict) -> float:
    parts = stats["parts"]
    total = sum(p["weight"] for p in parts.values())
    clipped = (max(-MAIN.cap, min(MAIN.cap, p["z"])) for p in parts.values())
    return sum(p["weight"] * z for p, z in zip(parts.values(), clipped, strict=True)) / total


def main() -> None:
    people = real_data.load_lifesnaps()
    eligible = 0
    fired = {v: 0 for v in ORDER}
    per_person = {v: [] for v in ORDER}
    b_no_last_week = 0
    caught = {
        s: {v: {"week_1": 0, "first_in_week_2": 0, "missed": 0} for v in ORDER} for s in SIZES
    }
    pairs = 0
    sample_pool = []
    for frame in people.values():
        day = frame.index.min().date() + timedelta(days=FIRST_CHECK)
        days = []
        while day <= frame.index.max().date():
            days.append(day)
            day += timedelta(days=7)
        weeks = [week_stats(frame, d) for d in days]
        person_fires = {v: 0 for v in ORDER}
        person_eligible = 0
        for i, now in enumerate(weeks):
            if now[0] is None:
                continue
            eligible += 1
            person_eligible += 1
            sample_pool.append((frame, days[i]))
            before = weeks[i - 1] if i else None
            if before is None or before[0] is None:
                b_no_last_week += 1
            for v in ORDER:
                hit = fires(v, now, before)
                fired[v] += hit
                person_fires[v] += hit
        if person_eligible:
            for v in ORDER:
                per_person[v].append((person_fires[v], person_fires[v] / person_eligible))

        for i in range(len(weeks) - 1):
            one, two = weeks[i], weeks[i + 1]
            if None in (one[0], two[0]) or "worse" in (one[0], two[0]):
                continue
            pairs += 1
            before = weeks[i - 1] if i else None
            for size, plant in SIZES.items():
                moved = planted(frame, days[i], days[i + 1], plant)
                p1, p2 = week_stats(moved, days[i]), week_stats(moved, days[i + 1])
                for v in ORDER:
                    if fires(v, p1, before):
                        caught[size][v]["week_1"] += 1
                    elif fires(v, p2, p1):
                        caught[size][v]["first_in_week_2"] += 1
                    else:
                        caught[size][v]["missed"] += 1

    pick = random.Random(20261202)
    for frame, day in pick.sample(sample_pool, min(CHECKS, len(sample_pool))):
        stats = score(*summaries(frame, day))
        assert abs(by_hand(stats) - stats["weighted_change"]) < 1e-9
        assert (stats["class"] == "worse") == (by_hand(stats) <= -MAIN.band)

    versions = {}
    for v in ORDER:
        rate = fired[v] / eligible
        found = caught[TARGET_SIZE][v]
        catch = (found["week_1"] + found["first_in_week_2"]) / pairs
        counts, rates = zip(*per_person[v], strict=True)
        versions[v] = {
            "fires_on_ordinary_weeks": fired[v],
            "of_eligible_weeks": eligible,
            "fire_rate": round(rate, 4),
            "meets_fire_ceiling": rate <= FIRE_CEILING,
            "fires_per_person": {
                "median": float(np.median(counts)),
                "max": int(max(counts)),
                "median_rate": round(float(np.median(rates)), 4),
                "max_rate": round(float(max(rates)), 4),
            },
            "medium_drop_caught": round(catch, 4),
            "meets_catch_floor": catch >= CATCH_FLOOR,
            "meets_both": rate <= FIRE_CEILING and catch >= CATCH_FLOOR,
        }
    passing = [v for v in ORDER if versions[v]["meets_both"]]
    out = {
        "ran": date.today().isoformat(),
        "plan": PLAN,
        "plan_commit": git("log", "-1", "--format=%h", "--", Path(PLAN).name),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "script_uncommitted_changes": bool(
            git("status", "--porcelain", "--", "health_rule_compare.py")
        ),
        "command": "PYTHONPATH=backend:eval python eval/health_rule_compare.py (repository root)",
        "people": len(people),
        "versions_defined": {
            "A": "class is worse (weighted change <= -0.5)",
            "B": "worse this week and last week (7 days earlier); no class last week = no fire",
            "C": "weighted change <= -1.0",
        },
        "targets": {"fire_ceiling": FIRE_CEILING, "catch_floor": CATCH_FLOOR, "tie_break": ORDER},
        "planted_drops": {
            "sizes": SIZES,
            "target_size": TARGET_SIZE,
            "duration": "2 weeks (two consecutive checks); week 2's baseline holds week 1",
            "pairs": pairs,
            "pairs_rule": "both weeks classifiable and neither worse before planting",
        },
        "b_eligible_weeks_with_no_class_last_week": b_no_last_week,
        "recomputed_by_hand": min(CHECKS, len(sample_pool)),
        "versions": versions,
        "caught_by_size": {
            size: {
                v: {
                    **c,
                    "of": pairs,
                    "caught_share": round((c["week_1"] + c["first_in_week_2"]) / pairs, 4),
                }
                for v, c in by_version.items()
            }
            for size, by_version in caught.items()
        },
        "passing_versions": passing,
        "chosen_by_tie_break": passing[0] if passing else None,
    }
    path = HERE / "results" / f"health_rule_compare_{out['ran']}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
