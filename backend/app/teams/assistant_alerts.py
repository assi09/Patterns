"""Retired supervisor-alert sharing. Stored choices never grant access under checkin-v4."""

from sqlalchemy.orm import Session

from app.db.models import SupervisorAlertSharing, Team, TeamMembership, User

CONSENT = "supervisor-assistant-v1"  # Historical records only.
WORDING = (
    "Individual check-in alerts go to the employee and HR only. "
    "Supervisor assistant sharing is no longer available, including for historical alerts."
)


def setting(db: Session, member: TeamMembership) -> dict:
    return {"enabled": False, "consent_version": CONSENT, "wording": WORDING}


def set_sharing(db: Session, member: TeamMembership, enabled: bool, consent: str | None) -> None:
    if enabled:
        raise ValueError("Supervisor assistant alert sharing is no longer available.")
    row = db.get(SupervisorAlertSharing, member.id)
    if row:
        db.delete(row)
    db.flush()


def received(db: Session, user: User, team: Team) -> list[dict]:
    """Kept for internal older callers; historical consent cannot reopen access."""
    return []
