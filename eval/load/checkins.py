"""Check-in alerts for the load test (eval/load/targets_2026-12-01.md), on the disposable database.

    PYTHONPATH=backend python eval/load/checkins.py due <db url> <out.json> [start_s spread_s]
    PYTHONPATH=backend python eval/load/checkins.py waiting <db url> <out.json> <count>
    PYTHONPATH=backend python eval/load/checkins.py verify <db url> <alerts.json>

- `due`: one waiting alert for every consenting member of teams A and C, due one after another
  from `start_s` seconds from now over `spread_s` seconds, for the minute pass to send during
  LOAD-03.
- `waiting`: `count` alerts for team A's first members, due in an hour, for LOAD-04's "send now"
  bursts.
- `verify`: each alert was delivered once. That means one "sent" in its log, one mark per
  recipient, and one recipient inbox message per alert. Email duplicates cannot be counted here:
  the outbox names each file after its subject, so a repeat overwrites the first.
"""

import json
import sys
import uuid
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.db.models import (
    CheckinAlert,
    CheckinEvent,
    CheckinMark,
    Notification,
    Team,
    User,
)
from app.teams import checkin
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

LOAD_TEAMS = ("Load A (synthetic)", "Load C (synthetic)")


def _members(db: Session, names) -> list[tuple[Team, object]]:
    out = []
    for name in names:
        team = db.scalar(select(Team).where(Team.name == name))
        out += [(team, m) for m in checkin._consenting(db, team_id=team.id)]
    return out


def _alert(
    db: Session, team: Team, user_id, send_after: datetime, now: datetime
) -> CheckinAlert:
    alert = CheckinAlert(
        team_id=team.id,
        user_id=user_id,
        rule=checkin.RULE,
        last_day=now.date() - timedelta(days=1),
        evidence=[],
        status="waiting",
        raised_at=now,
        send_after=send_after,
    )
    db.add(alert)
    db.flush()
    return alert


def due(url: str, out: Path, start_s: float = 40, spread_s: float = 210) -> None:
    now = datetime.now(UTC)
    rows = []
    with Session(create_engine(url)) as db:
        members = _members(db, LOAD_TEAMS)
        step = spread_s / max(1, len(members) - 1)
        for i, (team, m) in enumerate(members):
            at = now + timedelta(seconds=start_s + i * step)
            alert = _alert(db, team, m.user_id, at, now)
            rows.append(
                {
                    "alert": str(alert.id),
                    "team": team.name,
                    "send_after": at.timestamp(),
                }
            )
        db.commit()
    out.write_text(json.dumps(rows, indent=1))
    print(f"{len(rows)} alerts due from +{start_s:.0f}s to +{start_s + spread_s:.0f}s")


def waiting(url: str, out: Path, count: int) -> None:
    now = datetime.now(UTC)
    rows = []
    with Session(create_engine(url)) as db:
        members = _members(db, LOAD_TEAMS[:1])[:count]
        for team, m in members:
            alert = _alert(db, team, m.user_id, now + timedelta(hours=1), now)
            email = db.get(User, m.user_id).email
            rows.append({"alert": str(alert.id), "team": team.name, "member": email})
        db.commit()
    out.write_text(json.dumps(rows, indent=1))
    print(f"{len(rows)} waiting alerts")


def verify(url: str, alerts_file: Path) -> dict:
    alerts = json.loads(alerts_file.read_text())
    result = {"alerts": len(alerts), "delivered_once": 0, "problems": []}
    with Session(create_engine(url)) as db:
        for row in alerts:
            alert = db.get(CheckinAlert, uuid.UUID(row["alert"]))
            sent = db.scalar(
                select(func.count())
                .select_from(CheckinEvent)
                .where(CheckinEvent.alert_id == alert.id, CheckinEvent.event == "sent")
            )
            marks = db.scalars(
                select(CheckinMark).where(CheckinMark.alert_id == alert.id)
            ).all()
            by_person = Counter(m.user_id for m in marks)
            ok = (
                alert.status == "sent"
                and sent == 1
                and all(v == 1 for v in by_person.values())
            )
            if ok and marks:
                result["delivered_once"] += 1
            else:
                result["problems"].append(
                    {
                        "alert": row["alert"],
                        "status": alert.status,
                        "sent_events": sent,
                        "marks": len(marks),
                    }
                )
            row["sent_at"] = alert.sent_at.timestamp() if alert.sent_at else None
        # Inbox: each recipient gets one "check-in request" message per alert of their teams.
        recipients = Counter()
        for row in alerts:
            for m in db.scalars(
                select(CheckinMark).where(
                    CheckinMark.alert_id == uuid.UUID(row["alert"])
                )
            ):
                recipients[m.user_id] += 1
        inbox = {
            uid: db.scalar(
                select(func.count())
                .select_from(Notification)
                .where(
                    Notification.user_id == uid,
                    Notification.title == checkin.RECIPIENT_TITLE,
                )
            )
            for uid in recipients
        }
        result["inbox_matches_marks"] = all(
            inbox[u] >= recipients[u] for u in recipients
        )
        result["inbox_messages"] = sum(inbox.values())
        result["marks"] = sum(recipients.values())
    alerts_file.write_text(json.dumps(alerts, indent=1))
    print(json.dumps(result, indent=1))
    return result


if __name__ == "__main__":
    command, url, path = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    if command == "due":
        due(url, path, *map(float, sys.argv[4:6]))
    elif command == "waiting":
        waiting(url, path, int(sys.argv[4]))
    else:
        verify(url, path)
