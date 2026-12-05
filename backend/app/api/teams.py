"""Teams: supervisors create them and share a code; people join with consent and may leave.

Only a supervisor's own teams are visible to them, and only as a count of members. A person sees
their own memberships. Reports come later (docs/teams.md, build order).
"""

import uuid
from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select

from app.agent.llm import LLM, OpenAILLM
from app.analysis.evidence import Evidence, Window
from app.analysis.team import MIN_MEMBERS, OBSERVED_LOOKBACK_DAYS, team_info, team_observed, week_of
from app.api import schemas
from app.api.auth import Db, Now, approved_user
from app.api.errors import ApiError
from app.auth.accounts import LoginThrottle
from app.config import settings
from app.db.models import EVENT_CATEGORIES, Team, TeamEvent, TeamMembership, TeamReport, User
from app.db.models import TeamAction as TeamActionRow
from app.db.models import TeamAlert as TeamAlertRow
from app.db.models import TeamChatMessage as TeamChatMessageRow
from app.db.models import TeamNote as TeamNoteRow
from app.reminders import store
from app.reminders.schedule import zone
from app.teams import actions as team_actions
from app.teams import agent as team_agent
from app.teams import (
    checkin,
    explorer,
    hr,
    investigation,
    playbook,
    pulse,
    reports,
    view,
    wellbeing,
)
from app.teams import memberships as teams
from app.teams import observed as observed_text
from app.teams.briefing import displayed_briefing
from app.teams.event_schema import event_label

router = APIRouter(tags=["teams"])
# Wrong codes count like wrong passwords, so codes cannot be guessed one after another.
code_throttle = LoginThrottle(max_failures=10)

Person = Annotated[User, Depends(approved_user)]


def supervisor_user(user: Person) -> User:
    if user.role != "supervisor":
        raise ApiError(403, "not_supervisor", "Only supervisors can do this.")
    return user


Supervisor = Annotated[User, Depends(supervisor_user)]


def _team(db, team: Team) -> schemas.Team:
    return schemas.Team(
        id=str(team.id),
        name=team.name,
        invite_code=team.invite_code,
        members=teams.active_members(db, team),
        minimum_members=teams.MIN_MEMBERS,
        report_email=team.report_email,
        emails=schemas.TeamEmails(
            report_email=team.report_email,
            report=team.email_report,
            alerts=team.email_alerts,
            disconnects=team.email_disconnects,
        ),
        hr_email=db.get(User, team.hr_id).email if team.hr_id else None,
        hr_invited=(invite.email if (invite := hr.pending(db, team)) else None),
        paused=teams.overlap_problem(db, team),
        created_at=team.created_at,
    )


def _membership(membership: TeamMembership, team: Team, supervisor: User) -> schemas.Membership:
    return schemas.Membership(
        team_id=str(team.id),
        team=team.name,
        supervisor=supervisor.email,
        joined_at=membership.joined_at,
        agreement_update=teams.consent_text()
        if membership.consent_version != teams.CONSENT_VERSION
        else None,
        agreement_version=teams.CONSENT_VERSION,
        share_levels=membership.share_levels,
        levels_consent=teams.LEVELS_CONSENT_TEXT,
        levels_consent_version=teams.LEVELS_CONSENT_VERSION,
        checkin_alerts=checkin.agreed(membership),
        checkin_rule_changed=checkin.rule_changed(membership),
        checkin_consent=checkin.consent_text(),
        checkin_consent_version=checkin.CONSENT_VERSION,
    )


# Supervisors


@router.post("/teams", response_model=schemas.Team, status_code=201)
def create_team(body: schemas.NewTeam, db: Db, clock: Now, user: Supervisor) -> schemas.Team:
    return _team(db, teams.create_team(db, user, body.name, body.report_email, clock))


@router.get("/teams", response_model=list[schemas.Team])
def list_teams(db: Db, user: Supervisor) -> list[schemas.Team]:
    return [_team(db, team) for team in teams.supervised(db, user)]


@router.get("/teams/{team_id}", response_model=schemas.Team)
def get_team(team_id: str, db: Db, user: Supervisor) -> schemas.Team:
    return _team(db, teams.supervised_team(db, user, team_id))


@router.put("/teams/{team_id}/emails", response_model=schemas.Team)
def set_team_emails(team_id: str, body: schemas.TeamEmails, db: Db, user: Supervisor):
    """Which of the team's emails go out, and to which address (none: the supervisor's own)."""
    team = teams.supervised_team(db, user, team_id)
    teams.set_emails(db, team, body.report_email, body.report, body.alerts, body.disconnects)
    return _team(db, team)


@router.post("/teams/{team_id}/invite-code", response_model=schemas.Team)
def rotate_code(team_id: str, db: Db, clock: Now, user: Supervisor) -> schemas.Team:
    """A new code; the old one stops working, people already in the team stay."""
    team = teams.supervised_team(db, user, team_id)
    return _team(db, teams.rotate_code(db, team, user, clock))


# Weekly reports


def _week(report: TeamReport) -> schemas.Window:
    return schemas.Window(start=report.week_start, end=report.week_start + timedelta(days=6))


def _summary(report: TeamReport) -> schemas.TeamReportSummary:
    return schemas.TeamReportSummary(
        week=_week(report),
        status=report.status,
        headline=report.headline,
        members_included=report.members_included,
        created_at=report.created_at,
    )


def _evidence(stored: dict) -> schemas.Evidence:
    evidence = Evidence.model_validate(stored)
    return schemas.Evidence(
        id=evidence.id,
        tool=evidence.tool,
        metrics=list(evidence.metrics),
        windows=[schemas.Window(start=w.start, end=w.end) for w in evidence.windows],
        n=evidence.n,
        sufficient=evidence.sufficient,
        stats=evidence.stats,
    )


def _report(db, team: Team, report: TeamReport, user: User, clock) -> schemas.TeamReport:
    week = Window(start=report.week_start, end=report.week_start + timedelta(days=6))
    shared = reports.shared_levels(db, team, week)
    if shared:
        db.add(TeamEvent(team_id=team.id, user_id=user.id, event="levels_viewed", created_at=clock))
    return schemas.TeamReport(
        **_summary(report).model_dump(),
        members_total=report.members_total,
        minimum_members=MIN_MEMBERS,
        sections=[schemas.ReportSection(**s) for s in report.body.get("sections", [])],
        weekdays=[schemas.ReportSection(**w) for w in report.body.get("weekdays", [])],
        priorities=[schemas.ReportFinding(**f) for f in report.body.get("priorities", [])],
        alerts=list(report.body.get("alerts", [])),
        challenges=[schemas.ReportSection(**c) for c in report.body.get("challenges", [])],
        narrative=[
            schemas.NarrativeParagraph(
                text=p["text"], kind=p["kind"], metric=p["metric"], evidence_ids=p["evidence_ids"]
            )
            for p in report.body.get("narrative", [])
        ],
        evidence={key: _evidence(value) for key, value in report.evidence.items()},
        generated_by=report.generated_by,
        briefing=schemas.TeamBriefing(
            summary=told["summary"],
            items=[schemas.BriefingItem(**i) for i in told.get("items", [])],
            proposals=told.get("proposals", 0),
            made_at=told["made_at"],
        )
        if (told := displayed_briefing(report))
        else None,
        investigation=schemas.TeamInvestigation(**found)
        if (found := investigation.shown(report))
        else None,
        levels=[
            schemas.SharedLevels(
                member=email,
                levels={
                    m: schemas.TeamWeekLevel(mean=v.mean, level=v.level) for m, v in found.items()
                },
            )
            for email, found in shared
        ],
        **_labelled(db, team, report, clock),
    )


def _labelled(db, team: Team, report: TeamReport, clock) -> dict:
    """The report's findings and weekly comparison as MCP gives them (app.teams.view)."""
    if report.status != "ready":
        return {}
    found = view.overview(db, team, report.week_start, clock.date(), report=report, follow=False)
    weekly = found["this_week_vs_previous_four"]
    return {
        "findings": [schemas.TeamFindingView(**f) for f in found["priorities"]],
        "weekly": schemas.TeamWeeklyView(
            label=weekly["label"],
            week=weekly["week"],
            baseline=weekly["baseline"],
            summary=weekly["summary"],
        ),
    }


# The nightly team pulse


@router.get("/pulse/today", response_model=schemas.PulseToday)
def get_pulse(db: Db, user: Person, clock: Now) -> schemas.PulseToday:
    today = _local_today(user, clock)
    return schemas.PulseToday(
        asked=pulse.asked(db, user.id),
        day=today,
        question=pulse.QUESTION,
        scale=list(pulse.SCALE),
        rating=pulse.answer_of(db, user.id, today),
    )


@router.put("/pulse/today", response_model=schemas.PulseToday)
def put_pulse(body: schemas.PulseAnswer, db: Db, user: Person, clock: Now) -> schemas.PulseToday:
    today = _local_today(user, clock)
    try:
        pulse.save(db, user.id, today, body.rating, today=today)
    except pulse.PulseRejected as exc:
        raise ApiError(422, "invalid_pulse", str(exc)) from None
    return get_pulse(db, user, clock)


@router.get("/teams/{team_id}/pulse", response_model=schemas.TeamPulse)
def get_team_pulse(team_id: str, db: Db, user: Supervisor, clock: Now) -> schemas.TeamPulse:
    """Weekly team figures only, each from at least five people; never a person or a day."""
    team = teams.supervised_team(db, user, team_id)
    last = reports.last_full_week(_local_today(user, clock))
    return schemas.TeamPulse(
        question=pulse.QUESTION,
        minimum=MIN_MEMBERS,
        weeks=[schemas.PulseWeek(**w) for w in pulse.weeks(db, team, last)],
    )


@router.get("/teams/{team_id}/reports", response_model=list[schemas.TeamReportSummary])
def list_reports(team_id: str, db: Db, user: Supervisor) -> list[schemas.TeamReportSummary]:
    team = teams.supervised_team(db, user, team_id)
    found = db.scalars(
        select(TeamReport)
        .where(TeamReport.team_id == team.id)
        .order_by(TeamReport.week_start.desc())
    )
    return [_summary(report) for report in found]


@router.get("/teams/{team_id}/reports/{week}", response_model=schemas.TeamReport)
def get_report(
    team_id: str, week: date, db: Db, clock: Now, user: Supervisor
) -> schemas.TeamReport:
    team = teams.supervised_team(db, user, team_id)
    report = db.scalar(
        select(TeamReport).where(
            TeamReport.team_id == team.id, TeamReport.week_start == week_of(week).start
        )
    )
    if report is None:
        raise ApiError(404, "not_found", "There is no report for that week.")
    return _report(db, team, report, user, clock)


@router.get(
    "/teams/{team_id}/reports/{week}/evidence/{evidence_id}",
    response_model=schemas.TeamFindingEvidence,
)
def get_report_evidence(
    team_id: str, week: date, evidence_id: str, db: Db, user: Supervisor
) -> schemas.TeamFindingEvidence:
    """The record behind one finding of one of the team's reports, bounded as MCP gives it. Any
    other id, or another team's, is simply not found."""
    team = teams.supervised_team(db, user, team_id)
    report = db.scalar(
        select(TeamReport).where(
            TeamReport.team_id == team.id, TeamReport.week_start == week_of(week).start
        )
    )
    try:
        if report is None:
            raise view.NotFound
        return schemas.TeamFindingEvidence(**view.evidence_of(report, evidence_id))
    except view.NotFound:
        raise ApiError(404, "not_found", "There is no such evidence in that report.") from None


@router.get("/teams/{team_id}/daily-metrics", response_model=schemas.DailyTeamMetrics)
def get_daily_metrics(
    team_id: str, db: Db, clock: Now, user: Supervisor, day: date | None = None
) -> dict:
    """Daily team medians for the selected date, defaulting to today in the supervisor’s zone."""
    team = teams.supervised_team(db, user, team_id)
    if paused := teams.overlap_problem(db, team):
        raise ApiError(409, "paused", paused)
    tz = zone(store.timezone_of(user))
    today = clock.astimezone(tz).date()
    if day and day > today:
        raise ApiError(422, "future_day", "Choose today or an earlier date.")
    return explorer.daily_metrics(db, team, day or today, today, tz)


@router.get("/teams/{team_id}/metrics", response_model=schemas.TeamMetrics)
def get_team_metrics(
    team_id: str, db: Db, clock: Now, user: Supervisor, week: date | None = None
) -> schemas.TeamMetrics:
    """Every explorer metric for one finished week (the last one when none is asked), as MCP's
    team_metrics gives it (app.teams.explorer)."""
    team = teams.supervised_team(db, user, team_id)
    return schemas.TeamMetrics(**explorer.metrics_view(db, team, week, clock))


@router.get("/teams/{team_id}/metrics/{week}/{metric}", response_model=schemas.TeamMetricEvidence)
def get_team_metric(
    team_id: str, week: date, metric: str, db: Db, clock: Now, user: Supervisor
) -> schemas.TeamMetricEvidence:
    """One explorer metric's evidence for one week, with the evidence id MCP gives for it."""
    team = teams.supervised_team(db, user, team_id)
    try:
        return schemas.TeamMetricEvidence(**explorer.metric_view(db, team, week, metric, clock))
    except explorer.NotFound:
        raise ApiError(404, "not_found", "There is no such team metric.") from None


@router.post("/teams/{team_id}/reports", response_model=schemas.TeamReport)
def make_report(
    team_id: str, body: schemas.GenerateReport, db: Db, clock: Now, user: Supervisor
) -> schemas.TeamReport:
    """The report for a full week, made now if it was not made yet; never for a week in progress."""
    team = teams.supervised_team(db, user, team_id)
    latest = reports.last_full_week(clock.date())
    week = week_of(body.week) if body.week else latest
    if week.start > latest.start:
        raise ApiError(409, "week_not_over", "A week's report is made once the week is over.")
    report = reports.build_report(
        db, team, week, clock, report_writer(), settings.team_report_cap_usd
    )
    return _report(db, team, report, user, clock)


def report_writer() -> LLM | None:
    """The model that writes reports' prose, when switched on; tests replace it."""
    return OpenAILLM.from_settings(settings) if settings.team_report_narrative else None


# The supervisor's team agent: chat, notes, alerts and proposed actions


def _local_today(user: User, clock) -> date:
    return clock.astimezone(zone(store.timezone_of(user))).date()


def _chat_message(row: TeamChatMessageRow) -> schemas.TeamChatMessage:
    return schemas.TeamChatMessage(
        id=str(row.id),
        role=row.role,
        text=row.text,
        evidence=[_evidence(e) for e in row.evidence or []],
        rating=row.rating if row.role == "agent" else None,
        created_at=row.created_at,
    )


def _action(row: TeamActionRow, result: dict | None = None) -> schemas.TeamAction:
    return schemas.TeamAction(
        id=str(row.id),
        kind=row.kind,
        title=row.title,
        body=row.body,
        metric=row.metric,
        starts_on=row.starts_on,
        ends_on=row.ends_on,
        status=row.status,
        source=row.source,
        play=row.play,
        implementation=row.implementation,
        implementation_at=row.implementation_at,
        comparison=row.comparison if row.metric else None,
        observe_starts_on=row.observe_starts_on,
        observe_ends_on=row.observe_ends_on,
        event_id=str(row.event_id) if row.event_id else None,
        result=schemas.ChangeResult(
            outcome=result["outcome"]["outcome"],
            label=result["outcome"]["label"],
            reference=schemas.Window(
                start=result["outcome"]["reference"]["start"],
                end=result["outcome"]["reference"]["end"],
            ),
            reference_label=result["outcome"]["reference"]["label"],
            caveats=result["outcome"]["caveats"],
            verdict=result["verdict"],
            text=result["text"],
            evidence=_evidence(result["evidence"].model_dump(mode="json")),
        )
        if result
        else None,
        proposed_at=row.proposed_at,
        decided_at=row.decided_at,
    )


def _note(row: TeamNoteRow) -> schemas.TeamNote:
    category = row.category if row.category in EVENT_CATEGORIES else None
    return schemas.TeamNote(
        id=str(row.id),
        label=event_label(row.category, row.starts_on, row.ends_on, row.lifecycle),
        category=category,
        starts_on=row.starts_on,
        ends_on=row.ends_on,
        memo=row.memo,
        older=row.legacy,
        created_at=row.created_at,
    )


@router.get("/teams/{team_id}/chat", response_model=list[schemas.TeamChatMessage])
def team_chat(team_id: str, db: Db, user: Supervisor) -> list[schemas.TeamChatMessage]:
    team = teams.supervised_team(db, user, team_id)
    return [_chat_message(m) for m in team_agent.history_of(db, team, limit=100)]


@router.put("/teams/{team_id}/chat/{message_id}/rating", response_model=schemas.TeamChatMessage)
def rate_team_answer(
    team_id: str, message_id: str, body: schemas.RatingIn, db: Db, clock: Now, user: Supervisor
) -> schemas.TeamChatMessage:
    """The supervisor's thumbs up or down on one of the team agent's answers."""
    team = teams.supervised_team(db, user, team_id)
    try:
        key = uuid.UUID(message_id)
    except ValueError:
        key = None
    message = db.get(TeamChatMessageRow, key) if key else None
    if message is None or message.team_id != team.id or message.role != "agent":
        raise ApiError(404, "not_found", "That answer is no longer in this chat.")
    message.rating, message.rated_at = body.rating, clock if body.rating else None
    db.flush()
    return _chat_message(message)


@router.get("/teams/{team_id}/notes", response_model=list[schemas.TeamNote])
def list_notes(team_id: str, db: Db, user: Supervisor) -> list[schemas.TeamNote]:
    team = teams.supervised_team(db, user, team_id)
    return [_note(n) for n in team_agent.notes_of(db, team)]


@router.post("/teams/{team_id}/notes", response_model=schemas.TeamNote, status_code=201)
def add_note(
    team_id: str, body: schemas.TeamNoteIn, db: Db, clock: Now, user: Supervisor
) -> schemas.TeamNote:
    # Nothing typed is judged and nothing about the team's members decides it: the fields are
    # checked by their schema, and the memo is read by nothing but the supervisor's screen.
    team = teams.supervised_team(db, user, team_id)
    note = TeamNoteRow(
        team_id=team.id,
        memo=body.memo,
        starts_on=body.starts_on,
        ends_on=body.ends_on,
        category=body.category,
        created_at=clock,
    )
    db.add(note)
    db.flush()
    return _note(note)


@router.delete("/teams/{team_id}/notes/{note_id}", status_code=204)
def delete_note(team_id: str, note_id: str, db: Db, user: Supervisor) -> Response:
    team = teams.supervised_team(db, user, team_id)
    for note in team_agent.notes_of(db, team):
        if str(note.id) == note_id:
            team_agent.forget_note(db, team, note)
            return Response(status_code=204)
    raise ApiError(404, "not_found", "There is no such note.")


@router.get("/teams/{team_id}/observed", response_model=schemas.TeamObserved)
def observed(team_id: str, db: Db, clock: Now, user: Supervisor) -> schemas.TeamObserved:
    """What the team's latest night and day looked like, from the first sync: each figure from at
    least 5 members with a reading, none while the team's figures are paused."""
    team = teams.supervised_team(db, user, team_id)
    if teams.overlap_problem(db, team):
        return schemas.TeamObserved(figures=[], minimum_members=MIN_MEMBERS)
    try:
        today = clock.astimezone(zone(user.timezone or settings.timezone)).date()
    except ValueError:
        today = clock.date()
    start = today - timedelta(days=OBSERVED_LOOKBACK_DAYS + 1)
    frames = reports.member_frames(db, team, start, today)
    return schemas.TeamObserved(
        figures=[
            schemas.TeamObservedFigure(
                metric=e.metrics[0],
                day=e.windows[0].end,
                median=e.stats["median"],
                members=e.n,
                text=observed_text.sentence(e, today),
                evidence_id=e.id,
            )
            for e in team_observed(frames, today)
        ],
        minimum_members=MIN_MEMBERS,
    )


@router.get("/teams/{team_id}/alerts", response_model=list[schemas.TeamAlert])
def list_alerts(team_id: str, db: Db, user: Supervisor) -> list[schemas.TeamAlert]:
    team = teams.supervised_team(db, user, team_id)
    rows = db.scalars(
        select(TeamAlertRow)
        .where(TeamAlertRow.team_id == team.id)
        .order_by(TeamAlertRow.raised_at.desc())
        .limit(30)
    ).all()
    return [
        schemas.TeamAlert(
            id=str(a.id),
            metric=a.metric,
            label=team_info(a.metric).label,
            direction=a.direction,
            kind=a.kind,
            text=a.text,
            raised_at=a.raised_at,
            resolved_at=a.resolved_at,
        )
        for a in rows
    ]


@router.get("/teams/{team_id}/actions", response_model=list[schemas.TeamAction])
def list_actions(team_id: str, db: Db, clock: Now, user: Supervisor) -> list[schemas.TeamAction]:
    team = teams.supervised_team(db, user, team_id)
    rows = db.scalars(
        select(TeamActionRow)
        .where(TeamActionRow.team_id == team.id)
        .order_by(TeamActionRow.proposed_at.desc())
    ).all()
    results = playbook.results_of(db, team, _local_today(user, clock))
    return [_action(a, results.get(str(a.id))) for a in rows]


@router.get("/teams/{team_id}/playbook", response_model=list[schemas.TeamPlay])
def list_plays(team_id: str, db: Db, user: Supervisor) -> list[schemas.TeamPlay]:
    """The changes a supervisor can start; their own is also possible (play "custom")."""
    teams.supervised_team(db, user, team_id)
    return [
        schemas.TeamPlay(id=p.id, title=p.title, body=p.body, metrics=list(p.fits), days=p.days)
        for p in playbook.PLAYS
    ]


@router.post("/teams/{team_id}/actions", response_model=schemas.TeamActionDecision, status_code=201)
def plan_change(
    team_id: str, body: schemas.TeamActionIn, db: Db, clock: Now, user: Supervisor
) -> schemas.TeamActionDecision:
    """A change the supervisor starts: approved as made, and every member is told."""
    team = teams.supervised_team(db, user, team_id)
    today = _local_today(user, clock)
    starts_on = body.starts_on or today + timedelta(days=1)
    if not today <= starts_on <= today + timedelta(days=60):
        raise ApiError(422, "bad_start", "A change starts between today and 60 days from now.")
    own = " ".join(part for part in (body.title, body.body) if part)
    problem = own and team_agent._unsafe(own)
    if own and not problem and team_agent.names_asked(db, team, own):
        problem = "it names someone; keep it about the whole team."
    if problem:
        raise ApiError(422, "unsafe_change", f"Not planned: {problem}")
    try:
        action = playbook.start_change(
            db,
            team,
            play=body.play,
            metric=body.metric,
            title=body.title,
            body=body.body,
            starts_on=starts_on,
            days=body.days,
            source="supervisor",
            status="proposed",
            now=clock,
        )
    except playbook.DuplicateChange as error:
        raise ApiError(409, "duplicate_change", str(error)) from error
    except ValueError as error:
        raise ApiError(422, "bad_change", str(error)) from error
    told = team_actions.decide(db, team, action, True, clock)
    return schemas.TeamActionDecision(members_told=told, action=_action(action))


@router.put(
    "/teams/{team_id}/actions/{action_id}/implementation", response_model=schemas.TeamAction
)
def report_implementation(
    team_id: str,
    action_id: str,
    body: schemas.TeamImplementationIn,
    db: Db,
    clock: Now,
    user: Supervisor,
) -> schemas.TeamAction:
    """Did the team try it? Asked only of an approved change that has started; kept apart from
    approval, and never inferred from it or from its dates passing."""
    team = teams.supervised_team(db, user, team_id)
    action = team_actions.action_of(db, team, action_id)
    if action.status != "approved" or action.kind != "challenge":
        raise ApiError(409, "not_approved", "Only a confirmed change can be marked as tried.")
    if action.starts_on is None or action.starts_on > _local_today(user, clock):
        raise ApiError(409, "not_started", "This change has not started yet.")
    team_actions.mark_implementation(db, action, body.tried, clock)
    results = playbook.results_of(db, team, _local_today(user, clock))
    return _action(action, results.get(str(action.id)))


@router.post(
    "/teams/{team_id}/actions/{action_id}/{decision}", response_model=schemas.TeamActionDecision
)
def decide_action(
    team_id: str, action_id: str, decision: str, db: Db, clock: Now, user: Supervisor
) -> schemas.TeamActionDecision:
    if decision not in ("approve", "decline"):
        raise ApiError(404, "not_found", "Approve or decline.")
    team = teams.supervised_team(db, user, team_id)
    action = team_actions.action_of(db, team, action_id)
    told = team_actions.decide(db, team, action, decision == "approve", clock)
    return schemas.TeamActionDecision(members_told=told, action=_action(action))


# Members


def _team_for_code(db, user: User, code: str, clock) -> Team:
    key = f"team-code:{user.id}"
    code_throttle.check(key, clock)
    team = teams.team_for_code(db, code)
    if team is None:
        code_throttle.failed(key, clock)
        raise ApiError(404, "unknown_code", "No team has this code. Check it with your supervisor.")
    code_throttle.succeeded(key)
    return team


@router.post("/teams/preview", response_model=schemas.TeamPreview)
def preview(body: schemas.TeamCode, db: Db, clock: Now, user: Person) -> schemas.TeamPreview:
    """What joining the team means, for the person to read before agreeing."""
    team = _team_for_code(db, user, body.code, clock)
    return schemas.TeamPreview(
        team=team.name,
        supervisor=db.get(User, team.supervisor_id).email,
        consent=teams.consent_text(),
        consent_version=teams.CONSENT_VERSION,
    )


@router.post("/teams/join", response_model=schemas.Membership, status_code=201)
def join(body: schemas.JoinTeam, db: Db, clock: Now, user: Person) -> schemas.Membership:
    team = _team_for_code(db, user, body.code, clock)
    if body.consent_version != teams.CONSENT_VERSION:
        raise ApiError(409, "consent_changed", "What joining means has changed. Read it again.")
    membership = teams.join(db, team, user, clock)
    return _membership(membership, team, db.get(User, team.supervisor_id))


@router.post("/me/teams/{team_id}/agreement", response_model=schemas.Membership)
def renew_agreement(
    team_id: str, body: schemas.TeamAgreement, db: Db, user: Person, clock: Now
) -> schemas.Membership:
    """Accept the current daily and weekly aggregate agreement for an active membership."""
    if body.consent_version != teams.CONSENT_VERSION:
        raise ApiError(409, "consent_changed", "Read the updated team agreement first.")
    membership, team = teams.renew_agreement(db, user, team_id, clock)
    return _membership(membership, team, db.get(User, team.supervisor_id))


@router.get("/me/teams", response_model=list[schemas.Membership])
def my_teams(db: Db, user: Person) -> list[schemas.Membership]:
    return [_membership(*row) for row in teams.memberships(db, user)]


@router.post("/me/teams/{team_id}/levels", response_model=schemas.Membership)
def share_levels(
    team_id: str, body: schemas.ShareLevels, db: Db, clock: Now, user: Person
) -> schemas.Membership:
    """Turns on or off showing one's own named weekly levels to the supervisor."""
    if body.share and body.consent_version != teams.LEVELS_CONSENT_VERSION:
        raise ApiError(409, "consent_changed", "Read what sharing your levels means first.")
    membership = teams.share_levels(db, user, team_id, body.share, clock)
    team = db.get(Team, membership.team_id)
    return _membership(membership, team, db.get(User, team.supervisor_id))


@router.post("/me/teams/{team_id}/leave", status_code=204)
def leave(team_id: str, db: Db, clock: Now, user: Person) -> Response:
    teams.leave(db, user, team_id, clock)
    return Response(status_code=204)


@router.get("/teams/{team_id}/who5/mine", response_model=schemas.Who5Form)
def get_who5(team_id: str, db: Db, user: Person, clock: Now) -> schemas.Who5Form:
    try:
        member = wellbeing.membership(db, user.id, uuid.UUID(team_id))
    except (ValueError, TypeError):
        raise ApiError(404, "not_member", "No such membership.") from None
    return schemas.Who5Form(**wellbeing.form(db, member, _local_today(user, clock)))


@router.put("/teams/{team_id}/who5/mine", response_model=schemas.Who5Form)
def put_who5(team_id: str, body: schemas.Who5Answer, db: Db, user: Person, clock: Now):
    today = _local_today(user, clock)
    try:
        member = wellbeing.membership(db, user.id, uuid.UUID(team_id))
        if body.round_start != wellbeing.round_of(today).start:
            raise ValueError("This collection round has ended. Reload the questionnaire.")
        wellbeing.save(db, member, today, body.answers, body.consent_version)
    except (ValueError, TypeError) as exc:
        raise ApiError(422, "invalid_survey", str(exc)) from None
    return get_who5(team_id, db, user, clock)


@router.delete("/teams/{team_id}/who5/mine", status_code=204)
def delete_who5(team_id: str, db: Db, user: Person, clock: Now):
    try:
        member = wellbeing.membership(db, user.id, uuid.UUID(team_id))
    except (ValueError, TypeError):
        raise ApiError(404, "not_member", "No such membership.") from None
    wellbeing.withdraw(db, member, _local_today(user, clock))


@router.get("/teams/{team_id}/surveys", response_model=schemas.TeamSurveys)
def get_team_surveys(team_id: str, db: Db, user: Supervisor, clock: Now, week: date | None = None):
    from app.harness.tools import HarnessError, team_surveys

    try:
        return team_surveys(
            db, user, team_id, _local_today(user, clock), week.isoformat() if week else None
        )
    except HarnessError as exc:
        raise ApiError(403, "survey_unavailable", str(exc)) from None


@router.get("/teams/{team_id}/actions/{action_id}/followup", response_model=schemas.ActionFollowup)
def get_action_followup(team_id: str, action_id: str, db: Db, user: Supervisor, clock: Now):
    from app.harness.tools import HarnessError, team_action_followup

    try:
        return team_action_followup(db, user, team_id, action_id, _local_today(user, clock))
    except HarnessError as exc:
        raise ApiError(404, "not_found", str(exc)) from None


@router.get("/teams/{team_id}/action-feedback", response_model=list[schemas.ActionFeedbackForm])
def get_action_feedback(team_id: str, db: Db, user: Person, clock: Now):
    from app.db.models import ActionFeedback, ActionObservation
    from app.teams import followup

    try:
        member = wellbeing.membership(db, user.id, uuid.UUID(team_id))
    except (ValueError, TypeError):
        raise ApiError(404, "not_found", "No such membership.") from None
    today = _local_today(user, clock)
    rows = db.scalars(
        select(TeamActionRow).where(
            TeamActionRow.team_id == member.team_id, TeamActionRow.status == "approved"
        )
    )
    out = []
    for action in rows:
        observation = db.get(ActionObservation, action.id)
        if (
            observation is None
            or today <= observation.end
            or member.joined_at.date() > action.starts_on
        ):
            continue
        answer = db.get(ActionFeedback, (action.id, member.id))
        out.append(
            {
                "action_id": str(action.id),
                "title": action.title,
                "observation": {"start": observation.start, "end": observation.end},
                "question": followup.QUESTION,
                "sharing": followup.SHARING,
                "consent_version": followup.CONSENT,
                "answered": answer is not None,
                "rating": answer.rating if answer else None,
            }
        )
    return out


@router.put("/teams/{team_id}/actions/{action_id}/feedback", status_code=204)
def put_action_feedback(
    team_id: str,
    action_id: str,
    body: schemas.ActionFeedbackAnswer,
    db: Db,
    user: Person,
    clock: Now,
):
    from app.teams import followup

    try:
        member = wellbeing.membership(db, user.id, uuid.UUID(team_id))
        action = db.get(TeamActionRow, uuid.UUID(action_id))
        if action is None:
            raise ValueError("No such action.")
        followup.save_feedback(
            db, member, action, _local_today(user, clock), body.rating, body.consent_version
        )
    except (ValueError, TypeError) as exc:
        raise ApiError(422, "invalid_feedback", str(exc)) from None


@router.delete("/teams/{team_id}/actions/{action_id}/feedback", status_code=204)
def delete_action_feedback(team_id: str, action_id: str, db: Db, user: Person):
    from app.db.models import ActionFeedback

    try:
        member = wellbeing.membership(db, user.id, uuid.UUID(team_id))
        action = db.get(TeamActionRow, uuid.UUID(action_id))
        if action is None or action.team_id != member.team_id:
            raise ValueError("No such action.")
    except (ValueError, TypeError):
        raise ApiError(404, "not_found", "No such action.") from None
    answer = db.get(ActionFeedback, (action.id, member.id))
    if answer:
        db.delete(answer)


@router.get(
    "/teams/{team_id}/assistant-alert-sharing", response_model=schemas.AssistantAlertSharing
)
def get_assistant_alert_sharing(team_id: str, db: Db, user: Person):
    from app.teams import assistant_alerts

    try:
        member = wellbeing.membership(db, user.id, uuid.UUID(team_id))
    except (ValueError, TypeError):
        raise ApiError(404, "not_found", "No such membership.") from None
    return assistant_alerts.setting(db, member)


@router.put(
    "/teams/{team_id}/assistant-alert-sharing", response_model=schemas.AssistantAlertSharing
)
def put_assistant_alert_sharing(
    team_id: str, body: schemas.AssistantAlertSharingIn, db: Db, user: Person
):
    from app.teams import assistant_alerts

    try:
        member = wellbeing.membership(db, user.id, uuid.UUID(team_id))
        assistant_alerts.set_sharing(db, member, body.enabled, body.consent_version)
    except (ValueError, TypeError) as exc:
        raise ApiError(422, "invalid_consent", str(exc)) from None
    return assistant_alerts.setting(db, member)
