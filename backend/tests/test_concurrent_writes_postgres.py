"""The same write sent many times at once, on PostgreSQL (eval/load/targets_2026-12-01.md, LOAD-04).

Regressions from the load test of 2026-12-01:
- ten approvals of one proposed change sent together passed the "still proposed" check five to
  nine times, and each told the team again;
- ten "send now" of one check-in alert delivered it once, but the other nine reached the marks'
  unique constraint and got a 503 instead of "already sent";
- the minute timer and a person's "send now" could pick the same alert.

Each write now locks its row and reads it again first. Runs where FA_TEST_POSTGRES_URL points at a
PostgreSQL server it may create databases on (CI sets it; locally, the docker-compose one). Each
run makes and drops its own database.
"""

import os
import threading
import time
import uuid
from collections import Counter
from datetime import UTC, date, datetime, timedelta

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.api.errors import ApiError
from app.db.models import (
    CheckinAlert,
    CheckinEvent,
    CheckinMark,
    Notification,
    Team,
    TeamAction,
    User,
)
from app.teams import actions, checkin, memberships

ADMIN_URL = os.environ.get("FA_TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not ADMIN_URL, reason="FA_TEST_POSTGRES_URL is not set")
NOW = datetime(2026, 12, 1, 12, tzinfo=UTC)
AT_ONCE = 10
MEMBERS = 3
TOLD = select(func.count()).select_from(Notification).where(Notification.kind == "team_challenge")
BLOCKED = 0.5  # long enough for a request that is not waiting on a lock to have finished


@pytest.fixture
def engine():
    admin = make_url(ADMIN_URL)
    name = f"writes_race_{uuid.uuid4().hex[:10]}"
    plain = admin.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(plain, autocommit=True) as conn:
        conn.execute(f'CREATE DATABASE "{name}"')
    url = admin.set(database=name).render_as_string(hide_password=False)
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url.replace("%", "%%"))
    command.upgrade(config, "head")
    engine = create_engine(url, pool_size=AT_ONCE + 2)
    yield engine
    engine.dispose()
    with psycopg.connect(plain, autocommit=True) as conn:
        conn.execute(f'DROP DATABASE "{name}" WITH (FORCE)')


def seed(engine) -> dict:
    """A team with a supervisor, an HR contact and members who agreed to check-in alerts."""
    with Session(engine) as db:
        boss = User(email="boss@example.com", status="approved", role="supervisor")
        hr = User(email="hr@example.com", status="approved", role="hr")
        people = [
            User(email=f"m{i}@example.com", status="approved", role="member")
            for i in range(MEMBERS)
        ]
        db.add_all([boss, hr, *people])
        db.flush()
        team = memberships.create_team(db, boss, "Design", None, NOW - timedelta(days=30))
        team.hr_id = hr.id
        for person in people:
            membership = memberships.join(db, team, person, NOW - timedelta(days=20))
            checkin.set_consent(db, membership, team, True, NOW - timedelta(days=20))
        db.commit()
        return {"team": team.id, "boss": boss.id, "member": people[0].id}


def proposal(engine, team_id) -> uuid.UUID:
    with Session(engine) as db:
        action = TeamAction(
            team_id=team_id,
            kind="challenge",
            title="Meeting-free day",
            body="One day a week without meetings.",
            starts_on=date(2026, 12, 7),
            ends_on=date(2026, 12, 13),
            status="proposed",
            source="assistant",
            proposed_at=NOW,
        )
        db.add(action)
        db.commit()
        return action.id


def waiting_alert(engine, team_id, user_id, send_after: datetime) -> uuid.UUID:
    with Session(engine) as db:
        alert = CheckinAlert(
            team_id=team_id,
            user_id=user_id,
            rule=checkin.RULE,
            last_day=NOW.date() - timedelta(days=1),
            evidence=[],
            status="waiting",
            raised_at=NOW,
            send_after=send_after,
        )
        db.add(alert)
        db.commit()
        return alert.id


def together(engine, work, n: int = AT_ONCE) -> Counter:
    """Runs `work(session)` in n threads released at once, each committing its own session;
    counts how each ended: "ok", an ApiError's code, or any other error's class name."""
    gate = threading.Barrier(n)
    outcomes: Counter = Counter()
    lock = threading.Lock()

    def run(i):
        with Session(engine) as db:
            gate.wait()
            try:
                work(db, i)
                db.commit()
                result = "ok"
            except ApiError as error:
                db.rollback()
                result = error.code
            except Exception as error:  # noqa: BLE001 (any other failure is what this counts)
                db.rollback()
                result = type(error).__name__
        with lock:
            outcomes[result] += 1

    threads = [threading.Thread(target=run, args=(i,)) for i in range(n)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    return outcomes


def count(engine, query) -> int:
    with Session(engine) as db:
        return db.scalar(query)


def test_approving_one_change_at_once_tells_the_team_once(engine):
    ids = seed(engine)
    action_id = proposal(engine, ids["team"])

    def approve(db, _):
        team = db.get(Team, ids["team"])
        action = actions.action_of(db, team, str(action_id))
        actions.decide(db, team, action, True, NOW)

    outcomes = together(engine, approve)

    assert outcomes == Counter({"ok": 1, "already_decided": AT_ONCE - 1})
    told = TOLD
    assert count(engine, told) == MEMBERS
    with Session(engine) as db:
        assert db.get(TeamAction, action_id).status == "approved"


def test_approve_and_decline_at_once_leave_one_decision(engine):
    ids = seed(engine)
    action_id = proposal(engine, ids["team"])

    def decide(db, i):
        team = db.get(Team, ids["team"])
        actions.decide(db, team, actions.action_of(db, team, str(action_id)), i % 2 == 0, NOW)

    outcomes = together(engine, decide)

    assert outcomes["ok"] == 1 and outcomes["already_decided"] == AT_ONCE - 1
    with Session(engine) as db:
        status = db.get(TeamAction, action_id).status
    told = TOLD
    assert count(engine, told) == (MEMBERS if status == "approved" else 0)


def delivered_once(engine, alert_id) -> None:
    sent = (
        select(func.count())
        .select_from(CheckinEvent)
        .where(CheckinEvent.alert_id == alert_id, CheckinEvent.event == "sent")
    )
    marks = select(func.count()).select_from(CheckinMark).where(CheckinMark.alert_id == alert_id)
    asked = (
        select(func.count())
        .select_from(Notification)
        .where(Notification.title == checkin.RECIPIENT_TITLE)
    )
    assert count(engine, sent) == 1
    assert count(engine, marks) == 1  # the HR contact, once (checkin-v4: never the supervisor)
    assert count(engine, asked) == 1


def test_sending_one_alert_at_once_delivers_once_and_refuses_the_rest(engine):
    ids = seed(engine)
    alert_id = waiting_alert(engine, ids["team"], ids["member"], NOW + timedelta(hours=1))

    def send(db, _):
        checkin.send_now(db, db.get(User, ids["member"]), str(alert_id), NOW)

    outcomes = together(engine, send)

    # One delivery; every other request is told it already went, none fails.
    assert outcomes == Counter({"ok": 1, "already_sent": AT_ONCE - 1})
    delivered_once(engine, alert_id)


def test_send_and_stop_at_once_leave_one_outcome(engine):
    ids = seed(engine)
    alert_id = waiting_alert(engine, ids["team"], ids["member"], NOW + timedelta(hours=1))

    def send_or_stop(db, i):
        person = db.get(User, ids["member"])
        if i % 2 == 0:
            checkin.send_now(db, person, str(alert_id), NOW)
        else:
            checkin.stop(db, person, str(alert_id), NOW)

    outcomes = together(engine, send_or_stop)

    assert outcomes == Counter({"ok": 1, "already_sent": AT_ONCE - 1})
    with Session(engine) as db:
        status = db.get(CheckinAlert, alert_id).status
    if status == "sent":
        delivered_once(engine, alert_id)
    else:
        assert status == "withdrawn"
        marks = select(func.count()).select_from(CheckinMark)
        assert count(engine, marks) == 0


def test_the_timer_and_send_now_at_once_deliver_once(engine):
    ids = seed(engine)
    alert_id = waiting_alert(engine, ids["team"], ids["member"], NOW - timedelta(minutes=1))

    def timer_or_person(db, i):
        if i % 2 == 0:
            checkin.send_due(db, NOW)
        else:
            checkin.send_now(db, db.get(User, ids["member"]), str(alert_id), NOW)

    outcomes = together(engine, timer_or_person)

    # The timer finding nothing left to send is fine ("ok" with 0); a person's request after it
    # went is told so. Nothing fails, and the alert goes once.
    assert set(outcomes) <= {"ok", "already_sent"}
    delivered_once(engine, alert_id)


# Deterministic versions: the bursts above race only when threads happen to overlap, so without
# the lock they fail on some runs only. Here the first request holds its transaction open while
# the second arrives: with the lock the second must wait, then be refused; without it, it would
# finish at once and pass the check too.


def second_request(engine, work) -> tuple[threading.Thread, dict]:
    outcome: dict = {}

    def run():
        with Session(engine) as db:
            # Without the lock this request can wait on the first one's row or index entry: a
            # timeout makes that a failure, never a hang.
            db.execute(text("SET LOCAL lock_timeout = '5s'"))
            try:
                work(db)
                db.commit()
                outcome["result"] = "ok"
            except ApiError as error:
                db.rollback()
                outcome["result"] = error.code
            except Exception as error:  # noqa: BLE001 (a database error is an outcome here)
                db.rollback()
                outcome["result"] = type(error).__name__

    thread = threading.Thread(target=run)
    thread.start()
    return thread, outcome


def waits_then(engine, first: Session, work) -> str:
    thread, outcome = second_request(engine, work)
    time.sleep(BLOCKED)
    assert thread.is_alive(), "the second request did not wait for the first's lock"
    first.commit()
    first.close()
    thread.join(10)
    assert not thread.is_alive()
    return outcome["result"]


def test_a_second_approval_waits_for_the_first_then_is_refused(engine):
    ids = seed(engine)
    action_id = proposal(engine, ids["team"])

    def approve(db):
        team = db.get(Team, ids["team"])
        actions.decide(db, team, actions.action_of(db, team, str(action_id)), True, NOW)

    first = Session(engine)
    approve(first)  # approved, not yet committed

    assert waits_then(engine, first, approve) == "already_decided"
    told = TOLD
    assert count(engine, told) == MEMBERS


def test_a_second_send_now_waits_for_the_first_then_is_refused(engine):
    ids = seed(engine)
    alert_id = waiting_alert(engine, ids["team"], ids["member"], NOW + timedelta(hours=1))

    def send(db):
        checkin.send_now(db, db.get(User, ids["member"]), str(alert_id), NOW)

    first = Session(engine)
    send(first)  # sent, not yet committed

    assert waits_then(engine, first, send) == "already_sent"
    delivered_once(engine, alert_id)


def test_the_timer_skips_an_alert_being_sent_now(engine):
    """The minute timer does not wait on a person's open request: it skips that alert, and the
    alert goes once, from the person."""
    ids = seed(engine)
    alert_id = waiting_alert(engine, ids["team"], ids["member"], NOW - timedelta(minutes=1))
    first = Session(engine)
    checkin.send_now(first, first.get(User, ids["member"]), str(alert_id), NOW)

    with Session(engine) as timer:
        # Without skip_locked the timer would wait for the person's commit, which comes after it:
        # the timeout turns that into a failure instead of a hang.
        timer.execute(text("SET LOCAL lock_timeout = '2s'"))
        assert checkin.send_due(timer, NOW) == 0  # at once: skipped, not blocked
        timer.commit()
    first.commit()
    first.close()
    delivered_once(engine, alert_id)
