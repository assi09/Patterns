"""Counts left in TAWOS after the proposed filters. Free, no model, no labels.

Answers eval/tawos_audit_filters_2026-12-02.md, a labelled follow-up to the first audit, committed
before this script was written. Counts only: no user id, issue id, text or per-person row.

Run from the repository root with the throwaway container up: `python eval/tawos_audit_filters.py`.
"""

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from tawos_audit import dist, git, query

HERE = Path(__file__).parent
QUESTIONS = "eval/tawos_audit_filters_2026-12-02.md"
STRICT = ("Fixed", "Done")
WORK_SETS = {
    "S": STRICT,
    "W": STRICT + ("Complete", "Completed", "Implemented", "Deployed", "Resolved"),
}
POINT_RANGE = (1, 100)  # the TAWOS README's own sample query
LOOKBACK, ACTIVE_BEFORE, KEEP_WEEKS = 8, 4, 8
REFERENCE = {"persons": 100, "person_weeks": 3000}
MONDAY = pd.Timestamp("1970-01-05")

ROWS = """
SELECT p.Project_Key AS project, i.Assignee_ID AS assignee, i.Resolution_Date AS resolved,
       i.Story_Point AS points, i.Resolution AS resolution
FROM Issue i LEFT JOIN Project p ON p.ID = i.Project_ID
WHERE i.Resolution_Date IS NOT NULL AND i.Assignee_ID IS NOT NULL
"""


def evaluable(tickets: pd.DataFrame, minimum: int) -> pd.DataFrame:
    """One row per evaluable person-week: at least `minimum` tickets that week and a kept ticket
    in at least 4 of the 8 calendar weeks before it."""
    weekly = tickets.groupby(["assignee", "week"]).agg(
        tickets=("week", "size"), points=("points", "sum"), project=("project", "first")
    )
    rows = []
    for person, group in weekly.groupby(level="assignee"):
        active = set(group.index.get_level_values("week"))
        for (_, week), row in group.iterrows():
            before = sum((week - k) in active for k in range(1, LOOKBACK + 1))
            if row.tickets >= minimum and before >= ACTIVE_BEFORE:
                rows.append((person, row.project, row.tickets, row.points))
    return pd.DataFrame(rows, columns=["assignee", "project", "tickets", "points"])


def summary(weeks: pd.DataFrame, minimum: int, by_project: bool) -> dict:
    per_person = weeks.groupby("assignee").size()
    kept = weeks[weeks.assignee.isin(per_person[per_person >= KEEP_WEEKS].index)]
    shares = kept.project.value_counts()
    out = {
        "persons_with_an_evaluable_week": int(per_person.size),
        "persons_kept": int(kept.assignee.nunique()),
        "person_weeks_of_kept_persons": int(len(kept)),
        "projects_with_a_kept_person": int(shares.size),
        "largest_project": (
            {"key": str(shares.index[0]), "share": round(float(shares.iloc[0] / len(kept)), 4)}
            if len(kept)
            else None
        ),
        "tickets_per_week": dist(kept.tickets),
        "points_per_week": dist(kept.points),
        "reaches_reference": bool(
            kept.assignee.nunique() >= REFERENCE["persons"]
            and len(kept) >= REFERENCE["person_weeks"]
        ),
    }
    if minimum == 1:
        out["share_of_weeks_with_one_ticket"] = (
            round(float(np.mean(kept.tickets == 1)), 4) if len(kept) else None
        )
    if by_project:
        persons = kept.groupby("project").assignee.nunique()
        out["by_project"] = {
            key: {"persons": int(persons[key]), "person_weeks": int(n)}
            for key, n in sorted(Counter(kept.project).items(), key=lambda kv: -kv[1])
        }
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", default="tawos-audit-mysql")
    parser.add_argument("--database", default="TAWOS_DB")
    args = parser.parse_args()

    frame = query(args.container, args.database, ROWS)
    frame["resolved"] = pd.to_datetime(frame.resolved)
    frame["week"] = (frame.resolved.dt.normalize() - MONDAY).dt.days // 7
    low, high = POINT_RANGE
    in_range = frame.points.between(low, high)

    results = {}
    for name, work in WORK_SETS.items():
        is_work = frame.resolution.isin(work)
        kept = frame[is_work & in_range]
        results[name] = {
            "resolutions": list(work),
            "work_tickets_with_a_point": int((is_work & frame.points.notna()).sum()),
            "dropped_by_point_range": int((is_work & frame.points.notna() & ~in_range).sum()),
            "kept_tickets": int(len(kept)),
            **{f"T{t}": summary(evaluable(kept, t), t, by_project=t == 2) for t in (1, 2)},
        }

    out = {
        "ran": date.today().isoformat(),
        "label": "second labelled section, asked after the first audit's numbers were seen",
        "questions": QUESTIONS,
        "questions_commit": git("log", "-1", "--format=%h", "--", Path(QUESTIONS).name),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "script_uncommitted_changes": bool(
            git("status", "--porcelain", "--", "tawos_audit_filters.py")
        ),
        "command": "python eval/tawos_audit_filters.py (from the repository root)",
        "filters": {
            "point_range": list(POINT_RANGE),
            "lookback_weeks": LOOKBACK,
            "active_weeks_needed_before": ACTIVE_BEFORE,
            "evaluable_weeks_to_keep_a_person": KEEP_WEEKS,
            "reference_size": REFERENCE,
        },
        "results": results,
    }
    path = HERE / "results" / f"tawos_audit_filters_{out['ran']}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
