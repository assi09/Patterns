"""Check-in alerts: one person's sustained, extreme change, sent to the team's HR contact.

The second gateway of the team product (docs/escalation.md). Code does all of it, and no model
reads, writes or explains an alert:

1. **Consent.** Only members who turned on check-in alerts for a team, a third consent after
   joining and showing their weekly levels.
2. **The rule** (`detect`), checked after each successful Google Health sync (`after_sync`), on
   the person's own history: the last 7 days against the 28 before. Only days with a recorded
   wear time of at least 10 hours count as worn, and at least `MIN_WORN` of the 7 must be. In at
   least `DAYS_FAR` worn days, at least `MIN_SIGNALS` signals are abnormal on the same day: past
   the person's own median of the 28 days before by the signal's drop (`SIGNALS`), in its worse
   direction. A reading that is missing counts as not abnormal. One bad night or one signal never
   raises it; a few bad days rarely do, and the consent says so. Only someone who
   agreed to the current rule's wording is checked (`CONSENT_VERSION`): a change of the rule
   pauses everyone who agreed to an earlier one until they agree again.
3. **The person first, for one hour** (`WAIT`). They are told at once with the exact time it
   will go out, see the evidence behind it, and can send it now or stop it. A later sync never
   restarts the hour or raises a second one (`COOLDOWN`, and one waiting alert per person and
   team in the database).
4. **Then the team's HR contact**: whoever holds that role when it goes out, told only "please
   check in with <person>", never a metric, value or reason. They mark it checked in or not
   needed; an alert nobody has marked after `REMIND_AFTER` is shown once more to whoever still
   holds the role. Someone who leaves the role loses access to its alerts at once. Since
   checkin-v4 the supervisor receives none: on Dr. Romani's advice (2026-12-03), biometric alerts
   go to the employee and HR only, and a supervisor sees only team-level aggregates. An alert a
   supervisor received under an earlier rule is no longer shown to them (`ALERT_ROLES`).

Every step is written to `checkin_events` with who and when, and no health data.
"""

import logging
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.alarms.run import Sessions
from app.analysis.day import with_scores
from app.analysis.evidence import Evidence, Window
from app.analysis.tools import LOW_WEAR_MINUTES
from app.api.errors import ApiError
from app.db.daily import load_daily
from app.db.models import (
    CheckinAlert,
    CheckinEvent,
    CheckinMark,
    Notification,
    Team,
    TeamMembership,
    User,
)
from app.email import Mailer, MailError
from app.teams.hr import notice_email

logger = logging.getLogger(__name__)

# Stored on each alert; a change of the rule below gets a new name. checkin-v2 (2026-11-28) halved
# the margin, needs 4 days not 5, and dropped recovery as a signal (it is partly computed from
# sleep). checkin-v3 (2026-12-01, docs/decisions-2026-12-01.md D4a) dropped the stress score.
# checkin-v4 (2026-12-03) takes Dr. Romani's review (docs/expert-feedback.md): each signal is
# measured from the person's own 28-day median by the drop she recommended (sleep 60 min, HRV 20%
# of the person's own median, resting heart rate +7 bpm), and a day counts only when at least two
# signals are abnormal on that same day, on at least 4 of the 7 days ("2 of 3 signals off on at
# least 4 of 7 days"). v1-v3 counted 4 days for each signal separately. Of the formulations of her
# numbers compared on real people (eval/checkin_v4_compare.py), this one met every acceptance check
# fixed before the comparison and found the most moderate planted changes on the tuning set
# (docs/evaluation.md, "checkin-v4").
RULE = "checkin-v4"
SOURCE = "google_health"
WINDOW_DAYS = 7
BASELINE_DAYS = 28
MIN_BASELINE = 14  # days with a value in the 28 before, for a median to mean anything
MIN_WORN = 5  # of the 7 days
DAYS_FAR = 4  # of the 7 days: days on which at least MIN_SIGNALS signals are abnormal together
MIN_SIGNALS = 2  # abnormal on the same day
# signal -> (the worse direction, the drop from the person's own median that counts, and whether
# that drop is a share of the median rather than a fixed amount)
SIGNALS = {
    "sleep_minutes": ("down", 60.0, False),
    "hrv_ms": ("down", 0.20, True),
    "resting_hr": ("up", 7.0, False),
}
FRESH_DAYS = 1  # the window ends yesterday or today, not on old data

# The two-night ("sick-style") rule, also on Dr. Romani's review (2026-12-03): "2 nights in a row"
# ("prodromal shifts typically spike 24-48 hours before symptoms"), resting heart rate +8, HRV
# personalised ("about 2 SD or about 25% below"), skin temperature +0.7 C, breathing +3, at least
# 3 of the 4 far on each night. Each night is measured from the person's own median of the 28
# nights before it. Of her HRV readings compared on real people (eval/sick_alert_romani.py), 25%
# from the median was chosen by the rule frozen before the run; on the same nights it found about
# 8 times as many planted changes as the proposal she reviewed, at the same firing on ordinary
# nights (docs/evaluation.md). Same consent, hour, recipients and cooldown as the weekly rule.
TWO_NIGHT_RULE = "two-nights-v1"
NIGHT_SIGNALS = {  # signal -> (worse direction, drop from the median, drop is a share of it)
    "resting_hr": ("up", 8.0, False),
    "hrv_ms": ("down", 0.25, True),
    "respiratory_rate": ("up", 3.0, False),
    "skin_temp_variation_c": ("up", 0.7, False),
}
NIGHTS = 2
NIGHT_MIN_SIGNALS = 3  # far on each of the nights; also how many must be readable
WAIT = timedelta(hours=1)  # the person's time to send it themselves or stop it
COOLDOWN = timedelta(days=28)
REMIND_AFTER = timedelta(days=3)

# Consent is given to a role, not a person: whoever holds it when an alert is sent receives it, so
# a new HR contact needs no fresh consent (docs/escalation.md). The supervisor is not a recipient
# since checkin-v4: an individual flag never reaches them (Dr. Romani, 2026-12-03).
RECIPIENTS = "the team's HR contact"
ALERT_ROLES = ("hr",)
# Must match the stored one for the rules to run for someone. The weekly rule's wording alone was
# "checkin-v4"; adding the two-night rule changed what people agree to, so it has its own version
# and anyone who agreed to the weekly wording alone is asked again.
CONSENT_VERSION = "checkin-v4+two-nights"
CONSENT_TEXT = (
    "If your own data shows a sustained, extreme change, at least two of these on at least 4 days "
    "of a week, on the same day: time asleep 60 minutes or more below your usual, heart rate "
    "variability 20% or more below your usual, resting heart rate 7 beats or more above your "
    "usual (your usual is your own median of the four weeks before), "
    f"{RECIPIENTS} will be asked to check in with you, by name. Your supervisor is never told. "
    "A few bad days in a row, "
    "such as a cold, can occasionally be enough. The same happens if, on two nights in a row, at "
    "least three of these are far from your usual on each night: resting heart rate 8 beats or "
    "more above, heart rate variability 25% or more below, breathing rate 3 breaths a minute or "
    "more above, skin temperature 0.7 degrees or more above (your usual is your own median of the "
    "28 nights before). At most one alert of either kind goes out in four weeks. "
    "The inbox message and email do not include your "
    "name; they see it when they open Check-ins, with nothing else: no values, no metrics, no "
    "reason. You are told first, at once, and see what raised it. "
    "It goes out one hour later unless you stop it; you can also send it straight away. You can "
    "turn check-in alerts off at any time. This is a role: if someone else takes it on, they "
    "receive alerts from then on, and whoever leaves it loses access at once."
)

PERSON_TITLE = "Check-in alert: you can still stop it"
PERSON_BODY = (
    "Your data in {span} met the check-in rule you agreed to. At {at}, one hour from now, "
    f"{RECIPIENTS} will be asked to check in with you. Open it to see why, send it now, or stop it."
)
SPAN = {RULE: "the last 7 days", TWO_NIGHT_RULE: "the last two nights"}
# What lands in a recipient's inbox (and email): never the person's name. The name is shown only on
# the Check-ins screen, after checking that the reader still holds the role, so someone who leaves
# the role cannot read it back from an old notification.
RECIPIENT_TITLE = "You have a check-in request"
RECIPIENT_BODY = "Open Check-ins to see who it is about. It was raised by the agreed rule."
REMINDER_BODY = "Still open: " + RECIPIENT_BODY


# --- the rule -------------------------------------------------------------------------------


def _worn(frame: pd.DataFrame, days: pd.DatetimeIndex) -> pd.Series:
    """True for each day with confirmed wear: a recorded wear time of at least LOW_WEAR_MINUTES.
    A day without a wear time is not counted as worn, even when it has other readings: the rule
    can send a person's name to HR, so it rests only on days known to be worn."""
    if "wear_minutes" not in frame.columns:
        return pd.Series(False, index=days)
    wear = frame["wear_minutes"].reindex(days)
    return wear.notna() & (wear >= LOW_WEAR_MINUTES)


def checkable(frame: pd.DataFrame, today: date) -> str | None:
    """Why the rule cannot be applied this week, or None when it can. Not being checkable is not
    the same as nothing unusual: the week has too little data to tell (docs/escalation.md)."""
    if frame.empty:
        return "no data"
    last = frame.index.max().date()
    if (today - last).days > FRESH_DAYS:
        return "no recent data"
    days = pd.date_range(last - timedelta(days=WINDOW_DAYS - 1), last)
    if int(_worn(frame, days).sum()) < MIN_WORN:
        return "too few worn days"
    start = days[0] - pd.Timedelta(days=BASELINE_DAYS)
    end = days[0] - pd.Timedelta(days=1)
    usable = sum(
        metric in frame.columns and int(frame[metric].loc[start:end].notna().sum()) >= MIN_BASELINE
        for metric in SIGNALS
    )
    if usable < MIN_SIGNALS:
        return "too little history"
    return None


def detect(frame: pd.DataFrame, today: date) -> list[Evidence]:
    """The evidence for an alert, one record per signal that was abnormal on a day that counted;
    empty when the rule is not met or cannot be applied (`checkable`). `frame` is the person's
    daily data with the app's scores (`with_scores`)."""
    if checkable(frame, today) is not None:
        return []
    last = frame.index.max().date()
    recent = Window(start=last - timedelta(days=WINDOW_DAYS - 1), end=last)
    usual = Window(
        start=recent.start - timedelta(days=BASELINE_DAYS), end=recent.start - timedelta(days=1)
    )
    days = pd.date_range(recent.start, recent.end)
    worn = _worn(frame, days)
    worn_days = days[worn.to_numpy()]
    abnormal: dict[str, pd.Series] = {}
    limits: dict[str, tuple[float, float, float]] = {}
    for metric, (direction, drop, relative) in SIGNALS.items():
        if metric not in frame.columns:
            continue
        before = frame[metric].loc[pd.Timestamp(usual.start) : pd.Timestamp(usual.end)].dropna()
        if len(before) < MIN_BASELINE:
            continue
        median = float(before.median())
        margin = drop * median if relative else drop
        threshold = median - margin if direction == "down" else median + margin
        values = frame[metric].reindex(worn_days)
        # a missing reading is not abnormal: NaN compares False
        abnormal[metric] = values <= threshold if direction == "down" else values >= threshold
        limits[metric] = (median, margin, threshold)
    if not abnormal:
        return []
    together = pd.DataFrame(abnormal).sum(axis=1) >= MIN_SIGNALS
    days_together = int(together.sum())
    if days_together < DAYS_FAR:
        return []
    found = []
    for metric, flags in abnormal.items():
        on_counted_days = int((flags & together).sum())
        if not on_counted_days:
            continue
        median, margin, threshold = limits[metric]
        values = frame[metric].reindex(worn_days)
        found.append(
            Evidence(
                tool="checkin_rule",
                metrics=(metric,),
                windows=(usual, recent),
                n=int(values.notna().sum()),
                sufficient=True,
                stats={
                    "rule": RULE,
                    "direction": SIGNALS[metric][0],
                    "usual_median": round(median, 2),
                    "margin": round(margin, 2),
                    "threshold": round(threshold, 2),
                    "days_far": int(flags.sum()),
                    "days_together": days_together,
                    "days_worn": int(worn.sum()),
                    "recent_mean": round(float(values.mean()), 2),
                },
            )
        )
    return found


def _last_night(frame: pd.DataFrame) -> date | None:
    """The latest night with any nightly signal (sleep is dated by the morning it ended)."""
    columns = [m for m in NIGHT_SIGNALS if m in frame.columns]
    if not columns:
        return None
    rows = frame[columns].dropna(how="all")
    return rows.index.max().date() if not rows.empty else None


def _night(frame: pd.DataFrame, night: date) -> tuple[int, dict[str, dict]]:
    """How many signals can be read on `night` against at least MIN_BASELINE of the 28 nights
    before it, and each readable signal's median, line and whether it is past it."""
    stamp = pd.Timestamp(night)
    start, end = stamp - pd.Timedelta(days=BASELINE_DAYS), stamp - pd.Timedelta(days=1)
    readable: dict[str, dict] = {}
    for metric, (direction, drop, relative) in NIGHT_SIGNALS.items():
        if metric not in frame.columns or stamp not in frame.index:
            continue
        value = frame.at[stamp, metric]
        before = frame[metric].loc[start:end].dropna()
        if pd.isna(value) or len(before) < MIN_BASELINE:
            continue
        median = float(before.median())
        margin = drop * median if relative else drop
        line = median - margin if direction == "down" else median + margin
        far = value <= line if direction == "down" else value >= line  # equality counts
        readable[metric] = {
            "value": float(value),
            "median": median,
            "margin": margin,
            "line": line,
            "far": bool(far),
        }
    return len(readable), readable


def detect_two_nights(frame: pd.DataFrame, today: date) -> list[Evidence]:
    """The evidence for a two-night alert: the last two nights each have at least
    NIGHT_MIN_SIGNALS signals readable and far from the person's own median; one record per signal
    far on either night. Empty when not met, or when the nights are old or not consecutive."""
    last = _last_night(frame)
    if last is None or last < today - timedelta(days=FRESH_DAYS):
        return []
    nights = [last - timedelta(days=k) for k in range(NIGHTS - 1, -1, -1)]
    checked = [_night(frame, night) for night in nights]
    for readable_count, readable in checked:
        far = sum(r["far"] for r in readable.values())
        if readable_count < NIGHT_MIN_SIGNALS or far < NIGHT_MIN_SIGNALS:
            return []
    recent = Window(start=nights[0], end=last)
    usual = Window(start=last - timedelta(days=BASELINE_DAYS), end=last - timedelta(days=1))
    found = []
    for metric in NIGHT_SIGNALS:
        rows = [readable[metric] for _, readable in checked if metric in readable]
        far_nights = sum(r["far"] for r in rows)
        if not far_nights:
            continue
        latest = checked[-1][1].get(metric) or rows[-1]
        found.append(
            Evidence(
                tool="checkin_rule",
                metrics=(metric,),
                windows=(usual, recent),
                n=len(rows),
                sufficient=True,
                stats={
                    "rule": TWO_NIGHT_RULE,
                    "direction": NIGHT_SIGNALS[metric][0],
                    "usual_median": round(latest["median"], 2),
                    "margin": round(latest["margin"], 2),
                    "threshold": round(latest["line"], 2),
                    "days_far": far_nights,  # nights, for this rule
                    "days_worn": len(rows),
                    "recent_mean": round(sum(r["value"] for r in rows) / len(rows), 2),
                },
            )
        )
    return found


# --- consent --------------------------------------------------------------------------------


def consent_text() -> str:
    return CONSENT_TEXT


def agreed(membership: TeamMembership) -> bool:
    """Check-in alerts on, under the current rule's wording."""
    return membership.checkin_alerts and membership.checkin_consent_version == CONSENT_VERSION


def rule_changed(membership: TeamMembership) -> bool:
    """On under an earlier rule's wording: paused until the person agrees to the current one."""
    return membership.checkin_alerts and membership.checkin_consent_version != CONSENT_VERSION


def set_consent(
    db: Session, membership: TeamMembership, team: Team, on: bool, now: datetime
) -> TeamMembership:
    """Turns check-in alerts on (under the current wording) or off; off withdraws every alert
    still waiting. Turning on again after a rule change records the new wording."""
    if agreed(membership) == on and not rule_changed(membership):
        return membership
    membership.checkin_alerts = on
    membership.checkin_changed_at = now
    if on:
        membership.checkin_consent_version = CONSENT_VERSION
        return membership
    withdraw_waiting(db, team.id, membership.user_id, membership.user_id, now)
    return membership


def _withdraw(db: Session, alert: CheckinAlert, actor: uuid.UUID | None, now: datetime) -> None:
    alert.status = "withdrawn"
    alert.withdrawn_at = now
    _log(db, alert, actor, "withdrawn", now)


def _log(
    db: Session, alert: CheckinAlert, actor: uuid.UUID | None, event: str, now: datetime
) -> None:
    db.add(CheckinEvent(alert_id=alert.id, actor_id=actor, event=event, created_at=now))


def _notify(db: Session, user_id: uuid.UUID, title: str, body: str, link: str, now: datetime):
    db.add(
        Notification(
            user_id=user_id,
            kind="checkin",
            title=title[:80],
            body=body[:400],
            link=link,
            created_at=now,
        )
    )


# --- raising, sending, reminding ------------------------------------------------------------


def _recent_alert(db: Session, team: Team, user_id: uuid.UUID, now: datetime) -> bool:
    return (
        db.scalar(
            select(CheckinAlert.id).where(
                CheckinAlert.team_id == team.id,
                CheckinAlert.user_id == user_id,
                CheckinAlert.raised_at > now - COOLDOWN,
            )
        )
        is not None
    )


def _local_time(db: Session, user_id: uuid.UUID, moment: datetime) -> str:
    """ "14:32 (Asia/Beirut)": the exact time in the person's own zone, named."""
    user = db.get(User, user_id)
    try:
        zone = ZoneInfo(user.timezone or "UTC")
    except (ValueError, KeyError):
        zone = ZoneInfo("UTC")
    return f"{moment.astimezone(zone):%H:%M} ({zone.key})"


def _raise(db: Session, team: Team, membership: TeamMembership, now: datetime) -> bool:
    """Raises an alert for one consenting member if the rule qualifies and none was raised in the
    last COOLDOWN, whatever became of it: a repeat sync never restarts the hour or adds another."""
    if _recent_alert(db, team, membership.user_id, now):
        return False
    today = now.date()
    start = today - timedelta(days=WINDOW_DAYS + BASELINE_DAYS + FRESH_DAYS)
    frame = load_daily(db, membership.user_id, SOURCE, start, today + timedelta(days=1))
    if frame.empty:
        return False
    scored = with_scores(frame)
    rule, evidence = RULE, detect(scored, today)
    if not evidence:
        rule, evidence = TWO_NIGHT_RULE, detect_two_nights(scored, today)
    if not evidence:
        return False
    alert = CheckinAlert(
        team_id=team.id,
        user_id=membership.user_id,
        rule=rule,
        last_day=evidence[0].windows[1].end,
        evidence=[e.model_dump(mode="json") for e in evidence],
        status="waiting",
        raised_at=now,
        send_after=now + WAIT,
    )
    db.add(alert)
    db.flush()
    _log(db, alert, None, "raised", now)
    _notify(
        db,
        membership.user_id,
        PERSON_TITLE,
        PERSON_BODY.format(
            span=SPAN[rule], at=_local_time(db, membership.user_id, alert.send_after)
        ),
        f"/checkin/{alert.id}",
        now,
    )
    return True


def _consenting(db: Session, **where) -> list[TeamMembership]:
    query = select(TeamMembership).where(
        TeamMembership.left_at.is_(None),
        TeamMembership.checkin_alerts.is_(True),
        TeamMembership.checkin_consent_version == CONSENT_VERSION,
    )
    for column, value in where.items():
        query = query.where(getattr(TeamMembership, column) == value)
    return list(db.scalars(query))


def raise_for_team(db: Session, team: Team, now: datetime) -> int:
    """Checks every consenting member of the team; returns how many alerts were raised."""
    return sum(_raise(db, team, m, now) for m in _consenting(db, team_id=team.id))


def after_sync(db: Session, user_id: uuid.UUID, now: datetime) -> int:
    """Run after each successful health sync: checks the person in every team they agreed to
    check-in alerts for, and raises what qualifies for the first time."""
    return sum(
        _raise(db, db.get(Team, m.team_id), m, now) for m in _consenting(db, user_id=user_id)
    )


# The one rule for who holds a recipient role, used for delivery and for every later access: the
# account assigned to the team for that role, still carrying the matching account role.
ASSIGNED = {"supervisor": "supervisor_id", "hr": "hr_id"}


def current_holder(db: Session, team: Team, role: str) -> uuid.UUID | None:
    """Who holds `role` for the team now, or None: assigned to it on the team, and their account
    still has that role. A demoted account holds nothing, even while still assigned."""
    user_id = getattr(team, ASSIGNED[role]) if role in ASSIGNED else None
    user = db.get(User, user_id) if user_id else None
    return user.id if user is not None and user.role == role else None


def _recipients(db: Session, team: Team) -> list[tuple[uuid.UUID, str]]:
    """Whoever holds each recipient role at the moment of sending, so a demotion during the hour
    means nothing reaches that account."""
    found = []
    for role in ALERT_ROLES:
        holder = current_holder(db, team, role)
        if holder is not None and holder not in {user_id for user_id, _ in found}:
            found.append((holder, role))
    return found


def _email(db: Session, user_id: uuid.UUID, mailer: Mailer | None, app_url: str) -> None:
    """Tells a recipient by email that an alert is waiting, never whom it is about."""
    if mailer is None:
        return
    recipient = db.get(User, user_id)
    try:
        mailer.send(notice_email(recipient.email, app_url))
    except MailError as error:
        logger.warning("A check-in notice could not be emailed: %s", error)


def send_due(db: Session, now: datetime, mailer: Mailer | None = None, app_url: str = "") -> int:
    """Sends every alert whose wait is over, if the person still agrees; returns how many."""
    sent = 0
    # Locked, skipping any a person is sending or stopping now; PostgreSQL rechecks "waiting" on
    # rows it waited for, so one sent meanwhile is not delivered twice.
    due = db.scalars(
        select(CheckinAlert)
        .where(CheckinAlert.status == "waiting", CheckinAlert.send_after <= now)
        .with_for_update(skip_locked=True)
    ).all()
    for alert in due:
        team = db.get(Team, alert.team_id)
        if team is None or not _still_agrees(db, alert):
            _withdraw(db, alert, None, now)  # left the team or turned it off: nothing goes
            continue
        _deliver(db, alert, team, None, now, mailer, app_url)
        sent += 1
    return sent


def _deliver(
    db: Session,
    alert: CheckinAlert,
    team: Team,
    actor: uuid.UUID | None,
    now: datetime,
    mailer: Mailer | None = None,
    app_url: str = "",
) -> None:
    """Sends the alert to whoever holds the recipient role (HR) now; once only."""
    alert.status = "sent"
    alert.sent_at = now
    _log(db, alert, actor, "sent", now)
    for user_id, role in _recipients(db, team):
        db.add(CheckinMark(alert_id=alert.id, user_id=user_id, role=role))
        _notify(db, user_id, RECIPIENT_TITLE, RECIPIENT_BODY, "/checkins", now)
        _email(db, user_id, mailer, app_url)


def holds_role(db: Session, mark: CheckinMark, team: Team) -> bool:
    """Whether the mark's person still holds the role it was sent to them for, by the same rule
    as delivery (`current_holder`), and that role still receives alerts. Someone who left it, or
    whose account was demoted, loses every access at once; their mark stays as the record of what
    was delivered. A supervisor's mark from before checkin-v4 gives no access any more."""
    return mark.role in ALERT_ROLES and current_holder(db, team, mark.role) == mark.user_id


def remind_due(db: Session, now: datetime, mailer: Mailer | None = None, app_url: str = "") -> int:
    """Shows an alert nobody has marked after REMIND_AFTER once more to its recipients."""
    reminded = 0
    stale = db.scalars(
        select(CheckinAlert).where(
            CheckinAlert.status == "sent",
            CheckinAlert.reminded_at.is_(None),
            CheckinAlert.sent_at <= now - REMIND_AFTER,
        )
    ).all()
    for alert in stale:
        marks = db.scalars(select(CheckinMark).where(CheckinMark.alert_id == alert.id)).all()
        if any(mark.outcome for mark in marks):
            continue
        team = db.get(Team, alert.team_id)
        for mark in marks:
            if not holds_role(db, mark, team):
                continue  # left the role: no reminder, though their delivery record stays
            _notify(db, mark.user_id, RECIPIENT_TITLE, REMINDER_BODY, "/checkins", now)
            _email(db, mark.user_id, mailer, app_url)
        alert.reminded_at = now
        _log(db, alert, None, "reminded", now)
        reminded += 1
    return reminded


def run_due(
    sessions: Sessions, now: datetime, mailer: Mailer | None = None, app_url: str = ""
) -> Counter:
    """From the background loop, every minute: sends what is due and reminds what is unmarked.
    Alerts are raised after each successful health sync (`after_sync`), not here."""
    counts: Counter = Counter()
    with sessions() as db:
        counts["sent"] += send_due(db, now, mailer, app_url)
        counts["reminded"] += remind_due(db, now, mailer, app_url)
    return +counts


# --- what each person may see and do ---------------------------------------------------------


@dataclass(frozen=True)
class Mark:
    role: str
    outcome: str | None
    marked_at: datetime | None


@dataclass(frozen=True)
class Received:
    """A sent alert as a recipient sees it: who, which team, when; never why."""

    id: uuid.UUID
    person: str
    team: str
    sent_at: datetime
    mine: Mark
    others: list[Mark]
    note: str | None


def _team_roles(db: Session, user: User) -> dict[uuid.UUID, str]:
    """The teams this person receives check-in alerts for, by role: HR only since checkin-v4."""
    return {team.id: "hr" for team in db.scalars(select(Team).where(Team.hr_id == user.id))}


def received(db: Session, user: User) -> list[Received]:
    """The sent alerts this person is a recipient of, newest first."""
    rows = db.execute(
        select(CheckinMark, CheckinAlert, Team, User)
        .join(CheckinAlert, CheckinAlert.id == CheckinMark.alert_id)
        .join(Team, Team.id == CheckinAlert.team_id)
        .join(User, User.id == CheckinAlert.user_id)
        .where(CheckinMark.user_id == user.id, CheckinAlert.status == "sent")
        .order_by(CheckinAlert.sent_at.desc())
    ).all()
    out = []
    for mark, alert, team, person in rows:
        if not holds_role(db, mark, team):
            continue
        others = db.scalars(
            select(CheckinMark).where(
                CheckinMark.alert_id == alert.id, CheckinMark.user_id != user.id
            )
        )
        out.append(
            Received(
                id=alert.id,
                person=person.email,
                team=team.name,
                sent_at=alert.sent_at,
                mine=Mark(mark.role, mark.outcome, mark.marked_at),
                others=[Mark(o.role, o.outcome, o.marked_at) for o in others],
                note=mark.note,
            )
        )
    return out


def _my_mark(db: Session, user: User, alert_id: str) -> tuple[CheckinMark, CheckinAlert]:
    try:
        key = uuid.UUID(alert_id)
    except ValueError:
        raise ApiError(404, "not_found", "No such check-in alert.") from None
    row = db.execute(
        select(CheckinMark, CheckinAlert)
        .join(CheckinAlert, CheckinAlert.id == CheckinMark.alert_id)
        .where(
            CheckinMark.alert_id == key,
            CheckinMark.user_id == user.id,
            CheckinAlert.status == "sent",
        )
    ).first()
    if row is None or not holds_role(db, row[0], db.get(Team, row[1].team_id)):
        # Someone else's alert, or one from a role this person no longer holds, looks like one
        # that does not exist.
        raise ApiError(404, "not_found", "No such check-in alert.")
    return row[0], row[1]


def open_alert(db: Session, user: User, alert_id: str, now: datetime) -> Received:
    mark, alert = _my_mark(db, user, alert_id)
    if mark.opened_at is None:
        mark.opened_at = now
        _log(db, alert, user.id, "opened", now)
    return next(r for r in received(db, user) if r.id == alert.id)


def mark_alert(
    db: Session, user: User, alert_id: str, outcome: str, note: str | None, now: datetime
) -> Received:
    mark, alert = _my_mark(db, user, alert_id)
    mark.opened_at = mark.opened_at or now
    mark.outcome = outcome
    mark.note = (note or "").strip()[:500] or None
    mark.marked_at = now
    _log(db, alert, user.id, "marked", now)
    db.flush()
    return next(r for r in received(db, user) if r.id == alert.id)


def _own_waiting(db: Session, user: User, alert_id: str) -> tuple[CheckinAlert, Team]:
    try:
        key = uuid.UUID(alert_id)
    except ValueError:
        raise ApiError(404, "not_found", "No such check-in alert.") from None
    # Locked and read again: a second "send now" or "stop" sent at the same time waits, then sees
    # the alert sent and gets a 409. Without it, the losers reached the marks' unique constraint
    # and got a 503 (LOAD-04, 2026-12-01).
    alert = db.get(CheckinAlert, key, with_for_update=True, populate_existing=True)
    if alert is None or alert.user_id != user.id:
        raise ApiError(404, "not_found", "No such check-in alert.")
    if alert.status != "waiting":
        raise ApiError(409, "already_sent", "This alert was already sent or stopped.")
    return alert, db.get(Team, alert.team_id)


def _still_agrees(db: Session, alert: CheckinAlert) -> bool:
    """Whether the person is still an active member of the alert's team with check-in alerts on.
    An alert raised before a rule change still goes out: the person agreed to the rule that
    raised it, and can stop it as always."""
    membership = db.scalar(
        select(TeamMembership).where(
            TeamMembership.team_id == alert.team_id,
            TeamMembership.user_id == alert.user_id,
            TeamMembership.left_at.is_(None),
        )
    )
    return membership is not None and membership.checkin_alerts


def withdraw_waiting(
    db: Session, team_id: uuid.UUID, user_id: uuid.UUID, actor: uuid.UUID | None, now: datetime
) -> int:
    """Withdraws the person's waiting alerts in a team, at once (leaving it, turning alerts off)."""
    waiting = db.scalars(
        select(CheckinAlert).where(
            CheckinAlert.team_id == team_id,
            CheckinAlert.user_id == user_id,
            CheckinAlert.status == "waiting",
        )
    ).all()
    for alert in waiting:
        _withdraw(db, alert, actor, now)
    return len(waiting)


def send_now(
    db: Session,
    user: User,
    alert_id: str,
    now: datetime,
    mailer: Mailer | None = None,
    app_url: str = "",
) -> CheckinAlert:
    """The person sends their own waiting alert before the hour is up, if they are still in the
    team with check-in alerts on; from an old screen after leaving, nothing goes."""
    alert, team = _own_waiting(db, user, alert_id)
    if team is None or not _still_agrees(db, alert):
        # Refused (the request rolls back); when its hour ends, the timer withdraws it unsent.
        raise ApiError(
            409, "not_in_team", "You are no longer in this team with check-in alerts on."
        )
    _deliver(db, alert, team, user.id, now, mailer, app_url)
    db.flush()
    return alert


def stop(db: Session, user: User, alert_id: str, now: datetime) -> CheckinAlert:
    """The person stops this alert; check-in alerts stay on for later ones."""
    alert, _ = _own_waiting(db, user, alert_id)
    _withdraw(db, alert, user.id, now)
    db.flush()
    return alert


def own_alerts(db: Session, user: User) -> list[tuple[CheckinAlert, Team]]:
    """The person's own alerts with their evidence, newest first."""
    rows = db.execute(
        select(CheckinAlert, Team)
        .join(Team, Team.id == CheckinAlert.team_id)
        .where(CheckinAlert.user_id == user.id)
        .order_by(CheckinAlert.raised_at.desc())
    ).all()
    return [tuple(row) for row in rows]


def is_recipient(db: Session, user: User) -> bool:
    return bool(_team_roles(db, user))
