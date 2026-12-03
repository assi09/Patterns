"""Why the weekly label's ordinary weeks are not 80% steady (#301). Free, no model. Follows
eval/score_why_plan_2026-12-03.md, committed before this script.

Run from the repository root: `PYTHONPATH=backend:eval python eval/score_why.py`.
Writes counts and shares only (eval/results/score_why_<date>.json): no person's values, no ids.
"""

import json
import math
from collections import Counter
from dataclasses import replace
from datetime import date, timedelta

import numpy as np
import pandas as pd
import real_data
from score_real import (
    FIRST_CHECK,
    HERE,
    MAIN,
    NAMES,
    SIZES,
    git,
    score,
    summaries,
)

SEEDS = range(20)
INDEPENDENT_SD = math.sqrt(1 / 7 + 1 / 28)
BANDS = [round(0.05 * k, 2) for k in range(10, 31)]  # 0.50 to 1.50


def weeks_of(frame: pd.DataFrame):
    """Every eligible week of one person, as score_real.py walks them."""
    day = frame.index.min().date() + timedelta(days=FIRST_CHECK)
    while day <= frame.index.max().date():
        parts, windows = summaries(frame, day)
        stats = score(parts, windows)
        if stats["class"] is not None:
            yield day, parts, windows, stats
        day += timedelta(days=7)


def shuffled(frame: pd.DataFrame, seed: int) -> pd.DataFrame:
    """Each metric's values shuffled among the days that have one: same values, same gaps."""
    rng = np.random.default_rng(seed)
    out = frame.copy()
    for m in NAMES:
        if m in out.columns:
            has = out[m].notna().to_numpy()
            values = out[m].to_numpy(dtype=float).copy()
            values[has] = rng.permutation(values[has])
            out[m] = values
    return out


def classify(value: float, band: float) -> str:
    return "worse" if value <= -band else "better" if value >= band else "steady"


def main() -> None:
    people = real_data.load_lifesnaps()
    thirty = set(real_data.choose_lifesnaps(people))
    rows = []  # (group, metric count, has hrv, stats) per eligible week
    for pid, frame in people.items():
        for _, parts, _, stats in weeks_of(frame):
            rows.append((pid in thirty, len(parts[0]), "hrv_ms" in parts[0], stats))
    n = len(rows)
    classes = Counter(s["class"] for *_, s in rows)

    # 1. per metric
    per_metric = {}
    for m in NAMES:
        z = np.array([s["parts"][m]["z"] for *_, s in rows if m in s["parts"]])
        per_metric[m] = {
            "weeks": int(len(z)),
            "sd_of_change": round(float(z.std(ddof=1)), 3),
            "expected_if_days_independent": round(INDEPENDENT_SD, 3),
            "share_abs_at_or_beyond_0.5": round(float(np.mean(np.abs(z) >= 0.5)), 4),
            "share_abs_at_or_beyond_1.0": round(float(np.mean(np.abs(z) >= 1.0)), 4),
        }
    composite = np.array([s["weighted_change"] for *_, s in rows])

    # 2. shuffled days
    shuffle = []
    for seed in SEEDS:
        tally = Counter()
        sds = []
        for frame in people.values():
            for _, _, _, stats in weeks_of(shuffled(frame, seed)):
                tally[stats["class"]] += 1
                sds.append(stats["weighted_change"])
        total = sum(tally.values())
        shuffle.append(
            {
                "seed": seed,
                "eligible_weeks": total,
                "steady_share": round(tally["steady"] / total, 4),
                "composite_sd": round(float(np.std(sds, ddof=1)), 3),
            }
        )
        print("shuffle seed", seed, shuffle[-1], flush=True)
    steady = [r["steady_share"] for r in shuffle]

    # 3. what drives a non-steady week
    driver = Counter()
    holds_without = Counter()
    for *_, s in rows:
        if s["class"] == "steady":
            continue
        contrib = {
            m: p["weight"] * max(-MAIN.cap, min(MAIN.cap, p["z"])) for m, p in s["parts"].items()
        }
        top = max(contrib, key=lambda m: abs(contrib[m]))
        driver[top] += 1
        rest = {m: p for m, p in s["parts"].items() if m != top}
        if len(rest) >= MAIN.minimum_metrics:
            total = sum(p["weight"] for p in rest.values())
            value = sum(contrib[m] for m in rest) / total
            holds_without[top] += classify(value, MAIN.band) == s["class"]

    # 4. coverage
    def share(sel):
        chosen = [s["class"] for g, k, h, s in rows if sel(g, k, h)]
        return {
            "weeks": len(chosen),
            "steady_share": round(chosen.count("steady") / len(chosen), 4) if chosen else None,
        }

    coverage = {
        "metrics_3": share(lambda g, k, h: k == 3),
        "metrics_4": share(lambda g, k, h: k == 4),
        "metrics_5": share(lambda g, k, h: k == 5),
        "with_hrv": share(lambda g, k, h: h),
        "without_hrv": share(lambda g, k, h: not h),
    }

    # 5. band on the 30, reported on the 21 (diagnostic)
    def steady_at(band, group):
        vals = [s["weighted_change"] for g, _, _, s in rows if g == group]
        return sum(classify(v, band) == "steady" for v in vals) / len(vals), len(vals)

    chosen_band = next((b for b in BANDS if steady_at(b, True)[0] >= 0.80), None)
    band_check = None
    if chosen_band is not None:
        config = replace(MAIN, band=chosen_band)
        found = {size: [0, 0] for size in SIZES}
        found_main = {size: [0, 0] for size in SIZES}
        for frame in people.values():
            for day, _, _, stats in weeks_of(frame):
                for size, plant in SIZES.items():
                    after_parts, after_windows = summaries(frame, day, plant)
                    if classify(stats["weighted_change"], chosen_band) != "worse":
                        found[size][1] += 1
                        found[size][0] += (
                            score(after_parts, after_windows, config)["class"] == "worse"
                        )
                    if stats["class"] != "worse":
                        found_main[size][1] += 1
                        found_main[size][0] += score(after_parts, after_windows)["class"] == "worse"
        s30, n30 = steady_at(chosen_band, True)
        s21, n21 = steady_at(chosen_band, False)
        band_check = {
            "chosen_on_the_30": chosen_band,
            "steady_on_the_30": [round(s30, 4), n30],
            "steady_on_the_21": [round(s21, 4), n21],
            "planted_found_all_51_at_this_band": {k: v for k, v in found.items()},
            "planted_found_all_51_at_0.5": {k: v for k, v in found_main.items()},
        }

    out = {
        "ran": date.today().isoformat(),
        "plan": "eval/score_why_plan_2026-12-03.md",
        "plan_commit": git("log", "-1", "--format=%h", "--", "score_why_plan_2026-12-03.md"),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "script_uncommitted_changes": bool(git("status", "--porcelain", "--", "score_why.py")),
        "command": "PYTHONPATH=backend:eval python eval/score_why.py (from the repository root)",
        "config": {
            "weights": {m: w for m, w, _ in MAIN.metrics},
            "cap": MAIN.cap,
            "band": MAIN.band,
        },
        "eligible_weeks": n,
        "classes": dict(classes),
        "steady_share": round(classes["steady"] / n, 4),
        "1_per_metric": per_metric,
        "1_composite": {
            "sd": round(float(composite.std(ddof=1)), 3),
            "expected_if_days_and_metrics_independent": round(
                INDEPENDENT_SD * math.sqrt(sum(w * w for _, w, _ in MAIN.metrics)), 3
            ),
            "share_abs_at_or_beyond_0.5": round(float(np.mean(np.abs(composite) >= 0.5)), 4),
        },
        "2_shuffled_days": {
            "seeds": len(shuffle),
            "steady_share_min_median_max": [
                min(steady),
                round(float(np.median(steady)), 4),
                max(steady),
            ],
            "runs": shuffle,
        },
        "3_driver_of_non_steady_weeks": {
            "largest_weighted_change": dict(driver),
            "class_holds_without_it": dict(holds_without),
        },
        "4_coverage": coverage,
        "5_band_on_30_reported_on_21": band_check,
    }
    path = HERE / "results" / f"score_why_{out['ran']}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "2_shuffled_days"}, indent=1))
    print("shuffled steady min/median/max", out["2_shuffled_days"]["steady_share_min_median_max"])


if __name__ == "__main__":
    main()
