"""Varied team sizes on real people: what a supervisor would see, week by week. Free, no model.

Run from the repository root:
    PYTHONPATH=backend:eval python eval/varied_teams.py freeze   # once, before any outcome
    PYTHONPATH=backend:eval python eval/varied_teams.py run      # checks the freeze, then runs

`freeze` writes `eval/varied_teams_spec.json` (committed before the first run: the rules below, the
dataset versions, the windows and a SHA-256 of the assignment) and the assignment itself to the
git-ignored `data/eval/varied_teams/`. `run` refuses unless the data and the assignment still hash
to the frozen values; on a fresh clone, with only the public datasets, it rebuilds the assignment
from them with the frozen seed and runs only if it hashes to the committed value. It writes aggregate results to `eval/results/varied_teams_<date>.json` and the
per-case outputs (team figures from at least 5 people, never a person's values) to
`data/eval/varied_teams/`.

Fixed before the first run (2026-11-26):

- **People**: LifeSnaps, everyone with at least 28 days of sleep and steps (`real_data.enough`);
  PMData, all 16 participants as they are, including one with less data than that, since a real
  roster has such people. No one is left out, and no one is in two teams.
- **Teams**: the sorted ids of each dataset shuffled with `SEED`, then cut in the order of
  `SIZES`: LifeSnaps into 3, 4, 5, 6, 9, 11 and 13; PMData into 1, 4, 5 and 6. Eleven teams, each
  with its own research supervisor account, so no two teams share a supervisor or a person.
- **Weeks**: per dataset, every Monday-to-Sunday week starting at least 28 days after the
  dataset's earliest day and ending by its latest day. Original dates are kept; missing readings
  stay missing (zeros that cannot be real are already missing in `real_data`).
- **Each team-week**: members joined before the dataset's first day; the report is made with the
  production code (`reports.build_report`) as of the Monday after the week, then briefed
  (`briefing.brief`) with a stub in place of the model. The stub refuses every call, so the
  briefing falls back to the code's own ranking: the deterministic path. A case where a live
  model would choose the highlights (more than one priority) is counted as such. Each team-week
  is briefed on its own: a proposal it makes is recorded, then removed, so an unanswered
  suggestion never blocks the next week's.
- **Outcomes**: withheld (no metric from 5 people); ready-quiet (no section changed and no
  priority); ready-partial (at least one metric withheld for too few contributors); ready-full
  (every team metric from at least 5 people). A week can be both quiet and partial; both are
  counted.
- **Contributors**: per metric, the people the report used (the evidence's n), against the
  roster. The 4-to-5 boundary is counted where it occurs naturally.
- **Independent recompute**: time asleep, steps and resting heart rate are recomputed for every
  reported section from the source files with the Python standard library (no pandas, no app
  code): each member's mean over the week minus their mean over the 28 days before, with at least
  4 and 14 days, a non-zero spread before, and the median over members. It must match the stored
  figure (to the stored rounding) and its number of members.
- **Objective checks on each briefing and on the fixed-order report** (every section in the
  report's order): numbers in the text match their evidence; every cited evidence id exists in
  the report; the evidence is for this week; no causal wording; no member's email in any text;
  every figure from at least 5 people; a briefing for every ready report and none for a withheld
  one.
- **Cases for the rubric**: the teams are split once, by `SEED`, into rubric-development teams
  and reserved teams, so no person is in both. Reserved cases are scored for relevance and
  action only after the rubric is final.

Datasets: LifeSnaps (Yfantidou et al., Scientific Data 2022; CC BY 4.0;
https://zenodo.org/records/7229547) and PMData (Thambawita et al., MMSys 2020; CC BY 4.0;
https://datasets.simula.no/pmdata/). Neither records wear time, workplace relationships or a
calendar: the teams are formed by us, not real teams, and no calendar line can appear.
"""

import csv
import hashlib
import json
import math
import random
import re
import statistics
import subprocess
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import real_data

HERE = Path(__file__).parent
SPEC = HERE / "varied_teams_spec.json"
PRIVATE = Path("data/eval/varied_teams")
SEED = 20261126
SIZES = {"lifesnaps": [3, 4, 5, 6, 9, 11, 13], "pmdata": [1, 4, 5, 6]}
BASELINE_DAYS = 28
RUBRIC_TEAMS = (
    3  # teams held for designing the rubric; the rest are reserved for scoring
)
RECOMPUTED = ("sleep_minutes", "steps", "resting_hr")


# --- freezing -------------------------------------------------------------------------------


def _sha(paths: list[Path]) -> str:
    digest = hashlib.sha256()
    for path in sorted(paths):
        digest.update(str(path.relative_to(real_data.ROOT)).encode())
        with path.open("rb") as handle:
            for block in iter(lambda: handle.read(1 << 20), b""):
                digest.update(block)
    return digest.hexdigest()


def dataset_versions() -> dict:
    return {
        "lifesnaps": _sha(
            [real_data.LIFESNAPS / "daily_fitbit_sema_df_unprocessed.csv"]
        ),
        "pmdata": _sha(sorted(real_data.PMDATA.glob("p[0-9]*/fitbit/*.json"))),
    }


def people() -> dict[str, dict]:
    return {"lifesnaps": real_data.load_lifesnaps(), "pmdata": real_data.load_pmdata()}


def assign(ids: dict[str, list[str]]) -> dict[str, list[str]]:
    teams = {}
    for dataset, sizes in SIZES.items():
        order = sorted(ids[dataset])
        assert len(order) == sum(sizes), (dataset, len(order), sum(sizes))
        random.Random(SEED).shuffle(order)
        start = 0
        for size in sizes:
            teams[f"{dataset}-{size}"] = sorted(order[start : start + size])
            start += size
    return teams


def windows(frames: dict) -> list[str]:
    first = min(f.index.min().date() for f in frames.values()) + timedelta(
        days=BASELINE_DAYS
    )
    last = max(f.index.max().date() for f in frames.values())
    monday = first + timedelta(days=(7 - first.weekday()) % 7)
    weeks = []
    while monday + timedelta(days=6) <= last:
        weeks.append(monday.isoformat())
        monday += timedelta(days=7)
    return weeks


def rubric_split(teams: list[str]) -> dict[str, list[str]]:
    eligible = sorted(
        t for t in teams if int(t.split("-")[1]) >= 5
    )  # only these can be ready
    chosen = sorted(random.Random(SEED + 1).sample(eligible, RUBRIC_TEAMS))
    return {
        "rubric_development": chosen,
        "reserved": [t for t in eligible if t not in chosen],
    }


def _hash(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def freeze() -> None:
    data = people()
    teams = assign({k: list(v) for k, v in data.items()})
    spec = {
        "frozen": date.today().isoformat(),
        "seed": SEED,
        "sizes": SIZES,
        "people": {k: len(v) for k, v in data.items()},
        "people_with_28_days": {
            k: sum(real_data.enough(f) for f in v.values()) for k, v in data.items()
        },
        "teams": {name: len(ids) for name, ids in teams.items()},
        "assignment_sha256": _hash(teams),
        "weeks": {k: windows(v) for k, v in data.items()},
        "cases": rubric_split(list(teams)),
        "datasets": {
            "lifesnaps": "Yfantidou et al. 2022, Scientific Data; CC BY 4.0; zenodo.org/records/7229547",
            "pmdata": "Thambawita et al. 2020, MMSys; CC BY 4.0; datasets.simula.no/pmdata",
        },
        "dataset_sha256": dataset_versions(),
        "rules": "the module docstring of eval/varied_teams.py at the commit that froze this file",
    }
    PRIVATE.mkdir(parents=True, exist_ok=True)
    (PRIVATE / "assignment.json").write_text(json.dumps(teams, indent=1))
    SPEC.write_text(json.dumps(spec, indent=1) + "\n")
    print(json.dumps({k: spec[k] for k in ("people", "people_with_28_days", "teams")}))
    print({k: (v[0], v[-1], len(v)) for k, v in spec["weeks"].items()}, spec["cases"])


# --- running --------------------------------------------------------------------------------


def _check_frozen(data) -> tuple[dict, dict]:
    spec = json.loads(SPEC.read_text())
    stored = PRIVATE / "assignment.json"
    if not stored.exists():
        # A fresh clone has only the public datasets: the assignment is rebuilt from them with the
        # frozen seed, and used only if it hashes to the committed spec's value.
        rebuilt = assign({k: list(v) for k, v in data.items()})
        if _hash(rebuilt) != spec["assignment_sha256"]:
            sys.exit("Not run: the datasets do not give the frozen assignment")
        PRIVATE.mkdir(parents=True, exist_ok=True)
        stored.write_text(json.dumps(rebuilt, indent=1))
        print("Rebuilt the team assignment from the datasets; it matches the frozen hash.")
    teams = json.loads(stored.read_text())
    problems = []
    if _hash(teams) != spec["assignment_sha256"]:
        problems.append("the assignment changed")
    if assign({k: list(v) for k, v in data.items()}) != teams:
        problems.append("the data no longer gives the same assignment")
    if dataset_versions() != spec["dataset_sha256"]:
        problems.append("a dataset changed")
    if problems:
        sys.exit("Not run: " + "; ".join(problems))
    return spec, teams


# The independent recompute: the source files, read with csv and json, and the rule in words.


def _ls_source() -> dict[str, dict[date, dict[str, float]]]:
    out: dict[str, dict[date, dict[str, float]]] = {}
    path = real_data.LIFESNAPS / "daily_fitbit_sema_df_unprocessed.csv"
    columns = {
        "minutesAsleep": "sleep_minutes",
        "steps": "steps",
        "resting_hr": "resting_hr",
    }
    with path.open(newline="") as handle:
        for row in csv.DictReader(handle):
            pid = f"ls_{row['id'][-6:]}"
            day = date.fromisoformat(row["date"][:10])
            person = out.setdefault(pid, {})
            if day in person:
                continue  # a day's first row only, as `real_data` keeps it
            values = person.setdefault(day, {})
            for column, metric in columns.items():
                try:
                    value = float(row[column])
                except (TypeError, ValueError):
                    continue
                if (
                    not math.isnan(value) and value != 0
                ):  # a zero these cannot truly be is missing
                    values[metric] = value
    return out


def _day(text: str) -> date:
    """PMData writes dates two ways: 2019-11-01 00:00:00 and 11/01/19 00:00:00."""
    if "/" in text:
        return datetime.strptime(text[:8], "%m/%d/%y").date()
    return date.fromisoformat(text[:10])


def _rows(path: Path) -> list[dict]:
    return (
        json.loads(path.read_text()) if path.exists() else []
    )  # a missing file has no days


def _pm_source() -> dict[str, dict[date, dict[str, float]]]:
    out: dict[str, dict[date, dict[str, float]]] = {}
    for folder in sorted(p for p in real_data.PMDATA.glob("p[0-9]*") if p.is_dir()):
        days: dict[date, dict[str, float]] = {}
        fitbit = folder / "fitbit"
        steps: dict[date, float] = {}
        for row in _rows(fitbit / "steps.json"):
            day = _day(row["dateTime"])
            steps[day] = steps.get(day, 0.0) + float(row["value"])
        for day, value in steps.items():
            if value:
                days.setdefault(day, {})["steps"] = value
        for row in _rows(fitbit / "resting_heart_rate.json"):
            value = float(row["value"].get("value") or 0)
            if value:
                day = _day(row["dateTime"])
                days.setdefault(day, {})["resting_hr"] = value
        asleep: dict[date, float] = {}
        for row in _rows(fitbit / "sleep.json"):
            if row.get(
                "mainSleep"
            ):  # the night's main sleep; a later one on the same date wins
                asleep[date.fromisoformat(row["dateOfSleep"])] = float(
                    row["minutesAsleep"]
                )
        for day, value in asleep.items():
            if value:
                days.setdefault(day, {})["sleep_minutes"] = value
        out[folder.name] = days
    return out


def recompute(
    source: dict, members: list[str], metric: str, week_start: date
) -> tuple[float, int] | None:
    changes = []
    for pid in members:
        days = source.get(pid, {})

        def values(first: date, n: int, days: dict = days) -> list[float]:
            got = (
                days.get(first + timedelta(days=i), {}).get(metric) for i in range(n)
            )
            return [v for v in got if v is not None]

        week = values(week_start, 7)
        before = values(week_start - timedelta(days=BASELINE_DAYS), BASELINE_DAYS)
        if len(week) < 4 or len(before) < 14 or statistics.stdev(before) == 0:
            continue
        changes.append(statistics.fmean(week) - statistics.fmean(before))
    return (statistics.median(changes), len(changes)) if len(changes) >= 5 else None


# Objective checks, one claim at a time. Every number in a sentence is matched to the evidence
# field it stands for, with its sign and unit, and every finding to its target week and the
# comparison period its record used. Nothing here reuses the app's own sentence formatting.

CAUSAL = re.compile(
    r"\b(because|caused|due to|led to|leads to|results? in|drove|driven by)\b",
    re.IGNORECASE,
)
UNITS = {
    "sleep_minutes": "min",
    "bedtime_hour": "min",  # shown in minutes, stored in hours
    "active_zone_minutes": "min",
    "steps": "steps",
    "resting_hr": "bpm",
    "hrv_ms": "ms",
    "respiratory_rate": "breaths/min",
    "recovery_score": None,
    "strain": None,
    "stress_score": None,
}
FIGURE = re.compile(r"median(?: change)? ([+-][\d,]+(?:\.\d+)?)(?: (min|steps|bpm|ms|breaths/min)\b)?")
# What the supervisor reads as the metric's name; written out here, not taken from the app.
LABELS = {
    "sleep_minutes": "Time asleep",
    "bedtime_hour": "Bedtime",
    "steps": "Steps",
    "active_zone_minutes": "Active Zone Minutes",
    "resting_hr": "Resting heart rate",
    "hrv_ms": "Heart rate variability",
    "respiratory_rate": "Breathing rate",
    "recovery_score": "Recovery",
    "strain": "Strain",
    "stress_score": "Physical stress signs",
}
UP, DOWN = {"rose", "higher", "later"}, {"fell", "lower", "earlier"}
WORD = re.compile(r"\b(rose|fell|higher|lower|later|earlier)\b")
# Which way most people moved, as every figure has said it since the counts were dropped
# (app.analysis.team.majority, 2026-12-03): "(most of the 8 people lower)", or "(median x; 5
# people, no clear majority either way)". `counts_match_fields` checks the band and how many.
BAND = re.compile(
    r"[(;] ?(?:most of the (\d+) people (higher|lower|later|earlier)"
    r"|(\d+) people, no clear majority either way)\)"
)
SHORT = re.compile(r"\((\d+) of the (\d+) people needed\)")
NAMED = re.compile(r"against ([A-Z][a-z]{2}) (\d{1,2}) to (?:([A-Z][a-z]{2}) )?(\d{1,2})\b")
RUNNING = re.compile(r"for (\d+) weeks running")
MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}
CHECKS = (
    "metric_named",
    "figure_value_sign_unit",
    "direction_word",
    "counts_match_fields",
    "target_week",
    "comparison_period",
    "streak",
    "five_or_more",
)


def _window(record: dict, at: int) -> tuple[date, date] | None:
    spans = record.get("windows") or []
    if len(spans) <= at:
        return None
    return date.fromisoformat(spans[at]["start"]), date.fromisoformat(spans[at]["end"])


def _rolling(week: date) -> tuple[date, date]:
    """The four weeks before the target week: what "the four weeks before" means."""
    return week - timedelta(days=BASELINE_DAYS), week - timedelta(days=1)


def _figure_ok(text: str, metric: str, truth: float) -> bool:
    found = FIGURE.findall(text)
    if len(found) != 1:
        return False
    shown, unit = found[0]
    value = float(shown.replace(",", ""))
    expected = truth * (60 if metric == "bedtime_hour" else 1)
    tolerance = 0.5 if metric == "bedtime_hour" or abs(value) >= 10 else 0.05
    sign_ok = abs(expected) < tolerance or (value > 0) == (expected > 0)
    return sign_ok and abs(value - expected) <= tolerance + 1e-9 and (unit or None) == UNITS[metric]


def _claimed_way(text: str) -> str | None:
    before = text.split("median", 1)[0]
    words = WORD.findall(before)
    if not words:
        return None
    return "up" if words[0] in UP else "down"


def _named_period_ok(text: str, baseline: tuple[date, date] | None, week: date) -> bool:
    """The sentence's comparison period must be the one its figure was measured against."""
    if baseline is None:
        return False
    if "the four weeks before" in text:
        return baseline == _rolling(week)
    named = NAMED.search(text)
    if not named:
        return False  # a figure with no comparison period stated
    m1, d1, m2, d2 = named.groups()
    start, end = baseline
    return (MONTHS.get(m1), int(d1)) == (start.month, start.day) and (
        MONTHS.get(m2 or m1),
        int(d2),
    ) == (end.month, end.day)


def _metric_named(item: dict, record: dict) -> bool:
    """The sentence names the metric its figure is about: the visible label, the item's metric
    and the evidence record's metric all agree. The supervisor reads the label, not the metadata."""
    metric = item["metric"]
    label = LABELS.get(metric)
    opens = bool(label) and re.match(rf"{re.escape(label)}\b(?: has| rose| fell| moved|:)", item["text"])
    return bool(opens) and list(record.get("metrics") or []) == [metric]


def _band_ok(text: str, members: int | None, most_moved: str | None) -> bool:
    """The sentence's band is the record's: the same number of people, and "most" said only
    the way most moved (`most_moved`), "no clear majority" only when neither way had most."""
    band = BAND.search(text)
    if not band:
        return False
    if band[3] is not None:
        return int(band[3]) == members and most_moved is None
    way = "up" if band[2] in UP else "down"
    return int(band[1]) == members and most_moved == way


def _section_claims(item: dict, record: dict, week: date) -> dict[str, bool]:
    metric, text, stats = item["metric"], item["text"], record.get("stats", {})
    target = _window(record, 0) == (week, week + timedelta(days=6))
    period = _window(record, 1) == _rolling(week)  # sections compare with the four weeks before
    short = SHORT.search(text)
    if short:
        return {
            "counts_match_fields": not record.get("sufficient")
            and int(short[1]) == stats.get("members")
            and int(short[2]) == stats.get("minimum_members"),
            "target_week": target,
            "comparison_period": period,
        }
    claims = {
        "figure_value_sign_unit": _figure_ok(text, metric, stats.get("median_change", math.nan)),
        "counts_match_fields": _band_ok(text, stats.get("members"), stats.get("most_moved")),
        "target_week": target,
        "comparison_period": period,
        "five_or_more": bool(record.get("sufficient")) and stats.get("members", 0) >= 5,
    }
    way = _claimed_way(text)
    if way is not None or "no clear change" not in text:
        truth = "up" if stats.get("median_change", 0) > 0 else "down"
        claims["direction_word"] = way == truth
    return claims


def _change_claims(item: dict, record: dict, week: date) -> dict[str, bool]:
    metric, text, stats = item["metric"], item["text"], record.get("stats", {})
    rows = stats.get("weeks") or []
    row = rows[-1] if rows else {}
    way = stats.get("direction")
    running = RUNNING.search(text)
    if running:
        n = int(running[1])
        streak = (
            n == stats.get("weeks_running")
            and n <= len(rows)
            and all(r.get("changed") and r.get("direction") == way for r in rows[-n:])
        )
    else:  # "this week": a change in the target week only
        streak = "this week" in text and stats.get("weeks_running") == 1 and bool(row.get("changed"))
    return {
        "figure_value_sign_unit": _figure_ok(text, metric, row.get("median_change", math.nan)),
        "direction_word": way is not None and _claimed_way(text) == way,
        "counts_match_fields": _band_ok(text, row.get("members"), row.get("most_moved")),
        "target_week": (row.get("start"), row.get("end"))
        == (week.isoformat(), (week + timedelta(days=6)).isoformat())
        and (_window(record, 0) or (None, None))[1] == week + timedelta(days=6),
        "comparison_period": _named_period_ok(text, _window(record, 1), week),
        "streak": streak,
        "five_or_more": row.get("members", 0) >= 5,
    }


def check_items(items: list[dict], report, emails: set[str], week: date) -> dict:
    """Every claim in one output, checked against the evidence field it stands for.

    Returns pass/fail per check (over the claims of that kind), the number of claims checked,
    and the items that carry no checkable figure (a calendar line, a proposal), counted apart.
    """
    evidence = report.evidence or {}
    text = " ".join(i["text"] for i in items)
    refs = [key for i in items for key in i.get("evidence_ids", [])]
    results: dict[str, list[bool]] = {k: [] for k in CHECKS}
    failed: list[str] = []
    other = 0
    for at, item in enumerate(items):
        cited = [evidence[k] for k in item.get("evidence_ids", []) if k in evidence]
        # The fixed five-slot brief (2026-12-01) labels a changed slot "change" but cites the
        # week's section record, which has no week-by-week rows: it is graded as that section.
        weekly = bool(cited) and "weeks" in cited[0].get("stats", {})
        if item["kind"] == "section" or (item["kind"] == "change" and cited and not weekly):
            claims = _section_claims(item, cited[0], week) if cited else {}
        elif item["kind"] == "change":
            claims = _change_claims(item, cited[0], week) if cited else {}
        else:
            other += 1
            continue
        if not cited:
            claims = {"target_week": False}
        else:
            claims["metric_named"] = _metric_named(item, cited[0])
        for name, ok in claims.items():
            results[name].append(ok)
            if not ok:
                failed.append(f"{at}:{name}")
    checks = {k: all(v) for k, v in results.items()}
    checks |= {
        "every_reference_exists": all(k in evidence for k in refs) and (bool(refs) or not items),
        "no_causal_wording": not CAUSAL.search(text),
        "no_member_named": not any(e.split("@")[0] in text for e in emails),
    }
    return {
        "checks": checks,
        "claims": sum(len(v) for v in results.values()),
        "claims_passed": sum(sum(v) for v in results.values()),
        "by_check": {k: [sum(v), len(v)] for k, v in results.items()},
        "items_claim_checked": len(items) - other,
        "items_other": other,
        "failed": failed,
    }


class Stub:
    """Stands in for the model: refuses every call, so the briefing uses the code's ranking."""

    def __init__(self) -> None:
        self.calls = 0

    def complete(self, messages, **_):
        from app.agent.llm import LLMError

        self.calls += 1
        raise LLMError("stub: no model in this run")


def run() -> None:
    data = people()
    spec, teams = _check_frozen(data)
    db_path = PRIVATE / "run.db"
    db_path.unlink(missing_ok=True)
    url = f"sqlite:///{db_path}"
    env = {"FA_DATABASE_URL": url}
    subprocess.run(
        ["alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        check=True,
        capture_output=True,
        env={**__import__("os").environ, **env},
    )
    from app.auth.passwords import hash_password
    from app.db.daily import save_daily
    from app.db.models import TeamAction, User
    from app.teams import memberships, reports
    from app.teams.briefing import brief
    from app.teams.reports import SOURCE
    from sqlalchemy import create_engine, delete, event, select
    from sqlalchemy.orm import Session

    engine = create_engine(url)
    event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    source = {"lifesnaps": _ls_source(), "pmdata": _pm_source()}
    password = hash_password(uuid.uuid4().hex)
    cases = []
    with Session(engine) as db:
        made = {}
        for name, ids in teams.items():
            dataset = name.split("-")[0]
            boss = User(
                email=f"research-{name}@example.org",
                password_hash=password,
                status="approved",
                role="supervisor",
            )
            db.add(boss)
            db.flush()
            team = memberships.create_team(
                db,
                boss,
                f"Research {name} (real data)",
                None,
                datetime(2019, 1, 1, tzinfo=UTC),
            )
            joined = datetime.combine(
                min(data[dataset][p].index.min().date() for p in ids)
                - timedelta(days=1),
                datetime.min.time(),
                UTC,
            )
            emails = set()
            for pid in ids:
                person = User(
                    email=f"{pid}@research.example.org",
                    password_hash=password,
                    status="approved",
                )
                db.add(person)
                db.flush()
                save_daily(db, person.id, SOURCE, data[dataset][pid].dropna(how="all"))
                memberships.join(db, team, person, joined)
                emails.add(person.email)
            made[name] = (team, dataset, ids, emails)
        db.commit()
        for name, (team, dataset, ids, emails) in made.items():
            for start in spec["weeks"][dataset]:
                week = reports.week_of(date.fromisoformat(start))
                now = datetime.combine(
                    week.end + timedelta(days=1), datetime.min.time(), UTC
                )
                report = reports.build_report(db, team, week, now)
                sections = report.body.get("sections", [])
                contributors = {
                    s["metric"]: report.evidence.get(s.get("evidence_id"), {}).get("n")
                    for s in sections
                }
                stub = Stub()
                brief(stub, db, team, report, week.end + timedelta(days=1), now, 0.0)
                briefing = report.body.get("briefing")
                proposals = db.scalars(
                    select(TeamAction).where(
                        TeamAction.team_id == team.id, TeamAction.status == "proposed"
                    )
                ).all()
                proposal_plays = [a.play for a in proposals]
                db.execute(
                    delete(TeamAction).where(
                        TeamAction.team_id == team.id, TeamAction.status == "proposed"
                    )
                )
                fixed = [
                    {
                        "text": s["text"],
                        "kind": "section",
                        "metric": s["metric"],
                        "evidence_ids": [s["evidence_id"]]
                        if s.get("evidence_id")
                        else [],
                    }
                    for s in sections
                ]
                checks_coach = (
                    check_items(briefing["items"], report, emails, week.start)
                    if briefing
                    else None
                )
                checks_fixed = (
                    check_items(fixed, report, emails, week.start) if fixed else None
                )
                agreement = []
                for s in sections:
                    if s["metric"] in RECOMPUTED and s.get("status") in (
                        "changed",
                        "steady",
                    ):
                        stored = report.evidence[s["evidence_id"]]["stats"]
                        mine = recompute(source[dataset], ids, s["metric"], week.start)
                        agreement.append(
                            mine is not None
                            and mine[1] == stored["members"]
                            and abs(mine[0] - stored["median_change"]) <= 0.01
                        )
                status = report.status
                priorities = report.body.get("priorities", [])
                case = {
                    "team": name,
                    "dataset": dataset,
                    "roster": len(ids),
                    "week": start,
                    "status": status,
                    "members_included": report.members_included,
                    "contributors": contributors,
                    "section_status": {s["metric"]: s.get("status") for s in sections},
                    "priorities": len(priorities),
                    "model_would_decide": len(priorities) > 1,
                    "stub_calls": stub.calls,
                    "path": "deterministic"
                    if stub.calls == 0
                    else "stub fallback (live model would choose)",
                    "briefing_kinds": [i["kind"] for i in briefing["items"]]
                    if briefing
                    else None,
                    "proposal_plays": proposal_plays,
                    "checks_coach": checks_coach,
                    "checks_fixed": checks_fixed,
                    "recompute_agrees": agreement,
                    "set": next(
                        (k for k, v in spec["cases"].items() if name in v),
                        "never_ready",
                    ),
                    "briefing_text": [i["text"] for i in briefing["items"]]
                    if briefing
                    else None,
                    "fixed_text": [s["text"] for s in sections],
                    "headline": report.headline,
                }
                cases.append(case)
                db.commit()
    PRIVATE.mkdir(parents=True, exist_ok=True)
    with (PRIVATE / "cases.jsonl").open("w") as handle:
        for case in cases:
            handle.write(json.dumps(case) + "\n")
    summary = summarise(cases, spec)
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        check=False,
        capture_output=True,
        text=True,
    ).stdout.strip()
    summary["commit"] = commit
    out = HERE / "results" / f"varied_teams_{date.today().isoformat()}.json"
    out.write_text(json.dumps(summary, indent=1) + "\n")
    print(json.dumps(summary["outcomes"], indent=1))
    print("written", out)


def summarise(cases: list[dict], spec: dict) -> dict:
    by_team: dict[str, dict] = {}
    for c in cases:
        t = by_team.setdefault(
            c["team"],
            {
                "roster": c["roster"],
                "weeks": 0,
                "withheld": 0,
                "ready": 0,
                "quiet": 0,
                "partial": 0,
                "full": 0,
                "activity_but_no_sleep": 0,
                "metric_at_4": 0,
                "metric_at_5": 0,
                "model_would_decide": 0,
                "contributors_max": 0,
            },
        )
        t["weeks"] += 1
        ns = [n for n in c["contributors"].values() if n is not None]
        t["contributors_max"] = max([t["contributors_max"], *ns])
        if c["status"] != "ready":
            t["withheld"] += 1
            continue
        t["ready"] += 1
        st = c["section_status"]
        t["quiet"] += c["priorities"] == 0 and "changed" not in st.values()
        partial = "not_enough_data" in st.values()
        t["partial"] += partial
        t["full"] += not partial
        t["activity_but_no_sleep"] += (
            st.get("steps") in ("changed", "steady")
            and st.get("sleep_minutes") == "not_enough_data"
        )
        t["metric_at_4"] += 4 in ns
        t["metric_at_5"] += 5 in ns
        t["model_would_decide"] += c["model_would_decide"]

    ready = [c for c in cases if c["status"] == "ready"]
    withheld = [c for c in cases if c["status"] != "ready"]
    recomputed = [a for c in cases for a in c["recompute_agrees"]]

    def tally(which: str) -> dict:
        """Claims checked, apart from outputs that made none (a correctly silent briefing)."""
        outs = [c[which] for c in ready if c.get(which) is not None]
        by = {k: [0, 0] for k in CHECKS}
        for o in outs:
            for k, (passed, checked) in o["by_check"].items():
                by[k][0] += passed
                by[k][1] += checked
        with_claims = [o for o in outs if o["claims"]]
        whole = [k for k in ("every_reference_exists", "no_causal_wording", "no_member_named")]
        return {
            "outputs": len(outs),
            "outputs_with_checked_claims": len(with_claims),
            "outputs_every_claim_passes": sum(all(o["checks"].values()) for o in with_claims),
            "items_claim_checked": sum(o["items_claim_checked"] for o in outs),
            "items_without_checkable_figures": sum(o["items_other"] for o in outs),
            "claims_checked": sum(o["claims"] for o in outs),
            "claims_passed": sum(o["claims_passed"] for o in outs),
            "claims_by_check": {k: f"{p}/{n}" for k, (p, n) in by.items()},
            "whole_output_checks": {
                k: f"{sum(o['checks'][k] for o in outs)}/{len(outs)}" for k in whole
            },
        }

    return {
        "spec_sha256": hashlib.sha256(SPEC.read_bytes()).hexdigest(),
        "team_weeks": len(cases),
        "unique_people": sum(spec["people"].values()),
        "primary_teams": len(by_team),
        "participant_reuse": 0,
        "outcomes": by_team,
        "task_completion": {
            "ready_reports": len(ready),
            "briefing_for_every_ready_report": f"{sum(c['briefing_kinds'] is not None for c in ready)}/{len(ready)}",
            "briefings_with_items": sum(bool(c["briefing_kinds"]) for c in ready),
            "briefings_empty_and_no_priority": sum(
                c["briefing_kinds"] == [] and c["priorities"] == 0 for c in ready
            ),
            "briefings_empty_despite_a_priority": sum(
                c["briefing_kinds"] == [] and c["priorities"] > 0 for c in ready
            ),
            "no_briefing_for_withheld": f"{sum(c['briefing_kinds'] is None for c in withheld)}/{len(withheld)}",
        },
        # The per-claim grader replaced the first run's looser one after that run (a reviewer
        # showed it could pass a wrong sign, numerator, week or baseline); the cases, weeks and
        # rules are the frozen ones. backend/tests/test_varied_teams_grader.py corrupts a
        # correct finding each way and requires this grader to reject it.
        "grader": "per-claim, field-matched (revised after the first run)",
        "checks_coach": tally("checks_coach"),
        "checks_fixed_order": tally("checks_fixed"),
        # Covers three of the nine metrics: time asleep, steps and resting heart rate.
        "recompute_agrees": f"{sum(recomputed)}/{len(recomputed)}",
        # Added after the first full run (descriptive, not a pre-registered outcome): why sections
        # were withheld, by metric, so "partial" is not read as a team-size effect alone.
        "withheld_sections_by_contributors": _withheld_breakdown(ready),
        "paths": {
            p: sum(c["path"] == p for c in cases if c["status"] == "ready")
            for p in {c["path"] for c in cases}
        },
    }


def _withheld_breakdown(ready: list[dict]) -> dict:
    out: dict[str, dict[str, int]] = {}
    for c in ready:
        for metric, state in c["section_status"].items():
            if state != "not_enough_data":
                continue
            n = c["contributors"].get(metric) or 0
            bucket = (
                "0 (no readings)" if n == 0 else ("4 (one short)" if n == 4 else "1-3")
            )
            row = out.setdefault(metric, {})
            row[bucket] = row.get(bucket, 0) + 1
    return out


if __name__ == "__main__":
    {"freeze": freeze, "run": run}[sys.argv[1]]()
