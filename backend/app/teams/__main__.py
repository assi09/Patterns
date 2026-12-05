"""Command line for team reports: `python -m app.teams weekly`.

Run from the repository root with the virtual environment active; the deployed platform's
scheduler runs `weekly` on Mondays. A team's week is made once, so running it again is safe.
Prints counts only, never anyone's data: a team whose figures, briefing or email failed is
printed by stage and error type, never by name or with the error's message. `weekly` records each
run apart from its reports (`WeeklyRun`: its week, whether it was the cron's `--scheduled` run,
finished or crashed, its counts and the teams it paused), so monitoring can tell a Monday run that
never finished from one that withheld every report. It also reports to Sentry when
`FA_SENTRY_DSN` is set, the same failures and any crash, scrubbed, so a failed Monday run is seen
even while the API is healthy.
`investigate` runs the Monday investigation agent (`investigation.py`) on each team's latest
ready report that has none yet, for a report made before the agent was switched on; `weekly
--agent` runs it on Mondays when `FA_TEAM_INVESTIGATION` is on. Paid; counts and cost only.

`demo-members` fills a team with made-up members on a local database, to try reports before
real people join (`demo.py`). `demo-team` makes a new, labelled team of made-up members for a
presentation and records the ids it made; `--remove` deletes exactly those again, one named team
per run. On a deployed database it needs `--on-production`, and it never removes a team anyone
else ever joined.
"""

import argparse
import logging
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.engine import make_url

from app.agent.llm import LLMError, OpenAILLM
from app.analysis.team import week_of
from app.config import settings
from app.db.models import Team, WeeklyRun
from app.db.session import session_scope
from app.observability import init_sentry
from app.teams import explorer, investigation, memberships, reports, view
from app.teams.briefing import brief
from app.teams.demo import (
    DemoTeamError,
    add_demo_members,
    create_demo_team,
    remove_demo_team,
)
from app.teams.email import MailError, deliver, mailer_from_settings
from app.teams.research import create_research_team, read_bundle, refresh_research_team

LOCAL_HOSTS = {None, "localhost", "127.0.0.1", "::1", "db"}
logger = logging.getLogger("app.teams.weekly")
# Sentry reads these records before any handler runs, and scrubs them. Without a handler, Python
# would print each one with its traceback and message to the job's log, which shows counts only.
logger.addHandler(logging.NullHandler())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.teams")
    commands = parser.add_subparsers(dest="command", required=True)
    weekly = commands.add_parser("weekly", help="make every team's report for the last full week")
    weekly.add_argument("--week", type=date.fromisoformat, help="any day of the week to report")
    weekly.add_argument("--team", type=uuid.UUID, help="only this team")
    weekly.add_argument(
        "--narrate", action="store_true", help="have a model write the prose (paid; checked)"
    )
    weekly.add_argument("--no-email", action="store_true", help="make reports without emailing")
    weekly.add_argument(
        "--agent",
        action="store_true",
        help="build the fixed weekly briefing for each ready report (no model key needed)",
    )
    weekly.add_argument(
        "--scheduled",
        action="store_true",
        help="the cron's Monday run, which monitoring checks (not with --week or --team)",
    )
    probe = commands.add_parser(
        "investigate",
        help="run the investigation agent on each team's latest ready report without one (paid)",
    )
    probe.add_argument("--team", type=uuid.UUID, help="only this team")
    probe.add_argument("--week", type=date.fromisoformat, help="that week's report, not the latest")
    team_demo = commands.add_parser(
        "demo-team", help="a new, labelled team of made-up members for a presentation"
    )
    team_demo.add_argument("--supervisor", required=True, help="the presenter's account email")
    team_demo.add_argument("--name", required=True, help="must contain 'synthetic'")
    team_demo.add_argument("--count", type=int, default=8)
    team_demo.add_argument("--prefix", default="demo-member", help="made-up emails' start")
    team_demo.add_argument(
        "--lasting", action="store_true", help="time asleep lower for three weeks, not one"
    )
    team_demo.add_argument("--remove", action="store_true", help="delete the team and members")
    team_demo.add_argument("--on-production", action="store_true", help="confirm a deployed db")
    research = commands.add_parser(
        "research-teams",
        help="teams of real research participants from a bundle (eval/demo_research_bundle.py)",
    )
    research.add_argument("bundle", type=Path, help="the bundle made on the datasets' machine")
    research.add_argument("--supervisor", required=True, help="the presenter's account email")
    research.add_argument("--hr", help="an approved HR account to be the teams' HR contact")
    research.add_argument(
        "--refresh", action="store_true", help="replace the days of teams made from it before"
    )
    research.add_argument("--on-production", action="store_true", help="confirm a deployed db")
    demo = commands.add_parser(
        "demo-members", help="fill a team with made-up members (local database only)"
    )
    demo.add_argument("code", help="the team's invite code")
    demo.add_argument("--count", type=int, default=6)
    demo.add_argument("--sharing", type=int, default=3, help="how many share their levels")
    args = parser.parse_args(argv)

    now = datetime.now(UTC)
    if args.command == "demo-team":
        return _demo_team(args, now)
    if args.command == "research-teams":
        return _research_teams(args, now)
    if args.command == "demo-members":
        return _demo_members(args.code, args.count, args.sharing, now)
    if args.command == "investigate":
        return _investigate(args, now)
    if args.scheduled and (args.week or args.team):
        parser.error("--scheduled is the cron's run of every team for the last full week")
    init_sentry(settings)  # the cron job is its own process: the API's Sentry does not see it
    week = week_of(args.week) if args.week else reports.last_full_week(now.date())
    if week.start > reports.last_full_week(now.date()).start:
        print("That week is not over yet.", file=sys.stderr)
        return 1
    run_id = _start_run(week.start, args.scheduled, args.team is None, now)
    try:
        code, counts = _weekly(args, week, now)
    except Exception as error:  # noqa: BLE001 recorded, reported and printed by type only
        logger.error("Weekly job crashed (%s)", type(error).__name__, exc_info=error)
        print(f"Weekly job crashed ({type(error).__name__}).", file=sys.stderr)
        _end_run(run_id, status="crashed", error_type=type(error).__name__)
        return 1
    _end_run(run_id, status="crashed" if code == 2 else "finished", **counts)
    return min(code, 1)


def _weekly(args, week, now: datetime) -> tuple[int, dict]:
    """The run itself: 0 done, 1 done with an email that failed, 2 not started (a setting is
    missing, said in our own words). Returns the counts the run record keeps."""
    try:
        writer = OpenAILLM.from_settings(settings) if args.narrate else None
        mailer = None if args.no_email else mailer_from_settings(settings)
    except (LLMError, MailError) as error:
        print(error, file=sys.stderr)
        return 2, {"error_type": type(error).__name__}
    made = withheld = written = emailed = failed = briefed = 0
    investigated = worded = 0
    investigator = _investigator() if args.agent else None
    paused: list[str] = []
    cost = 0.0
    with session_scope() as session:
        query = select(Team).order_by(Team.created_at)
        if args.team:
            query = query.where(Team.id == args.team)
        for team in session.scalars(query):
            report = reports.build_report(
                session, team, week, now, writer, settings.team_report_cap_usd
            )
            # Two teams too alike: no report by design, and the run says so, so monitoring does
            # not count the team as missing later if the overlap clears (docs/monitoring.md).
            overlap = memberships.overlap_problem(session, team) is not None
            if overlap:
                paused.append(str(team.id))
            made += report.status == "ready"
            withheld += report.status == "withheld" and not overlap
            written += report.generated_by == "model"
            if not overlap:
                # The explorer's figures, made with the report so they carry its date; a
                # failure here never stops the report, its briefing or its email.
                try:
                    with session.begin_nested():
                        explorer.week_figures(session, team, week, now)
                except Exception as error:  # noqa: BLE001
                    _failed("metric figures", error)
            if args.agent and report.status == "ready":
                try:
                    briefed += (
                        brief(
                            None,
                            session,
                            team,
                            report,
                            week.end + timedelta(days=1),  # the Monday after the report's week
                            now,
                            settings.team_briefing_cap_usd,
                        )
                        is not None
                    )
                except Exception as error:  # noqa: BLE001 the report and its email still go out
                    _failed("briefing", error)
                # Code's findings every week; the agent, when configured, only words their
                # summary. If it fails, code's findings are kept on their own.
                tries = (investigator, None) if investigator is not None else (None,)
                for model in tries if settings.team_investigation else ():
                    try:
                        with session.begin_nested():
                            investigation.investigate(
                                model,
                                session,
                                team,
                                report,
                                week.end + timedelta(days=1),
                                now,
                                settings.team_briefing_cap_usd,
                            )
                        break
                    except Exception as error:  # noqa: BLE001 the fixed briefing still stands
                        _failed("investigation", error)
                kept = (report.body or {}).get(investigation.KEY) or {}
                investigated += bool(kept.get("shown"))
                worded += kept.get("worded_by") == "agent"
            cost += report.cost_usd
            if mailer is not None:
                try:
                    emailed += deliver(session, team, report, mailer, settings.app_url, now)
                except MailError as error:
                    failed += 1  # the report is kept; the next run tries the email again
                    _failed("email", error)
    print(
        f"Week of {week.start}: {made} reports ready, {withheld} withheld (too few people)"
        + (f", {len(paused)} paused (teams too alike)." if paused else ".")
    )
    if writer:
        print(f"{written} written by the model, the rest templated; ${cost:.4f}.")
    if args.agent:
        print(f"{briefed} briefed by the team agent; ${cost:.4f} in all.")
    if args.agent and settings.team_investigation:
        print(f"{investigated} investigated, {worded} worded by the agent.")
    if mailer is not None:
        where = "sent" if settings.email_backend == "resend" else "written to data/outbox/"
        print(f"{emailed} emails {where}" + (f", {failed} failed." if failed else "."))
    counts = {
        "ready": made,
        "withheld": withheld,
        "paused": paused,
        "emailed": emailed,
        "email_failures": failed,
        "briefed": briefed,
    }
    return (1 if failed else 0), counts


def _start_run(week_start: date, scheduled: bool, every_team: bool, now: datetime) -> uuid.UUID:
    """The run's record, committed before any work, so even a killed run leaves one (running)."""
    with session_scope() as db:
        run = WeeklyRun(
            week_start=week_start, scheduled=scheduled, every_team=every_team, started_at=now
        )
        db.add(run)
        db.flush()
        return run.id


def _end_run(run_id: uuid.UUID, **fields) -> None:
    """Close the record in its own transaction: a crash has already rolled back the reports'."""
    try:
        with session_scope() as db:
            run = db.get(WeeklyRun, run_id)
            for name, value in fields.items():
                setattr(run, name, value)
            run.finished_at = datetime.now(UTC)
    except Exception as error:  # noqa: BLE001 the run stays "running", which monitoring flags
        logger.error("Weekly job: its run record failed (%s)", type(error).__name__, exc_info=error)


def _failed(stage: str, error: Exception) -> None:
    """One team's part of the run failed; the run goes on. Printed and logged (for Sentry, when
    it is on) by stage and error type only: never the team, never the error's message."""
    kind = type(error).__name__
    print(f"Weekly job: a team's {stage} failed ({kind}).", file=sys.stderr)
    logger.error("Weekly job: a team's %s failed (%s)", stage, kind, exc_info=error)


def _demo_team(args, now: datetime) -> int:
    from app.db.models import User

    local = make_url(settings.database_url).host in LOCAL_HOSTS
    if not local and not args.on_production:
        print("This database is deployed: add --on-production to confirm.", file=sys.stderr)
        return 1
    with session_scope() as session:
        boss = session.scalar(select(User).where(User.email == args.supervisor))
        if boss is None or boss.role != "supervisor" or boss.status != "approved":
            print("The supervisor must be an approved supervisor account.", file=sys.stderr)
            return 1
        try:
            if args.remove:
                team = session.scalar(
                    select(Team).where(Team.supervisor_id == boss.id, Team.name == args.name)
                )
                if team is None:
                    print("No such team.", file=sys.stderr)
                    return 1
                removed = remove_demo_team(session, team)
                print(f"{args.name}: removed, with {removed} made-up accounts and their data.")
                return 0
            team, added = create_demo_team(
                session, boss, args.name, args.count, args.prefix, args.lasting, now.date(), now
            )
        except DemoTeamError as error:
            print(error, file=sys.stderr)
            return 1
        print(
            f"{team.name}: made with {added.created} made-up members ({added.sharing} sharing "
            f"their levels), team id {team.id}."
        )
    return 0


def _research_teams(args, now: datetime) -> int:
    from app.db.models import User

    local = make_url(settings.database_url).host in LOCAL_HOSTS
    if not local and not args.on_production:
        print("This database is deployed: add --on-production to confirm.", file=sys.stderr)
        return 1
    with session_scope() as session:
        boss = session.scalar(select(User).where(User.email == args.supervisor))
        if boss is None or boss.role != "supervisor" or boss.status != "approved":
            print("The supervisor must be an approved supervisor account.", file=sys.stderr)
            return 1
        hr = None
        if args.hr:
            hr = session.scalar(select(User).where(User.email == args.hr))
            if hr is None:
                print("No account has that HR address.", file=sys.stderr)
                return 1
        try:
            for team in read_bundle(args.bundle, now.date()):
                if args.refresh:
                    made = refresh_research_team(session, boss, team, now)
                    print(f"{team.name}: {len(team.members)} members' days replaced.")
                else:
                    made = create_research_team(session, boss, hr, team, now)
                    print(f"{team.name}: made with {len(team.members)} members, id {made.id}.")
        except DemoTeamError as error:
            session.rollback()
            print(error, file=sys.stderr)
            return 1
    return 0


def _investigator():
    """The investigation agent's model when `FA_TEAM_INVESTIGATION` is on, or None. A missing key
    is said and the run goes on: code's findings and the fixed briefing need no model."""
    if not settings.team_investigation:
        return None
    try:
        return OpenAILLM.from_settings(settings)
    except LLMError as error:
        print(f"Agent wording skipped, code's findings only: {error}", file=sys.stderr)
        return None


def _investigate(args, now: datetime) -> int:
    """The investigation on reports made before it was switched on: code's findings, worded by the
    agent when a model key is set. Counts and cost only."""
    try:
        llm = OpenAILLM.from_settings(settings)
    except LLMError as error:
        print(f"Agent wording skipped, code's findings only: {error}", file=sys.stderr)
        llm = None
    ran = shown = worded = 0
    cost = 0.0
    with session_scope() as session:
        query = select(Team).order_by(Team.created_at)
        if args.team:
            query = query.where(Team.id == args.team)
        for team in session.scalars(query):
            report = view.week_report(session, team, args.week)
            if report is None:
                continue
            for model in (llm, None) if llm is not None else (None,):
                try:
                    with session.begin_nested():
                        investigation.investigate(
                            model,
                            session,
                            team,
                            report,
                            report.week_start + timedelta(days=7),  # the Monday after its week
                            now,
                            settings.team_briefing_cap_usd,
                        )
                    break
                except Exception as error:  # noqa: BLE001 one team's failure never stops the rest
                    _failed("investigation", error)
            kept = (report.body or {}).get(investigation.KEY) or {}
            if kept.get("made_at") == now.isoformat():  # made on this run
                ran += 1
                shown += bool(kept.get("shown"))
                worded += kept.get("worded_by") == "agent"
                cost += kept.get("cost_usd") or 0.0
    print(
        f"{ran} reports investigated, {shown} with findings, {worded} worded by the agent; "
        f"${cost:.4f}."
    )
    return 0


def _demo_members(code: str, count: int, sharing: int, now: datetime) -> int:
    if make_url(settings.database_url).host not in LOCAL_HOSTS:
        print("Made-up members go only into a local database.", file=sys.stderr)
        return 1
    if not 1 <= count <= 50 or not 0 <= sharing <= count:
        print("Use 1 to 50 members, and at most that many sharing.", file=sys.stderr)
        return 1
    with session_scope() as session:
        team = memberships.team_for_code(session, code)
        if team is None:
            print("No team has this code.", file=sys.stderr)
            return 1
        added = add_demo_members(session, team, count, sharing, now.date(), now)
        name = team.name
    print(
        f"{name}: {added.created} made-up members created, {added.joined} joined, "
        f"{added.sharing} sharing their levels."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
