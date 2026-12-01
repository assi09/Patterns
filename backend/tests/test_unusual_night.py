"""The one-night message (app/teams/unusual_night.py): the rule over many synthetic people, then its
delivery, which the frozen plan fixed as design choices: to the person only, off until they turn
it on, at most once per three days, after a successful sync, in non-medical words."""

import inspect
import re
import uuid
from datetime import UTC, datetime, timedelta

import pandas as pd
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select

from app.api import auth
from app.api.main import create_app
from app.auth import accounts
from app.db.daily import save_daily
from app.db.models import Notification, SyncRun, UnusualNightSetting, User
from app.db.session import session_scope
from app.synthetic import Step, generate
from app.teams import checkin, memberships
from app.teams import unusual_night as rule

NOW = datetime(2026, 10, 26, 7, tzinfo=UTC)
TODAY = NOW.date()
PASSWORD = "correct horse battery"
LARGE = {"resting_hr": 8, "hrv_ms": -15, "respiratory_rate": 2.0, "skin_temp_variation_c": 1.0}
MEDICAL = re.compile(
    r"ill|sick|fever|infect|disease|diagnos|symptom|doctor|medical|care|covid|flu|stress|worr",
    re.IGNORECASE,
)


def night(moved=None, seed=0, last=TODAY, days=60) -> pd.DataFrame:
    """Calm synthetic nights ending on `last`, with `moved` added to that last night only."""
    effects = [Step(metric, last, delta) for metric, delta in (moved or {}).items()]
    return generate(last - timedelta(days=days - 1), days, effects, seed=seed).frame


# The rule, as the second plan froze it


def test_the_rule_is_the_one_the_second_plan_chose():
    assert rule.RULE == "unusual-night-v2"
    assert rule.MIN_SIGNALS == 3
    assert rule.FAR == 0.5 and rule.FAR in rule.CANDIDATES
    assert set(rule.SIGNALS) == {
        "resting_hr",
        "hrv_ms",
        "respiratory_rate",
        "skin_temp_variation_c",
    }


def test_ordinary_nights_almost_never_fire():
    """Over 20 calm people and 100 nights each, well under the plan's budget of 1 in 30."""
    fired = nights = 0
    for seed in range(20):
        data = night(seed=seed, days=130)
        for day in data.index[30:]:
            nights += 1
            fired += bool(rule.detect(data.loc[:day], day.date()))
    assert nights == 2000
    assert fired / nights < 1 / 30, fired / nights


def test_a_large_change_in_all_four_is_usually_found():
    found = sum(bool(rule.detect(night(LARGE, seed), TODAY)) for seed in range(200))
    assert found >= 140, found


@pytest.mark.parametrize(
    "moved, at_most",
    [
        ({"resting_hr": 8}, 4),  # the plan: one signal must not be enough (at most 1 in 100)
        ({"resting_hr": 8, "hrv_ms": -15}, 20),  # needs three: two rarely meet a third by chance
    ],
)
def test_one_or_two_signals_are_rarely_enough(moved, at_most):
    fired = sum(bool(rule.detect(night(moved, seed), TODAY)) for seed in range(200))
    assert fired <= at_most, fired


def test_what_it_returns_names_each_far_signal_and_its_usual_range():
    found = next(f for seed in range(50) if (f := rule.detect(night(LARGE, seed), TODAY)))
    assert len(found) >= rule.MIN_SIGNALS
    for signal in found:
        assert signal.far and signal.metric in rule.SIGNALS
        assert signal.usual_low <= signal.usual_high and signal.margin > 0


def test_a_night_with_fewer_than_three_readable_signals_is_not_eligible():
    data = night(LARGE).drop(columns=["respiratory_rate", "skin_temp_variation_c"])
    assert not rule.eligible(data, TODAY)
    assert rule.detect(data, TODAY) == []


def test_too_few_nights_before_it_raise_nothing():
    assert rule.detect(night(LARGE, days=10), TODAY) == []


def test_only_the_night_just_ended_is_checked():
    data = night(LARGE, last=TODAY - timedelta(days=2))
    assert rule.last_night(data, TODAY) is None
    assert rule.last_night(night(), TODAY) == TODAY


def test_a_width_must_have_been_chosen(monkeypatch):
    monkeypatch.setattr(rule, "FAR", None)
    with pytest.raises(RuntimeError):
        rule.detect(night(), TODAY)


def test_the_message_says_unusual_for_you_and_nothing_medical():
    every = [rule.Signal(m, d, 0.0, 0.0, 1.0, 1.0, True) for m, (d, _) in rule.SIGNALS.items()]
    for found in (every[:3], every):
        text = rule.message(found)
        assert text.startswith("Your readings last night look unusual for you")
        assert not MEDICAL.search(text + rule.TITLE), text
        for signal in found:
            assert rule.MOVED[signal.metric] in text
    assert ", heart rate variability lower and breathing rate higher" in rule.message(every[:3])


# Delivery


@pytest.fixture
def engine(tmp_path):
    url = f"sqlite:///{tmp_path / 'test.db'}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    return create_engine(url)


@pytest.fixture
def client(engine):
    app = create_app()

    def db():
        with session_scope(engine) as session:
            yield session

    app.dependency_overrides[auth.get_db] = db
    app.dependency_overrides[auth.now] = lambda: NOW
    return TestClient(app)


def unusual_seed() -> int:
    return next(s for s in range(50) if rule.detect(night(LARGE, s), TODAY))


def person(engine, moved=LARGE, enabled=True, last=TODAY, timezone=None) -> uuid.UUID:
    """A member of a team with a supervisor and an HR contact, who agreed to check-in alerts."""
    with session_scope(engine) as db:
        boss = User(email="boss@example.com", status="approved", role="supervisor")
        hr = User(email="hr@example.com", status="approved", role="hr")
        me = User(email="me@example.com", status="approved", timezone=timezone)
        db.add_all([boss, hr, me])
        db.flush()
        team = memberships.create_team(db, boss, "Design", None, NOW)
        team.hr_id = hr.id
        membership = memberships.join(db, team, me, NOW - timedelta(days=60))
        checkin.set_consent(db, membership, team, True, NOW - timedelta(days=60))
        save_daily(db, me.id, "google_health", night(moved, unusual_seed(), last))
        if enabled:
            rule.set_enabled(db, me.id, True, NOW - timedelta(days=1))
        return me.id


def check(engine, user_id, when=NOW) -> bool:
    with session_scope(engine) as db:
        return rule.after_sync(db, user_id, when)


def messages(engine) -> list[tuple[str, str]]:
    with session_scope(engine) as db:
        rows = db.execute(
            select(User.email, Notification.kind).join(User, User.id == Notification.user_id)
        ).all()
        return [tuple(row) for row in rows]


def test_it_is_off_until_the_person_turns_it_on(engine):
    me = person(engine, enabled=False)
    assert not check(engine, me)
    assert messages(engine) == []
    with session_scope(engine) as db:
        assert not rule.setting(db, me).enabled
        assert db.scalar(select(func.count()).select_from(UnusualNightSetting)) == 0


def test_it_goes_to_the_person_and_no_one_else(engine):
    me = person(engine)
    assert check(engine, me)
    assert messages(engine) == [("me@example.com", rule.KIND)]
    with session_scope(engine) as db:
        sent = db.scalar(select(Notification))
        assert sent.title == rule.TITLE and sent.link is None
        assert sent.body.startswith("Your readings last night look unusual for you")
        assert not MEDICAL.search(sent.body)


def test_no_code_path_reaches_a_supervisor_hr_or_email():
    source = inspect.getsource(rule)
    code = source.split('"""', 2)[2]  # past the module's own description
    for name in ("supervisor", "hr_id", "Team", "Mailer", "email", "checkin", "recipients"):
        assert name not in code, name


def test_at_most_one_message_per_three_days(engine):
    me = person(engine)
    assert check(engine, me)
    assert not check(engine, me)  # a repeat sync of the same night
    assert not check(engine, me, NOW + timedelta(days=2, hours=23))
    with session_scope(engine) as db:
        assert db.scalar(select(func.count()).select_from(Notification)) == 1


def test_after_three_days_an_unusual_night_can_send_again(engine):
    me = person(engine)
    assert check(engine, me)
    later = NOW + rule.GAP
    with session_scope(engine) as db:  # an unusual night again, three days on
        save_daily(db, me, "google_health", night(LARGE, unusual_seed(), later.date()))
    assert check(engine, me, later)
    assert len(messages(engine)) == 2


def test_an_ordinary_night_sends_nothing(engine):
    me = person(engine, moved={})
    assert not check(engine, me)


def test_an_old_unusual_night_synced_late_sends_nothing(engine):
    me = person(engine, last=TODAY - timedelta(days=3))
    assert not check(engine, me)


def test_no_data_sends_nothing(engine):
    with session_scope(engine) as db:
        me = User(email="me@example.com", status="approved")
        db.add(me)
        db.flush()
        rule.set_enabled(db, me.id, True, NOW)
        me_id = me.id
    assert not check(engine, me_id)


def test_the_night_is_the_person_s_own_morning(engine):
    """At 23:00 UTC on the 25th it is already the 26th in Beirut: the night just ended is the
    26th's, so the message comes; in UTC that night has not ended yet."""
    me = person(engine, timezone="Asia/Beirut")
    assert check(engine, me, datetime(2026, 10, 25, 23, tzinfo=UTC))


def test_turning_it_off_stops_it(engine):
    me = person(engine)
    with session_scope(engine) as db:
        rule.set_enabled(db, me, False, NOW)
    assert not check(engine, me)


@pytest.mark.parametrize("synced", [True, False])
def test_it_runs_after_a_successful_sync_only(engine, monkeypatch, synced):
    from app.api import google as google_api

    me = person(engine)

    def fake_sync(sessions, box, user_id, health_for, today):
        if synced:
            with sessions() as db:
                db.add(
                    SyncRun(
                        user_id=user_id,
                        source="google_health",
                        status="succeeded",
                        range_start=today,
                        range_end=today,
                        started_at=datetime.now(UTC),
                        finished_at=datetime.now(UTC),
                    )
                )

    monkeypatch.setattr(google_api.connections, "sync", fake_sync)
    monkeypatch.setattr(google_api.connections, "now_utc", lambda: NOW)
    parts = google_api.GoogleParts(None, None, None)
    google_api.sync_health(parts, lambda: session_scope(engine), me, TODAY)
    assert len(messages(engine)) == (1 if synced else 0)


def test_a_failing_check_in_rule_does_not_stop_it(engine, monkeypatch):
    from app.api import google as google_api

    me = person(engine)

    def broken(*args, **kwargs):
        raise RuntimeError("check-in rule broke")

    monkeypatch.setattr(google_api.connections, "sync", lambda *a: None)
    monkeypatch.setattr(google_api.connections, "succeeded_since", lambda *a: True)
    monkeypatch.setattr(google_api.connections, "now_utc", lambda: NOW)
    monkeypatch.setattr(google_api.checkin, "after_sync", broken)
    google_api.sync_health(
        google_api.GoogleParts(None, None, None), lambda: session_scope(engine), me, TODAY
    )
    assert messages(engine) == [("me@example.com", rule.KIND)]


# The setting through the API


def signed_in(client: TestClient, engine, email: str) -> dict:
    with session_scope(engine) as db:
        user = db.scalar(select(User).where(User.email == email))
        accounts.set_password(db, user, PASSWORD)
    token = client.post("/auth/login", json={"email": email, "password": PASSWORD}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def test_the_person_turns_it_on_and_off(engine, client):
    person(engine, enabled=False)
    me = signed_in(client, engine, "me@example.com")
    assert client.get("/me/unusual-night", headers=me).json() == {"enabled": False}
    put = client.put("/me/unusual-night", headers=me, json={"enabled": True})
    assert put.status_code == 200 and put.json() == {"enabled": True}
    assert client.get("/me/unusual-night", headers=me).json() == {"enabled": True}
    client.put("/me/unusual-night", headers=me, json={"enabled": False})
    assert client.get("/me/unusual-night", headers=me).json() == {"enabled": False}


def test_each_person_s_setting_is_their_own(engine, client):
    person(engine, enabled=False)
    boss = signed_in(client, engine, "boss@example.com")
    client.put("/me/unusual-night", headers=boss, json={"enabled": True})
    me = signed_in(client, engine, "me@example.com")
    assert client.get("/me/unusual-night", headers=me).json() == {"enabled": False}


def test_the_setting_needs_a_sign_in_and_a_yes_or_no(engine, client):
    person(engine, enabled=False)
    assert client.get("/me/unusual-night").status_code == 401
    me = signed_in(client, engine, "me@example.com")
    assert client.put("/me/unusual-night", headers=me, json={}).status_code == 422
    assert client.put("/me/unusual-night", headers=me, json={"enabled": "maybe"}).status_code == 422


def test_no_language_model_is_involved():
    source = inspect.getsource(rule).lower()
    assert "app.agent" not in source and "openai" not in source and "llm" not in source
