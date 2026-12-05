"""The investigation agent's golden set (docs/investigation-agent.md). Local; `run` calls a paid model.

    PYTHONPATH=backend:eval python eval/investigation_golden.py build
    PYTHONPATH=backend:eval python eval/investigation_golden.py run dev
    PYTHONPATH=backend:eval python eval/investigation_golden.py run held_out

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
    effects = {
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
    if kind in ("calendar_and_sleep", "busy_calendar_steady"):
        _calendar(
            db, people, today, {"after_hours_minutes": 45.0, "meeting_minutes": 90.0}, week, seed
        )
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
    report = reports.build_report(db, team, week, SYN_NOW)
    return (
        team,
        report,
        {"calendar": kind in ("calendar_and_sleep",), "past_change": kind == "ended_change"},
    )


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
    result["trace"] = [
        s for s in reply.trace if s.get("rejected") or s.get("answer") or s.get("error")
    ]
    result["seconds"] = round(time.monotonic() - started, 1)
    return result


def run(split: str) -> None:
    from app.agent.llm import OpenAILLM
    from app.config import settings

    frozen = json.loads(CASES.read_text())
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
    out = RESULTS / f"investigation_{split}_{stamp}.json"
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
    elif sys.argv[1:2] == ["run"] and sys.argv[2:3] in (["dev"], ["held_out"]):
        run(sys.argv[2])
    else:
        sys.exit(__doc__)
