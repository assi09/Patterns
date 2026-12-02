"""TAWOS counts after each of the owner's filter steps, against the owner's gate. Free, no model.

Answers eval/tawos_filter_steps_2026-12-02.md, committed before this script was written. Counts
only: no user id, issue id, text or per-person row.

Run from the repository root with the throwaway container up: `python eval/tawos_filter_steps.py`.
"""

import argparse
import json
from datetime import date
from pathlib import Path

import pandas as pd
from tawos_audit import git, query

HERE = Path(__file__).parent
QUESTIONS = "eval/tawos_filter_steps_2026-12-02.md"
STRICT = ("Fixed", "Done")
WORK = STRICT + ("Complete", "Completed", "Implemented", "Deployed", "Resolved")
POINT_RANGE = (1, 100)
LOOKBACK, ACTIVE_BEFORE, MIN_TICKETS, KEEP_WEEKS = 8, 4, 2, 8
GATE = {"persons": 100, "person_weeks": 3000}
MONDAY = pd.Timestamp("1970-01-05")

ROWS = """
SELECT p.Project_Key AS project, i.Assignee_ID AS assignee, i.Resolution_Date AS resolved,
       i.Story_Point AS points, i.Resolution AS resolution
FROM Issue i LEFT JOIN Project p ON p.ID = i.Project_ID
WHERE i.Resolution_Date IS NOT NULL AND i.Assignee_ID IS NOT NULL
"""


def counts(tickets: pd.DataFrame, per_project: bool = True) -> dict:
    weeks = tickets[["assignee", "week", "project"]].drop_duplicates()
    out = {
        "tickets": int(len(tickets)),
        "persons": int(tickets.assignee.nunique()),
        "person_weeks": int(len(weeks)),
    }
    if per_project:
        out["by_project"] = {
            key: {
                "tickets": int(len(group)),
                "persons": int(group.assignee.nunique()),
                "person_weeks": int(len(weeks[weeks.project == key])),
            }
            for key, group in sorted(tickets.groupby("project"), key=lambda kv: -len(kv[1]))
        }
    return out


def usable(tickets: pd.DataFrame) -> pd.DataFrame:
    """The tickets of person-weeks whose person was active in at least 4 of the 8 weeks before."""
    active = tickets.groupby("assignee").week.agg(lambda w: set(w))
    keep = set()
    for person, weeks in active.items():
        for week in weeks:
            if sum((week - k) in weeks for k in range(1, LOOKBACK + 1)) >= ACTIVE_BEFORE:
                keep.add((person, week))
    mask = [(a, w) in keep for a, w in zip(tickets.assignee, tickets.week, strict=True)]
    return tickets[mask]


def gate(tickets: pd.DataFrame) -> dict:
    weeks = tickets[["assignee", "week", "project"]].drop_duplicates()
    per_person = weeks.groupby("assignee").size()
    kept = weeks[weeks.assignee.isin(per_person[per_person >= KEEP_WEEKS].index)]
    share = kept.project.value_counts(normalize=True)
    persons, person_weeks = int(kept.assignee.nunique()), int(len(kept))
    return {
        "persons_with_8_or_more_weeks": persons,
        "their_person_weeks": person_weeks,
        "projects": int(share.size),
        "dm_share": round(float(share.get("DM", 0.0)), 4),
        "by_project": {
            key: {
                "persons": int(group.assignee.nunique()),
                "person_weeks": int(len(group)),
            }
            for key, group in sorted(kept.groupby("project"), key=lambda kv: -len(kv[1]))
        },
        "gate": GATE,
        "meets_gate": persons >= GATE["persons"] and person_weeks >= GATE["person_weeks"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", default="tawos-audit-mysql")
    parser.add_argument("--database", default="TAWOS_DB")
    args = parser.parse_args()

    frame = query(args.container, args.database, ROWS)
    frame["resolved"] = pd.to_datetime(frame.resolved)
    frame["week"] = (frame.resolved.dt.normalize() - MONDAY).dt.days // 7

    step1 = frame[frame.points.notna()]
    step2 = step1[step1.resolution.isin(WORK)]
    step3 = step2[step2.points.between(*POINT_RANGE)]
    step4 = usable(step3)
    sizes = step4.groupby(["assignee", "week"]).size()
    full = sizes[sizes >= MIN_TICKETS].index
    step5 = step4[step4.set_index(["assignee", "week"]).index.isin(full)]

    out = {
        "ran": date.today().isoformat(),
        "questions": QUESTIONS,
        "questions_commit": git("log", "-1", "--format=%h", "--", Path(QUESTIONS).name),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "script_uncommitted_changes": bool(
            git("status", "--porcelain", "--", "tawos_filter_steps.py")
        ),
        "command": "python eval/tawos_filter_steps.py (from the repository root)",
        "work_set": list(WORK),
        "point_range": list(POINT_RANGE),
        "steps": {
            "0_resolved_and_assigned": counts(frame),
            "1_pointed": counts(step1),
            "2_work_set": counts(step2),
            "2_reference_fixed_and_done_only": counts(
                step1[step1.resolution.isin(STRICT)], per_project=False
            ),
            "3_points_1_to_100": counts(step3),
            "4_active_in_4_of_previous_8_weeks": counts(step4),
            "5_at_least_2_tickets": counts(step5),
        },
        "gate_main_after_step_5": gate(step5),
        "gate_secondary_after_step_4": gate(step4),
    }
    path = HERE / "results" / f"tawos_filter_steps_{out['ran']}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
