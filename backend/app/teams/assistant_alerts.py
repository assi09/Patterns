"""Supervisor assistant access to check-in alerts: unused since checkin-v4, when a supervisor
stopped receiving alerts (Dr. Romani, 2026-12-03). The setting is kept so stored choices still
read back."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    CheckinAlert,
    CheckinMark,
    SupervisorAlertSharing,
    Team,
    TeamMembership,
    User,
)
from app.teams import checkin

CONSENT = "supervisor-assistant-v1"
WORDING = (
    "Optional: allow your supervisor's connected assistants (such as Codex or Claude) to read "
    "check-in alerts already sent to your supervisor, including your email address, when "
    "sent and follow-up status. No readings, metrics, reasons or private notes are shared. "
    "This includes previously sent alerts. HR's assistant has no access. You can turn this off."
)


def setting(db: Session, member: TeamMembership) -> dict:
    row = db.get(SupervisorAlertSharing, member.id)
    return {
        "enabled": row is not None and row.consent_version == CONSENT,
        "consent_version": CONSENT,
        "wording": WORDING,
    }


def set_sharing(db: Session, member: TeamMembership, enabled: bool, consent: str | None) -> None:
    row = db.get(SupervisorAlertSharing, member.id)
    if not enabled:
        if row:
            db.delete(row)
    elif consent != CONSENT:
        raise ValueError("Agree to the assistant sharing wording first.")
    elif row is None:
        db.add(SupervisorAlertSharing(membership_id=member.id, consent_version=CONSENT))
    else:
        row.consent_version = CONSENT
    db.flush()


def received(db: Session, user: User, team: Team) -> list[dict]:
    rows = db.execute(
        select(CheckinAlert, CheckinMark, TeamMembership)
        .join(CheckinMark, CheckinMark.alert_id == CheckinAlert.id)
        .join(
            TeamMembership,
            (TeamMembership.user_id == CheckinAlert.user_id)
            & (TeamMembership.team_id == CheckinAlert.team_id),
        )
        .join(SupervisorAlertSharing, SupervisorAlertSharing.membership_id == TeamMembership.id)
        .where(
            CheckinAlert.team_id == team.id,
            CheckinAlert.status == "sent",
            CheckinMark.user_id == user.id,
            CheckinMark.role == "supervisor",
            TeamMembership.left_at.is_(None),
            SupervisorAlertSharing.consent_version == CONSENT,
        )
        .order_by(CheckinAlert.sent_at.desc())
    )
    return [
        {
            "id": str(alert.id),
            "email_address": db.get(User, alert.user_id).email,
            "sent_at": alert.sent_at.isoformat(),
            "follow_up_status": mark.outcome,
            "marked_at": mark.marked_at.isoformat() if mark.marked_at else None,
        }
        for alert, mark, member in rows
        if checkin.holds_role(db, mark, team)
    ]
