"""The weekly team metric explorer (docs/team-metrics.md): every metric the live sync supports,
for one finished week, browsed on request in the app and through MCP.

A week's figures describe the people in the team when its report was made, less any who have left
since; a week without a report has no such record and gets no figures (`roster_unavailable`).
Each figure is the median of eligible members' changes from their own 28 days before the week,
with the same coverage rules as the weekly report applied to each metric on its own: a team can
have a figure for time asleep and too few staged nights for REM. Figures are descriptive. None is
tested; browsing adds no finding to the fixed brief. A metric may also appear in the brief
with separate report evidence.

A team week is computed once and stored (`TeamMetricWeek`), so the app and MCP read the same
evidence id, and a figure once shown does not change when more days sync later. Only live Google
Health data is read (`reports.SOURCE`); Takeout history never fills a live figure.
"""

import hashlib
import json
import math
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta, tzinfo
from statistics import median

import pandas as pd
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.analysis.evidence import Evidence, Window
from app.analysis.team import (
    BASELINE_DAYS,
    MIN_BASELINE_DAYS,
    MIN_MEMBERS,
    USUAL_MEANS,
    baseline_of,
    level_figure,
    member_means,
    most_means,
    prepare,
    team_metric_change,
    week_of,
)
from app.db.daily import load_daily
from app.db.models import Team, TeamMembership, TeamMetricWeek, TeamReport
from app.teams import reports
from app.teams.memberships import CONSENT_VERSION, overlap_problem


@dataclass(frozen=True)
class ExplorerMetric:
    key: str  # the daily column, as the live sync stores it (app/sync/daily.py)
    category: str
    subgroup: str
    label: str
    unit: str  # the unit of the change as shown
    zero: str  # when 0 is a real reading and when a day is missing instead
    note: str | None = None  # how Patterns derives it, when it is not read as is
    scale: float = 1.0  # stored units to shown units (bedtime: hours to minutes)


STAGED = (
    "Counted only on nights recorded with sleep stages; a night without stages is missing, never 0."
)
LEVEL = (
    "0 is real on a worn day with no minutes at this level; a day without activity data, or "
    "barely worn, is missing."
)
ZONE = (
    "0 is real on a worn day the heart rate never reached this zone; a day without zone data, or "
    "barely worn, is missing."
)
AZM_ZERO = (
    "0 when Google reports zero for the zone sums; a day whose roll-up carries no sum at all, or "
    "barely worn, is missing, so a day without zone minutes may count as missing, not 0."
)
TOTAL = "A day without data, or barely worn, is missing; 0 is not expected on a worn day."
NIGHTLY = "A day without a reading is missing; never 0."
SCORE = "Computed by Patterns on days with enough of its inputs; otherwise missing."

# Category, then subgroup, then metric, in the order the explorer lists them.
CATALOG: tuple[ExplorerMetric, ...] = (
    ExplorerMetric(
        "sleep_minutes",
        "Sleep",
        "Duration",
        "Time asleep",
        "min",
        "One value per night of main sleep; a night without a main sleep is missing.",
    ),
    ExplorerMetric(
        "time_in_bed",
        "Sleep",
        "Duration",
        "Time in bed",
        "min",
        "One value per night of main sleep; a night without a main sleep is missing.",
        "Patterns-calculated: the length of the main sleep session, from its start to its end.",
    ),
    ExplorerMetric(
        "bedtime_hour",
        "Sleep",
        "Timing",
        "Bedtime",
        "min",
        "One value per night of main sleep; a later bedtime is a positive change.",
        "Patterns-calculated: the main sleep session's start in local time.",
        scale=60.0,
    ),
    ExplorerMetric("deep_sleep_minutes", "Sleep", "Stages", "Deep sleep", "min", STAGED),
    ExplorerMetric("light_sleep_minutes", "Sleep", "Stages", "Light sleep", "min", STAGED),
    ExplorerMetric("rem_sleep_minutes", "Sleep", "Stages", "REM sleep", "min", STAGED),
    ExplorerMetric("awake_in_bed_minutes", "Sleep", "Stages", "Awake in bed", "min", STAGED),
    ExplorerMetric(
        "sleep_efficiency",
        "Sleep",
        "Efficiency",
        "Sleep efficiency",
        "percentage points",
        "Missing on a night without a main sleep or without minutes asleep.",
        "Patterns-calculated: minutes asleep ÷ time in bed × 100, rounded. The Google Health "
        "API gives no efficiency, so this is not Fitbit's own figure.",
    ),
    ExplorerMetric("steps", "Movement", "Totals", "Steps", "steps", TOTAL),
    ExplorerMetric("distance_km", "Movement", "Totals", "Distance", "km", TOTAL),
    ExplorerMetric(
        "calories",
        "Movement",
        "Totals",
        "Calories burned",
        "kcal",
        TOTAL,
        "Total calories, including the body's resting burn.",
    ),
    ExplorerMetric(
        "lightly_active_minutes", "Movement", "Activity intensity", "Light activity", "min", LEVEL
    ),
    ExplorerMetric(
        "moderately_active_minutes",
        "Movement",
        "Activity intensity",
        "Moderate activity",
        "min",
        LEVEL,
    ),
    ExplorerMetric(
        "very_active_minutes", "Movement", "Activity intensity", "Vigorous activity", "min", LEVEL
    ),
    ExplorerMetric(
        "hr_zone_light_minutes",
        "Heart",
        "Time in heart-rate zones",
        "Below fat burn zone",
        "min",
        ZONE,
        "Actual minutes in the zone, each counted once.",
    ),
    ExplorerMetric(
        "hr_zone_moderate_minutes",
        "Heart",
        "Time in heart-rate zones",
        "Fat burn zone",
        "min",
        ZONE,
        "Actual minutes in the zone, each counted once.",
    ),
    ExplorerMetric(
        "hr_zone_vigorous_minutes",
        "Heart",
        "Time in heart-rate zones",
        "Cardio zone",
        "min",
        ZONE,
        "Actual minutes in the zone, each counted once.",
    ),
    ExplorerMetric(
        "hr_zone_peak_minutes",
        "Heart",
        "Time in heart-rate zones",
        "Peak zone",
        "min",
        ZONE,
        "Actual minutes in the zone, each counted once.",
    ),
    ExplorerMetric(
        "active_zone_minutes",
        "Heart",
        "Active Zone Minutes",
        "Active Zone Minutes (weighted)",
        "min",
        AZM_ZERO,
        "Weighted: a fat burn minute counts once, a cardio or peak minute twice, so this is not "
        "the time spent in zones.",
    ),
    ExplorerMetric(
        "resting_hr", "Heart", "Resting and overnight", "Resting heart rate", "bpm", NIGHTLY
    ),
    ExplorerMetric(
        "hrv_ms", "Heart", "Resting and overnight", "Heart rate variability", "ms", NIGHTLY
    ),
    # Added 2026-12-01 (D5 of docs/decisions-2026-12-01.md) so every collected metric is visible
    # here; neither ranks high for well-being, and neither is in the briefing.
    ExplorerMetric(
        "respiratory_rate",
        "Heart",
        "Resting and overnight",
        "Breathing rate",
        "breaths/min",
        NIGHTLY,
        "Fitbit's average breathing rate during the night's sleep.",
    ),
    ExplorerMetric(
        "skin_temp_variation_c",
        "Heart",
        "Resting and overnight",
        "Skin temperature variation",
        "°C",
        "A night without a reading is missing; never 0. Missing until Fitbit has the person's own "
        "baseline.",
        "Fitbit's nightly skin temperature minus the person's own baseline, as Google reports "
        "both; already relative to the person.",
    ),
    ExplorerMetric(
        "recovery_score",
        "Scores",
        "Patterns scores",
        "Recovery",
        "points",
        SCORE,
        "Patterns-calculated (0-100) from heart rate variability, resting heart rate and time "
        "asleep, each against the person's 28 days before.",
    ),
    ExplorerMetric(
        "strain",
        "Scores",
        "Patterns scores",
        "Strain",
        "points",
        SCORE,
        "Patterns-calculated (0-21) from time in heart-rate zones, or Active Zone Minutes on a "
        "day without zone data.",
    ),
    ExplorerMetric(
        "stress_score",
        "Scores",
        "Patterns scores",
        "Stress",
        "points",
        SCORE,
        "Patterns-calculated (0-100) from daytime heart rate while still, heart rate "
        "variability, resting heart rate and time asleep.",
    ),
)
BY_KEY = {m.key: m for m in CATALOG}

MEASURED = (
    "For each person, the week's average minus the average of their own 28 days before; the "
    "figure is the median of those changes."
)
METHOD = (
    "A person counts on this metric with at least 4 days of it in the week and 14 in the 28 days "
    "before; a figure needs at least 5 such people. Google Health daily series only."
)
LIMITS = (
    "Team aggregates from at least 5 people; no person's value is shown.",
    "A description of a change, not a test: browsing many metrics, some move by chance.",
    "Describes a change in readings; it does not establish a cause.",
    "Browsing this description adds no finding to the fixed brief. The same metric may already "
    "appear there with separate report evidence.",
)


ROSTER_UNAVAILABLE = (
    "Unavailable: who belonged to the team that week is not on record. Figures describe the "
    "people in the team when the week's report was made, and this week has no report."
)


class NotFound(LookupError):
    """No such metric or evidence for this team's week; says no more than that."""


class NotRecorded(NotFound):
    """A catalogue metric added after this team's week was stored: the week is never recomputed,
    so it has no figure for it. Its daily figures exist."""


def compute(frames: list, week: Window) -> dict[str, Evidence]:
    """Every catalogue metric's evidence for `week`, from members' live daily frames."""
    prepared = [prepare(frame) for frame in frames]
    out = {}
    for metric in CATALOG:
        levels = [
            found
            for frame in prepared
            if (found := member_means(frame, metric.key, week)) is not None
        ]
        out[metric.key] = team_metric_change(
            [week_mean - usual for usual, week_mean in levels], metric.key, week, levels
        )
    return out


def roster_cutoff(db: Session, team: Team, week: Window) -> datetime | None:
    """When the week's report was made: who belonged to the team then is who the week's figures
    describe. None without a report, when that roster is not on record."""
    return db.scalar(
        select(TeamReport.created_at).where(
            TeamReport.team_id == team.id, TeamReport.week_start == week.start
        )
    )


def historical_roster(db: Session, team: Team, cutoff: datetime) -> tuple[int, list[uuid.UUID]]:
    """How many people were in the team at `cutoff`, and the contributors: those whose membership
    at the cutoff is still unbroken.

    Membership rows keep their join and leave times (a rejoin is a new row), so who belonged at a
    past moment is on record. Someone who joined after the cutoff is never counted, however much
    earlier data they bring. Someone who has left since is left out of a new snapshot, and so is
    someone who left and rejoined: the membership they hold now began after the cutoff, so it
    does not cover the week, and the one that did ended when they withdrew."""
    rows = db.execute(
        select(TeamMembership.user_id, TeamMembership.joined_at, TeamMembership.left_at).where(
            TeamMembership.team_id == team.id
        )
    ).all()
    at_cutoff = [
        (u, left)
        for u, joined, left in rows
        if joined <= cutoff and (left is None or left > cutoff)
    ]
    unbroken = {u for u, left in at_cutoff if left is None}  # the same record, still active
    return len({u for u, _ in at_cutoff}), sorted(unbroken)


def week_figures(db: Session, team: Team, week: Window, now: datetime) -> TeamMetricWeek | None:
    """The team's stored figures for a finished `week`, made now if they were not made yet,
    from the people in the team when the week's report was made, less any who have left since.
    None when that roster is not on record (no report for the week). The caller checks the week
    is over and the team is not paused."""
    found = _stored(db, team, week)
    if found is not None:
        return found
    cutoff = roster_cutoff(db, team, week)
    if cutoff is None:
        return None
    belonged, eligible = historical_roster(db, team, cutoff)
    # The same days the report reads, and nothing after the week's last day.
    start, end = week.start - timedelta(days=reports.HISTORY_DAYS), week.end + timedelta(days=1)
    frames = [
        frame
        for user_id in eligible
        if not (frame := load_daily(db, user_id, reports.SOURCE, start, end)).empty
    ]
    row = TeamMetricWeek(
        team_id=team.id,
        week_start=week.start,
        members_total=belonged,
        members_with_data=len(frames),
        results={k: e.model_dump(mode="json") for k, e in compute(frames, week).items()},
        made_at=now,
    )
    try:
        with db.begin_nested():  # a request racing this one may store the week first
            db.add(row)
    except IntegrityError:
        return _stored(db, team, week)
    return row


def _span(window: Window) -> dict:
    return {"start": window.start.isoformat(), "end": window.end.isoformat()}


def weeks_offered(db: Session, team: Team, today: date) -> list[str]:
    """Weeks to choose from, newest first: the last full week, and every week with a report or
    stored figures."""
    latest = reports.last_full_week(today).start
    starts = {latest}
    for model in (TeamReport, TeamMetricWeek):
        starts |= set(db.scalars(select(model.week_start).where(model.team_id == team.id)))
    return [s.isoformat() for s in sorted(starts, reverse=True) if s <= latest]


def _state(record: dict) -> str:
    if record["sufficient"]:
        return "figure"
    return "below_minimum" if record["n"] else "no_data"


def _why(metric: ExplorerMetric, record: dict) -> str | None:
    n = record["n"]
    if record["sufficient"]:
        return None
    if n:
        return (
            f"Withheld: {n} of the {MIN_MEMBERS} people needed had enough {metric.label.lower()} "
            "data for this week and the 28 days before."
        )
    return (
        f"Unavailable: no one had enough synced {metric.label.lower()} data for this week and "
        "the 28 days before."
    )


def _change(metric: ExplorerMetric, raw: float) -> dict:
    value = raw * metric.scale
    value = round(value) if metric.scale != 1.0 or abs(value) >= 10 else round(value, 1)
    shown = f"{value:+,}" if isinstance(value, int) else f"{value:+,.1f}"
    return {"value": value, "unit": metric.unit, "text": f"{shown} {metric.unit}"}


def _row(metric: ExplorerMetric, record: dict) -> dict:
    out = {
        "metric": metric.key,
        "label": metric.label,
        "unit": metric.unit,
        "state": _state(record),
        "evidence_id": record["id"],
        "contributors": record["n"],
        "change": None,
        "withheld": _why(metric, record),
    }
    if record["sufficient"]:
        out["change"] = _change(metric, record["stats"]["median_change"])
        out |= _usual_and_week(metric.key, record["stats"])
    return out


def _usual_and_week(metric: str, stats: dict) -> dict:
    """The team's usual and this week's level, when the stored figures carry them (weeks stored
    before 2026-12-04 do not, and are never recomputed)."""
    if "median_usual" not in stats:
        return {}
    return {
        "usual": level_figure(metric, stats["median_usual"]),
        "this_week": level_figure(metric, stats["median_week"]),
    }


def _unavailable_then(week: Window, as_of: date) -> dict:
    return {
        "state": "not_available_then",
        "week": _span(week),
        "message": f"These figures were not available by {as_of.isoformat()}.",
    }


def metrics_view(
    db: Session,
    team: Team,
    week: date | None,
    now: datetime,
    as_of: date | None = None,
    today: date | None = None,
) -> dict:
    """The explorer's list for one week, grouped by category and subgroup, each metric with its
    change or why it has none. The same dict for the app and MCP. `today` is the supervisor's
    own date when it differs from `now`'s; `as_of` limits it to figures stored by that day."""
    today = today or now.date()
    asked = week_of(week) if week is not None else reports.last_full_week(today)
    head = {
        "team_id": str(team.id),
        "week": _span(asked),
        "baseline": _span(baseline_of(asked)),
        "weeks": weeks_offered(db, team, today),
        "minimum_members": MIN_MEMBERS,
    }
    if asked.start > reports.last_full_week(today).start:
        return head | {"state": "week_not_over", "message": "This week is not over yet."}
    if paused := overlap_problem(db, team):
        return head | {"state": "paused", "message": paused}
    if as_of is not None and as_of < today:
        # Only figures stored by then: making them now would read days synced since.
        stored = _stored(db, team, asked)
        if stored is None or stored.made_at.date() > as_of:
            return head | _unavailable_then(asked, as_of)
        row = stored
    else:
        row = week_figures(db, team, asked, now)
        if row is None:
            return head | {"state": "roster_unavailable", "message": ROSTER_UNAVAILABLE}
    categories: list[dict] = []
    for metric in CATALOG:
        if metric.key not in row.results:
            continue  # added to the catalogue after this week was stored; never computed late
        if not categories or categories[-1]["name"] != metric.category:
            categories.append({"name": metric.category, "subgroups": []})
        groups = categories[-1]["subgroups"]
        if not groups or groups[-1]["name"] != metric.subgroup:
            groups.append({"name": metric.subgroup, "metrics": []})
        groups[-1]["metrics"].append(_row(metric, row.results[metric.key]))
    return head | {
        "state": "ready",
        "made_on": row.made_at.date().isoformat(),
        "roster": row.members_total,
        "members_with_data": row.members_with_data,
        "categories": categories,
    }


def _stored(db: Session, team: Team, week: Window) -> TeamMetricWeek | None:
    return db.scalar(
        select(TeamMetricWeek).where(
            TeamMetricWeek.team_id == team.id, TeamMetricWeek.week_start == week.start
        )
    )


def metric_view(
    db: Session,
    team: Team,
    week: date | None,
    metric: str,
    now: datetime,
    as_of: date | None = None,
    today: date | None = None,
) -> dict:
    """One metric's evidence for one week: what was measured, its dates, method, the team figure
    and its coverage, and its limits. NotFound for an unknown metric. The same dict for both."""
    info = BY_KEY.get(metric)
    if info is None:
        raise NotFound
    listed = metrics_view(db, team, week, now, as_of, today)
    if listed["state"] != "ready":
        return listed | {"metric": metric, "label": info.label}
    asked = week_of(date.fromisoformat(listed["week"]["start"]))
    record = _stored(db, team, asked).results.get(metric)
    if record is None:  # added to the catalogue after this week was stored
        raise NotRecorded
    out = {
        "state": _state(record),
        "evidence_id": record["id"],
        "team_id": listed["team_id"],
        "metric": metric,
        "label": info.label,
        "category": info.category,
        "subgroup": info.subgroup,
        "unit": info.unit,
        "week": listed["week"],
        "baseline": listed["baseline"],
        "made_on": listed["made_on"],
        "figure_label": "Median change from each person's own previous 28 days",
        "change": None,
        # Which way most of the contributors moved, never the counts (analysis.team.most_moved),
        # and what "most" means in words: never the bare share, which reads as the share that moved.
        "most_moved": None,
        "most_means": None,
        "coverage": {
            "contributors": record["n"],
            "minimum": MIN_MEMBERS,
            "roster": listed["roster"],
            "with_any_data": listed["members_with_data"],
        },
        "withheld": _why(info, record),
        "measured": MEASURED,
        "method": METHOD,
        "zero_and_missing": info.zero,
        "derivation": info.note,
        "source": "Google Health daily series",
        "limitations": list(LIMITS),
    }
    if record["sufficient"]:
        stats = record["stats"]
        out |= {
            "change": _change(info, stats["median_change"]),
            "most_moved": stats["most_moved"],
            "most_means": most_means(stats["most_share"]),
        } | _usual_and_week(metric, stats)
        if "usual" in out:
            out["usual_means"] = USUAL_MEANS
    return out


# Daily figures (docs/team-metrics.md, section 5): one date, live, today partial.

# Complete once the night is over, so today's can be compared with usual: the night's sleep and
# HRV, Fitbit's resting heart rate for the date, and recovery, built from those. Every other
# metric is a running total or covers the waking day, so today's is unfinished and a comparison
# would read as a drop.
NIGHT_METRICS = frozenset(
    {m.key for m in CATALOG if m.category == "Sleep"}
    | {"hrv_ms", "resting_hr", "respiratory_rate", "skin_temp_variation_c", "recovery_score"}
)
UNFINISHED = (
    "Today is not over, so this is not compared with usual yet. No comparison is returned; "
    "this neither establishes nor rules out a drop, and does not explain missing readings. "
    "A different day's baseline must be obtained with a separate call for that day."
)


def _with_id(record: Evidence, team: Team) -> dict:
    """The record with an id that is a hash of its public content and team: a day is not stored,
    so equal results share an id in the app and MCP, and a changed result gets a new one."""
    payload = record.model_dump(mode="json", exclude={"id"})
    payload["team"] = str(team.id)
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:16]
    return record.model_copy(update={"id": digest}).model_dump(mode="json")


def _day_change(frame, metric: ExplorerMetric, day: date, usual: Window) -> float | None:
    """One member's reading on `day` minus their own mean over `usual`, in shown units; None
    without the reading or with fewer than MIN_BASELINE_DAYS days of it before."""
    if metric.key not in frame.columns:
        return None
    column = frame[metric.key]
    today = column.get(pd.Timestamp(day))
    before = column.loc[pd.Timestamp(usual.start) : pd.Timestamp(usual.end)].dropna()
    if today is None or not math.isfinite(today) or len(before) < MIN_BASELINE_DAYS:
        return None
    return (float(today) - float(before.mean())) * metric.scale


def daily_metrics(
    db: Session, team: Team, day: date, today: date, tz: tzinfo, metric: str | None = None
) -> dict:
    """Each metric on one local calendar day: the median reading, and the median of members'
    changes from their own 28 days before, each from at least MIN_MEMBERS members who agreed to
    daily figures and had joined by that day. Today's unfinished metrics are not compared."""
    members = db.scalars(
        select(TeamMembership).where(
            TeamMembership.team_id == team.id,
            TeamMembership.left_at.is_(None),
            TeamMembership.consent_version == CONSENT_VERSION,
        )
    )
    catalog = [BY_KEY[metric]] if metric else list(CATALOG)
    partial = day == today
    usual = Window(start=day - timedelta(days=BASELINE_DAYS), end=day - timedelta(days=1))
    values: dict[str, list[float]] = {m.key: [] for m in catalog}
    changes: dict[str, list[float]] = {m.key: [] for m in catalog}
    for membership in members:
        joined = membership.joined_at
        if joined.tzinfo is None:  # SQLite stores naive UTC.
            joined = joined.replace(tzinfo=UTC)
        if joined.astimezone(tz).date() > day:
            continue
        frame = load_daily(
            db,
            membership.user_id,
            reports.SOURCE,
            day - timedelta(days=reports.HISTORY_DAYS),
            day + timedelta(days=1),
        )
        if frame.empty or frame.index[-1].date() != day:
            continue
        frame = prepare(frame)
        row = frame.iloc[-1]
        for m in catalog:
            v = row.get(m.key)
            if v is not None and math.isfinite(v):
                values[m.key].append(float(v))
            if (change := _day_change(frame, m, day, usual)) is not None:
                changes[m.key].append(change)
    metrics = []
    for m in catalog:
        readings = values[m.key]
        sufficient = len(readings) >= MIN_MEMBERS
        reading = Evidence(
            tool="team_daily_median",
            metrics=(m.key,),
            windows=(Window(start=day, end=day),),
            n=len(readings),
            sufficient=sufficient,
            stats={"median": round(median(readings), 2)} if sufficient else {},
        )
        compared = None
        if not partial or m.key in NIGHT_METRICS:
            moved = changes[m.key]
            enough = len(moved) >= MIN_MEMBERS
            compared = _with_id(
                Evidence(
                    tool="team_daily_change",
                    metrics=(m.key,),
                    windows=(Window(start=day, end=day), usual),
                    n=len(moved),
                    sufficient=enough,
                    stats={"median_change": round(median(moved), 2)} if enough else {},
                ),
                team,
            )
        metrics.append(
            {
                "metric": m.key,
                "category": m.category,
                "label": m.label,
                "unit": {
                    "bedtime_hour": "hours relative to midnight",
                    "sleep_efficiency": "%",
                }.get(m.key, m.unit),
                "evidence": _with_id(reading, team),
                "change_unit": m.unit,
                "change": compared,
                "change_note": None if compared else UNFINISHED,
            }
        )
    return {
        "day": day.isoformat(),
        "partial": partial,
        "minimum_members": MIN_MEMBERS,
        "usual": {"start": usual.start.isoformat(), "end": usual.end.isoformat()},
        "metrics": metrics,
    }
