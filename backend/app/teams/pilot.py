"""The team product's pilot report: counts only, computed where the data lives.

Run inside the deployed `api` service, which reaches the database:
`railway ssh -s api -- python -m app.teams.pilot --since 2026-11-17 --until 2026-12-04`.

It reads and never writes. The pilot is every team that is not a demo or research team
(`DemoTeam`), and the people in it apart from made-up accounts (`DemoAccount`). It prints totals,
shares and spreads of counts or hours: no name, email, id, invite code, note, memo, alert text or
health value, and no row per person. `app.pilot_report` is the retired chat's report, kept with it.

Four parts, as asked of a pilot: the weekly reports (made, withheld, emailed, briefed, and the
Monday job), the check-in alerts to HR (raised, sent, withdrawn, opened and marked, and how long
HR took to open one), the consents of the people in a team now (the team agreement, sharing
levels, check-in alerts on the current version or paused on an older one, the one-night message,
the weekly WHO-5), and the syncs (Google connections, sync runs and how recently each member's
data last arrived). Teams, memberships and assistant (MCP) calls give the denominators.
"""

import argparse
import json
import sys
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    CalendarConnection,
    CheckinAlert,
    CheckinMark,
    DemoAccount,
    DemoTeam,
    GoogleConnection,
    HarnessCall,
    SyncRun,
    Team,
    TeamMembership,
    TeamReport,
    UnusualNightSetting,
    WeeklyRun,
    WellbeingResponse,
)
from app.db.session import session_scope
from app.teams import checkin, memberships, wellbeing
from app.teams.reports import SOURCE

FLOOR = 5  # team figures need at least this many people (app.analysis.team.MIN_MEMBERS)
RECENT_DAYS = 2  # a member whose data arrived within this many days counts as syncing


def _aware(moment: datetime | None) -> datetime | None:
    if moment is None:
        return None
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _spread(values: list[float], digits: int = 1) -> dict:
    """Count, median, 90th percentile and maximum; None for each when there are none."""
    values = sorted(values)
    if not values:
        return {"n": 0, "median": None, "p90": None, "max": None}
    at = min(len(values) - 1, round(0.9 * (len(values) - 1)))
    return {
        "n": len(values),
        "median": round(median(values), digits),
        "p90": round(values[at], digits),
        "max": round(values[-1], digits),
    }


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 3) if whole else None


def report(db: Session, since: date, until: date, now: datetime) -> dict:
    """The pilot's counts for [since, until], both days included (UTC), and its state at `now`."""
    start = datetime.combine(since, time.min, UTC)
    end = datetime.combine(until + timedelta(days=1), time.min, UTC)

    def within(moment: datetime | None) -> bool:
        return moment is not None and start <= _aware(moment) < end

    demo_teams = set(db.scalars(select(DemoTeam.team_id)))
    made_up = set(db.scalars(select(DemoAccount.user_id)))
    teams = [t for t in db.scalars(select(Team)) if t.id not in demo_teams]
    team_ids = {t.id for t in teams}
    rows = (
        [
            m
            for m in db.scalars(select(TeamMembership).where(TeamMembership.team_id.in_(team_ids)))
            if m.user_id not in made_up
        ]
        if team_ids
        else []
    )
    current = [m for m in rows if m.left_at is None]
    members = {m.user_id for m in current}
    size = Counter(m.team_id for m in current)
    supervisors = {t.supervisor_id for t in teams}

    out: dict = {
        "window": {"since": since.isoformat(), "until": until.isoformat()},
        "as_of": now.date().isoformat(),
        "scope": {
            "pilot_teams": len(teams),
            "demo_or_research_teams_left_out": len(demo_teams),
        },
    }
    out["teams"] = {
        "count": len(teams),
        "members_now": _spread([size.get(t.id, 0) for t in teams], 0),
        "at_or_above_the_floor_of_5": sum(size.get(t.id, 0) >= FLOOR for t in teams),
        "with_an_hr_contact": sum(t.hr_id is not None for t in teams),
        "email_switches_on": {
            "weekly_report": sum(t.email_report for t in teams),
            "alerts": sum(t.email_alerts for t in teams),
            "disconnects": sum(t.email_disconnects for t in teams),
        },
    }
    out["people"] = {
        "supervisors": len(supervisors),
        "hr_contacts": len({t.hr_id for t in teams if t.hr_id is not None}),
        "members_now": len(members),
        "memberships_now": len(current),
        "joined_in_window": sum(within(m.joined_at) for m in rows),
        "left_in_window": sum(within(m.left_at) for m in rows),
        "left_in_window_by": dict(
            Counter(m.removed_by_role or "themselves" for m in rows if within(m.left_at))
        ),
    }

    # Consents: what each current membership has agreed to, and on which version.
    one_night = set(
        db.scalars(select(UnusualNightSetting.user_id).where(UnusualNightSetting.enabled))
    )
    who5 = (
        [
            r
            for r in db.scalars(
                select(WellbeingResponse).where(
                    WellbeingResponse.membership_id.in_({m.id for m in rows})
                )
            )
            if since <= r.completed_on <= until
        ]
        if rows
        else []
    )
    out["consents"] = {
        "memberships_now": len(current),
        "team_agreement": {
            "current_version": memberships.CONSENT_VERSION,
            "on_current": sum(m.consent_version == memberships.CONSENT_VERSION for m in current),
            "on_older": sum(m.consent_version != memberships.CONSENT_VERSION for m in current),
        },
        "sharing_levels": {
            "current_version": memberships.LEVELS_CONSENT_VERSION,
            "on_current": sum(
                m.share_levels and m.levels_consent_version == memberships.LEVELS_CONSENT_VERSION
                for m in current
            ),
            "on_older_version": sum(
                m.share_levels and m.levels_consent_version != memberships.LEVELS_CONSENT_VERSION
                for m in current
            ),
            "off": sum(not m.share_levels for m in current),
        },
        "checkin_alerts": {
            "current_version": checkin.CONSENT_VERSION,
            "on_current": sum(
                m.checkin_alerts and m.checkin_consent_version == checkin.CONSENT_VERSION
                for m in current
            ),
            "paused_on_an_older_version": sum(
                m.checkin_alerts and m.checkin_consent_version != checkin.CONSENT_VERSION
                for m in current
            ),
            "off": sum(not m.checkin_alerts for m in current),
        },
        "one_night_message_on": len(members & one_night),
        "who5_in_window": {
            "consent_version": wellbeing.CONSENT,
            "responses": len(who5),
            "memberships_answering": len({r.membership_id for r in who5}),
        },
    }

    # Weekly reports, by the week they cover, and the Monday job's runs.
    reports = (
        [
            r
            for r in db.scalars(select(TeamReport).where(TeamReport.team_id.in_(team_ids)))
            if since <= r.week_start <= until
        ]
        if team_ids
        else []
    )
    weeks: dict[date, Counter] = {}
    for r in reports:
        count = weeks.setdefault(r.week_start, Counter())
        count["made"] += 1
        count[r.status] += 1
        count["emailed"] += r.emailed_at is not None
        count["briefed"] += bool((r.body or {}).get("briefing"))  # as monitoring counts
    total = sum(weeks.values(), Counter())
    runs = [r for r in db.scalars(select(WeeklyRun)) if within(r.started_at)]
    scheduled = [r for r in runs if r.scheduled]
    out["weekly_reports"] = {
        "by_week": [
            {"week_start": w.isoformat(), **{k: c.get(k, 0) for k in _REPORT_KEYS}}
            for w, c in sorted(weeks.items())
        ],
        "total": {k: total.get(k, 0) for k in _REPORT_KEYS},
        "ready_briefed_share": _rate(total.get("briefed", 0), total.get("ready", 0)),
        "ready_emailed_share": _rate(
            sum(r.emailed_at is not None for r in reports if r.status == "ready"),
            total.get("ready", 0),
        ),
        "monday_job": {
            "scheduled_runs": len(scheduled),
            "by_status": dict(Counter(r.status for r in scheduled)),
            "email_failures": sum(r.email_failures for r in scheduled),
            "other_runs": len(runs) - len(scheduled),
        },
    }

    # Check-in alerts to HR, raised in the window.
    alerts = (
        [
            a
            for a in db.scalars(select(CheckinAlert).where(CheckinAlert.team_id.in_(team_ids)))
            if within(a.raised_at) and a.user_id not in made_up
        ]
        if team_ids
        else []
    )
    marks = (
        list(
            db.scalars(select(CheckinMark).where(CheckinMark.alert_id.in_({a.id for a in alerts})))
        )
        if alerts
        else []
    )
    sent_at = {a.id: _aware(a.sent_at) for a in alerts}
    opened = [m for m in marks if m.opened_at is not None]
    out["checkins"] = {
        "raised": len(alerts),
        "by_rule": dict(Counter(a.rule for a in alerts)),
        "by_status_now": dict(Counter(a.status for a in alerts)),
        "sent": sum(a.sent_at is not None for a in alerts),
        "withdrawn": sum(a.withdrawn_at is not None for a in alerts),
        "reminded": sum(a.reminded_at is not None for a in alerts),
        "recipients": dict(Counter(m.role for m in marks)),
        "alerts_opened": len({m.alert_id for m in opened}),
        "alerts_marked": len({m.alert_id for m in marks if m.outcome}),
        "outcomes": dict(Counter(m.outcome for m in marks if m.outcome)),
        "hours_from_sent_to_first_open": _spread(
            [
                (min(_aware(m.opened_at) for m in opened if m.alert_id == a) - sent_at[a])
                / timedelta(hours=1)
                for a in {m.alert_id for m in opened}
                if sent_at.get(a) is not None
            ]
        ),
    }

    # Syncs: the members' Google connections and how recently their data arrived.
    connections = (
        list(db.scalars(select(GoogleConnection).where(GoogleConnection.user_id.in_(members))))
        if members
        else []
    )
    calendars = (
        list(db.scalars(select(CalendarConnection).where(CalendarConnection.user_id.in_(members))))
        if members
        else []
    )
    synced = (
        [
            r
            for r in db.scalars(select(SyncRun).where(SyncRun.user_id.in_(members)))
            if within(r.started_at)
        ]
        if members
        else []
    )
    last_ok: dict = {}
    for r in synced:
        if r.source == SOURCE and r.status == "succeeded" and r.finished_at is not None:
            moment = _aware(r.finished_at)
            last_ok[r.user_id] = max(moment, last_ok.get(r.user_id, moment))
    out["syncs"] = {
        "members_now": len(members),
        "google_health": dict(Counter(c.status for c in connections)),
        "members_never_connected": len(members) - len(connections),
        "google_calendar": dict(Counter(c.status for c in calendars)),
        "runs_in_window": {
            "count": len(synced),
            "by_source_and_status": dict(Counter(f"{r.source}:{r.status}" for r in synced)),
            "health_success_share": _rate(
                sum(r.source == SOURCE and r.status == "succeeded" for r in synced),
                sum(r.source == SOURCE for r in synced),
            ),
        },
        "members_synced_within_2_days": sum(
            (now - moment) <= timedelta(days=RECENT_DAYS) for moment in last_ok.values()
        ),
        "days_since_last_health_sync": _spread(
            [(now - moment) / timedelta(days=1) for moment in last_ok.values()]
        ),
    }

    calls = (
        [
            c
            for c in db.scalars(select(HarnessCall).where(HarnessCall.user_id.in_(supervisors)))
            if within(c.at)
        ]
        if supervisors
        else []
    )
    out["assistants"] = {
        "supervisors_calling": len({c.user_id for c in calls}),
        "calls": len(calls),
        "ok": sum(c.ok for c in calls),
        "refused": sum(bool(c.refused) for c in calls),
        "failed": sum(not c.ok and not c.refused for c in calls),
    }
    return out


_REPORT_KEYS = ("made", "ready", "withheld", "briefed", "emailed")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="The team pilot's counts; prints JSON only.")
    parser.add_argument("--since", type=date.fromisoformat, required=True)
    parser.add_argument("--until", type=date.fromisoformat, default=None, help="included")
    args = parser.parse_args(argv)
    now = datetime.now(UTC)
    until = args.until or now.date()
    if until < args.since:
        parser.error("--until is before --since")
    with session_scope() as db:
        result = report(db, args.since, until, now)
        db.rollback()  # it only reads; nothing is ever written
    json.dump(result, sys.stdout, indent=2)
    sys.stdout.write("\n")


if __name__ == "__main__":
    main()
