"""`GET /metrics` in Prometheus' text format, for Grafana Cloud or a local Prometheus to scrape.

Two kinds of numbers. Requests are counted as they happen, by route pattern (`/days/{day}`, never
a real date or id) and status, with their durations. Everything about the agent and the pilot is
read from the database at scrape time, so it survives redeploys: answers by outcome and question
type, answer latency, verifier rejections, tool errors, thumbs, every dollar spent against the
caps, Google syncs, accounts and the daily questions; and, for the team product, whether the
Monday job's scheduled run for the week now due finished, that week's reports, check-in alerts
by status (with any overdue) and check-in consents by whether they match the current rule; and
the team agent's operations: Monday briefings, their cost per successful one, MCP calls refused
(blocked) or failed, and what waits for approval. No label ever holds a person, a team, an email
or anything they wrote.

The endpoint exists only when `FA_METRICS_TOKEN` is set, and answers only with that token as a
bearer token, so the numbers are not public.
"""

import hmac
import time
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from datetime import time as clock

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest
from prometheus_client.core import CounterMetricFamily, GaugeMetricFamily
from prometheus_client.registry import Collector
from sqlalchemy import func, select

from app import email as mail
from app.analysis.team import week_of
from app.config import settings
from app.db.models import (
    HARNESS_KINDS,
    HARNESS_STATUSES,
    AnswerTrace,
    ChatMessage,
    CheckIn,
    CheckinAlert,
    DemoTeam,
    GoogleConnection,
    HarnessCall,
    HarnessSubmission,
    Pulse,
    Spend,
    SyncRun,
    Team,
    TeamChatMessage,
    TeamMembership,
    TeamReport,
    User,
    WeeklyRun,
)
from app.db.session import session_scope
from app.teams import checkin

CONTENT_TYPE = "text/plain; version=0.0.4; charset=utf-8"
WINDOW = timedelta(hours=24)  # the period the latency quantiles describe
CACHE_SECONDS = 30  # one database read serves scrapes this close together
# The Monday job runs at 06:00 UTC (railway.cron.json, docs/deployment.md). A week's reports are
# "due" from an hour after that, so a run still going, or one Railway started late, is not missing.
WEEKLY_RUN = clock(6, 0)
WEEKLY_GRACE = timedelta(hours=1)
CHECKIN_OVERDUE = timedelta(minutes=10)  # the send pass runs every minute
BRIEFING_WINDOW = timedelta(days=28)  # four Monday runs
# How each Monday briefing chose its highlights (`app.teams.briefing.brief`'s stop reason).
BRIEFING_RESULTS = {
    "fixed_metrics": "code_only",  # the same five weekly sections, no model selection
    "selected": "model_chose",  # the model picked from several priority findings
    "ranked": "code_only",  # one finding or none: no model call was needed
    "ranked_fallback": "fell_back",  # the model failed or answered out of bounds: code's order
}
HELD_STALE = timedelta(days=7)

registry = CollectorRegistry()
REQUESTS = Counter(
    "patterns_http_requests",
    "API requests by method, route pattern and status.",
    ["method", "route", "status"],
    registry=registry,
)
DURATION = Histogram(
    "patterns_http_request_seconds",
    "API request duration by route pattern.",
    ["method", "route"],
    buckets=(0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60),
    registry=registry,
)


def _quantile(values: list[float], q: float) -> float:
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, round(q * (len(ordered) - 1)))] if ordered else 0.0


def _utc(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)  # SQLite drops the zone


def due_week(now: datetime):
    """The latest finished week whose Monday run, plus its grace, has passed; and that run."""
    week = week_of(now.date() - timedelta(days=7))
    run_at = datetime.combine(week.end + timedelta(days=1), WEEKLY_RUN, tzinfo=UTC)
    if now < run_at + WEEKLY_GRACE:
        week = week_of(week.start - timedelta(days=7))
        run_at -= timedelta(days=7)
    return week, run_at


def _weekly(db, now: datetime) -> list:
    """The due week, two ways. Whether the cron's scheduled run for it finished, from the run's own
    record (`WeeklyRun`): a report made by hand cannot stand in for it. And each team's report:
    ready, withheld (too few people: a successful run), paused (no report by design, as the run
    recorded it, so an overlap that clears later does not turn it into missing) or missing (the
    team existed at the run time and nothing made or excused its report)."""
    week, run_at = due_week(now)
    runs = list(
        db.scalars(
            select(WeeklyRun)
            .where(WeeklyRun.week_start == week.start)
            .order_by(WeeklyRun.started_at.desc())
        )
    )
    scheduled = next((r for r in runs if r.scheduled and _utc(r.started_at) >= run_at), None)
    state = GaugeMetricFamily(
        "patterns_weekly_scheduled_run",
        "The due week's scheduled Monday run, by state (none: it never started).",
        labels=["state"],
    )
    for name in ("finished", "crashed", "running", "none"):
        state.add_metric([name], int((scheduled.status if scheduled else "none") == name))
    finished = GaugeMetricFamily(
        "patterns_weekly_scheduled_run_finished_timestamp_seconds",
        "When the due week's scheduled run finished (0: it has not).",
    )
    done = scheduled is not None and scheduled.status == "finished"
    finished.add_metric([], _utc(scheduled.finished_at).timestamp() if done else 0)
    # Armed from the first week a scheduled run was recorded for, never before it: the first
    # --scheduled run (06:00) records next week's due week while the previous week is still due
    # until 07:00, and that week, run without the flag, must not then count as a missed run.
    first = db.scalar(select(func.min(WeeklyRun.week_start)).where(WeeklyRun.scheduled.is_(True)))
    armed = GaugeMetricFamily(
        "patterns_weekly_scheduled_run_armed",
        "1 when the due week is the first week with a scheduled run recorded, or later.",
    )
    armed.add_metric([], int(first is not None and first <= week.start))
    excused = {
        team_id
        for r in runs
        if r.status == "finished" and r.every_team
        for team_id in (r.paused or [])
    }
    stored = {
        r.team_id: r
        for r in db.scalars(select(TeamReport).where(TeamReport.week_start == week.start))
    }
    counts = dict.fromkeys(("ready", "withheld", "paused", "missing"), 0)
    for team in db.scalars(select(Team).where(Team.created_at < run_at)):
        report = stored.get(team.id)
        if report is not None:
            counts[report.status] += 1
        elif str(team.id) in excused:
            counts["paused"] += 1
        else:
            counts["missing"] += 1
    reports = GaugeMetricFamily(
        "patterns_weekly_reports",
        "Team reports for the week now due, by status (missing: the Monday job made none).",
        labels=["status"],
    )
    for status, count in counts.items():
        reports.add_metric([status], count)
    made = list(stored.values())
    # Demo teams (`demo-team`, `research-teams`) have made-up members and their weeks are built
    # with --no-email on purpose: an email nobody was meant to get is not a missed one.
    demo = set(db.scalars(select(DemoTeam.team_id)))
    unsent = GaugeMetricFamily(
        "patterns_weekly_reports_not_emailed",
        "The due week's stored reports not yet emailed, demo teams aside.",
    )
    unsent.add_metric([], sum(1 for r in made if r.emailed_at is None and r.team_id not in demo))
    briefed = GaugeMetricFamily(
        "patterns_weekly_briefings", "The due week's ready reports with a Monday briefing."
    )
    briefed.add_metric([], sum(1 for r in made if (r.body or {}).get("briefing")))
    unbriefed = GaugeMetricFamily(
        "patterns_weekly_reports_not_briefed",
        "The due week's ready reports with no Monday briefing (the Monday run briefs each one).",
    )
    unbriefed.add_metric(
        [], sum(1 for r in made if r.status == "ready" and not (r.body or {}).get("briefing"))
    )
    last = GaugeMetricFamily(
        "patterns_weekly_report_last_made_timestamp_seconds",
        "When the due week's last report was made (0: none).",
    )
    last.add_metric([], max((_utc(r.created_at).timestamp() for r in made), default=0))
    due = GaugeMetricFamily(
        "patterns_weekly_week_start_timestamp_seconds", "The Monday that starts the week now due."
    )
    due.add_metric([], datetime.combine(week.start, clock(0), tzinfo=UTC).timestamp())
    return [state, finished, armed, reports, unsent, briefed, unbriefed, last, due]


def _checkins(db, now: datetime) -> list:
    """Check-in alerts by status, those overdue (the minute pass has stopped sending), and active
    members' check-in consents: current (the rule runs for them) or paused (an earlier rule)."""
    alerts = GaugeMetricFamily(
        "patterns_checkin_alerts", "Check-in alerts by status.", labels=["status"]
    )
    by_status = dict.fromkeys(("waiting", "sent", "withdrawn"), 0)
    by_status.update(
        db.execute(select(CheckinAlert.status, func.count()).group_by(CheckinAlert.status)).all()
    )
    for status, count in by_status.items():
        alerts.add_metric([status], count)
    overdue = GaugeMetricFamily(
        "patterns_checkin_alerts_overdue",
        "Check-in alerts still waiting 10 minutes after they were due to go out.",
    )
    overdue.add_metric(
        [],
        db.scalar(
            select(func.count()).where(
                CheckinAlert.status == "waiting", CheckinAlert.send_after < now - CHECKIN_OVERDUE
            )
        )
        or 0,
    )
    consents = GaugeMetricFamily(
        "patterns_checkin_consents",
        "Active members with check-in alerts on: current rule, or paused (an earlier rule).",
        labels=["state"],
    )
    on = select(TeamMembership.checkin_consent_version).where(
        TeamMembership.left_at.is_(None), TeamMembership.checkin_alerts.is_(True)
    )
    versions = list(db.scalars(on))
    current = sum(1 for v in versions if v == checkin.CONSENT_VERSION)
    consents.add_metric(["current"], current)
    consents.add_metric(["paused"], len(versions) - current)
    return [alerts, overdue, consents]


def _agentops(db, now: datetime) -> list:
    """The team agent's work and its safety, as the course's monitoring lecture (C9) lists them:
    Monday briefings over the last four weeks by how they chose their highlights, their cost per
    successful briefing and how long one took; MCP calls by tool and result, so a refused call
    (a blocked action) is told from a failure; and what assistants sent for approval, by status,
    with how long the oldest has waited. Counts only: no team, person or text."""
    rows = db.execute(
        select(
            AnswerTrace.stop_reason,
            AnswerTrace.cost_usd,
            AnswerTrace.latency_ms,
            AnswerTrace.steps,
        )
        .join(TeamChatMessage, TeamChatMessage.id == AnswerTrace.team_message_id)
        .where(
            AnswerTrace.stop_reason.in_(BRIEFING_RESULTS),
            AnswerTrace.created_at >= now - BRIEFING_WINDOW,
        )
    ).all()
    briefings = GaugeMetricFamily(
        "patterns_team_briefings",
        "Monday briefings made in the last 28 days, by how their highlights were chosen.",
        labels=["result"],
    )
    by_result = dict.fromkeys(BRIEFING_RESULTS.values(), 0)
    for stop, *_ in rows:
        by_result[BRIEFING_RESULTS[stop]] += 1
    for result, count in by_result.items():
        briefings.add_metric([result], count)
    # Successful: made with no fallback and no failed model step (an event match that errored
    # leaves the briefing out a heads-up). Its cost counts every briefing's, failed ones too.
    succeeded = sum(
        1
        for stop, _, _, steps in rows
        if stop != "ranked_fallback" and not any(step.get("error") for step in steps or ())
    )
    cost = sum(row[1] or 0.0 for row in rows)
    successes = GaugeMetricFamily(
        "patterns_team_briefings_successful",
        "Monday briefings in the last 28 days made with no fallback and no failed model step.",
    )
    successes.add_metric([], succeeded)
    spent = GaugeMetricFamily(
        "patterns_team_briefing_cost_usd",
        "What the Monday briefings of the last 28 days cost in model calls, in dollars.",
    )
    spent.add_metric([], round(cost, 6))
    families = [briefings, successes, spent]
    if succeeded:  # no successful briefing: no figure, rather than a misleading zero
        per = GaugeMetricFamily(
            "patterns_team_briefing_cost_per_success_usd",
            "Model cost of the last 28 days' briefings divided by the successful ones.",
        )
        per.add_metric([], round(cost / succeeded, 6))
        families.append(per)
    if rows:
        slowest = GaugeMetricFamily(
            "patterns_team_briefing_seconds_p95",
            "How long making a Monday briefing took, slowest 5% excluded (last 28 days).",
        )
        slowest.add_metric([], _quantile([row[2] / 1000 for row in rows], 0.95))
        families.append(slowest)

    calls = CounterMetricFamily(
        "patterns_mcp_calls",
        "MCP tool calls by tool and result: ok, refused (a blocked action) or failed; unknown "
        "for calls recorded before refusals were told apart.",
        labels=["tool", "result"],
    )
    for tool, ok, refused, count in db.execute(
        select(HarnessCall.tool, HarnessCall.ok, HarnessCall.refused, func.count()).group_by(
            HarnessCall.tool, HarnessCall.ok, HarnessCall.refused
        )
    ):
        if ok:
            result = "ok"
        else:
            result = "unknown" if refused is None else "refused" if refused else "failed"
        calls.add_metric([tool, result], count)

    held = GaugeMetricFamily(
        "patterns_held_submissions",
        "What assistants sent through MCP for approval in the app, by kind and status.",
        labels=["kind", "status"],
    )
    counts = {(kind, status): 0 for kind in HARNESS_KINDS for status in HARNESS_STATUSES}
    counts.update(
        {
            (kind, status): count
            for kind, status, count in db.execute(
                select(HarnessSubmission.kind, HarnessSubmission.status, func.count()).group_by(
                    HarnessSubmission.kind, HarnessSubmission.status
                )
            )
        }
    )
    for (kind, status), count in counts.items():
        held.add_metric([kind, status], count)
    waiting = HarnessSubmission.status == "pending"
    stale = GaugeMetricFamily(
        "patterns_held_submissions_stale",
        "Submissions still waiting for approval after 7 days.",
    )
    stale.add_metric(
        [],
        db.scalar(
            select(func.count()).where(waiting, HarnessSubmission.created_at < now - HELD_STALE)
        )
        or 0,
    )
    oldest = db.scalar(select(func.min(HarnessSubmission.created_at)).where(waiting))
    age = GaugeMetricFamily(
        "patterns_held_submission_oldest_seconds",
        "How long the oldest submission still waiting for approval has waited (0: none waits).",
    )
    age.add_metric([], max(0.0, (now - _utc(oldest)).total_seconds()) if oldest else 0.0)
    return [*families, calls, held, stale, age]


def _families(db, now: datetime) -> list:
    """Every database-backed metric, from aggregate queries only."""
    answers = CounterMetricFamily(
        "patterns_answers",
        "Agent answers by outcome and question type.",
        labels=["outcome", "type"],
    )
    for outcome, kind, count in db.execute(
        select(AnswerTrace.outcome, AnswerTrace.question_type, func.count()).group_by(
            AnswerTrace.outcome, AnswerTrace.question_type
        )
    ):
        answers.add_metric([outcome, kind or "unknown"], count)

    totals = db.execute(
        select(
            func.coalesce(func.sum(AnswerTrace.rejected_claims), 0),
            func.count().filter(AnswerTrace.tool_errors > 0),
            func.count().filter(AnswerTrace.repair_rounds > 0),
            func.coalesce(func.sum(AnswerTrace.model_calls), 0),
            func.coalesce(func.sum(AnswerTrace.tool_calls), 0),
        )
    ).one()
    simple = [
        ("patterns_rejected_claims", "Claims the verifier stopped.", totals[0]),
        ("patterns_answers_with_tool_errors", "Answers in which a tool failed.", totals[1]),
        ("patterns_answers_with_repairs", "Answers the agent had to repair.", totals[2]),
        ("patterns_model_calls", "Model calls made for answers.", totals[3]),
        ("patterns_tool_calls", "Tool calls made for answers.", totals[4]),
    ]
    families = [answers]
    for name, text, value in simple:
        family = CounterMetricFamily(name, text)
        family.add_metric([], value)
        families.append(family)

    recent = [
        ms / 1000
        for (ms,) in db.execute(
            select(AnswerTrace.latency_ms).where(AnswerTrace.created_at >= now - WINDOW)
        )
    ]
    latency = GaugeMetricFamily(
        "patterns_answer_latency_seconds",
        "Answer time over the last 24 hours, by quantile.",
        labels=["quantile"],
    )
    for q in (0.5, 0.9, 0.99):
        latency.add_metric([str(q)], _quantile(recent, q))
    recent_count = GaugeMetricFamily("patterns_answers_last_24h", "Answers in the last 24 hours.")
    recent_count.add_metric([], len(recent))
    families += [latency, recent_count]

    thumbs = CounterMetricFamily("patterns_thumbs", "Thumbs on answers.", labels=["rating"])
    for rating, count in db.execute(
        select(ChatMessage.rating, func.count())
        .where(ChatMessage.rating.is_not(None))
        .group_by(ChatMessage.rating)
    ):
        thumbs.add_metric([rating], count)
    families.append(thumbs)

    spend = CounterMetricFamily(
        "patterns_llm_spend_usd", "Model spending by kind.", labels=["kind"]
    )
    for kind, usd in db.execute(select(Spend.kind, func.sum(Spend.cost_usd)).group_by(Spend.kind)):
        spend.add_metric([kind], float(usd or 0))
    today = datetime(now.year, now.month, now.day, tzinfo=UTC)
    per_person = [
        float(v or 0)
        for (v,) in db.execute(
            select(func.sum(Spend.cost_usd)).where(Spend.at >= today).group_by(Spend.user_id)
        )
    ]
    caps = GaugeMetricFamily("patterns_spend_cap_usd", "The spending caps.", labels=["cap"])
    caps.add_metric(["daily_total"], settings.chat_daily_cap_total_usd)
    caps.add_metric(["daily_person"], settings.chat_daily_cap_per_user_usd)
    caps.add_metric(["all_time"], settings.llm_spend_cap_usd)
    spent_today = GaugeMetricFamily(
        "patterns_spend_today_usd",
        "Spent today (UTC): everyone, and the heaviest person.",
        labels=["who"],
    )
    spent_today.add_metric(["everyone"], sum(per_person))
    spent_today.add_metric(["heaviest_person"], max(per_person, default=0.0))
    at_cap = GaugeMetricFamily(
        "patterns_people_at_daily_cap", "People who reached their daily cap today."
    )
    at_cap.add_metric([], sum(1 for v in per_person if v >= settings.chat_daily_cap_per_user_usd))
    families += [spend, caps, spent_today, at_cap]

    syncs = CounterMetricFamily("patterns_sync_runs", "Google syncs by status.", labels=["status"])
    for status, count in db.execute(select(SyncRun.status, func.count()).group_by(SyncRun.status)):
        syncs.add_metric([status], count)
    durations = [
        (finished - started).total_seconds()
        for started, finished in db.execute(
            select(SyncRun.started_at, SyncRun.finished_at).where(
                SyncRun.started_at >= now - WINDOW,
                SyncRun.status == "succeeded",
                SyncRun.finished_at.is_not(None),
            )
        )
    ]
    sync_time = GaugeMetricFamily(
        "patterns_sync_seconds", "Successful sync time over the last 24 hours.", labels=["quantile"]
    )
    for q in (0.5, 0.9):
        sync_time.add_metric([str(q)], _quantile(durations, q))
    families += [syncs, sync_time]

    for name, text, column in (
        ("patterns_accounts", "Accounts by status.", User.status),
        ("patterns_google_connections", "Google connections by status.", GoogleConnection.status),
    ):
        family = GaugeMetricFamily(name, text, labels=["status"])
        for status, count in db.execute(select(column, func.count()).group_by(column)):
            family.add_metric([status], count)
        families.append(family)

    for name, text, model in (
        ("patterns_check_ins", "Morning check-ins answered.", CheckIn),
        ("patterns_evening_answers", "Evening team questions answered.", Pulse),
    ):
        family = CounterMetricFamily(name, text)
        family.add_metric([], db.scalar(select(func.count()).select_from(model)) or 0)
        families.append(family)
    return families + _weekly(db, now) + _checkins(db, now) + _agentops(db, now)


class DatabaseCollector(Collector):
    """Reads the database once per scrape (or reuses a read from the last 30 seconds)."""

    def __init__(self, sessions=session_scope) -> None:
        self.sessions = sessions
        self._last: tuple[float, list] | None = None

    def collect(self) -> Iterator:
        if self._last and time.monotonic() - self._last[0] < CACHE_SECONDS:
            yield from self._last[1]
            return
        up = GaugeMetricFamily("patterns_database_up", "Whether the database could be read.")
        try:
            with self.sessions() as db:
                families = _families(db, datetime.now(UTC))
            up.add_metric([], 1)
        except Exception:  # a scrape must not fail because the database is down: report it
            families = []
            up.add_metric([], 0)
        families.append(up)
        self._last = (time.monotonic(), families)
        yield from families


_collector: DatabaseCollector | None = None


def alert_email(payload: dict, to: str) -> mail.Email:
    """Grafana's webhook body as a short email: what fired or resolved, and why it matters."""
    alerts = [a for a in payload.get("alerts") or [] if isinstance(a, dict)]
    firing = [a for a in alerts if a.get("status") == "firing"]
    lines = []
    for a in alerts:
        name = (a.get("labels") or {}).get("alertname", "Alert")
        summary = (a.get("annotations") or {}).get("summary", "")
        state = "RESOLVED" if a.get("status") == "resolved" else "FIRING"
        lines.append(f"{state}: {name}. {summary}".strip())
    head = (firing or alerts or [{}])[0]
    name = (head.get("labels") or {}).get("alertname", "Alert")
    more = f" (+{len(alerts) - 1})" if len(alerts) > 1 else ""
    state = "FIRING" if firing else "RESOLVED"
    text = "\n".join(lines) or "Grafana sent an alert with no details."
    text += "\n\nDashboard: https://grafana-production-9dd0690c.up.railway.app"
    html = "<br>".join(line.replace("&", "&amp;").replace("<", "&lt;") for line in text.split("\n"))
    return mail.Email(to=to, subject=f"[Patterns] {state}: {name}{more}", text=text, html=html)


def _route(request: Request) -> str:
    route = request.scope.get("route")
    return getattr(route, "path", None) or "unmatched"  # a pattern, never the real path


def install(app: FastAPI, sessions=session_scope) -> None:
    """Counts every request, and serves /metrics when a token is configured."""
    global _collector
    if _collector is not None:  # the app is built again (tests do): replace, never duplicate
        registry.unregister(_collector)
    _collector = DatabaseCollector(sessions)
    registry.register(_collector)

    @app.middleware("http")
    async def count_requests(request: Request, call_next):
        started = time.perf_counter()
        response = await call_next(request)
        route = _route(request)
        if route != "/metrics":
            REQUESTS.labels(request.method, route, str(response.status_code)).inc()
            DURATION.labels(request.method, route).observe(time.perf_counter() - started)
        return response

    @app.post("/alerts/grafana", include_in_schema=False)
    async def grafana_alert(request: Request) -> Response:
        """Grafana's webhook: Railway blocks the email ports Grafana's own mail would use, so its
        alerts come here (with the metrics token) and leave by Resend's HTTPS API, to the admins."""
        token = settings.metrics_token.get_secret_value() if settings.metrics_token else ""
        if not token:
            return Response(status_code=404)
        given = request.headers.get("authorization", "")
        if not hmac.compare_digest(given, f"Bearer {token}"):
            return Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})
        try:
            payload = await request.json()
        except ValueError:
            return JSONResponse({"error": "not JSON"}, status_code=422)
        if not isinstance(payload, dict):
            return JSONResponse({"error": "not an object"}, status_code=422)
        sent = 0
        try:
            mailer = mail.mailer_from_settings(settings)
            for to in settings.admin_emails:
                mailer.send(alert_email(payload, to))
                sent += 1
        except mail.MailError as error:
            return JSONResponse({"error": str(error)}, status_code=502)
        return JSONResponse({"sent": sent})

    @app.get("/metrics", include_in_schema=False)
    def metrics(request: Request) -> Response:
        token = settings.metrics_token.get_secret_value() if settings.metrics_token else ""
        given = request.headers.get("authorization", "")
        if not token:
            return Response(status_code=404)
        if not hmac.compare_digest(given, f"Bearer {token}"):
            return Response(status_code=401, headers={"WWW-Authenticate": "Bearer"})
        return Response(generate_latest(registry), media_type=CONTENT_TYPE)
