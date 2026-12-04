"""Check-in alerts over HTTP (docs/escalation.md, app/teams/checkin.py).

- The person: turns check-in alerts on or off per team, sees their own alerts with the evidence
  behind them, and can stop one while it waits.
- HR: sees the alerts sent to them (who, which team, when; never why), opens and marks them.
  Someone else's alert answers like one that does not exist. Since checkin-v4 a supervisor
  receives none and sees none (Dr. Romani's review, 2026-12-03).
- The supervisor: names the team's HR contact.
- The supervisor or HR: removes someone who left, by email, with the same reply whether or not
  the address was a member (docs/teams.md, "Someone who left").

Everything here is code; no model is involved.
"""

import logging
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select

from app import email as mail
from app.api import schemas
from app.api.auth import Db, Now, approved_user
from app.api.errors import ApiError
from app.api.teams import Supervisor, _membership
from app.auth.accounts import LoginThrottle
from app.config import settings
from app.db.models import CheckinAlert, Team, User
from app.email import Mailer
from app.reminders.loop import _NoMail
from app.teams import checkin, hr
from app.teams import memberships as teams

router = APIRouter(tags=["checkins"])
Person = Annotated[User, Depends(approved_user)]
log = logging.getLogger(__name__)
# Every removal request counts, found or not, so addresses cannot be tried one after another.
removal_throttle = LoginThrottle(max_failures=10, window=timedelta(days=1))


def get_mailer() -> Mailer:
    """The configured mailer; FastAPI dependency so tests can catch what would be sent. Without
    one, sending fails with a clear error while linking an existing HR account still works."""
    try:
        return mail.mailer_from_settings(settings)
    except mail.MailError as error:
        return _NoMail(str(error))


def _evidence(record: dict) -> schemas.CheckinEvidence:
    stats = record["stats"]
    usual, recent = record["windows"]
    return schemas.CheckinEvidence(
        id=record["id"],
        metric=record["metrics"][0],
        direction=stats["direction"],
        rule=stats.get("rule"),
        # checkin-v4 measures from the person's median; alerts stored under v1-v3 kept a range
        usual_low=stats.get("usual_low"),
        usual_high=stats.get("usual_high"),
        usual_median=stats.get("usual_median"),
        threshold=stats.get("threshold"),
        days_together=stats.get("days_together"),
        margin=stats["margin"],
        days_far=stats["days_far"],
        days_worn=stats["days_worn"],
        recent_mean=stats["recent_mean"],
        usual=schemas.Window(**usual),
        recent=schemas.Window(**recent),
    )


def _own(db, alert: CheckinAlert, team: Team) -> schemas.OwnCheckin:
    return schemas.OwnCheckin(
        id=str(alert.id),
        team_id=str(team.id),
        team=team.name,
        status=alert.status,
        raised_at=alert.raised_at,
        send_after=alert.send_after,
        sent_at=alert.sent_at,
        withdrawn_at=alert.withdrawn_at,
        recipients=checkin.RECIPIENTS,
        evidence=[_evidence(record) for record in alert.evidence],
    )


def _received(item: checkin.Received) -> schemas.ReceivedCheckin:
    def mark(m: checkin.Mark) -> schemas.CheckinMark:
        return schemas.CheckinMark(role=m.role, outcome=m.outcome, marked_at=m.marked_at)

    return schemas.ReceivedCheckin(
        id=str(item.id),
        person=item.person,
        team=item.team,
        sent_at=item.sent_at,
        mine=mark(item.mine),
        others=[mark(m) for m in item.others],
        note=item.note,
    )


# The person


@router.post("/me/teams/{team_id}/checkin", response_model=schemas.Membership)
def share_checkin(
    team_id: str, body: schemas.ShareCheckin, db: Db, clock: Now, user: Person
) -> schemas.Membership:
    """Turns check-in alerts on or off for one team; off withdraws any alert still waiting."""
    if body.share and body.consent_version != checkin.CONSENT_VERSION:
        raise ApiError(409, "consent_changed", "Read what check-in alerts mean first.")
    membership, team = teams.own_membership(db, user, team_id)
    checkin.set_consent(db, membership, team, body.share, clock)
    return _membership(membership, team, db.get(User, team.supervisor_id))


@router.get("/me/checkins", response_model=list[schemas.OwnCheckin])
def my_checkins(db: Db, user: Person) -> list[schemas.OwnCheckin]:
    return [_own(db, alert, team) for alert, team in checkin.own_alerts(db, user)]


@router.post("/me/checkins/{alert_id}/send", response_model=schemas.OwnCheckin)
def send_now(
    alert_id: str,
    db: Db,
    clock: Now,
    user: Person,
    mailer: Annotated[Mailer, Depends(get_mailer)],
) -> schemas.OwnCheckin:
    """The person sends their own waiting alert now, before the hour is up."""
    alert = checkin.send_now(db, user, alert_id, clock, mailer, settings.app_url)
    return _own(db, alert, db.get(Team, alert.team_id))


@router.post("/me/checkins/{alert_id}/stop", response_model=schemas.OwnCheckin)
def stop(alert_id: str, db: Db, clock: Now, user: Person) -> schemas.OwnCheckin:
    """The person stops this alert. Check-in alerts stay on; the switch turns them off."""
    alert = checkin.stop(db, user, alert_id, clock)
    return _own(db, alert, db.get(Team, alert.team_id))


# HR


@router.get("/checkins", response_model=list[schemas.ReceivedCheckin])
def received(db: Db, user: Person) -> list[schemas.ReceivedCheckin]:
    return [_received(item) for item in checkin.received(db, user)]


@router.post("/checkins/{alert_id}/open", response_model=schemas.ReceivedCheckin)
def open_checkin(alert_id: str, db: Db, clock: Now, user: Person) -> schemas.ReceivedCheckin:
    return _received(checkin.open_alert(db, user, alert_id, clock))


@router.post("/checkins/{alert_id}/mark", response_model=schemas.ReceivedCheckin)
def mark_checkin(
    alert_id: str, body: schemas.MarkCheckin, db: Db, clock: Now, user: Person
) -> schemas.ReceivedCheckin:
    return _received(checkin.mark_alert(db, user, alert_id, body.outcome, body.note, clock))


# The supervisor


@router.put("/teams/{team_id}/hr", response_model=schemas.TeamHr)
def set_hr(
    team_id: str,
    body: schemas.TeamHr,
    db: Db,
    clock: Now,
    user: Supervisor,
    mailer: Annotated[Mailer, Depends(get_mailer)],
) -> schemas.TeamHr:
    """Names the team's HR contact. An existing HR account is linked at once; an address
    without an account is emailed an invitation to sign up as this team's HR; none removes it."""
    team = teams.supervised_team(db, user, team_id)
    email, invited = hr.set_contact(db, team, user, body.email, clock, mailer, settings.app_url)
    return schemas.TeamHr(email=email, invited=invited)


# The supervisor or HR: someone who left


@router.get("/hr/teams", response_model=list[schemas.HrTeam])
def hr_teams(db: Db, user: Person) -> list[schemas.HrTeam]:
    """The teams whose HR contact this user is, by name, for removing someone who left."""
    rows = db.scalars(select(Team).where(Team.hr_id == user.id).order_by(Team.name))
    return [schemas.HrTeam(id=str(team.id), name=team.name) for team in rows]


@router.post("/teams/{team_id}/removals", response_model=schemas.RemovalReply, status_code=202)
def remove_member(
    team_id: str,
    body: schemas.RemoveMember,
    db: Db,
    clock: Now,
    user: Person,
    mailer: Annotated[Mailer, Depends(get_mailer)],
) -> schemas.RemovalReply:
    """Ends the membership of someone who left. The reply is the same whether or not the address
    was a member, and so is its status; only the person removed is emailed."""
    team, role = teams.removable_team(db, user, team_id)
    key = f"{user.id}:{team.id}"
    removal_throttle.check(key, clock)
    removal_throttle.failed(key, clock)  # counts every request
    person = teams.remove(db, team, user, role, body.email, clock)
    if person is not None:
        db.commit()  # removed even if the email cannot go out
        try:
            mailer.send(teams.removed_email(team, role, person.email, settings.app_url))
        except Exception:  # noqa: BLE001 - a failure must not answer differently
            log.warning("removal email not sent", exc_info=False)
    return schemas.RemovalReply(message=teams.REMOVAL_REPLY.format(team=team.name))
