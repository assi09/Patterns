"""Teams of real research participants, for presenting the team product on real data.

The people come from two public research datasets, LifeSnaps (Yfantidou et al., Scientific Data
2022) and PMData (Thambawita et al., MMSys 2020), both CC BY 4.0. They were never coworkers: the
teams are formed by us, as in the evaluation (`eval/varied_teams.py`). Their days come in a bundle
made on the machine that holds the datasets (`eval/demo_research_bundle.py`), with every date
moved forward by the same whole number of weeks per dataset, so weekdays stay right and the data
end yesterday. Values are never changed and missing readings stay missing.

A team made here is recorded like a demo team (`DemoTeam`, `DemoAccount`), so
`python -m app.teams demo-team --remove` deletes exactly what was made. Its name says it holds
research data, its member accounts are @example.com addresses with a password nobody is told,
and it is visible only to its supervisor and its HR contact, as any team is.
"""

import gzip
import json
import secrets
from dataclasses import dataclass
from datetime import UTC, date, datetime, time
from pathlib import Path

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.passwords import hash_password
from app.db.daily import save_daily
from app.db.models import DemoAccount, DemoTeam, Team, TeamMembership, User
from app.teams import checkin, memberships
from app.teams.demo import DOMAIN, DemoTeamError
from app.teams.reports import SOURCE

LABEL = "research data"  # every such team's name says so
BUNDLE_VERSION = 1


@dataclass(frozen=True)
class ResearchMember:
    first: date  # their first day, moved forward
    frame: pd.DataFrame  # one row per day, metric columns, values as recorded


@dataclass(frozen=True)
class ResearchTeam:
    name: str
    prefix: str
    dataset: str
    members: list[ResearchMember]


def read_bundle(path: Path, today: date) -> list[ResearchTeam]:
    """The teams in a bundle. Refuses a bundle with a day from today on: data end yesterday."""
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        raw = json.load(handle)
    if raw.get("version") != BUNDLE_VERSION:
        raise DemoTeamError(f"This bundle is not version {BUNDLE_VERSION}: make it again.")
    teams = []
    for team in raw["teams"]:
        members = []
        for person in team["members"]:
            first = date.fromisoformat(person["first"])
            days = pd.date_range(first, periods=person["days"], freq="D")
            frame = pd.DataFrame(person["values"], index=days, dtype=float)
            if frame.empty:
                raise DemoTeamError(f"{team['name']}: a member has no days.")
            if frame.index[-1].date() >= today:
                raise DemoTeamError(f"{team['name']}: a member has a day from today on.")
            members.append(ResearchMember(first, frame))
        teams.append(ResearchTeam(team["name"], team["prefix"], team["dataset"], members))
    return teams


def _emails(team: ResearchTeam) -> list[str]:
    return [f"{team.prefix}-{i + 1}@{DOMAIN}" for i in range(len(team.members))]


def _check(db: Session, supervisor: User, hr: User | None, team: ResearchTeam) -> None:
    if LABEL not in team.name.lower():
        raise DemoTeamError(f"A research team's name must say it holds {LABEL}.")
    if not team.prefix.startswith("demo"):
        raise DemoTeamError("Its members' emails must start with 'demo'.")
    if hr is not None and (hr.role != "hr" or hr.status != "approved"):
        raise DemoTeamError("The HR contact must be an approved HR account.")
    if db.scalar(select(Team).where(Team.supervisor_id == supervisor.id, Team.name == team.name)):
        raise DemoTeamError(f"{supervisor.email} already has a team named {team.name!r}.")
    if db.scalar(select(User).where(User.email.in_(_emails(team)))):
        raise DemoTeamError(f"Accounts starting {team.prefix!r} already exist.")


def create_research_team(
    db: Session, supervisor: User, hr: User | None, team: ResearchTeam, now: datetime
) -> Team:
    """A new team of `team`'s people under `supervisor`, with `hr` as its HR contact.

    Each member joins on their first day, so past weeks have a roster; the first half share their
    weekly levels, and everyone has check-in alerts on under the current wording, so the alert
    rules run for them as for anyone who agreed."""
    _check(db, supervisor, hr, team)
    joined = [datetime.combine(m.first, time(), tzinfo=UTC) for m in team.members]
    made = memberships.create_team(db, supervisor, team.name, None, min(joined))
    made.hr_id = hr.id if hr is not None else None
    db.add(DemoTeam(team_id=made.id, created_at=now))
    db.flush()
    for i, (email, member) in enumerate(zip(_emails(team), team.members, strict=True)):
        # A random password nobody is told: these accounts exist only to hold data.
        person = User(
            email=email,
            password_hash=hash_password(secrets.token_urlsafe(32)),
            status="approved",
            created_at=joined[i],
        )
        db.add(person)
        db.flush()
        db.add(DemoAccount(user_id=person.id, team_id=made.id))
        save_daily(db, person.id, SOURCE, member.frame)
        membership = memberships.join(db, made, person, joined[i])
        if i < len(team.members) // 2:
            memberships.share_levels(db, person, str(made.id), True, joined[i])
        checkin.set_consent(db, membership, made, True, joined[i])
    db.flush()
    _as_synced(db, made, now)
    return made


def _as_synced(db: Session, team: Team, now: datetime) -> None:
    """What a member's health sync triggers for alerts to HR (`app/api/google.py`): these
    accounts never sync, so the check-in rules run here, after their days are stored, with the
    same consent, wait and recipients as anyone's."""
    members = db.scalars(
        select(TeamMembership.user_id).where(
            TeamMembership.team_id == team.id, TeamMembership.left_at.is_(None)
        )
    )
    for user_id in list(members):
        checkin.after_sync(db, user_id, now)
    db.flush()


def refresh_research_team(db: Session, supervisor: User, team: ResearchTeam, now: datetime) -> Team:
    """Replaces the stored days of an existing research team's members with the bundle's, which
    end a day later each day the bundle is made again. Matches members by their email."""
    made = db.scalar(
        select(Team).where(Team.supervisor_id == supervisor.id, Team.name == team.name)
    )
    if made is None or db.get(DemoTeam, made.id) is None:
        raise DemoTeamError(f"No research team named {team.name!r} to refresh.")
    accounts = set(db.scalars(select(DemoAccount.user_id).where(DemoAccount.team_id == made.id)))
    for email, member in zip(_emails(team), team.members, strict=True):
        person = db.scalar(select(User).where(User.email == email))
        if person is None or person.id not in accounts:
            raise DemoTeamError(f"{team.name}: {email} is not one of this team's accounts.")
        active = db.scalar(
            select(TeamMembership).where(
                TeamMembership.team_id == made.id,
                TeamMembership.user_id == person.id,
                TeamMembership.left_at.is_(None),
            )
        )
        if active is None:
            raise DemoTeamError(f"{team.name}: {email} is no longer a member.")
        save_daily(db, person.id, SOURCE, member.frame)
    db.flush()
    _as_synced(db, made, now)
    return made
