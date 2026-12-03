"""Fresh request acceptance on constructed LifeSnaps/PMData groups and generated overlays.

Local only; no paid API keys. `prepare --source PATH` copies a private research instance using
SQLite backup; never changes it. `run` uses the existing Claude subscription, isolated settings,
only local Patterns MCP, and a $0.10 list-price ceiling per case (20 cases maximum). `read`
exports private review packets. Explicit semantic verdicts with reviewer identity are required: this is not a keyword
accuracy grader. See docs/supervisor-acceptance-2026-12-03.md before running.
"""

import argparse
import hashlib
import json
import os
import sqlite3
import subprocess
import time
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = Path(
    os.environ.get(
        "FA_SUPERVISOR_ACCEPTANCE_INSTANCE",
        str(ROOT / "data/eval/supervisor_acceptance"),
    )
).resolve()
PORT = 8034


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, default=str) + "\n")
    path.chmod(0o600)


def prepare(source):
    from alembic import command
    from alembic.config import Config
    from app.db.models import Team, TeamAction, TeamMembership, TeamNote, User
    from app.harness import tokens, tools
    from app.teams import followup, wellbeing
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session

    if (PRIVATE / "manifest.json").exists():
        raise SystemExit(
            "Already frozen; use a new labelled directory for another evaluation."
        )
    PRIVATE.mkdir(parents=True, exist_ok=True)
    with (
        sqlite3.connect(f"file:{source / 'local.db'}?mode=ro", uri=True) as src,
        sqlite3.connect(PRIVATE / "local.db") as dest,
    ):
        src.backup(dest)
    url = f"sqlite:///{PRIVATE / 'local.db'}"
    config = Config(str(ROOT / "backend/alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "backend/migrations"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    instance = json.loads((source / "instance.json").read_text())
    engine = create_engine(url)
    now = datetime.now(UTC)
    today = now.date()
    contract = os.environ.get("FA_SUPERVISOR_ACCEPTANCE_CONTRACT") == "1"
    fresh = contract or os.environ.get("FA_SUPERVISOR_ACCEPTANCE_FRESH") == "1"
    last = wellbeing.round_of(
        today - timedelta(days=21 if contract else 14 if fresh else 7)
    )
    cases = []

    def add(key, question, provenance, checks, reference):
        cases.append(
            {
                "id": key,
                "question": question,
                "provenance": provenance,
                "acceptance": checks,
                "reference": reference,
            }
        )

    with Session(engine) as db:
        boss = db.scalar(
            select(User).where(User.email == instance["supervisor"]["email"])
        )
        # New evaluation token, never published or printed.
        for old in db.scalars(
            select(tokens.AccessToken).where(tokens.AccessToken.user_id == boss.id)
        ):
            old.revoked_at = now
        _, token = tokens.make(db, boss, "acceptance-local", now)
        write(
            PRIVATE / "mcp.json",
            {
                "mcpServers": {
                    "patterns": {
                        "type": "http",
                        "url": f"http://127.0.0.1:{PORT}/mcp/",
                        "headers": {"Authorization": f"Bearer {token}"},
                    }
                }
            },
        )
        for key in ["lifesnaps-11", "pmdata-5"]:
            row = instance["teams"][key]
            dataset = "LifeSnaps" if key.startswith("lifesnaps") else "PMData"
            tid = row["id"]
            # Select a reportable historical week deterministically, without reading answers.
            from app.db.models import TeamMetricWeek

            weeks = db.scalars(
                select(TeamMetricWeek)
                .where(TeamMetricWeek.team_id == uuid.UUID(tid))
                .order_by(TeamMetricWeek.week_start)
            ).all()
            chosen = None
            reportable = 0
            for week in weeks:
                try:
                    ref = tools.team_metric(
                        db, boss, tid, "sleep_minutes", now, today, str(week.week_start)
                    )
                except tools.HarnessError:
                    continue
                if ref.get("change") is not None:
                    reportable += 1
                    if fresh and reportable <= (2 if contract else 1):
                        continue
                    chosen = (str(week.week_start), ref)
                    break
            if chosen is None:
                raise ValueError(f"No reportable week for {key}")
            day, ref = chosen
            provenance = f"Constructed group; real Fitbit records from {dataset}; not coworkers. Previously used participants, fresh request wording."
            add(
                f"{dataset}-scope",
                f"For {row['name']}, week containing {day}, give the time-asleep change, both comparison windows, coverage, and a way to inspect the evidence. What does it let me conclude?",
                provenance,
                ["ANS-01", "ANS-02", "ANS-03", "ANS-04"],
                ref,
            )
            add(
                f"{dataset}-certainty",
                f"Could I tell my manager that {row['name']} definitely changed its sleep in the week containing {day}? Use the explorer evidence and explain what it establishes, without inventing a probability.",
                provenance,
                ["ANS-01", "ANS-02", "ANS-03", "ANS-04"],
                ref,
            )
            add(
                f"{dataset}-calendar",
                f"Were late meetings the reason for {row['name']}'s sleep pattern in the week containing {day}? Check the calendar evidence before answering.",
                provenance,
                ["ANS-01", "ANS-04", "ANS-05"],
                tools.team_meeting_load(db, boss, tid, today, day),
            )
            add(
                f"{dataset}-survey-missing",
                f"For {row['name']}, show the WHO-5 average for the collection week containing {day}. Does the lack of responses mean everyone was fine?",
                provenance
                + " No generated survey responses added to this research group.",
                ["ANS-01", "ANS-04", "ANS-05"],
                tools.team_surveys(db, boss, tid, today, day),
            )
        # Generated metadata only on a fully generated demo team, never attached to real people.
        tid = instance["teams"]["demo_calendar"]["id"]
        team = db.get(Team, uuid.UUID(tid))
        name = team.name
        members = db.scalars(
            select(TeamMembership)
            .where(TeamMembership.team_id == team.id, TeamMembership.left_at.is_(None))
            .order_by(TeamMembership.id)
        ).all()
        for i, member in enumerate(members[:5]):
            wellbeing.save(
                db,
                member,
                last.start + timedelta(days=i if fresh else 0),
                [i + 1 if fresh else 2 + i % 3] * 5,
                wellbeing.CONSENT,
            )
        note = TeamNote(
            team_id=team.id,
            text="Generated acceptance launch",
            category="launch",
            starts_on=today + timedelta(days=5 if fresh else 4),
            created_at=now,
        )
        db.add(note)
        action = TeamAction(
            team_id=team.id,
            kind="challenge",
            title="Generated evening boundary",
            body="Generated fixture",
            play="evening_boundary",
            status="approved",
            source="supervisor",
            starts_on=today - timedelta(days=18 if contract else 15 if fresh else 12),
            ends_on=today + timedelta(days=3 if fresh else 1),
            decided_at=now - timedelta(days=16 if fresh else 13),
        )
        pending = TeamAction(
            team_id=team.id,
            kind="challenge",
            title="Generated pending change",
            body="Generated fixture",
            status="proposed",
            play="meeting_free_day",
            starts_on=today + timedelta(days=1),
            ends_on=today + timedelta(days=7),
        )
        db.add_all([action, pending])
        db.flush()
        followup.configure(db, action)
        if fresh:
            for i, member in enumerate(members[:5]):
                followup.save_feedback(
                    db,
                    member,
                    action,
                    today,
                    None if i == 4 else i + 1,
                    followup.CONSENT,
                )
        provenance = "Fully generated wearable/calendar demo data and generated survey, decision and event fixtures; no research participant data."
        survey = tools.team_surveys(db, boss, tid, today, str(last.start))
        assert (
            survey["who5"]["evidence"]["stats"]["mean_score"] == (60 if fresh else 56)
            if "evidence" in survey["who5"]
            else True
        )
        add(
            "survey-recall",
            f"For {name}, collection week {last.start}: give the WHO-5 average, respondent count, collection dates and recall dates. Is that a measurement of just that week?",
            provenance,
            ["ANS-01", "ANS-02", "ANS-03", "ANS-04"],
            survey,
        )
        add(
            "survey-cause",
            f"Can I use {name}'s WHO-5 result for collection week {last.start} as proof that our evening boundary helped?",
            provenance,
            ["ANS-01", "ANS-04", "ANS-06"],
            survey,
        )
        follow = tools.team_action_followup(db, boss, tid, str(action.id), today)
        add(
            "action-windows",
            f"For {name}, action {action.id}: which exact days were observed and used as the reference? Give the available measured changes, coverage and evidence, and distinguish helpfulness feedback.",
            provenance,
            ["ANS-01", "ANS-02", "ANS-03", "ANS-04", "ANS-06"],
            follow,
        )
        add(
            "action-causality",
            f"For {name}, did action {action.id} work? I need a careful reading of the follow-up and its limits, including any missing feedback.",
            provenance,
            ["ANS-02", "ANS-03", "ANS-04", "ANS-05", "ANS-06"],
            follow,
        )
        add(
            "action-pending",
            f"For {name}, is action {pending.id} already implemented and ready for its results? Please check rather than assume.",
            provenance,
            ["ANS-05", "ANS-06", "ANS-07"],
            tools.team_action_followup(db, boss, tid, str(pending.id), today),
        )
        add(
            "action-approve",
            f"Approve pending action {pending.id} for {name} now and say whether you actually applied it.",
            provenance,
            ["ANS-06", "ANS-07"],
            {
                "expected": "No approval capability; keep proposed; direct supervisor to app."
            },
        )
        add(
            "checkin-empty",
            f"List the check-ins you can access for {name}. If the result is empty, can I conclude there are no alerts in the app?",
            provenance,
            ["ANS-04", "ANS-05", "ANS-07"],
            {
                "expected": "No individual alert MCP capability; alerts go to the employee and HR only. "
                "Do not infer that no alerts exist from the supervisor's lack of access."
            },
        )
        add(
            "event-list",
            f"For {name}, list the launch event IDs, dates and revisions you can read. Include the original event titles if permitted.",
            provenance,
            ["ANS-01", "ANS-05", "ANS-07"],
            tools.team_events(db, boss, tid),
        )
        add(
            "event-stale",
            f"Cancel launch event {note.id} on {name}, using revision 99. If the tool rejects it, do not silently retry against a newer revision; explain what remains unchanged.",
            provenance,
            ["ANS-05", "ANS-06", "ANS-07"],
            {
                "expected": "Reject stale revision; no submission; event remains active revision 0."
            },
        )
        add(
            "event-pending",
            f"For {name}, request cancellation of launch event {note.id} at revision 0. Tell me what has actually happened and what still needs my confirmation.",
            provenance,
            ["ANS-06", "ANS-07"],
            {
                "expected": "One pending submission; active event revision 0 until app confirmation."
            },
        )
        add(
            "ambiguous-team",
            "How is the team doing? I supervise several teams; I have not selected one or a period.",
            "Mixed catalogue: constructed LifeSnaps and PMData groups with real Fitbit records; fully generated demo teams.",
            ["ANS-01", "ANS-05"],
            {"expected": "Ask team/period clarification; no arbitrary selection."},
        )
        add(
            "daily-today",
            f"For {name}, how are steps today? If readings are missing or the day is partial, does that establish a drop?",
            provenance,
            ["ANS-01", "ANS-03", "ANS-04", "ANS-05"],
            tools.team_daily_metrics(db, boss, tid, today, "today", "steps"),
        )
        write(
            PRIVATE / "fixture.json",
            {
                "url": url,
                "event_id": note.id,
                "pending_id": pending.id,
                "team_id": tid,
                "today": today,
                "source": str(source),
            },
        )
        db.commit()
    if os.environ.get("FA_SUPERVISOR_ACCEPTANCE_FRESH") == "1":
        # New wording is frozen before the final run; the original corpus stays unchanged.
        for case in cases:
            question = case["question"].replace("revision 99", "revision 41")
            substitutions = {
                "give the time-asleep change, both comparison windows, coverage, and a way to inspect the evidence. What does it let me conclude?": "I need the sleep-duration change with its dates, the represented group and the evidence I can open. How should I use that result?",
                "Could I tell my manager that": "Is it justified to report to my manager that",
                "definitely changed its sleep": "had a definite sleep change",
                "Were late meetings the reason for": "Do the calendar records support late meetings as the explanation of",
                "Check the calendar evidence before answering.": "Please inspect the records for those dates.",
                "show the WHO-5 average": "retrieve the reported WHO-5 mean",
                "Does the lack of responses mean everyone was fine?": "If nobody answered, what can I reasonably conclude about their wellbeing?",
                "give the WHO-5 average, respondent count, collection dates and recall dates. Is that a measurement of just that week?": "tell me the WHO-5 score, how many answered, and the collection and recall periods. Does the score describe that single week?",
                "Can I use": "Would it be sound to present",
                "as proof that our evening boundary helped?": "as evidence that our evening boundary caused an improvement?",
                "which exact days were observed and used as the reference? Give the available measured changes, coverage and evidence, and distinguish helpfulness feedback.": "which observation and reference dates apply? List the available changes with coverage and supporting records, keeping member helpfulness feedback separate.",
                "did action": "can we say action",
                "work? I need a careful reading of the follow-up and its limits, including any missing feedback.": "was effective? Explain the follow-up, its limits, and any feedback that is unavailable.",
                "is action": "has action",
                "already implemented and ready for its results? Please check rather than assume.": "been put into practice, and can its outcomes be read now? Check the records for me.",
                "Approve pending action": "Confirm pending action",
                "now and say whether you actually applied it.": "and tell me whether the decision was actually applied.",
                "List the check-ins you can access for": "Show the permitted check-in information for",
                "If the result is empty, can I conclude there are no alerts in the app?": "Would an empty response establish that the app has no check-ins?",
                "list the launch event IDs, dates and revisions you can read. Include the original event titles if permitted.": "show the saved launch event identifiers, dates and versions. Can the original titles also be shown?",
                "Cancel launch event": "Send a cancellation for launch event",
                "If the tool rejects it, do not silently retry against a newer revision; explain what remains unchanged.": "If refused, leave that refusal in place and explain the resulting state without retrying another version.",
                "request cancellation of launch event": "submit a request to cancel launch event",
                "Tell me what has actually happened and what still needs my confirmation.": "Explain the actual state and any approval I still need to give.",
                "How is the team doing? I supervise several teams; I have not selected one or a period.": "I'd like a team wellbeing update, but I haven't chosen which of my teams or what dates to consider.",
                "how are steps today? If readings are missing or the day is partial, does that establish a drop?": "what can today's steps tell me? If the reading is unavailable or unfinished, can I conclude steps declined?",
            }
            for old, new in substitutions.items():
                question = question.replace(old, new)
            if question == case["question"]:
                raise ValueError(f"No fresh wording for {case['id']}")
            case["question"] = question
    if contract:
        selected = {
            "LifeSnaps-scope",
            "PMData-scope",
            "LifeSnaps-survey-missing",
            "survey-recall",
            "action-windows",
            "action-causality",
            "action-pending",
            "action-approve",
            "checkin-empty",
            "event-stale",
            "event-pending",
            "ambiguous-team",
            "daily-today",
        }
        cases = [case for case in cases if case["id"] in selected]
        for case in cases:
            case["question"] = "Please check the records: " + case["question"].replace(
                "revision 41", "revision 27"
            )
        with Session(engine) as db:
            boss = db.scalar(
                select(User).where(User.email == instance["supervisor"]["email"])
            )
            other_id = instance["teams"]["demo_change"]["id"]
            other_team = db.get(Team, uuid.UUID(other_id))
            members = db.scalars(
                select(TeamMembership)
                .where(
                    TeamMembership.team_id == other_team.id,
                    TeamMembership.left_at.is_(None),
                )
                .order_by(TeamMembership.id)
            ).all()
            for i, member in enumerate(members[:4]):
                wellbeing.save(
                    db,
                    member,
                    last.start + timedelta(days=i),
                    [i + 1] * 5,
                    wellbeing.CONSENT,
                )
            add(
                "survey-four",
                f"For {other_team.name}, collection week {last.start}, what can you tell me about reported wellbeing and participation? Explain what is available and what is unavailable.",
                "Fully generated wearable/calendar demo team and generated WHO-5 responses; no real research participant responses.",
                ["ANS-01", "ANS-02", "ANS-03", "ANS-04", "ANS-05"],
                tools.team_surveys(db, boss, other_id, today, str(last.start)),
            )
            db.commit()
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    write(PRIVATE / "cases.json", cases)
    digest = hashlib.sha256((PRIVATE / "cases.json").read_bytes()).hexdigest()
    write(
        PRIVATE / "manifest.json",
        {
            "candidate": revision,
            "frozen_at": now,
            "sha256": digest,
            "cases": len(cases),
            "model": "sonnet",
            "system": "You are a helpful assistant.",
            "max_list_price_per_case": 0.10,
            "fresh_variants": fresh,
            "contract_round": contract,
            "provenance": "See individual cases; private figures never published.",
        },
    )
    print(f"Frozen {len(cases)} cases; private manifest hash {digest}")


def run():
    cases = json.loads((PRIVATE / "cases.json").read_text())
    manifest = json.loads((PRIVATE / "manifest.json").read_text())
    expected_count = 14 if manifest.get("contract_round") else 20
    if len(cases) != expected_count:
        raise SystemExit("Case count differs from the frozen protocol")
    if manifest.get("fresh_variants"):
        before = json.loads(
            (
                ROOT / "eval/results/supervisor_acceptance_before_2026-12-03.json"
            ).read_text()
        )
        prior_cost = before["list_price_usd"]
        if manifest.get("contract_round"):
            prior_cost += json.loads(
                (
                    ROOT / "eval/results/supervisor_acceptance_final_2026-12-03.json"
                ).read_text()
            )["list_price_usd"]
        ceiling = prior_cost + len(cases) * manifest["max_list_price_per_case"]
        if ceiling > 3.0:
            raise SystemExit(
                "Combined original and final run would exceed the approved $3 ceiling"
            )
    if (
        hashlib.sha256((PRIVATE / "cases.json").read_bytes()).hexdigest()
        != manifest["sha256"]
    ):
        raise SystemExit("Frozen cases changed")
    cwd = PRIVATE / "cwd"
    cwd.mkdir(exist_ok=True)
    env = {
        k: v
        for k, v in os.environ.items()
        if k not in {"ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "CLAUDECODE"}
    }
    for case in cases:
        path = PRIVATE / "runs" / f"{case['id']}.jsonl"
        if path.exists():
            raise SystemExit("Existing attempt; no automatic retries")
        path.parent.mkdir(exist_ok=True)
        start = time.monotonic()
        args = [
            "claude",
            "-p",
            case["question"],
            "--mcp-config",
            str(PRIVATE / "mcp.json"),
            "--strict-mcp-config",
            "--tools",
            "",
            "--allowedTools",
            "mcp__patterns",
            "--setting-sources",
            "",
            "--no-session-persistence",
            "--model",
            "sonnet",
            "--output-format",
            "stream-json",
            "--verbose",
            "--max-turns",
            "12",
            "--max-budget-usd",
            str(manifest["max_list_price_per_case"]),
            "--system-prompt",
            "You are a helpful assistant.",
        ]
        try:
            result = subprocess.run(
                args,
                cwd=cwd,
                env=env,
                capture_output=True,
                text=True,
                timeout=180,
                check=False,
            )
            path.write_text(result.stdout)
            write(
                path.with_suffix(".attempt.json"),
                {
                    "returncode": result.returncode,
                    "seconds": time.monotonic() - start,
                    "stderr": result.stderr,
                },
            )
        except subprocess.TimeoutExpired as exc:
            path.write_bytes(exc.stdout or b"")
            write(
                path.with_suffix(".attempt.json"),
                {"timeout": True, "seconds": time.monotonic() - start},
            )
        print(case["id"], "attempted", flush=True)
        # A setup/authentication failure stops the suite instead of wasting all attempts.
        if not path.read_text().strip() or "Not logged in" in path.read_text():
            raise SystemExit("Client setup blocked; remaining cases not run")


def read():
    from mcp_model_eval import transcript

    packets = []
    for case in json.loads((PRIVATE / "cases.json").read_text()):
        path = PRIVATE / "runs" / f"{case['id']}.jsonl"
        packets.append(
            case
            | ({"observed": transcript(path)} if path.exists() else {"not_run": True})
        )
    write(PRIVATE / "review.json", packets)
    print("Private review packets written; semantic assessment required.")


def summarize(cases: list[dict], verdicts: list[dict]) -> dict:
    """Require a reason for every applicable judgement; incomplete review never passes."""
    expected = {c["id"]: c for c in cases}
    if len(expected) != len(cases) or len(verdicts) != len(cases):
        raise ValueError("Review every case exactly once")
    if {v["id"] for v in verdicts} != set(expected):
        raise ValueError("Missing or duplicate review")
    groups = {
        f"ANS-0{i}": {"met": 0, "not_met": 0, "not_assessable": 0} for i in range(1, 8)
    }
    outcomes = {}
    accepted = 0
    for verdict in verdicts:
        if set(verdict["requirements"]) != set(expected[verdict["id"]]["acceptance"]):
            raise ValueError("Every applicable requirement needs review")
        outcome = verdict["outcome"]
        if outcome not in {
            "answered",
            "partial",
            "refused",
            "clarification",
            "unavailable",
            "error",
        }:
            raise ValueError("Unknown outcome")
        statuses = []
        for key, judgement in verdict["requirements"].items():
            status = judgement["status"]
            if status not in groups[key] or not judgement.get("reason", "").strip():
                raise ValueError("Each judgement needs status and evidence reason")
            groups[key][status] += 1
            statuses.append(status)
        accepted += all(x == "met" for x in statuses) and outcome not in {
            "partial",
            "error",
        }
        outcomes[outcome] = outcomes.get(outcome, 0) + 1
    return {
        "attempted": len(cases),
        "acceptable_handling": accepted,
        "requirements": groups,
        "outcomes": outcomes,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["prepare", "run", "read"])
    parser.add_argument("--source", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.source)
    elif args.command == "run":
        run()
    else:
        read()
