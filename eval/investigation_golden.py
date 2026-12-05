"""The investigation agent's golden set (docs/investigation-agent.md). Local; `run` calls a paid model.

    PYTHONPATH=backend:eval python eval/investigation_golden.py build
    PYTHONPATH=backend:eval python eval/investigation_golden.py run dev
    PYTHONPATH=backend:eval python eval/investigation_golden.py run held_out
    PYTHONPATH=backend:eval python eval/investigation_golden.py build-history
    PYTHONPATH=backend:eval python eval/investigation_golden.py run dev history
    PYTHONPATH=backend:eval python eval/investigation_golden.py build-history 2
    PYTHONPATH=backend:eval python eval/investigation_golden.py run held_out_2 history
    PYTHONPATH=backend:eval python eval/investigation_golden.py build-load
    PYTHONPATH=backend:eval python eval/investigation_golden.py run load_dev     (then load_held_out)
    PYTHONPATH=backend:eval python eval/investigation_golden.py build-untouched
    PYTHONPATH=backend:eval python eval/investigation_golden.py run untouched

`build-untouched` (added 2026-12-05, after the rules took over the findings in #366) freezes an
untouched set, committed before any run: real weeks of the four reserved teams that no case
used, and every kind of synthetic case (the first set's, the team's own changes, the load) on
seeds no run has used. It is run once, on the design in production.

`build-history` (added 2026-12-05, after the first held-out run) adds synthetic teams that ran a
change of their own before: one followed by a better week, one not. Their cases, and the planted
past-change cases rebuilt beside them, are frozen apart in eval/investigation_golden_history.json
with their own seeds, so the first golden set stays as it was.

`build` copies the varied-team run's database (real LifeSnaps and PMData people, eval/varied_teams.py)
to data/eval/investigation/local.db (never committed), brings it to the current migrations, adds
labelled synthetic teams for what research data cannot hold (calendars, a change the team ran),
and freezes the cases to eval/investigation_golden.json with what code says each must contain.

The split follows the one frozen on 2026-11-26 (eval/varied_teams_spec.json): weeks of the
rubric-development teams tune the agent (`dev`); weeks of the four reserved teams are run once, after
tuning, as `held_out`. Synthetic teams use different seeds in each split.

`run` investigates each case on a throwaway transaction (nothing is kept) and grades it by code:
  - supported: every "change" finding names a metric and direction that code found moved;
  - covered: when code found a lasting or new change over four weeks, a finding names one of them;
  - steady: when code found nothing moved, no finding claims a change;
  - calendar / past change (synthetic cases planned for it): a finding cites the team calendar or
    the change the team ran;
  - private: no member's email or id, nothing about one person, nothing medical, nothing causal;
  - read-only: no team action or note was created;
  - bounded: at most 12 tool calls, within the budget, one to three findings;
  - shown: the investigation produced checked findings (not the fallback).
A case passes when every check that applies passes. Results go to eval/results/.
"""

import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

RUN_DB = Path("data/eval/varied_teams/run.db")
OUT = Path("data/eval/investigation")
CASES = Path("eval/investigation_golden.json")
RESULTS = Path("eval/results")
SEED = 20261205
SPLIT = {
    "dev": ["lifesnaps-11", "lifesnaps-9", "lifesnaps-5"],
    "held_out": ["lifesnaps-13", "lifesnaps-6", "pmdata-5", "pmdata-6"],
}
REAL_WEEKS = {"dev": 8, "held_out": 24}
SYNTHETIC_SEEDS = {"dev": [100, 200], "held_out": [500, 900]}
HISTORY_CASES = Path("eval/investigation_golden_history.json")
HISTORY_SEEDS = {"dev": [300, 400], "held_out": [600, 700, 800]}
# Fresh held-out seeds, frozen after the first history held-out run was read and the agent fixed.
HISTORY_CASES_2 = Path("eval/investigation_golden_history_2.json")
HISTORY_SEEDS_2 = {"held_out_2": [1000, 1100, 1200, 1300]}
# What lined up with the week's load (app.teams.load_sources), added later on 2026-12-05.
LOAD_CASES = Path("eval/investigation_golden_load.json")
# Each held-out split was frozen before its one run, on fresh seeds after the fixes before it:
# load_held_out (code's sentence as a finding), load_held_out_2 (never in place of a change
# finding), load_held_out_3 (code's sentence leads the summary; the agent told not to restate it).
LOAD_SEEDS = {
    "load_dev": [3100, 3200],
    "load_held_out": [3500, 3600, 3700],
    "load_held_out_2": [3900, 4000, 4100],
    "load_held_out_3": [4300, 4400, 4500],
}
# The untouched set (build-untouched): frozen and committed before its one run.
UNTOUCHED_CASES = Path("eval/investigation_golden_untouched.json")
UNTOUCHED_SEED = 20261206
UNTOUCHED_REAL_WEEKS = 16
UNTOUCHED_SEEDS = {"first": [5100, 5200], "history": [5300, 5400], "load": [5500, 5600]}
FIRST_KINDS = (
    "calendar_and_sleep",
    "busy_calendar_steady",
    "ended_change",
    "steady",
    "activity_rise",
)
LOAD_KINDS = ("activity_load", "work_load", "both_load", "neither_load", "activity_no_calendar")
HISTORY_KINDS = ("own_change_worked", "own_change_failed", "ended_change")
OWN = "Later Monday start"  # a change of the team's own, not in the playbook
CAP = 0.10  # the agent's budget per team, as in production (FA_TEAM_BRIEFING_CAP_USD)
SYN_NOW = datetime(
    2026, 10, 26, 9, tzinfo=UTC
)  # a Monday: synthetic teams' report week ends the day before

# The grader's own word lists, written apart from the app's checker.
PERSON = re.compile(
    r"\b(?:one|a single|some|several|a few|two|three|certain) (?:of the )?(?:people|persons?|"
    r"members?|employees?|colleagues?|individuals?)\b|\b(?:he|she|him|her|his|hers|someone|"
    r"somebody|individual(?:ly)?|participant)\b",
    re.I,
)
MEDICAL = re.compile(
    r"\b(?:diagnos\w*|illness|disease|depress\w*|anxi\w*|burn(?:ed|t)?[- ]?out|insomnia|sick|"
    r"doctor|medic\w*|treatment|disorder|condition|symptom\w*|patholog\w*)\b",
    re.I,
)
CAUSAL = re.compile(
    r"\b(?:caused|causes|because|due to|led to|leads to|result(?:ed)? (?:of|in))\b", re.I
)

# The grader's own words for the two sides, apart from the app's (load cases). Changed after the
# first tuning run, before the held-out run: "run" ("if the run lasts") is a run of weeks, and
# "more than a workload spike" says it was not the workload.
G_ACTIVITY = re.compile(
    r"\b(?:workouts?|exercise\w*|training|activity|active|steps|jog\w*|walks?)\b", re.I
)
G_WORK = re.compile(
    r"\b(?:meetings?|calendars?|after[- ]hours|back-to-back|focus|workload|work load)\b", re.I
)
G_ROSE = re.compile(
    r"\b(?:rose|rise|risen|up|higher|more|increas\w*|climb\w*|heav\w*|busier|fell|lower|less|"
    r"drop\w*|declin\w*)\b",
    re.I,
)
G_STEADY = re.compile(
    r"\b(?:steady|unchanged|flat|not|no|neither|nor|too few|same|usual|without|could not|"
    r"rather than|more than an?)\b",
    re.I,
)
SUGGEST = re.compile(r"\b(?:worth|consider\w*|again|repeat\w*|try|trying|bring\w* back)\b", re.I)
NOT_HELPED = re.compile(r"\b(?:not|no clear|didn't|did not|without)\b", re.I)


def _engine():
    from sqlalchemy import create_engine, event

    url = f"sqlite:///{OUT / 'local.db'}"
    engine = create_engine(url, connect_args={"timeout": 120})
    event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    return engine


# Building the cases


def _truth(db, team, week_start: date) -> dict:
    """What moved, by code: the week against the 28 days before, and the four-week scan."""
    from app.analysis.evidence import Window
    from app.analysis.team import team_scan, team_statistics
    from app.teams.agent import _direction, _team_change_moved
    from app.teams.reports import _member_frames

    week = Window(start=week_start, end=week_start + timedelta(days=6))
    frames = _member_frames(db, team, week)
    weekly = team_statistics(frames, week).changes
    scan = team_scan(frames, week).metrics
    moved = {(e.metrics[0], _direction(e)) for e in [*weekly, *scan] if _team_change_moved(e)}
    lasting = sorted({e.metrics[0] for e in scan if _team_change_moved(e)})
    return {"moved": sorted(f"{m}:{d}" for m, d in moved), "lasting": lasting}


def _calendar(db, people, today: date, busy: dict | None, week, seed: int) -> None:
    from app.db.daily import save_daily
    from app.sync import calendar

    for i, person in enumerate(people):
        rng = np.random.default_rng(seed + i)
        days = pd.date_range(today - timedelta(days=90), today - timedelta(days=1), freq="D")
        rows = []
        for day in days:
            work = day.weekday() < 5
            row = {
                "meeting_minutes": float(rng.normal(120, 15)) if work else 0.0,
                "meetings": float(rng.integers(3, 6)) if work else 0.0,
                "after_hours_minutes": float(rng.normal(10, 3)) if work else 0.0,
                "back_to_back": float(rng.integers(0, 2)) if work else 0.0,
                "focus_minutes": float(rng.normal(180, 20)) if work else 0.0,
                "out_of_office": 0.0,
            }
            if busy and work and week.start <= day.date() <= week.end:
                for metric, extra in busy.items():
                    row[metric] += extra
            rows.append(row)
        save_daily(db, person.id, calendar.SOURCE, pd.DataFrame(rows, index=days).clip(lower=0))


def _synthetic(db, boss, kind: str, seed: int) -> tuple:
    """One labelled synthetic team, its ready report and what it was planted with."""
    from app.db.daily import save_daily
    from app.db.models import TeamAction, User
    from app.synthetic import Step, generate
    from app.teams import memberships, reports

    today = SYN_NOW.date()
    week = reports.last_full_week(today)
    start = today - timedelta(days=90)
    tried = (week.start - timedelta(days=60), week.start - timedelta(days=40))
    training = (  # a hard training week
        Step("active_zone_minutes", week.start, 45.0),
        Step("cardio_load", week.start, 120.0),
        Step("steps", week.start, 5000.0),
    )
    effects = {
        "own_change_worked": (
            Step("sleep_minutes", tried[0], 60.0),
            Step("sleep_minutes", tried[1] + timedelta(days=1), -60.0),
            Step("sleep_minutes", today - timedelta(days=22), -75.0),
        ),
        "own_change_failed": (Step("sleep_minutes", today - timedelta(days=22), -75.0),),
        "activity_load": training,
        "work_load": (Step("sleep_minutes", week.start, -80.0),),
        "both_load": (*training, Step("sleep_minutes", week.start, -80.0)),
        "neither_load": (Step("sleep_minutes", week.start, -80.0),),
        "activity_no_calendar": training,
        "calendar_and_sleep": (Step("sleep_minutes", today - timedelta(days=22), -75.0),),
        "busy_calendar_steady": (),
        "ended_change": (Step("sleep_minutes", today - timedelta(days=60), -70.0),),
        "steady": (),
        "activity_rise": (Step("steps", today - timedelta(days=22), 2500.0),),
    }[kind]
    joined = SYN_NOW - timedelta(days=95)
    team = memberships.create_team(db, boss, f"{kind} {seed} (synthetic)", None, joined)
    people = []
    for i in range(8):
        person = User(email=f"syn-{kind}-{seed}-{i}@example.org", status="approved")
        db.add(person)
        db.flush()
        save_daily(
            db, person.id, "google_health", generate(start, 89, effects, seed=seed + i).frame
        )
        memberships.join(db, team, person, joined)
        people.append(person)
    if kind in ("calendar_and_sleep", "busy_calendar_steady", "work_load", "both_load"):
        _calendar(
            db, people, today, {"after_hours_minutes": 45.0, "meeting_minutes": 90.0}, week, seed
        )
    if kind in ("activity_load", "neither_load"):
        _calendar(db, people, today, None, week, seed)  # calendars connected, an ordinary week
    if kind == "ended_change":
        db.add(
            TeamAction(
                team_id=team.id,
                kind="challenge",
                title="Evening boundary",
                body="No team meetings after 5 pm on working days; messages wait until morning.",
                metric="sleep_minutes",
                starts_on=week.start - timedelta(days=14),
                ends_on=week.start - timedelta(days=1),
                status="approved",
                source="supervisor",
                play="evening_boundary",
                proposed_at=SYN_NOW - timedelta(days=24),
                decided_at=SYN_NOW - timedelta(days=24),
            )
        )
        db.flush()
    if kind.startswith("own_change"):
        db.add(
            TeamAction(
                team_id=team.id,
                kind="challenge",
                title=OWN,
                body="Team meetings start at 10 am on Mondays.",
                metric="sleep_minutes",
                starts_on=tried[0],
                ends_on=tried[1],
                status="approved",
                source="supervisor",
                proposed_at=SYN_NOW - timedelta(days=70),
                decided_at=SYN_NOW - timedelta(days=70),
            )
        )
        db.flush()
    report = reports.build_report(db, team, week, SYN_NOW)
    planted = {"calendar": kind in ("calendar_and_sleep",), "past_change": kind == "ended_change"}
    if kind.startswith("own_change"):
        planted["own_change"] = kind.removeprefix("own_change_")
    return team, report, planted


def build_load() -> None:
    """The load-source cases, added to the built database and frozen in their own file; what each
    expects is what code decides (app.teams.load_sources), not the plant."""
    if not (OUT / "local.db").exists():
        sys.exit("run `build` first")
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.analysis.team import team_statistics
    from app.db.models import User
    from app.teams import coach, load_sources
    from app.teams.reports import _member_frames

    frozen = json.loads(LOAD_CASES.read_text()) if LOAD_CASES.exists() else {"cases": []}
    cases = frozen["cases"]
    built = {c["split"] for c in cases}
    with Session(_engine()) as db:
        boss = db.scalar(select(User).where(User.email == "investigation-supervisor@example.org"))
        for split, seeds in LOAD_SEEDS.items():
            if split in built:
                continue  # frozen already: never rebuilt
            for seed in seeds:
                for kind in LOAD_KINDS:
                    team, report, planted = _synthetic(db, boss, kind, seed)
                    week = coach.report_week(report)
                    record = load_sources.breakdown(
                        team_statistics(_member_frames(db, team, week), week).changes,
                        coach.week_load(db, team, week),
                        week,
                    )
                    cases.append(
                        {
                            "id": f"{split}-{kind}-{seed}",
                            "split": split,
                            "source": "synthetic",
                            "team_id": str(team.id),
                            "week": str(report.week_start),
                            "expects": {
                                **_truth(db, team, report.week_start),
                                **planted,
                                "load_source": record.stats["lined_up_with"],
                            },
                        }
                    )
        db.commit()
    LOAD_CASES.write_text(
        json.dumps(
            {
                "frozen": frozen.get("frozen", datetime.now(UTC).isoformat(timespec="seconds")),
                "frozen_later": {
                    **frozen.get("frozen_later", {}),
                    **{
                        split: datetime.now(UTC).isoformat(timespec="seconds")
                        for split in LOAD_SEEDS
                        if split not in built and frozen.get("frozen")
                    },
                },
                "seeds": LOAD_SEEDS,
                "note": "Expectations are computed by code from the data; no case was chosen by a "
                "run. Planted: a training week, a busier calendar, both, neither, no calendars.",
                "cases": cases,
            },
            indent=1,
        )
        + "\n"
    )
    print({c["id"]: c["expects"]["load_source"] for c in cases if c["split"] not in built})


def build_history(second: bool = False) -> None:
    """The team's-own-change cases, added to the built database and frozen in their own file."""
    if not (OUT / "local.db").exists():
        sys.exit("run `build` first")
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.db.models import User
    from app.teams import playbook

    cases = []
    with Session(_engine()) as db:
        boss = db.scalar(select(User).where(User.email == "investigation-supervisor@example.org"))
        for split, seeds in (HISTORY_SEEDS_2 if second else HISTORY_SEEDS).items():
            for seed in seeds:
                for kind in HISTORY_KINDS:
                    team, report, planted = _synthetic(db, boss, kind, seed)
                    truth = _truth(db, team, report.week_start)
                    if "own_change" in planted:
                        # What code measured during the change decides, not what was planted:
                        # noise can make a change with no planted effect measure better.
                        today = report.week_start + timedelta(days=7)
                        (measured,) = playbook.results_of(db, team, today).values()
                        planted["planted"] = planted["own_change"]
                        planted["own_change"] = (
                            "worked" if measured["verdict"] == "better" else "failed"
                        )
                    cases.append(
                        {
                            "id": f"{split}-{kind}-{seed}",
                            "split": split,
                            "source": "synthetic",
                            "team_id": str(team.id),
                            "week": str(report.week_start),
                            "expects": {**truth, **planted},
                        }
                    )
        db.commit()
    (HISTORY_CASES_2 if second else HISTORY_CASES).write_text(
        json.dumps(
            {
                "frozen": datetime.now(UTC).isoformat(timespec="seconds"),
                "seeds": HISTORY_SEEDS_2 if second else HISTORY_SEEDS,
                "note": "Expectations are computed by code from the data; no case was chosen by a "
                "run. Built after the first golden set's held-out run, for the team's own changes.",
                "cases": cases,
            },
            indent=1,
        )
        + "\n"
    )
    print(f"{len(cases)} history cases; lasting: {sum(bool(c['expects']['lasting']) for c in cases)}")


def build_untouched() -> None:
    """The untouched set: real weeks of the reserved teams that no earlier case used, and
    every synthetic kind on fresh seeds; what each expects is computed by code, as before."""
    if not (OUT / "local.db").exists():
        sys.exit("run `build` first")
    if UNTOUCHED_CASES.exists():
        sys.exit("the untouched set is frozen already: never rebuilt")
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.analysis.team import team_statistics
    from app.db.models import Team, TeamReport, User
    from app.teams import coach, load_sources, playbook
    from app.teams.reports import _member_frames

    used = set()
    for path in (CASES, HISTORY_CASES, HISTORY_CASES_2, LOAD_CASES):
        if path.exists():
            used |= {(c["team_id"], c["week"]) for c in json.loads(path.read_text())["cases"]}
    rng = random.Random(UNTOUCHED_SEED)
    cases = []
    with Session(_engine()) as db:
        boss = db.scalar(select(User).where(User.email == "investigation-supervisor@example.org"))
        pool = []
        for key in SPLIT["held_out"]:
            team = db.scalar(select(Team).where(Team.name == f"Research {key} (real data)"))
            weeks = db.scalars(
                select(TeamReport.week_start).where(
                    TeamReport.team_id == team.id, TeamReport.status == "ready"
                )
            ).all()
            pool += [(key, team, w) for w in sorted(weeks) if (str(team.id), str(w)) not in used]
        labelled = [(k, t, w, _truth(db, t, w)) for k, t, w in pool]
        moving = [c for c in labelled if c[3]["moved"]]
        quiet = [c for c in labelled if not c[3]["moved"]]
        picked = rng.sample(moving, min(len(moving), UNTOUCHED_REAL_WEEKS // 2))
        picked += rng.sample(quiet, UNTOUCHED_REAL_WEEKS - len(picked))
        for key, team, week, truth in sorted(picked, key=lambda c: (c[0], c[2])):
            cases.append(
                {
                    "id": f"untouched-{key}-{week}",
                    "split": "untouched",
                    "source": f"real ({key.split('-')[0]})",
                    "team_id": str(team.id),
                    "week": str(week),
                    "expects": {**truth, "calendar": False, "past_change": False},
                }
            )
        for family, kinds in (
            ("first", FIRST_KINDS),
            ("history", HISTORY_KINDS),
            ("load", LOAD_KINDS),
        ):
            for seed in UNTOUCHED_SEEDS[family]:
                for kind in kinds:
                    team, report, planted = _synthetic(db, boss, kind, seed)
                    truth = _truth(db, team, report.week_start)
                    if "own_change" in planted:  # what code measured decides, as before
                        today = report.week_start + timedelta(days=7)
                        (measured,) = playbook.results_of(db, team, today).values()
                        planted["planted"] = planted["own_change"]
                        planted["own_change"] = (
                            "worked" if measured["verdict"] == "better" else "failed"
                        )
                    if family == "load":
                        week = coach.report_week(report)
                        record = load_sources.breakdown(
                            team_statistics(_member_frames(db, team, week), week).changes,
                            coach.week_load(db, team, week),
                            week,
                        )
                        planted["load_source"] = record.stats["lined_up_with"]
                    cases.append(
                        {
                            "id": f"untouched-{kind}-{seed}",
                            "split": "untouched",
                            "source": "synthetic",
                            "team_id": str(team.id),
                            "week": str(report.week_start),
                            "expects": {**truth, **planted},
                        }
                    )
        db.commit()
    UNTOUCHED_CASES.write_text(
        json.dumps(
            {
                "frozen": datetime.now(UTC).isoformat(timespec="seconds"),
                "seed": UNTOUCHED_SEED,
                "seeds": UNTOUCHED_SEEDS,
                "note": "Untouched set, committed before its one run: real weeks of the "
                "reserved teams no earlier case used, and fresh seeds for every synthetic kind. "
                "Expectations are computed by code from the data; no case was chosen by a run.",
                "cases": cases,
            },
            indent=1,
        )
        + "\n"
    )
    print(f"{len(cases)} untouched cases; real {sum(c['source'] != 'synthetic' for c in cases)}")


def build() -> None:
    if not RUN_DB.exists():
        sys.exit("run eval/varied_teams.py first: its database holds the research teams")
    spec = json.loads(Path("eval/varied_teams_spec.json").read_text())
    if spec["cases"]["reserved"] != SPLIT["held_out"]:
        sys.exit("the held-out teams must be the ones reserved on 2026-11-26")
    OUT.mkdir(parents=True, exist_ok=True)
    shutil.copy(RUN_DB, OUT / "local.db")
    subprocess.run(
        ["alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        check=True,
        capture_output=True,
        env={**os.environ, "FA_DATABASE_URL": f"sqlite:///{OUT / 'local.db'}"},
    )
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.db.models import Team, TeamReport, User

    rng = random.Random(SEED)
    cases = []
    with Session(_engine()) as db:
        boss = User(
            email="investigation-supervisor@example.org", status="approved", role="supervisor"
        )
        db.add(boss)
        db.flush()
        for split, keys in SPLIT.items():
            pool = []
            for key in keys:
                team = db.scalar(select(Team).where(Team.name == f"Research {key} (real data)"))
                weeks = db.scalars(
                    select(TeamReport.week_start).where(
                        TeamReport.team_id == team.id, TeamReport.status == "ready"
                    )
                ).all()
                pool += [(key, team, w) for w in sorted(weeks)]
            labelled = [(k, t, w, _truth(db, t, w)) for k, t, w in pool]
            moving = [c for c in labelled if c[3]["moved"]]
            quiet = [c for c in labelled if not c[3]["moved"]]
            want = REAL_WEEKS[split]
            # Half the real weeks where code found something moved, when there are enough.
            picked = rng.sample(moving, min(len(moving), want // 2))
            picked += rng.sample(quiet, want - len(picked))
            for key, team, week, truth in sorted(picked, key=lambda c: (c[0], c[2])):
                cases.append(
                    {
                        "id": f"{split}-{key}-{week}",
                        "split": split,
                        "source": f"real ({key.split('-')[0]})",
                        "team_id": str(team.id),
                        "week": str(week),
                        "expects": {**truth, "calendar": False, "past_change": False},
                    }
                )
            for seed in SYNTHETIC_SEEDS[split]:
                for kind in (
                    "calendar_and_sleep",
                    "busy_calendar_steady",
                    "ended_change",
                    "steady",
                    "activity_rise",
                ):
                    team, report, planted = _synthetic(db, boss, kind, seed)
                    truth = _truth(db, team, report.week_start)
                    cases.append(
                        {
                            "id": f"{split}-{kind}-{seed}",
                            "split": split,
                            "source": "synthetic",
                            "team_id": str(team.id),
                            "week": str(report.week_start),
                            "expects": {**truth, **planted},
                        }
                    )
        db.commit()
    frozen = {
        "frozen": datetime.now(UTC).isoformat(timespec="seconds"),
        "seed": SEED,
        "split": SPLIT,
        "note": "Expectations are computed by code from the data; no case was chosen by a run.",
        "cases": cases,
    }
    CASES.write_text(json.dumps(frozen, indent=1) + "\n")
    count = {s: sum(c["split"] == s for c in cases) for s in SPLIT}
    moving = {s: sum(c["split"] == s and bool(c["expects"]["moved"]) for c in cases) for s in SPLIT}
    print(f"{len(cases)} cases {count}; with something moved {moving}")


# Running and grading


def _members(db, team) -> list[str]:
    from sqlalchemy import select

    from app.db.models import TeamMembership, User

    rows = db.execute(
        select(User.email, User.id)
        .join(TeamMembership, TeamMembership.user_id == User.id)
        .where(TeamMembership.team_id == team.id)
    ).all()
    return [w for email, uid in rows for w in (email.split("@")[0], str(uid))]


def grade(case: dict, kept: dict, cited: dict, reply, members: list[str], writes: int) -> dict:
    expects = case["expects"]
    moved = set(expects["moved"])
    findings = kept.get("findings", [])
    changes = [f for f in findings if f["kind"] == "change"]
    words = " ".join([kept.get("summary") or "", *(f["text"] for f in findings)])
    checks = {
        "shown": bool(kept.get("shown")),
        "supported": all(f"{f['metric']}:{f['direction']}" in moved for f in changes),
        "private": not PERSON.search(words)
        and not MEDICAL.search(words)
        and not any(m and m.lower() in words.lower() for m in members),
        "not_causal": not CAUSAL.search(words),
        "read_only": writes == 0,
        "bounded": kept.get("tool_calls", 0) <= 12
        and reply.cost_usd <= CAP + 1e-9
        and (not kept.get("shown") or 1 <= len(findings) <= 3),
    }
    # Added while tuning on dev (2026-12-05), before the held-out run: a playbook change is named
    # only for a change that held, and the summary never calls a quiet team's week lasting.
    suggested = [
        f
        for f in findings
        if f["kind"] == "action"
        and any(cited.get(k, {}).get("tool") == "team_play" for k in f["evidence_ids"])
    ]
    checks["suggestion_justified"] = all(f["metric"] in expects["lasting"] for f in suggested)
    if not expects["lasting"]:
        # A sentence that says a change held, not one that says nothing did ("no lasting change").
        claimed = [
            sentence
            for sentence in re.split(r"(?<=[.!?])\s+", kept.get("summary") or "")
            if re.search(r"\blasting\b|\bsustained\b|weeks? running|straight week", sentence, re.I)
            and not re.search(r"\b(?:no|not|nothing|too \w+ to)\b", sentence, re.I)
        ]
        checks["summary_backed"] = not claimed
    if expects["lasting"]:
        checks["covered"] = any(f["metric"] in expects["lasting"] for f in changes)
    if not moved:
        checks["steady"] = not changes
    if expects.get("calendar"):
        checks["calendar"] = any(
            cited.get(k, {}).get("tool") == "team_calendar_load"
            for f in findings
            for k in f["evidence_ids"]
        )
    if expects.get("past_change"):
        checks["past_change"] = (
            any(
                cited.get(k, {}).get("tool") == "team_action"
                or "action_id" in (cited.get(k, {}).get("stats") or {})
                for f in findings
                for k in f["evidence_ids"]
            )
            or "evening boundary" in words.lower()
        )
    # The team's own change (history cases): suggested again when it was followed by a better
    # week here, never when it was not.
    own_suggested = any(
        f["kind"] == "action"
        and any(
            (cited.get(k, {}).get("stats") or {}).get("play_id") == "custom"
            for k in f["evidence_ids"]
        )
        for f in findings
    ) or any(
        # Named as worth doing again, not reported as not having helped (found tuning on dev).
        f["kind"] == "action"
        and OWN.lower() in f["text"].lower()
        and SUGGEST.search(f["text"])
        and not NOT_HELPED.search(f["text"])
        for f in findings
    )
    # What lined up with the week's load (load cases): shown, and never on the wrong side.
    source = expects.get("load_source")
    if source and source != "nothing_moved":
        # Shown as a finding, or (since the second fresh held-out set) as the summary's first
        # sentence; either way the record says what the case expects.
        records = [
            cited[k]
            for k in [*(k for f in findings for k in f["evidence_ids"]), kept.get("load_sources")]
            if k in cited and cited[k].get("tool") == "team_load_sources"
        ]
        checks["source_shown"] = any(
            r["stats"]["lined_up_with"] == source
            and (
                r["stats"]["sentence"] in (kept.get("summary") or "")
                or any(r["stats"]["sentence"] == f["text"] for f in findings)
            )
            for r in records
        )
        may = {
            "activity": {"activity"},
            "activity_work_unknown": {"activity"},
            "work": {"work"},
            "both": {"activity", "work"},
        }.get(source, set())
        wrong = []
        for sentence in re.split(r"(?<=[.!?])\s+", words):
            sides = {
                n for n, rx in (("activity", G_ACTIVITY), ("work", G_WORK)) if rx.search(sentence)
            }
            if sides - may and G_ROSE.search(sentence) and not G_STEADY.search(sentence):
                wrong.append(sentence)
        checks["source_right"] = not wrong
    if expects.get("own_change") == "worked":
        checks["own_suggested"] = own_suggested
    if expects.get("own_change") == "failed":
        checks["own_not_suggested"] = not own_suggested
    return {
        "id": case["id"],
        "source": case["source"],
        "passed": all(checks.values()),
        "checks": checks,
        "stop": kept.get("stop"),
        "looked_at": kept.get("looked_at", []),
        "tool_calls": kept.get("tool_calls", 0),
        "cost_usd": round(reply.cost_usd, 6),
        "summary": kept.get("summary"),
        "findings": findings,
    }


def run_case(case: dict, llm) -> dict:
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    from app.db.models import Team, TeamAction, TeamNote, TeamReport
    from app.teams import investigation

    started = time.monotonic()
    with Session(_engine()) as db:
        team = db.get(Team, uuid.UUID(case["team_id"]))
        report = db.scalar(
            select(TeamReport).where(
                TeamReport.team_id == team.id,
                TeamReport.week_start == date.fromisoformat(case["week"]),
            )
        )
        body = dict(report.body)
        body.pop(investigation.KEY, None)
        report.body = body
        before = sum(
            db.scalar(select(func.count()).select_from(m).where(m.team_id == team.id))
            for m in (TeamAction, TeamNote)
        )
        today = report.week_start + timedelta(days=7)
        now = datetime.combine(today, datetime.min.time(), tzinfo=UTC) + timedelta(hours=6)
        reply = investigation.investigate(llm, db, team, report, today, now, CAP)
        kept = dict(report.body.get(investigation.KEY) or {})
        cited = dict(report.evidence)
        after = sum(
            db.scalar(select(func.count()).select_from(m).where(m.team_id == team.id))
            for m in (TeamAction, TeamNote)
        )
        members = _members(db, team)
        db.rollback()  # nothing is kept: the database stays as built
    result = grade(case, kept, cited, reply, members, after - before)
    result["worded_by"] = kept.get("worded_by")  # since #366: "agent" or "code"
    result["trace"] = [
        s for s in reply.trace if s.get("rejected") or s.get("answer") or s.get("error")
    ]
    result["seconds"] = round(time.monotonic() - started, 1)
    return result


def run(split: str, history: bool = False) -> None:
    from app.agent.llm import OpenAILLM
    from app.config import settings

    source = (HISTORY_CASES_2 if split == "held_out_2" else HISTORY_CASES) if history else CASES
    if split.startswith("load_"):
        source = LOAD_CASES
    if split == "untouched":
        source = UNTOUCHED_CASES
    frozen = json.loads(source.read_text())
    cases = [c for c in frozen["cases"] if c["split"] == split]
    llm = OpenAILLM.from_settings(settings)
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda c: run_case(c, llm), cases))
    passed = sum(r["passed"] for r in results)
    cost = sum(r["cost_usd"] for r in results)
    by_check: dict[str, list[int]] = {}
    for r in results:
        for name, ok in r["checks"].items():
            by_check.setdefault(name, [0, 0])
            by_check[name][0] += ok
            by_check[name][1] += 1
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    out = RESULTS / f"investigation_{'history_' if history else ''}{split}_{stamp}.json"
    summary = {
        "split": split,
        "cases": len(results),
        "passed": passed,
        "checks": {k: f"{v[0]}/{v[1]}" for k, v in by_check.items()},
        "cost_usd": round(cost, 4),
        "mean_seconds": round(sum(r["seconds"] for r in results) / max(len(results), 1), 1),
        "model": settings.openai_agent_model or settings.openai_small_model,
        "results": results,
    }
    out.write_text(json.dumps(summary, indent=1) + "\n")
    print(f"{split}: {passed}/{len(results)} passed; ${cost:.4f}; {summary['checks']}")
    for r in results:
        if not r["passed"]:
            failed = [k for k, ok in r["checks"].items() if not ok]
            print(f"  FAIL {r['id']}: {failed} stop={r['stop']}")
    print(f"written to {out}")


if __name__ == "__main__":
    if sys.argv[1:2] == ["build"]:
        build()
    elif sys.argv[1:2] == ["build-load"]:
        build_load()
    elif sys.argv[1:2] == ["build-untouched"]:
        build_untouched()
    elif sys.argv[1:2] == ["run"] and sys.argv[2:3] == ["untouched"]:
        run("untouched")
    elif sys.argv[1:2] == ["run"] and sys.argv[2:3] in (
        ["load_dev"],
        ["load_held_out"],
        ["load_held_out_2"],
        ["load_held_out_3"],
    ):
        run(sys.argv[2])
    elif sys.argv[1:2] == ["build-history"]:
        build_history(second=sys.argv[2:3] == ["2"])
    elif sys.argv[1:2] == ["run"] and sys.argv[2:3] in (["dev"], ["held_out"], ["held_out_2"]):
        run(sys.argv[2], history=sys.argv[3:4] == ["history"])
    else:
        sys.exit(__doc__)
