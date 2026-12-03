"""Check-in alerts (docs/escalation.md): the rule over many synthetic people, then the flow from
consent to HR only, and what each person may and may not see."""

import uuid
from datetime import UTC, datetime, timedelta

import numpy as np
import pandas as pd
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError

from app.analysis.day import with_scores
from app.api import auth
from app.api.main import create_app
from app.auth import accounts
from app.db.daily import save_daily
from app.db.models import (
    CheckinAlert,
    CheckinEvent,
    CheckinMark,
    Notification,
    Team,
    TeamMembership,
    User,
)
from app.db.session import session_scope
from app.synthetic import LowWear, Step, generate
from app.teams import checkin, memberships

NOW = datetime(2026, 10, 26, 9, tzinfo=UTC)
TODAY = NOW.date()
PASSWORD = "correct horse battery"
WEEK_START = TODAY - timedelta(days=6)
# A sustained, extreme change in two signals over the whole last week.
EXTREME = (Step("sleep_minutes", WEEK_START, -180.0), Step("hrv_ms", WEEK_START, -30.0))


def frame(effects=(), seed=0, days=90):
    return with_scores(generate(TODAY - timedelta(days=days - 1), days, effects, seed=seed).frame)


# The rule


def test_calm_people_almost_never_raise_one():
    """Over 100 calm people and 100 weekly windows each, the rule fires on fewer than 0.5% of
    windows: under one alert per person every four years at one check a week."""
    raised = windows = 0
    for seed in range(100):
        data = frame(seed=seed, days=400)
        for end in range(60, 400, 3):
            cut = data.iloc[: end + 1]
            windows += 1
            raised += bool(checkin.detect(cut, cut.index.max().date()))
    assert windows >= 10_000
    assert raised / windows < 0.005, raised / windows


def test_a_sustained_extreme_change_is_found():
    found = sum(bool(checkin.detect(frame(EXTREME, seed), TODAY)) for seed in range(100))
    assert found >= 95, found


def test_the_evidence_names_each_signal_and_its_usual_range():
    evidence = checkin.detect(frame(EXTREME, 3), TODAY)
    metrics = {e.metrics[0] for e in evidence}
    assert {"sleep_minutes", "hrv_ms"} <= metrics
    for e in evidence:
        assert e.stats["days_far"] >= checkin.DAYS_FAR
        assert e.windows[1].end == TODAY and e.windows[1].days == 7
        assert e.windows[0].days == 28


@pytest.mark.parametrize(
    "effects",
    [
        (Step("sleep_minutes", WEEK_START, -180.0),),  # one signal only
        (Step("sleep_minutes", TODAY, -300.0), Step("hrv_ms", TODAY, -40.0)),  # one bad night
    ],
)
def test_one_signal_or_one_bad_night_is_not_enough(effects):
    found = sum(bool(checkin.detect(frame(effects, seed), TODAY)) for seed in range(30))
    assert found <= 1, found


def test_three_bad_days_only_occasionally_raise_one():
    """The rule needs 4 days with two signals abnormal together, so 3 bad days plus one ordinary
    day on which two signals happen to dip together can meet it. The consent says a few bad days
    "can occasionally be enough"; measured 9 of 200 for v2 (2026-11-28) and 12 of 200 for v4
    (2026-12-03). The bound, fixed on 2026-11-28 and unchanged, keeps it occasional: at most
    7.5%."""
    start = TODAY - timedelta(days=2)
    effects = (Step("sleep_minutes", start, -180.0), Step("hrv_ms", start, -30.0))
    found = sum(bool(checkin.detect(frame(effects, seed), TODAY)) for seed in range(200))
    assert found <= 15, found


@pytest.mark.parametrize("with_sleep", [False, True])
def test_the_stress_score_is_never_a_signal(with_sleep):
    """checkin-v3: a stress score far above usual all week counts for nothing, alone or as the
    second signal next to time asleep (docs/decisions-2026-12-01.md, D4a)."""
    found = 0
    for seed in range(30):
        data = frame((Step("sleep_minutes", WEEK_START, -180.0),) if with_sleep else (), seed)
        data.loc[data.index >= pd.Timestamp(WEEK_START), "stress_score"] = 100.0
        evidence = checkin.detect(data, TODAY)
        assert all(e.metrics != ("stress_score",) for e in evidence)
        found += bool(evidence)
    assert found <= 1, found


def test_the_rule_and_its_consent_change_together():
    assert checkin.RULE == "checkin-v4"
    assert checkin.CONSENT_VERSION == "checkin-v4+two-nights"  # both rules, one agreement
    assert checkin.DAYS_FAR == 4 and checkin.MIN_SIGNALS == 2
    # Dr. Romani's review (2026-12-03): from the person's own median, these drops
    assert checkin.SIGNALS == {
        "sleep_minutes": ("down", 60.0, False),
        "hrv_ms": ("down", 0.20, True),
        "resting_hr": ("up", 7.0, False),
    }
    assert "recovery_score" not in checkin.SIGNALS
    # D4a of docs/decisions-2026-12-01.md: nothing backs the stress score as a signal.
    assert set(checkin.SIGNALS) == {"sleep_minutes", "hrv_ms", "resting_hr"}
    assert "by name" in checkin.CONSENT_TEXT and "stress" not in checkin.CONSENT_TEXT
    assert "at least 4 days" in checkin.CONSENT_TEXT and "occasionally" in checkin.CONSENT_TEXT
    # The inbox message carries no name (RECIPIENT_BODY); the name is shown in Check-ins only.
    assert "message has your name" not in checkin.CONSENT_TEXT
    assert "when they open Check-ins" in checkin.CONSENT_TEXT
    assert "on the same day" in checkin.CONSENT_TEXT
    assert "Your supervisor is never told" in checkin.CONSENT_TEXT
    assert checkin.RECIPIENTS == "the team's HR contact" and checkin.ALERT_ROLES == ("hr",)


def test_a_barely_worn_week_raises_nothing():
    effects = EXTREME + (LowWear(WEEK_START, TODAY, wear_minutes=300),)
    assert not any(checkin.detect(frame(effects, seed), TODAY) for seed in range(20))


def test_days_without_a_recorded_wear_time_do_not_count_as_worn():
    """Only confirmed wear counts: other readings on a day without a wear time are not enough,
    because the rule can send a name to HR."""
    week = slice(pd.Timestamp(WEEK_START), pd.Timestamp(TODAY))
    for seed in range(20):
        data = frame(EXTREME, seed)
        unknown = data.copy()
        unknown.loc[week, "wear_minutes"] = np.nan  # sleep and heart readings stay
        assert checkin.detect(unknown, TODAY) == []
        assert checkin.detect(data.drop(columns="wear_minutes"), TODAY) == []
        three = data.copy()
        three.loc[
            pd.Timestamp(WEEK_START) : pd.Timestamp(WEEK_START + timedelta(days=2)), "wear_minutes"
        ] = np.nan
        assert checkin.detect(three, TODAY) == []  # four confirmed days are not five


def test_days_worn_reports_confirmed_wear_only():
    data = frame(EXTREME, 3)
    data.loc[pd.Timestamp(TODAY), "wear_minutes"] = np.nan
    evidence = checkin.detect(data, TODAY)
    assert evidence and all(e.stats["days_worn"] == 6 for e in evidence)


def test_old_data_raises_nothing():
    data = frame(EXTREME, 1)
    assert checkin.detect(data, TODAY + timedelta(days=3)) == []


def test_too_little_history_raises_nothing():
    assert checkin.detect(frame(EXTREME, 1, days=20), TODAY) == []


# checkin-v4, deterministic: a person whose usual is exactly known. Over the 28 days before, sleep
# alternates 410/430 min (median 420), HRV 48/52 ms (median 50) and resting heart rate 59/61 bpm
# (median 60), so the bars are sleep <= 360, HRV <= 40 and resting heart rate >= 67.
MON = TODAY - timedelta(days=6)


def known_person(baseline_days: int = 28, worn: int = 7) -> pd.DataFrame:
    days = pd.date_range(MON - timedelta(days=baseline_days), TODAY)
    i = np.arange(len(days))
    data = pd.DataFrame(
        {
            "sleep_minutes": np.where(i % 2, 430.0, 410.0),
            "hrv_ms": np.where(i % 2, 52.0, 48.0),
            "resting_hr": np.where(i % 2, 61.0, 59.0),
            "wear_minutes": 900.0,
        },
        index=days,
    )
    week = data.index >= pd.Timestamp(MON)
    data.loc[week, ["sleep_minutes", "hrv_ms", "resting_hr"]] = [420.0, 50.0, 60.0]
    unworn = list(data.index[week])[worn:]
    data.loc[unworn, "wear_minutes"] = 300.0
    return data


def set_days(data: pd.DataFrame, metric: str, offsets, value: float) -> pd.DataFrame:
    for offset in offsets:
        data.loc[pd.Timestamp(MON + timedelta(days=offset)), metric] = value
    return data


def test_v4_measures_from_the_persons_own_median():
    data = set_days(known_person(), "sleep_minutes", range(4), 360.0)
    data = set_days(data, "resting_hr", range(4), 67.0)
    evidence = {e.metrics[0]: e.stats for e in checkin.detect(data, TODAY)}
    assert set(evidence) == {"sleep_minutes", "resting_hr"}
    assert evidence["sleep_minutes"]["usual_median"] == 420.0
    assert evidence["sleep_minutes"]["threshold"] == 360.0
    assert evidence["resting_hr"]["threshold"] == 67.0
    assert evidence["sleep_minutes"]["days_together"] == 4


def test_v4_counts_days_with_two_signals_together_not_each_signal_apart():
    """Sleep is low Mon-Thu and resting heart rate high Thu-Sun: each signal is abnormal on 4
    days, which met v1-v3 (4 days per signal), but only Thursday has both, so v4 raises nothing.
    The same signals on the same 4 days raise it."""
    apart = set_days(known_person(), "sleep_minutes", range(0, 4), 300.0)
    apart = set_days(apart, "resting_hr", range(3, 7), 75.0)
    assert checkin.detect(apart, TODAY) == []
    together = set_days(known_person(), "sleep_minutes", range(0, 4), 300.0)
    together = set_days(together, "resting_hr", range(0, 4), 75.0)
    assert len(checkin.detect(together, TODAY)) == 2


@pytest.mark.parametrize(
    ("metric", "at", "inside"),
    [("sleep_minutes", 360.0, 360.5), ("hrv_ms", 40.0, 40.1), ("resting_hr", 67.0, 66.9)],
)
def test_v4_a_value_exactly_at_the_bar_counts_and_just_inside_does_not(metric, at, inside):
    other = "resting_hr" if metric != "resting_hr" else "sleep_minutes"
    other_value = 75.0 if other == "resting_hr" else 300.0
    for value, fires in ((at, True), (inside, False)):
        data = set_days(known_person(), metric, range(4), value)
        data = set_days(data, other, range(4), other_value)
        assert bool(checkin.detect(data, TODAY)) is fires, (metric, value)


def test_v4_three_days_together_are_not_enough_four_are():
    for days, fires in ((3, False), (4, True)):
        data = set_days(known_person(), "sleep_minutes", range(days), 300.0)
        data = set_days(data, "hrv_ms", range(days), 30.0)
        assert bool(checkin.detect(data, TODAY)) is fires


def test_v4_a_missing_reading_is_not_abnormal():
    data = set_days(known_person(), "sleep_minutes", range(4), 300.0)
    data = set_days(data, "resting_hr", range(4), 75.0)
    data.loc[pd.Timestamp(MON), "resting_hr"] = np.nan  # one of the 4 days has no reading
    assert checkin.detect(data, TODAY) == []


def test_v4_too_little_data_is_not_the_same_as_nothing_unusual():
    """`checkable` says why a week cannot be judged; only a checkable week with nothing raised
    means the rule looked and found nothing."""
    assert checkin.checkable(known_person(), TODAY) is None
    assert checkin.detect(known_person(), TODAY) == []  # judged: nothing unusual
    assert checkin.checkable(known_person(worn=4), TODAY) == "too few worn days"
    assert checkin.checkable(known_person(baseline_days=10), TODAY) == "too little history"
    assert checkin.checkable(known_person(), TODAY + timedelta(days=3)) == "no recent data"
    assert checkin.checkable(known_person().iloc[0:0], TODAY) == "no data"
    extreme = set_days(known_person(worn=4), "sleep_minutes", range(7), 200.0)
    extreme = set_days(extreme, "resting_hr", range(7), 90.0)
    assert checkin.detect(extreme, TODAY) == []  # far off, but too few worn days to judge


# --- the two-night rule (two-nights-v1, Dr. Romani 2026-12-03) ----------------------------------
# A person built by hand: over the nights before, resting heart rate cycles 59/60/61 (median 60,
# line 68), HRV 48/50/52 (median 50, line 25% below = 37.5), breathing 14/15/16 (median 15, line
# 18) and skin temperature -0.1/0/0.1 (median 0, line 0.7). Three levels keep the median where it is
# when the first planted night enters the second night's 28 nights.

NIGHT_LINES = {
    "resting_hr": 68.0,
    "hrv_ms": 37.5,
    "respiratory_rate": 18.0,
    "skin_temp_variation_c": 0.7,
}
JUST_INSIDE = {
    "resting_hr": 67.9,
    "hrv_ms": 37.6,
    "respiratory_rate": 17.9,
    "skin_temp_variation_c": 0.69,
}


def nightly_person(baseline_nights: int = 30) -> pd.DataFrame:
    days = pd.date_range(TODAY - timedelta(days=baseline_nights), TODAY)
    step = np.arange(len(days)) % 3 - 1  # -1, 0, 1, ...
    data = pd.DataFrame(
        {
            "resting_hr": 60.0 + step,
            "hrv_ms": 50.0 + 2.0 * step,
            "respiratory_rate": 15.0 + step,
            "skin_temp_variation_c": np.round(0.1 * step, 1),
        },
        index=days,
    )
    # the last two nights at the usual median, so nothing is far until a test moves them
    data.loc[data.index[-2:], list(NIGHT_LINES)] = [60.0, 50.0, 15.0, 0.0]
    return data


def set_nights(data: pd.DataFrame, values: dict, nights=(1, 0)) -> pd.DataFrame:
    """`nights` counted back from today: 0 is last night, 1 the night before."""
    for back in nights:
        for metric, value in values.items():
            data.loc[pd.Timestamp(TODAY - timedelta(days=back)), metric] = value
    return data


THREE_FAR = {"resting_hr": 70.0, "hrv_ms": 35.0, "respiratory_rate": 19.0}


def test_two_nights_with_three_signals_far_raise_one_measured_from_the_median():
    found = checkin.detect_two_nights(set_nights(nightly_person(), THREE_FAR), TODAY)
    assert {e.metrics[0] for e in found} == set(THREE_FAR)
    by = {e.metrics[0]: e.stats for e in found}
    assert by["resting_hr"]["usual_median"] == 60.0 and by["resting_hr"]["threshold"] == 68.0
    assert by["hrv_ms"]["threshold"] == 37.5  # 25% below the person's own median of 50
    assert all(e.stats["rule"] == checkin.TWO_NIGHT_RULE for e in found)
    assert all(e.stats["days_far"] == 2 and e.stats["days_worn"] == 2 for e in found)


def test_one_night_alone_is_never_enough():
    for nights in ((0,), (1,)):
        data = set_nights(nightly_person(), THREE_FAR, nights)
        assert checkin.detect_two_nights(data, TODAY) == []


def test_two_signals_far_on_both_nights_are_not_enough():
    two = {"resting_hr": 70.0, "hrv_ms": 35.0}
    assert checkin.detect_two_nights(set_nights(nightly_person(), two), TODAY) == []


def test_three_far_on_one_night_and_two_on_the_other_are_not_enough():
    data = set_nights(nightly_person(), THREE_FAR, (0,))
    data = set_nights(data, {"resting_hr": 70.0, "hrv_ms": 35.0}, (1,))
    assert checkin.detect_two_nights(data, TODAY) == []


def test_a_value_exactly_on_the_line_counts():
    exact = dict(NIGHT_LINES)
    assert len(checkin.detect_two_nights(set_nights(nightly_person(), exact), TODAY)) == 4


@pytest.mark.parametrize("metric", list(NIGHT_LINES))
def test_just_inside_the_line_does_not_count(metric):
    """Three signals exactly on their line and the fourth at the median fire; moving one of the
    three just inside its line leaves two far, which is not enough."""
    others = [m for m in NIGHT_LINES if m != metric]
    three = {m: NIGHT_LINES[m] for m in [metric, *others[:2]]}
    assert checkin.detect_two_nights(set_nights(nightly_person(), three), TODAY)
    three[metric] = JUST_INSIDE[metric]
    assert checkin.detect_two_nights(set_nights(nightly_person(), three), TODAY) == []


def test_with_one_signal_missing_the_other_three_must_all_be_far():
    data = set_nights(nightly_person(), THREE_FAR)
    data["skin_temp_variation_c"] = np.nan
    assert len(checkin.detect_two_nights(data, TODAY)) == 3
    data["respiratory_rate"] = np.nan  # two readable: the rule cannot apply
    assert checkin.detect_two_nights(data, TODAY) == []


def test_a_missing_reading_on_one_night_is_not_far():
    data = set_nights(nightly_person(), THREE_FAR)
    data.loc[pd.Timestamp(TODAY), "respiratory_rate"] = np.nan  # last night: 2 far, 3 readable
    assert checkin.detect_two_nights(data, TODAY) == []


def test_old_nights_or_too_little_history_raise_nothing():
    data = set_nights(nightly_person(), THREE_FAR)
    assert checkin.detect_two_nights(data, TODAY + timedelta(days=3)) == []
    short = set_nights(nightly_person(baseline_nights=10), THREE_FAR)
    assert checkin.detect_two_nights(short, TODAY) == []


def test_the_two_night_numbers_are_hers():
    assert checkin.NIGHTS == 2 and checkin.NIGHT_MIN_SIGNALS == 3
    assert checkin.NIGHT_SIGNALS == {
        "resting_hr": ("up", 8.0, False),
        "hrv_ms": ("down", 0.25, True),
        "respiratory_rate": ("up", 3.0, False),
        "skin_temp_variation_c": ("up", 0.7, False),
    }
    text = checkin.consent_text()
    assert "two nights in a row" in text and "0.7 degrees" in text and "25%" in text


def test_a_two_night_alert_goes_through_the_same_hour_to_hr_only(engine):
    """Consent, the person's hour, HR only and the shared cooldown, as for the weekly rule."""
    team_id = make_team(engine, consenting=(2,), extreme=())
    with session_scope(engine) as db:
        person = db.scalar(select(User).where(User.email == "member02@example.com"))
        save_daily(db, person.id, "google_health", set_nights(nightly_person(), THREE_FAR))
    assert raise_now(engine, team_id) == 1
    with session_scope(engine) as db:
        alert = db.scalar(select(CheckinAlert))
        assert alert.rule == checkin.TWO_NIGHT_RULE
    told = inbox(engine, "member02@example.com")
    assert len(told) == 1 and "the last two nights" in told[0].body
    assert inbox(engine, "hr@example.com") == []  # nothing before the hour
    assert send(engine, NOW + timedelta(minutes=61)) == 1
    assert len(inbox(engine, "hr@example.com")) == 1
    assert inbox(engine, "boss@example.com") == []
    assert raise_now(engine, team_id, NOW + timedelta(days=1)) == 0  # one in four weeks


def test_no_language_model_is_involved():
    with open(checkin.__file__) as file:
        source = file.read()
    assert "llm" not in source.lower().replace("fulfil", "")
    assert "app.agent" not in source


# The flow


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


def make_team(engine, consenting=(0, 2, 3, 4, 5), extreme=(0, 1)) -> str:
    """Boss supervises six members, HR is the contact. Members 0 and 1 had an extreme week;
    member 1 never agreed to check-in alerts."""
    start = TODAY - timedelta(days=89)
    with session_scope(engine) as db:
        boss = User(email="boss@example.com", status="approved", role="supervisor")
        hr = User(email="hr@example.com", status="approved", role="hr")
        db.add_all([boss, hr])
        db.flush()
        team = memberships.create_team(db, boss, "Design", None, NOW)
        team.hr_id = hr.id
        for i in range(6):
            person = User(email=f"member{i:02d}@example.com", status="approved")
            db.add(person)
            db.flush()
            effects = EXTREME if i in extreme else ()
            save_daily(db, person.id, "google_health", generate(start, 90, effects, seed=i).frame)
            membership = memberships.join(db, team, person, NOW - timedelta(days=60))
            if i in consenting:
                checkin.set_consent(db, membership, team, True, NOW - timedelta(days=60))
        return str(team.id)


def signed_in(client: TestClient, engine, email: str) -> dict:
    with session_scope(engine) as db:
        user = db.scalar(select(User).where(User.email == email))
        accounts.set_password(db, user, PASSWORD)
    token = client.post("/auth/login", json={"email": email, "password": PASSWORD}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


def raise_now(engine, team_id: str, when=NOW) -> int:
    with session_scope(engine) as db:
        return checkin.raise_for_team(db, db.get(Team, uuid.UUID(team_id)), when)


def send(engine, when) -> int:
    with session_scope(engine) as db:
        return checkin.send_due(db, when)


def inbox(engine, email: str) -> list[Notification]:
    with session_scope(engine) as db:
        user = db.scalar(select(User).where(User.email == email))
        rows = db.scalars(select(Notification).where(Notification.user_id == user.id)).all()
        db.expunge_all()
        return list(rows)


def test_only_the_person_who_agreed_gets_one_and_is_told_first(engine, client):
    team_id = make_team(engine)
    assert raise_now(engine, team_id) == 1  # member 1 had the same week but never agreed
    told = inbox(engine, "member00@example.com")
    assert [n.title for n in told] == [checkin.PERSON_TITLE]
    assert inbox(engine, "boss@example.com") == [] and inbox(engine, "hr@example.com") == []

    mine = client.get("/me/checkins", headers=signed_in(client, engine, "member00@example.com"))
    [alert] = mine.json()
    assert alert["status"] == "waiting"
    assert len(alert["evidence"]) >= 2
    # Consent is to roles, so the person reads the roles, never who holds them.
    assert alert["recipients"] == "the team's HR contact"
    assert "@" not in alert["recipients"]


def test_after_the_wait_only_hr_is_asked_to_check_in_and_nothing_more(engine, client):
    """checkin-v4: an individual alert goes to the person and HR only; the supervisor gets no
    notice, no email and nothing on Check-ins (Dr. Romani's review, 2026-12-03)."""
    team_id = make_team(engine)
    raise_now(engine, team_id)
    assert send(engine, NOW + timedelta(minutes=59)) == 0
    assert send(engine, NOW + timedelta(minutes=61)) == 1
    assert inbox(engine, "boss@example.com") == []
    boss = signed_in(client, engine, "boss@example.com")
    assert client.get("/checkins", headers=boss).json() == []
    with session_scope(engine) as db:
        assert [m.role for m in db.scalars(select(CheckinMark))] == ["hr"]
    for email in ("hr@example.com",):
        [note] = inbox(engine, email)
        assert note.title == "You have a check-in request"
        text = (note.title + note.body).lower()
        assert "member00" not in text  # the name only behind the role check on Check-ins
        for word in ("sleep", "hrv", "heart", "recovery", "stress", "minutes", "below", "above"):
            assert word not in text
        assert not any(ch.isdigit() for ch in text)  # no value, date or count
        seen = client.get("/checkins", headers=signed_in(client, engine, email)).json()
        assert len(seen) == 1
        assert seen[0]["person"] == "member00@example.com"
        assert "evidence" not in seen[0]


@pytest.mark.parametrize("send_now", [False, True])
@pytest.mark.parametrize("has_hr", [False, True])
def test_delivery_and_reminder_email_never_reach_supervisor(engine, send_now, has_hr):
    from app.email import Email

    class RecordingMailer:
        def __init__(self):
            self.messages: list[Email] = []

        def send(self, email: Email) -> None:
            self.messages.append(email)

    team_id = make_team(engine)
    if not has_hr:
        with session_scope(engine) as db:
            db.get(Team, uuid.UUID(team_id)).hr_id = None
    raise_now(engine, team_id)
    mailer = RecordingMailer()
    with session_scope(engine) as db:
        alert = db.scalar(select(CheckinAlert))
        if send_now:
            person = db.get(User, alert.user_id)
            checkin.send_now(db, person, str(alert.id), NOW, mailer, "https://example.com")
        else:
            assert checkin.send_due(db, NOW + timedelta(minutes=61), mailer) == 1
    assert [message.to for message in mailer.messages] == (["hr@example.com"] if has_hr else [])
    with session_scope(engine) as db:
        # Historical supervisor delivery records must not re-enable reminder emails.
        boss = db.scalar(select(User).where(User.email == "boss@example.com"))
        alert = db.scalar(select(CheckinAlert))
        db.add(CheckinMark(alert_id=alert.id, user_id=boss.id, role="supervisor"))
    mailer.messages.clear()
    with session_scope(engine) as db:
        checkin.remind_due(db, NOW + timedelta(days=5), mailer)
    assert [message.to for message in mailer.messages] == (["hr@example.com"] if has_hr else [])
    assert inbox(engine, "boss@example.com") == []


def test_nobody_else_sees_or_marks_it(engine, client):
    team_id = make_team(engine)
    raise_now(engine, team_id)
    send(engine, NOW + timedelta(minutes=61))
    hr = signed_in(client, engine, "hr@example.com")
    alert_id = client.get("/checkins", headers=hr).json()[0]["id"]
    for email in ("member02@example.com", "member00@example.com"):
        other = signed_in(client, engine, email)
        assert client.get("/checkins", headers=other).json() == []
        response = client.post(
            f"/checkins/{alert_id}/mark", headers=other, json={"outcome": "checked_in"}
        )
        assert response.status_code == 404


def test_marks_and_every_step_are_logged(engine, client):
    team_id = make_team(engine)
    raise_now(engine, team_id)
    send(engine, NOW + timedelta(minutes=61))
    hr = signed_in(client, engine, "hr@example.com")
    alert_id = client.get("/checkins", headers=hr).json()[0]["id"]
    client.post(f"/checkins/{alert_id}/open", headers=hr)
    marked = client.post(
        f"/checkins/{alert_id}/mark", headers=hr, json={"outcome": "checked_in", "note": "Talked"}
    ).json()
    assert marked["mine"] == {
        "role": "hr",
        "outcome": "checked_in",
        "markedAt": marked["mine"]["markedAt"],
    }
    boss = client.get("/checkins", headers=signed_in(client, engine, "boss@example.com")).json()
    assert boss == []  # the supervisor never sees an individual alert, marked or not
    with session_scope(engine) as db:
        events = [
            e.event for e in db.scalars(select(CheckinEvent).order_by(CheckinEvent.created_at))
        ]
    # The test client's clock stays at NOW, so compare what was logged rather than its order.
    assert sorted(events) == sorted(["raised", "sent", "opened", "marked"])


def test_the_person_can_stop_it_while_it_waits(engine, client):
    team_id = make_team(engine)
    raise_now(engine, team_id)
    me = signed_in(client, engine, "member00@example.com")
    alert_id = client.get("/me/checkins", headers=me).json()[0]["id"]
    stopped = client.post(f"/me/checkins/{alert_id}/stop", headers=me).json()
    assert stopped["status"] == "withdrawn"
    assert send(engine, NOW + timedelta(minutes=61)) == 0
    assert inbox(engine, "hr@example.com") == []
    teams = client.get("/me/teams", headers=me).json()
    assert teams[0]["checkinAlerts"] is True  # stops this alert only; the switch stays on
    again = client.post(f"/me/checkins/{alert_id}/stop", headers=me)
    assert again.status_code == 409
    other = signed_in(client, engine, "member02@example.com")
    assert client.post(f"/me/checkins/{alert_id}/stop", headers=other).status_code == 404


def test_the_person_can_send_it_now(engine, client):
    team_id = make_team(engine)
    raise_now(engine, team_id)
    me = signed_in(client, engine, "member00@example.com")
    alert_id = client.get("/me/checkins", headers=me).json()[0]["id"]
    other = signed_in(client, engine, "member02@example.com")
    assert client.post(f"/me/checkins/{alert_id}/send", headers=other).status_code == 404
    sent = client.post(f"/me/checkins/{alert_id}/send", headers=me).json()
    assert sent["status"] == "sent"
    assert len(inbox(engine, "hr@example.com")) == 1 and inbox(engine, "boss@example.com") == []
    assert client.post(f"/me/checkins/{alert_id}/send", headers=me).status_code == 409
    assert send(engine, NOW + timedelta(minutes=61)) == 0  # never twice
    assert len(inbox(engine, "hr@example.com")) == 1


def test_the_person_is_told_the_exact_time_one_hour_later(engine, client):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        db.scalar(select(User).where(User.email == "member00@example.com")).timezone = "Asia/Beirut"
    raise_now(engine, team_id)  # NOW is 09:00 UTC, 11:00 in Beirut
    [note] = inbox(engine, "member00@example.com")
    assert "At 12:00 (Asia/Beirut), one hour from now" in note.body
    me = signed_in(client, engine, "member00@example.com")
    [alert] = client.get("/me/checkins", headers=me).json()
    assert alert["sendAfter"].startswith("2026-10-26T10:00")


def test_the_consent_says_one_hour():
    assert "one hour later" in checkin.CONSENT_TEXT
    assert timedelta(hours=1) == checkin.WAIT


def test_repeat_syncs_neither_restart_the_hour_nor_send_twice(engine):
    make_team(engine)
    with session_scope(engine) as db:
        person = db.scalar(select(User).where(User.email == "member00@example.com"))
        person_id = person.id
        assert checkin.after_sync(db, person_id, NOW) == 1
    for later in (timedelta(minutes=20), timedelta(minutes=50)):
        with session_scope(engine) as db:
            assert checkin.after_sync(db, person_id, NOW + later) == 0
    with session_scope(engine) as db:
        [alert] = db.scalars(select(CheckinAlert)).all()
        assert alert.send_after.replace(tzinfo=UTC) == NOW + checkin.WAIT  # not restarted
    assert send(engine, NOW + timedelta(minutes=61)) == 1
    with session_scope(engine) as db:
        assert checkin.after_sync(db, person_id, NOW + timedelta(hours=2)) == 0
    assert send(engine, NOW + timedelta(hours=3)) == 0
    assert len(inbox(engine, "hr@example.com")) == 1


def test_the_database_holds_one_waiting_alert_per_person(engine):
    team_id = make_team(engine)
    raise_now(engine, team_id)
    with pytest.raises(IntegrityError), session_scope(engine) as db:
        first = db.scalar(select(CheckinAlert))
        db.add(
            CheckinAlert(
                team_id=first.team_id,
                user_id=first.user_id,
                rule=checkin.RULE,
                last_day=first.last_day,
                evidence=[],
                status="waiting",
                raised_at=NOW,
                send_after=NOW,
            )
        )
        db.flush()


@pytest.mark.parametrize("synced", [True, False])
def test_the_rule_runs_after_a_successful_sync_only(engine, monkeypatch, synced):
    from app.api import google as google_api
    from app.db.models import SyncRun

    make_team(engine)
    with session_scope(engine) as db:
        person_id = db.scalar(select(User.id).where(User.email == "member00@example.com"))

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
    monkeypatch.setattr(google_api.connections, "now_utc", lambda: NOW)  # the data's own today
    parts = google_api.GoogleParts(None, None, None)
    google_api.sync_health(parts, lambda: session_scope(engine), person_id, TODAY)
    with session_scope(engine) as db:
        assert len(db.scalars(select(CheckinAlert)).all()) == (1 if synced else 0)


def test_leaving_the_team_stops_it_too(engine, client):
    team_id = make_team(engine)
    raise_now(engine, team_id)
    me = signed_in(client, engine, "member00@example.com")
    assert client.post(f"/me/teams/{team_id}/leave", headers=me).status_code == 204
    assert send(engine, NOW + timedelta(minutes=61)) == 0
    with session_scope(engine) as db:
        assert db.scalar(select(CheckinAlert.status)) == "withdrawn"


def test_one_alert_per_four_weeks(engine):
    team_id = make_team(engine)
    assert raise_now(engine, team_id) == 1
    assert raise_now(engine, team_id, NOW + timedelta(days=1)) == 0


def test_without_an_hr_contact_the_supervisor_is_never_the_fallback(engine):
    """checkin-v4: with no HR contact a sent alert reaches nobody; it never falls back to the
    supervisor (before v4 the supervisor alone received it)."""
    team_id = make_team(engine)
    with session_scope(engine) as db:
        db.get(Team, uuid.UUID(team_id)).hr_id = None
    raise_now(engine, team_id)
    send(engine, NOW + timedelta(minutes=61))
    with session_scope(engine) as db:
        assert list(db.scalars(select(CheckinMark))) == []
    assert inbox(engine, "boss@example.com") == []


def test_an_unmarked_alert_is_shown_once_more(engine):
    team_id = make_team(engine)
    raise_now(engine, team_id)
    send(engine, NOW + timedelta(minutes=61))
    with session_scope(engine) as db:
        assert checkin.remind_due(db, NOW + timedelta(days=2)) == 0
        assert checkin.remind_due(db, NOW + timedelta(days=5)) == 1
        assert checkin.remind_due(db, NOW + timedelta(days=9)) == 0
    assert len(inbox(engine, "hr@example.com")) == 2


def test_consent_needs_the_current_text(engine, client):
    team_id = make_team(engine, consenting=())
    me = signed_in(client, engine, "member03@example.com")
    stale = client.post(
        f"/me/teams/{team_id}/checkin", headers=me, json={"share": True, "consentVersion": "old"}
    )
    assert stale.status_code == 409
    [membership] = client.get("/me/teams", headers=me).json()
    assert "the team's HR contact" in membership["checkinConsent"]
    assert "@" not in membership["checkinConsent"]
    on = client.post(
        f"/me/teams/{team_id}/checkin",
        headers=me,
        json={"share": True, "consentVersion": membership["checkinConsentVersion"]},
    )
    assert on.json()["checkinAlerts"] is True


def agreed_to_the_old_rule(engine, email: str, version: str = "checkin-v2") -> None:
    """As a pilot member who turned alerts on under an earlier rule."""
    with session_scope(engine) as db:
        user = db.scalar(select(User).where(User.email == email))
        membership = db.scalar(select(TeamMembership).where(TeamMembership.user_id == user.id))
        membership.checkin_alerts, membership.checkin_consent_version = True, version


def test_agreeing_to_the_weekly_wording_alone_does_not_cover_the_two_night_rule(engine):
    """The weekly rule's wording ("checkin-v4") did not mention two nights: whoever agreed to it
    alone is paused until they read the wording that covers both."""
    team_id = make_team(engine, consenting=())
    agreed_to_the_old_rule(engine, "member00@example.com", "checkin-v4")
    assert raise_now(engine, team_id) == 0


def test_a_rule_change_pauses_whoever_agreed_to_the_old_one_until_they_agree_again(engine, client):
    team_id = make_team(engine, consenting=())
    agreed_to_the_old_rule(engine, "member00@example.com")  # had the extreme week
    assert raise_now(engine, team_id) == 0  # paused: never checked under a rule not agreed to
    me = signed_in(client, engine, "member00@example.com")
    [membership] = client.get("/me/teams", headers=me).json()
    assert membership["checkinAlerts"] is False and membership["checkinRuleChanged"] is True
    assert membership["checkinConsentVersion"] == checkin.CONSENT_VERSION

    on = client.post(
        f"/me/teams/{team_id}/checkin",
        headers=me,
        json={"share": True, "consentVersion": checkin.CONSENT_VERSION},
    ).json()
    assert on["checkinAlerts"] is True and on["checkinRuleChanged"] is False
    assert raise_now(engine, team_id) == 1  # agreed again: checked under the new rule


@pytest.mark.parametrize("stopped", [False, True])
def test_an_alert_waiting_when_the_rule_changed_still_goes_out_unless_stopped(
    engine, client, stopped
):
    """Raised under v1, then the rule changed while its hour ran: new alerts are paused, but this
    one keeps the time the person was told and can still be stopped, as the screen says."""
    team_id = make_team(engine, consenting=(0,))
    assert raise_now(engine, team_id) == 1
    agreed_to_the_old_rule(engine, "member00@example.com")
    me = signed_in(client, engine, "member00@example.com")
    [membership] = client.get("/me/teams", headers=me).json()
    assert membership["checkinAlerts"] is False and membership["checkinRuleChanged"] is True
    [alert] = client.get("/me/checkins", headers=me).json()
    assert alert["status"] == "waiting"
    assert alert["sendAfter"].startswith((NOW + checkin.WAIT).isoformat()[:16])
    assert raise_now(engine, team_id, NOW + timedelta(minutes=5)) == 0  # nothing new
    if stopped:
        assert client.post(f"/me/checkins/{alert['id']}/stop", headers=me).status_code == 200
    delivered = send(engine, NOW + checkin.WAIT + timedelta(minutes=1))
    assert delivered == (0 if stopped else 1)
    expected = [] if stopped else [checkin.RECIPIENT_TITLE]
    assert [n.title for n in inbox(engine, "hr@example.com")] == expected
    assert inbox(engine, "boss@example.com") == []  # v4 delivers to HR only, whenever raised


def test_turning_a_paused_consent_off_turns_it_off(engine, client):
    team_id = make_team(engine, consenting=())
    agreed_to_the_old_rule(engine, "member00@example.com")
    me = signed_in(client, engine, "member00@example.com")
    off = client.post(f"/me/teams/{team_id}/checkin", headers=me, json={"share": False}).json()
    assert off["checkinAlerts"] is False and off["checkinRuleChanged"] is False
    with session_scope(engine) as db:
        assert not db.scalar(select(TeamMembership.checkin_alerts))
    assert raise_now(engine, team_id) == 0


def test_the_supervisor_names_an_hr_account_and_nothing_else(engine, client):
    team_id = make_team(engine)
    boss = signed_in(client, engine, "boss@example.com")
    ok = client.put(f"/teams/{team_id}/hr", headers=boss, json={"email": "HR@example.com"})
    assert ok.json() == {"email": "hr@example.com", "invited": False}
    member = client.put(
        f"/teams/{team_id}/hr", headers=boss, json={"email": "member02@example.com"}
    )
    assert member.status_code == 409 and member.json()["error"]["code"] == "not_hr"
    someone = signed_in(client, engine, "member02@example.com")
    refused = client.put(f"/teams/{team_id}/hr", headers=someone, json={"email": None})
    assert refused.status_code == 403
    assert client.put(f"/teams/{team_id}/hr", headers=boss, json={"email": None}).json() == {
        "email": None,
        "invited": False,
    }


def test_hr_sees_no_team_reports(engine, client):
    team_id = make_team(engine)
    hr = signed_in(client, engine, "hr@example.com")
    assert client.get(f"/teams/{team_id}", headers=hr).status_code == 403


def test_numbers_are_finite():
    for e in checkin.detect(frame(EXTREME, 5), TODAY):
        assert all(np.isfinite(v) for v in e.stats.values() if isinstance(v, float))


# Leaving the role


def replace_hr(engine, team_id: str, new_email: str = "new.hr@example.com") -> None:
    with session_scope(engine) as db:
        new = User(email=new_email, status="approved", role="hr")
        db.add(new)
        db.flush()
        db.get(Team, uuid.UUID(team_id)).hr_id = new.id


def demote_hr(engine, team_id: str) -> None:
    with session_scope(engine) as db:
        db.scalar(select(User).where(User.email == "hr@example.com")).role = "member"


@pytest.mark.parametrize("leave", [replace_hr, demote_hr])
def test_a_former_hr_contact_loses_access_at_once_and_gets_no_reminder(engine, client, leave):
    """Regression: an alert is sent, then HR changes. The former contact can no longer list,
    open or mark it, even with its id from before, and is not reminded; their delivery record
    stays for the audit. Since v4 the supervisor never had access, so nobody is reminded."""
    team_id = make_team(engine)
    raise_now(engine, team_id)
    assert send(engine, NOW + timedelta(minutes=61)) == 1
    old = signed_in(client, engine, "hr@example.com")
    [before] = client.get("/checkins", headers=old).json()
    alert_id = before["id"]

    leave(engine, team_id)

    assert client.get("/checkins", headers=old).json() == []
    assert client.post(f"/checkins/{alert_id}/open", headers=old).status_code == 404
    marked = client.post(f"/checkins/{alert_id}/mark", headers=old, json={"outcome": "checked_in"})
    assert marked.status_code == 404

    with session_scope(engine) as db:
        checkin.remind_due(db, NOW + timedelta(days=5))
    assert len(inbox(engine, "hr@example.com")) == 1  # only the first delivery, no reminder
    assert inbox(engine, "boss@example.com") == []

    with session_scope(engine) as db:
        former = db.scalar(select(User).where(User.email == "hr@example.com"))
        record = db.scalar(select(CheckinMark).where(CheckinMark.user_id == former.id))
        assert record is not None and record.role == "hr" and record.outcome is None
        acted = db.scalars(select(CheckinEvent).where(CheckinEvent.actor_id == former.id)).all()
        assert acted == []  # nothing they tried after leaving was logged as done

    boss = signed_in(client, engine, "boss@example.com")
    assert client.get("/checkins", headers=boss).json() == []
    assert (
        client.post(
            f"/checkins/{alert_id}/mark", headers=boss, json={"outcome": "checked_in"}
        ).status_code
        == 404
    )


def test_changing_who_is_hr_needs_no_fresh_consent(engine):
    team_id = make_team(engine)
    replace_hr(engine, team_id)
    with session_scope(engine) as db:
        consenting = db.scalars(
            select(TeamMembership).where(TeamMembership.checkin_alerts.is_(True))
        ).all()
        assert len(consenting) == 5  # nobody's consent was reset
    assert raise_now(engine, team_id) == 1
    send(engine, NOW + timedelta(minutes=61))
    assert [n.title for n in inbox(engine, "new.hr@example.com")] == ["You have a check-in request"]
    assert inbox(engine, "hr@example.com") == []


# A former recipient never learns the name


def test_someone_demoted_during_the_hour_receives_nothing(engine, client):
    """Regression: the timer sent to the account saved on the team without checking that it still
    held its role, so a demoted HR contact got the request. Since v4 nobody else gets it either."""
    demoted = "hr@example.com"
    team_id = make_team(engine)
    raise_now(engine, team_id)
    with session_scope(engine) as db:
        db.scalar(select(User).where(User.email == demoted)).role = "member"
    assert send(engine, NOW + timedelta(minutes=61)) == 1
    assert inbox(engine, demoted) == []
    assert inbox(engine, "boss@example.com") == []
    with session_scope(engine) as db:
        gone = db.scalar(select(User).where(User.email == demoted))
        assert db.scalar(select(CheckinMark).where(CheckinMark.user_id == gone.id)) is None
    assert client.get("/checkins", headers=signed_in(client, engine, demoted)).json() == []


def test_a_former_hr_contact_cannot_read_the_name_in_their_inbox(engine, client):
    """Regression: the inbox kept the original notification, which named the person."""
    team_id = make_team(engine)
    raise_now(engine, team_id)
    send(engine, NOW + timedelta(minutes=61))
    replace_hr(engine, team_id)
    old = signed_in(client, engine, "hr@example.com")
    shown = client.get("/notifications", headers=old)
    assert shown.status_code == 200 and shown.json()["items"]  # their inbox still works
    assert "member00" not in shown.text
    assert client.get("/checkins", headers=old).json() == []


def test_leaving_the_team_withdraws_at_once_and_send_now_refuses(engine, client):
    """Regression: leaving left the alert waiting until its hour ended, and Send now on an old
    screen still sent it to the former supervisor."""
    team_id = make_team(engine)
    raise_now(engine, team_id)
    me = signed_in(client, engine, "member00@example.com")
    alert_id = client.get("/me/checkins", headers=me).json()[0]["id"]
    assert client.post(f"/me/teams/{team_id}/leave", headers=me).status_code == 204
    with session_scope(engine) as db:
        assert db.scalar(select(CheckinAlert.status)) == "withdrawn"  # before any timer runs
    assert client.post(f"/me/checkins/{alert_id}/send", headers=me).status_code == 409
    assert inbox(engine, "boss@example.com") == [] and inbox(engine, "hr@example.com") == []


def test_send_now_rechecks_membership_and_consent(engine, client):
    """Even if a waiting alert survived a lapse in consent, Send now checks again and sends
    nothing."""
    team_id = make_team(engine)
    raise_now(engine, team_id)
    me = signed_in(client, engine, "member00@example.com")
    alert_id = client.get("/me/checkins", headers=me).json()[0]["id"]
    with session_scope(engine) as db:  # consent off without the usual withdrawal
        person = db.scalar(select(User).where(User.email == "member00@example.com"))
        db.scalar(
            select(TeamMembership).where(TeamMembership.user_id == person.id)
        ).checkin_alerts = False
    refused = client.post(f"/me/checkins/{alert_id}/send", headers=me)
    assert refused.status_code == 409 and refused.json()["error"]["code"] == "not_in_team"
    assert inbox(engine, "boss@example.com") == [] and inbox(engine, "hr@example.com") == []
    assert send(engine, NOW + timedelta(minutes=1)) == 0
    with session_scope(engine) as db:
        assert db.scalar(select(CheckinAlert.status)) == "waiting"  # its hour is not up yet
    assert send(engine, NOW + timedelta(minutes=61)) == 0  # when it is, withdrawn and unsent
    with session_scope(engine) as db:
        assert db.scalar(select(CheckinAlert.status)) == "withdrawn"
    assert inbox(engine, "boss@example.com") == [] and inbox(engine, "hr@example.com") == []


def test_an_alert_a_supervisor_received_before_v4_is_no_longer_shown(engine, client):
    """checkin-v4: alerts sent under v1-v3 also reached the supervisor. Their delivery record
    stays for the audit, but the supervisor can no longer list, open or mark them, and is not
    reminded; HR keeps access."""
    team_id = make_team(engine)
    raise_now(engine, team_id)
    send(engine, NOW + timedelta(minutes=61))
    with session_scope(engine) as db:  # as an alert sent under checkin-v3 was delivered
        boss_user = db.scalar(select(User).where(User.email == "boss@example.com"))
        alert = db.scalar(select(CheckinAlert))
        db.add(CheckinMark(alert_id=alert.id, user_id=boss_user.id, role="supervisor"))
        alert_id = str(alert.id)
    boss = signed_in(client, engine, "boss@example.com")
    assert client.get("/checkins", headers=boss).json() == []
    assert client.post(f"/checkins/{alert_id}/open", headers=boss).status_code == 404
    marked = client.post(f"/checkins/{alert_id}/mark", headers=boss, json={"outcome": "checked_in"})
    assert marked.status_code == 404
    with session_scope(engine) as db:
        assert checkin.remind_due(db, NOW + timedelta(days=5)) == 1  # HR is reminded
    assert inbox(engine, "boss@example.com") == []
    assert len(inbox(engine, "hr@example.com")) == 2
    hr = signed_in(client, engine, "hr@example.com")
    assert len(client.get("/checkins", headers=hr).json()) == 1
    with session_scope(engine) as db:
        record = db.scalar(select(CheckinMark).where(CheckinMark.role == "supervisor"))
        assert record is not None  # the delivery record stays


def test_delivery_and_access_use_the_same_rule(engine):
    team_id = make_team(engine)
    with session_scope(engine) as db:
        team = db.get(Team, uuid.UUID(team_id))
        for email, role in (("boss@example.com", "supervisor"), ("hr@example.com", "hr")):
            user = db.scalar(select(User).where(User.email == email))
            mark = CheckinMark(alert_id=uuid.uuid4(), user_id=user.id, role=role)
            for account_role in ("member", "supervisor", "hr"):
                user.role = account_role
                delivered = (user.id, role) in checkin._recipients(db, team)
                # v4: only the HR role receives; a supervisor neither receives nor keeps access
                expected = account_role == role and role in checkin.ALERT_ROLES
                assert delivered == checkin.holds_role(db, mark, team) == expected
