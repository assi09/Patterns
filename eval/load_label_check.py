"""How sound are the load-label truth labels? A labelled diagnostic, no model, nothing changes.

Answers eval/load_label_check_2026-12-03.md, committed before this script was written. Counts and
rates only: no ids, no text.

Run from the repository root with the throwaway container up:
  PYTHONPATH=backend:eval python eval/load_label_check.py
"""

import argparse
import json
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from load_label_data import LABELS, load, person_weeks, query, split
from load_label_jev import metrics
from tawos_audit import git

HERE = Path(__file__).parent
RESULTS = HERE / "results"
QUESTIONS = "eval/load_label_check_2026-12-03.md"
EXTRA = """
SELECT i.ID AS issue, i.Total_Effort_Minutes AS effort,
       i.Story_Point_Changed_After_Estimation AS changed
FROM Issue i
WHERE i.Resolution_Date IS NOT NULL AND i.Assignee_ID IS NOT NULL AND i.Story_Point IS NOT NULL
"""


def rule(value: float, low: float, high: float) -> str:
    return "heavy" if value > high else "minimal" if value < low else "normal"


def by_quantile(values: pd.Series) -> list[str]:
    low, high = values.quantile([0.25, 0.75])
    return [rule(v, low, high) for v in values]


def agree(truth: list[str], other: list[str]) -> dict:
    m = metrics(truth, other)
    return {"weeks": m["n"], "agreement": m["agreement"], "kappa": m["kappa"]}


def shares(labels) -> dict:
    counts = Counter(labels)
    n = sum(counts.values())
    return {label: round(counts[label] / n, 4) if n else None for label in LABELS}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", default="tawos-audit-mysql")
    parser.add_argument("--database", default="TAWOS_DB")
    args = parser.parse_args()

    kept = load(args.container, args.database)
    extra = query(args.container, args.database, EXTRA)
    kept = kept.merge(extra, on="issue", how="left")
    items = person_weeks(kept, "main")
    secondary = person_weeks(kept, "secondary")
    _, golden = split({w.person: w.project for w in secondary})
    frame = pd.DataFrame(
        {
            "person": [w.person for w in items],
            "week": [w.week for w in items],
            "points": [w.points for w in items],
            "count": [len(w.tickets) for w in items],
            "label": [w.label for w in items],
        }
    )

    # 1. rule adherence, recomputed with pandas quantiles per person
    recomputed = frame.groupby("person", group_keys=False).points.apply(
        lambda s: pd.Series(by_quantile(s), index=s.index)
    )
    differ = int((recomputed != frame.label).sum())

    # 2. ties on the percentiles
    bounds = frame.groupby("person").points.quantile([0.25, 0.75]).unstack()
    low = frame.person.map(bounds[0.25])
    high = frame.person.map(bounds[0.75])
    on_line = np.isclose(frame.points, low) | np.isclose(frame.points, high)

    # 3. duplicates
    ids = pd.concat([w.tickets.issue for w in items])
    duplicated_ids = int(ids.duplicated().sum())

    # 4. batch closures
    batch_some = [w.tickets.resolved.value_counts().max() >= 2 for w in items]
    batch_all = [w.tickets.resolved.nunique() == 1 for w in items]

    # 5. re-estimated points
    changed = pd.concat([w.tickets.changed for w in items]).fillna(0)
    weeks_changed = [bool((w.tickets.changed.fillna(0) == 1).any()) for w in items]

    # 6. reference stability: earlier kept weeks only (4 to 8 of them)
    truth6, other6 = [], []
    for _, group in frame.sort_values(["person", "week"]).groupby("person"):
        pts, labels = group.points.tolist(), group.label.tolist()
        for i in range(4, len(pts)):
            ref = pd.Series(pts[max(0, i - 8) : i])
            lo, hi = ref.quantile([0.25, 0.75])
            truth6.append(labels[i])
            other6.append(rule(pts[i], lo, hi))

    # 7. an independent effort measure
    full_effort = [bool((w.tickets.effort.fillna(0) > 0).all()) for w in items]
    effort = pd.DataFrame(
        {
            "person": frame.person,
            "effort": [float(w.tickets.effort.fillna(0).sum()) for w in items],
            "label": frame.label,
        }
    )[full_effort]
    enough = effort.groupby("person").size()
    effort = effort[effort.person.isin(enough[enough >= 8].index)]
    effort_labels = effort.groupby("person", group_keys=False).effort.apply(
        lambda s: pd.Series(by_quantile(s), index=s.index)
    )

    # 8. ticket count
    count_labels = frame.groupby("person", group_keys=False)["count"].apply(
        lambda s: pd.Series(by_quantile(s.astype(float)), index=s.index)
    )
    rho = frame.groupby("person")[["points", "count"]].apply(
        lambda g: g.points.corr(g["count"], method="spearman")
    )
    rho = rho.dropna()

    # 9. trivial baselines on the golden set
    gold = frame[frame.person.isin(golden)]
    p = shares(gold.label)
    designs = json.loads((RESULTS / "load_label_decision_2026-12-02.json").read_text())
    main_block = designs["analyses"]["main"]

    def subset(mask):
        return {"weeks": int(mask.sum()), "label_shares": shares(frame.label[mask])}

    out = {
        "ran": date.today().isoformat(),
        "label": "labelled diagnostic after #312 and #313; nothing changes",
        "questions": QUESTIONS,
        "questions_commit": git("log", "-1", "--format=%h", "--", Path(QUESTIONS).name),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "script_uncommitted_changes": bool(
            git("status", "--porcelain", "--", "load_label_check.py")
        ),
        "main_weeks": len(frame),
        "q1_rule_adherence": {"weeks": len(frame), "labels_that_differ": differ},
        "q2_ties": {
            "label_shares": shares(frame.label),
            "weeks_exactly_on_a_percentile": int(on_line.sum()),
            "share": round(float(on_line.mean()), 4),
        },
        "q3_duplicates": {"tickets": int(len(ids)), "counted_twice": duplicated_ids},
        "q4_batch_closures": {
            "weeks_with_2_or_more_tickets_at_the_same_second": subset(pd.Series(batch_some)),
            "weeks_with_all_tickets_at_the_same_second": subset(pd.Series(batch_all)),
            "share_some": round(float(np.mean(batch_some)), 4),
            "share_all": round(float(np.mean(batch_all)), 4),
        },
        "q5_re_estimated": {
            "tickets": int(len(changed)),
            "share_re_estimated": round(float((changed == 1).mean()), 4),
            "share_of_weeks_with_one": round(float(np.mean(weeks_changed)), 4),
        },
        "q6_reference_stability": agree(truth6, other6),
        "q7_effort_field": {
            "weeks_with_effort_on_every_ticket": int(sum(full_effort)),
            "persons_with_8_such_weeks": int(effort.person.nunique()),
            **agree(effort.label.tolist(), effort_labels.tolist()),
        },
        "q8_ticket_count": {
            **agree(frame.label.tolist(), count_labels.tolist()),
            "spearman_points_vs_count_per_person": {
                "persons": int(len(rho)),
                "p25": round(float(rho.quantile(0.25)), 3),
                "median": round(float(rho.median()), 3),
                "p75": round(float(rho.quantile(0.75)), 3),
            },
        },
        "q9_trivial_baselines_golden": {
            "weeks": int(len(gold)),
            "truth_shares": p,
            "always_normal": {
                "accuracy": p["normal"],
                "macro_f1": round(2 * p["normal"] / (1 + p["normal"]) / 3, 4),
            },
            "random_in_truth_proportions": {
                "expected_accuracy": round(sum(v * v for v in p.values()), 4),
                "expected_macro_f1": round(sum(p.values()) / 3, 4),
            },
            "designs_from_313": {
                name: {
                    "accuracy": main_block[name]["agreement"],
                    "macro_f1": main_block[name]["macro_f1"],
                }
                for name in ("rules_only", "jev", "classifier")
            },
        },
    }
    path = RESULTS / "load_label_check_2026-12-03.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
