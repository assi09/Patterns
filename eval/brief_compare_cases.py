"""Freeze 24 synthetic briefing recipes and labels before comparing either brief.

PYTHONPATH=backend:eval python eval/brief_compare_cases.py freeze
PYTHONPATH=backend:eval python eval/brief_compare_cases.py check

Labels are planted changes, not judgments by supervisors and not claims that the report's
statistical tests must detect them. Figures are always computed by production analysis.
No real data or model client is read here.
"""

import itertools
import json
import sys
from datetime import date
from pathlib import Path

SPEC = Path(__file__).with_suffix(".json")
SEED = 20261201
CHANGES = {
    "hrv_ms": -20.0,
    "sleep_minutes": -120.0,
    "resting_hr": 10.0,
    "steps": -5000.0,
}


def recipes() -> dict:
    cases = []
    for pair_number, pair in enumerate(itertools.combinations(CHANGES, 2)):
        for variant in range(4):
            effects = {metric: CHANGES[metric] for metric in pair}
            if variant == 1:
                effects = {metric: -value for metric, value in effects.items()}
            elif variant == 2:
                effects["active_zone_minutes"] = 45.0
                effects["bedtime_hour"] = 2.0
            elif variant == 3 and "hrv_ms" in pair:
                extra = next(metric for metric in CHANGES if metric not in pair)
                effects[extra] = CHANGES[extra]
            cases.append(
                {
                    "id": f"pair-{pair_number + 1}-variant-{variant + 1}",
                    "member_seeds": [
                        SEED + 100 * pair_number + 10 * variant + i for i in range(7)
                    ],
                    "effects": effects,
                    "missing_hrv_members": 3 if variant == 3 else 0,
                    "labelled_findings": [
                        {"metric": metric, "direction": "up" if amount > 0 else "down"}
                        for metric, amount in effects.items()
                        if not (variant == 3 and metric == "hrv_ms")
                    ],
                }
            )
    return {
        "seed": SEED,
        "start": "2026-08-03",
        "days": 84,
        "effect_start": "2026-10-19",
        "week_start": "2026-10-19",
        "week_end": "2026-10-25",
        "labels": "All planted changes readable by at least five people; no unplanted finding.",
        "limits": "Author labels, not supervisor relevance. No accuracy conclusion before comparison.",
        "cases": cases,
    }


def frames(case: dict) -> list:
    """Build made-up members only; the caller runs both briefs on identical frames."""
    from app.synthetic import Step, generate

    spec = recipes()
    effects = tuple(
        Step(metric, date.fromisoformat(spec["effect_start"]), amount)
        for metric, amount in case["effects"].items()
    )
    result = []
    for member, seed in enumerate(case["member_seeds"]):
        frame = generate(
            date.fromisoformat(spec["start"]), spec["days"], effects, seed
        ).frame
        if member < case["missing_hrv_members"]:
            frame["hrv_ms"] = float("nan")
        result.append(frame)
    return result


def main() -> None:
    expected = recipes()
    if sys.argv[1:] == ["freeze"]:
        if SPEC.exists():
            raise SystemExit(
                "Freeze already exists; use check, do not replace labels after a run."
            )
        SPEC.write_text(json.dumps(expected, indent=2) + "\n")
    elif sys.argv[1:] == ["check"]:
        if json.loads(SPEC.read_text()) != expected:
            raise SystemExit("Frozen recipes or labels changed.")
    else:
        raise SystemExit("Usage: brief_compare_cases.py freeze|check")
    print(
        f"24 synthetic cases and labels {'frozen' if sys.argv[1] == 'freeze' else 'verified'}."
    )


if __name__ == "__main__":
    main()
