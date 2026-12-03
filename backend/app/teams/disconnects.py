"""Tell a supervisor when members' Fitbit data stops reaching Patterns, without saying who.

A member counts as disconnected once STALE has passed since their last successful Google Health
sync (or since they joined, if they never synced): an expired or revoked Google sign-in, or a phone
that stopped opening the app, look the same from here. Each member is counted once per stretch
without data: the stretch ends when they sync again. The supervisor gets one inbox message and one
email a day at most, with how many members and never which ones.
"""

import html
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import DemoAccount, Notification, SyncRun, Team, TeamMembership, User
from app.email import Email, Mailer, MailError
from app.reminders import store

logger = logging.getLogger(__name__)

STALE = timedelta(days=3)
SOURCE = "google_health"
LINK = "/settings"
KIND = "team_sync"


@dataclass(frozen=True)
class Disconnected:
    new: int  # members counted for the first time in this stretch
    total: int  # every member without data for STALE, the new ones included


def _aware(moment: datetime) -> datetime:
    # SQLite hands timestamps back without their zone; they were stored in UTC.
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _since(db: Session, member: TeamMembership) -> datetime:
    """When this member's data was last known to be flowing: their last successful sync, or
    when they joined if that is later (someone who just joined has not had time to sync)."""
    last = db.scalar(
        select(func.max(SyncRun.finished_at)).where(
            SyncRun.user_id == member.user_id,
            SyncRun.source == SOURCE,
            SyncRun.status == "succeeded",
        )
    )
    joined = _aware(member.joined_at)
    return max(_aware(last), joined) if last is not None else joined


def check(db: Session, team: Team, now: datetime) -> tuple[Disconnected, list[TeamMembership]]:
    """How many current members have gone STALE without data, and which are new this stretch.
    Made-up demo members are left out: they cannot sign in, so they never sync."""
    demo = select(DemoAccount.user_id)
    members = db.scalars(
        select(TeamMembership).where(
            TeamMembership.team_id == team.id,
            TeamMembership.left_at.is_(None),
            TeamMembership.user_id != team.supervisor_id,
            TeamMembership.user_id.not_in(demo),
        )
    ).all()
    total, new = 0, []
    for member in members:
        since = _since(db, member)
        if now - since < STALE:
            continue
        total += 1
        reported = member.disconnect_reported_at
        if reported is None or _aware(reported) < since:
            new.append(member)
    return Disconnected(new=len(new), total=total), new


def _words(team: Team, found: Disconnected) -> tuple[str, str]:
    days = STALE.days
    who = "1 member" if found.total == 1 else f"{found.total} members"
    title = f"{team.name}: {who} not syncing"[:80]
    body = (
        f"{who} of {team.name} {'has' if found.total == 1 else 'have'} not synced their Fitbit "
        f"data for {days} days or more. Their data does not count in the team's figures until "
        "they reconnect. Patterns does not say who: you could remind the whole team to open the "
        "app and check Google Health in Settings."
    )
    return title, body


def compose(team: Team, found: Disconnected, to: str, app_url: str) -> Email:
    title, body = _words(team, found)
    page = (
        '<div style="font-family:-apple-system,Segoe UI,sans-serif;color:#1F1915;'
        'max-width:480px;line-height:1.5">'
        f'<p style="font-size:17px;margin:0 0 8px"><strong>{html.escape(title)}</strong></p>'
        f'<p style="font-size:15px;margin:0 0 16px">{html.escape(body)}</p>'
        f'<p style="font-size:13px;color:#6E645B;margin:0">'
        f'<a href="{html.escape(app_url.rstrip("/"))}" style="color:#CC4620">Open Patterns</a>'
        "</p></div>"
    )
    return Email(to=to, subject=title, text=f"{body}\n\n{app_url}\n", html=page)


def notify(db: Session, team: Team, now: datetime, mailer: Mailer, app_url: str) -> int:
    """Once a day, from the team alert pass: tell the supervisor if anyone new went quiet.
    Returns how many members were newly counted."""
    found, new = check(db, team, now)
    if not new:
        return 0
    supervisor = db.get(User, team.supervisor_id)
    if supervisor is None:
        return 0
    for member in new:
        member.disconnect_reported_at = now
    title, body = _words(team, found)
    db.add(
        Notification(
            user_id=supervisor.id,
            kind=KIND,
            title=title,
            body=body[:400],
            link=LINK,
            created_at=now,
        )
    )
    if team.email_disconnects and store.notification_settings(db, supervisor.id).email:
        try:
            mailer.send(compose(team, found, team.report_email or supervisor.email, app_url))
        except MailError as error:
            logger.warning("A disconnection email failed: %s", str(error)[:200])
    db.flush()
    return found.new
