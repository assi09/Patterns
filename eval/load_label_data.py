"""Person-weeks, truth labels, the split and Jev's input for the load-label evaluation.

Follows eval/load_label_plan_2026-12-02.md (frozen). Reads the throwaway TAWOS container; ticket
text stays in memory and in the request to Jev. Nothing here writes text or ids to the repository.
"""

import hashlib
import io
import random
import re
import subprocess
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from tawos_filter_steps import MIN_TICKETS, MONDAY, POINT_RANGE, WORK, usable

SEED = 20261202
TUNING_SHARE = 0.40
KEEP_WEEKS = 8
BASELINE_WEEKS = 4
DESCRIPTION_CHARS = 300
MAX_TICKETS = 20
LABELS = ("minimal", "normal", "heavy")

ROWS = """
SELECT i.ID AS issue, p.Project_Key AS project, i.Assignee_ID AS assignee,
       i.Resolution_Date AS resolved, i.Story_Point AS points, i.Resolution AS resolution,
       i.Type AS type, i.Priority AS priority,
       COALESCE(i.Title, '') AS title, COALESCE(i.Description_Text, '') AS text
FROM Issue i LEFT JOIN Project p ON p.ID = i.Project_ID
WHERE i.Resolution_Date IS NOT NULL AND i.Assignee_ID IS NOT NULL AND i.Story_Point IS NOT NULL
"""

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
MENTION = re.compile(r"@[\w.\-]+|\[~[^\]]*\]")
PLACEHOLDER = re.compile(r"<\s*(?:USER|EMAIL)\s*>", re.IGNORECASE)
URL = re.compile(r"(?:https?|ftp)://\S+|www\.\S+", re.IGNORECASE)
ISSUE_KEY = re.compile(r"\b[A-Z][A-Z0-9]+-\d+\b")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
SPACES = re.compile(r"\s+")


def redact(text: str) -> str:
    """What may leave the machine: no emails, mentions, placeholders, URLs or issue keys."""
    text = CONTROL.sub(" ", text or "")
    for pattern in (EMAIL, URL, MENTION, PLACEHOLDER, ISSUE_KEY):
        text = pattern.sub(" ", text)
    return SPACES.sub(" ", text).strip()


@dataclass
class Week:
    person: str
    project: str
    week: int
    points: float
    tickets: pd.DataFrame = field(repr=False)
    label: str = ""


def query(container: str, database: str, sql: str) -> pd.DataFrame:
    """Like tawos_audit.query, but reads ticket text as UTF-8 (a stray byte becomes U+FFFD)."""
    command = [
        "docker",
        "exec",
        "-i",
        container,
        "mysql",
        "--batch",
        "--default-character-set=utf8mb4",
        "-uroot",
        database,
    ]
    out = subprocess.run(command, input=sql.encode(), capture_output=True, check=True)
    text = out.stdout.decode("utf-8", errors="replace")
    return pd.read_csv(
        io.StringIO(text), sep="	", na_values=["NULL"], keep_default_na=False, quoting=3
    )


def load(container: str, database: str) -> pd.DataFrame:
    frame = query(container, database, ROWS)
    frame["resolved"] = pd.to_datetime(frame.resolved)
    frame["week"] = (frame.resolved.dt.normalize() - MONDAY).dt.days // 7
    frame = frame[frame.resolution.isin(WORK) & frame.points.between(*POINT_RANGE)]
    frame["assignee"] = frame.assignee.astype(int).astype(str)
    for column in ("type", "priority", "title", "text"):
        frame[column] = frame[column].fillna("").astype(str)
    for column in ("title", "text"):  # mysql --batch writes tabs and newlines as \t and \n
        frame[column] = frame[column].str.replace(r"\\[ntr0]", " ", regex=True)
    return frame


def person_weeks(kept: pd.DataFrame, analysis: str) -> list[Week]:
    """Kept weeks of persons with at least 8 of them, labelled from the person's own points."""
    weeks = usable(kept)
    if analysis == "main":
        sizes = weeks.groupby(["assignee", "week"]).size()
        full = sizes[sizes >= MIN_TICKETS].index
        weeks = weeks[weeks.set_index(["assignee", "week"]).index.isin(full)]
    out = []
    for person, group in weeks.groupby("assignee"):
        by_week = list(group.groupby("week"))
        if len(by_week) < KEEP_WEEKS:
            continue
        points = np.array([g.points.sum() for _, g in by_week])
        low, high = np.percentile(points, [25, 75])
        for (week, tickets), total in zip(by_week, points, strict=True):
            label = "heavy" if total > high else "minimal" if total < low else "normal"
            out.append(
                Week(person, tickets.project.iloc[0], int(week), float(total), tickets, label)
            )
    return out


def split(persons: dict[str, str]) -> tuple[set[str], set[str]]:
    """Persons by project, shuffled with the seed: 40% tuning, 60% golden; one-person projects
    go wholly to the golden set."""
    rng = random.Random(SEED)
    tuning, golden = set(), set()
    by_project: dict[str, list[str]] = {}
    for person, project in sorted(persons.items()):
        by_project.setdefault(project, []).append(person)
    for project in sorted(by_project):
        members = sorted(by_project[project])
        rng.shuffle(members)
        n = int(len(members) * TUNING_SHARE) if len(members) > 1 else 0
        tuning.update(members[:n])
        golden.update(members[n:])
    return tuning, golden


def digest(persons: set[str]) -> str:
    return hashlib.sha256("\n".join(sorted(persons)).encode()).hexdigest()


def shares(series: pd.Series) -> dict[str, float]:
    counts = series.replace("", "unknown").value_counts(normalize=True)
    return {str(k): round(float(v), 2) for k, v in counts.items()}


def baseline(kept: pd.DataFrame, person: str, week: int) -> pd.DataFrame:
    rows = kept[(kept.assignee == person) & kept.week.between(week - BASELINE_WEEKS, week - 1)]
    return rows


def summary(rows: pd.DataFrame, week: int) -> dict:
    """The previous 4 calendar weeks, by plain code: no points, no labels."""
    per_week = [int((rows.week == week - k).sum()) for k in range(BASELINE_WEEKS, 0, -1)]
    return {
        "tickets_per_week_oldest_first": per_week,
        "average_tickets_per_week": round(sum(per_week) / BASELINE_WEEKS, 2),
        "weeks_with_no_tickets": sum(n == 0 for n in per_week),
        "type_share": shares(rows.type) if len(rows) else {},
        "priority_share": shares(rows.priority) if len(rows) else {},
        "average_title_characters": round(float(rows.title.str.len().mean()), 1)
        if len(rows)
        else 0,
        "average_description_characters": (
            round(float(rows.text.str.len().mean()), 1) if len(rows) else 0
        ),
    }


def this_week(tickets: pd.DataFrame) -> dict:
    latest = tickets.sort_values(["resolved", "issue"], ascending=False).head(MAX_TICKETS)
    return {
        "ticket_count": int(len(tickets)),
        "tickets_shown": int(len(latest)),
        "tickets": [
            {
                "type": row.type or "unknown",
                "priority": row.priority or "unknown",
                "title": redact(row.title),
                "description": redact(row.text)[:DESCRIPTION_CHARS],
            }
            for row in latest.itertuples()
        ],
    }


def state(kept: pd.DataFrame, item: Week) -> dict:
    rows = baseline(kept, item.person, item.week)
    return {"this_week": this_week(item.tickets), "previous_4_weeks": summary(rows, item.week)}


def weighted_counts(kept: pd.DataFrame, item: Week, bug_weight: float) -> tuple[float, float]:
    """This week's and the previous 4 weeks' mean weighted ticket counts (Bug = bug_weight)."""

    def weigh(rows: pd.DataFrame) -> float:
        return float(np.where(rows.type.str.lower() == "bug", bug_weight, 1.0).sum())

    rows = baseline(kept, item.person, item.week)
    return weigh(item.tickets), weigh(rows) / BASELINE_WEEKS


def rules_label(now: float, usual: float, low: float, high: float) -> str:
    if usual == 0:
        return "heavy" if now > 0 else "normal"
    ratio = now / usual
    return "minimal" if ratio < low else "heavy" if ratio > high else "normal"
