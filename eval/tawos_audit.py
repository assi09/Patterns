"""Counts-only audit of TAWOS for a weekly ticket-load label. Free, no model.

Answers eval/tawos_audit_questions_2026-12-02.md, committed before this script was written. Reads
a throwaway local MySQL container holding the TAWOS dump (never committed). Only lengths, dates,
points and ids leave MySQL, in memory; no ticket text is read and the results hold counts, shares
and percentiles only: no user id, no issue id, no per-person row.

Run from the repository root: `python eval/tawos_audit.py` (`--help` for the container and dump).
"""

import argparse
import hashlib
import io
import json
import subprocess
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).parent
QUESTIONS = "eval/tawos_audit_questions_2026-12-02.md"
SOURCE = {
    "doi": "10.5522/04/21308124",
    "url": "https://ndownloader.figshare.com/files/37806375",
    "file": "TAWOS.sql.zip",
    "md5_published": "e9c5ecc7649d55f0cf2fb4efb5664494",
    "version": "TAWOS v1.1 (figshare version 1, published 2022-10-11)",
    "licence": "Apache 2.0, research use only; no re-identification",
    "dump_header": "mysqldump 8.0.30, server 8.0.21, database tawos_cleaned (README says 8.0.22)",
}
WEEK_THRESHOLDS = (4, 8, 12, 20)
CUT = 1000  # characters of description text, an illustration for the cost estimate only
CHARS_PER_TOKEN = 4

ROWS = """
SELECT p.Project_Key AS project,
       i.Assignee_ID AS assignee,
       i.Project_ID = u.Project_ID AS same_project,
       i.Resolution_Date AS resolved,
       i.Story_Point AS points,
       i.Resolution AS resolution,
       i.Status AS status,
       COALESCE(i.Title REGEXP '[^[:space:]]', 0) AS has_title,
       COALESCE(i.Description_Text REGEXP '[^[:space:]]', 0) AS has_text,
       COALESCE(CHAR_LENGTH(i.Title), 0) AS title_chars,
       COALESCE(CHAR_LENGTH(i.Description_Text), 0) AS text_chars,
       i.Timespent AS timespent,
       i.Total_Effort_Minutes AS total_effort,
       i.In_Progress_Minutes AS in_progress,
       i.Resolution_Time_Minutes AS resolution_time
FROM Issue i
LEFT JOIN Project p ON p.ID = i.Project_ID
LEFT JOIN User u ON u.ID = i.Assignee_ID
"""


def git(*args: str) -> str:
    out = subprocess.run(["git", *args], capture_output=True, text=True, check=False, cwd=HERE)
    return out.stdout.strip()


def query(container: str, database: str, sql: str) -> pd.DataFrame:
    out = subprocess.run(
        ["docker", "exec", "-i", container, "mysql", "--batch", "-uroot", database],
        input=sql,
        capture_output=True,
        text=True,
        check=True,
    )
    return pd.read_csv(
        io.StringIO(out.stdout), sep="\t", na_values=["NULL"], keep_default_na=False, quoting=3
    )


def dist(values) -> dict | None:
    arr = np.asarray(pd.Series(values).dropna(), dtype=float)
    if not len(arr):
        return None
    q = np.percentile(arr, [0, 10, 25, 50, 75, 90, 100])
    names = ("min", "p10", "p25", "median", "p75", "p90", "max")
    out = {name: round(float(v), 2) for name, v in zip(names, q, strict=True)}
    out["mean"] = round(float(arr.mean()), 2)
    out["n"] = int(len(arr))
    return out


def files(zip_path: Path) -> dict:
    md5, sha = hashlib.md5(), hashlib.sha256()
    with zip_path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            md5.update(block)
            sha.update(block)
    folder = zip_path.parent
    read = lambda name: (folder / name).read_text().strip() if (folder / name).exists() else None  # noqa: E731
    return {
        **SOURCE,
        "size_bytes": zip_path.stat().st_size,
        "md5": md5.hexdigest(),
        "md5_matches_published": md5.hexdigest() == SOURCE["md5_published"],
        "sha256": sha.hexdigest(),
        "download_started_utc": read("started.txt"),
        "download_finished_utc": read("finished.txt"),
        "download_timing": read("time.txt"),
    }


def coverage(frame: pd.DataFrame) -> dict:
    point, assigned, resolved = (
        frame.points.notna(),
        frame.assignee.notna(),
        frame.resolved.notna(),
    )
    return {
        "issues": int(len(frame)),
        "story_point": int(point.sum()),
        "story_point_above_0": int((frame.points > 0).sum()),
        "assignee": int(assigned.sum()),
        "resolution_date": int(resolved.sum()),
        "all_three": int((point & assigned & resolved).sum()),
    }


def weeks_per_person(tickets: pd.DataFrame, with_points: bool) -> tuple[dict, pd.Series]:
    weekly = tickets.groupby(["assignee", "week"]).agg(
        tickets=("week", "size"), points=("points", "sum")
    )
    per_person = weekly.groupby(level="assignee").size()
    out = {
        "persons": int(per_person.size),
        "person_weeks": int(len(weekly)),
        "active_weeks_per_person": dist(per_person),
        "at_least": {
            str(k): {
                "persons": int((per_person >= k).sum()),
                "person_weeks": int(per_person[per_person >= k].sum()),
            }
            for k in WEEK_THRESHOLDS
        },
        "tickets_per_person_week": dist(weekly.tickets),
    }
    if with_points:
        out["points_per_person_week"] = dist(weekly.points)
    return out, per_person


def gaps(tickets: pd.DataFrame, per_person: pd.Series) -> dict:
    keep = per_person[per_person >= 8].index
    shares, longest, span_total, gap_total = [], [], 0, 0
    for _, weeks in tickets[tickets.assignee.isin(keep)].groupby("assignee").week:
        days = np.sort(weeks.unique()).astype("datetime64[D]").astype(int)
        span = (days[-1] - days[0]) // 7 + 1
        missing = span - len(days)
        span_total += int(span)
        gap_total += int(missing)
        shares.append(missing / span)
        longest.append(int((np.diff(days) // 7 - 1).max()) if len(days) > 1 else 0)
    return {
        "persons": int(len(keep)),
        "span_weeks": span_total,
        "gap_weeks": gap_total,
        "gap_share_overall": round(gap_total / span_total, 4) if span_total else None,
        "gap_share_per_person": dist(shares),
        "longest_gap_run_weeks_per_person": dist(longest),
    }


def text(tickets: pd.DataFrame) -> dict:
    titled, described = tickets.has_title == 1, tickets.has_text == 1
    title_chars = tickets.title_chars.where(titled, 0)
    text_chars = tickets.text_chars.where(described, 0)
    return {
        "tickets": int(len(tickets)),
        "with_title": int(titled.sum()),
        "with_description_text": int(described.sum()),
        "with_both": int((titled & described).sum()),
        "title_chars": dist(tickets.title_chars[titled]),
        "description_text_chars": dist(tickets.text_chars[described]),
        "token_estimate": {
            "rule": f"characters / {CHARS_PER_TOKEN}",
            "titles_only": int(title_chars.sum() / CHARS_PER_TOKEN),
            "titles_and_full_description": int((title_chars + text_chars).sum() / CHARS_PER_TOKEN),
            f"titles_and_description_cut_at_{CUT}": int(
                (title_chars + text_chars.clip(upper=CUT)).sum() / CHARS_PER_TOKEN
            ),
        },
    }


def effort(frame: pd.DataFrame) -> dict:
    columns = {
        "Timespent": "timespent",
        "Total_Effort_Minutes": "total_effort",
        "In_Progress_Minutes": "in_progress",
        "Resolution_Time_Minutes": "resolution_time",
    }
    return {name: int((frame[col] > 0).sum()) for name, col in columns.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--container", default="tawos-audit-mysql")
    parser.add_argument("--database", default="TAWOS_DB")
    parser.add_argument("--zip", default="data/tawos/TAWOS.sql.zip", type=Path)
    args = parser.parse_args()

    frame = query(args.container, args.database, ROWS)
    frame["resolved"] = pd.to_datetime(frame.resolved)
    frame["week"] = frame.resolved.dt.to_period("W-SUN").dt.start_time
    users = int(query(args.container, args.database, "SELECT COUNT(*) AS n FROM User").n[0])
    version = str(query(args.container, args.database, "SELECT VERSION() AS v").v[0])

    resolved = frame[frame.resolved.notna()]
    assigned = resolved[resolved.assignee.notna()]
    pointed = assigned[assigned.points.notna()]
    q3_all, per_all = weeks_per_person(assigned, with_points=False)
    q3_pointed, per_pointed = weeks_per_person(pointed, with_points=True)
    eight = assigned[assigned.assignee.isin(per_all[per_all >= 8].index)]
    with_assignee = frame[frame.assignee.notna()]

    out = {
        "ran": date.today().isoformat(),
        "questions": QUESTIONS,
        "questions_commit": git("log", "-1", "--format=%h", "--", Path(QUESTIONS).name),
        "script_commit": git("rev-parse", "--short", "HEAD"),
        "script_uncommitted_changes": bool(git("status", "--porcelain", "--", "tawos_audit.py")),
        "command": "python eval/tawos_audit.py (from the repository root)",
        "download": files(args.zip),
        "mysql_version_loaded_into": version,
        "q1_coverage": {
            "all": coverage(frame),
            "by_project": {key: coverage(group) for key, group in sorted(frame.groupby("project"))},
            "resolution_years": {
                str(year): int(n)
                for year, n in resolved.resolved.dt.year.value_counts().sort_index().items()
            },
        },
        "q2_resolved": {
            "tickets": int(len(resolved)),
            "by_resolution": {
                str(k): int(n) for k, n in resolved.resolution.fillna("NULL").value_counts().items()
            },
            "by_status": {
                str(k): int(n) for k, n in resolved.status.fillna("NULL").value_counts().items()
            },
        },
        "q3_weeks_per_person": {
            "i_resolved_assigned": q3_all,
            "ii_resolved_assigned_pointed": q3_pointed,
        },
        "q4_gaps_persons_with_8_weeks": {
            "i_resolved_assigned": gaps(assigned, per_all),
            "ii_resolved_assigned_pointed": gaps(pointed, per_pointed),
        },
        "q5_text": {
            "a_resolved_assigned": text(assigned),
            "b_persons_with_8_weeks": text(eight),
        },
        "q6_effort_fields_above_0": {
            "all_issues": effort(frame),
            "resolved_assigned": effort(assigned),
        },
        "q7_user_ids": {
            "user_rows": users,
            "distinct_assignee_ids": int(with_assignee.assignee.nunique()),
            "distinct_assignee_ids_by_project": {
                key: int(group.assignee.nunique())
                for key, group in sorted(with_assignee.groupby("project"))
            },
            "issues_whose_assignee_belongs_to_another_project": int(
                (with_assignee.same_project == 0).sum()
            ),
            "issues_whose_assignee_has_no_user_row": int(with_assignee.same_project.isna().sum()),
        },
    }
    path = HERE / "results" / f"tawos_audit_{out['ran']}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
