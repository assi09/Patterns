"""What lined up with a week's load and recovery moves (app/teams/load_sources.py): the team's own
activity, its work calendar, both or neither, decided by code from made-up teams, and shown by the
investigation agent only in code's words."""

from datetime import date, timedelta
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

from app.analysis.evidence import Evidence, Window
from app.analysis.team import team_info, team_statistics
from app.analysis.team_calendar import team_load
from app.synthetic import Step, generate
from app.teams import load_sources
from app.teams.agent import TeamClaim
from app.teams.investigation import lead_with_sources, place_sources, sourced_summary

START = date(2026, 7, 1)
DAYS = 90
WEEK = Window(start=START + timedelta(days=DAYS - 7), end=START + timedelta(days=DAYS - 1))
TRAINING = (  # a hard training week: more active zone minutes and steps
    Step("active_zone_minutes", WEEK.start, 45.0),
    Step("cardio_load", WEEK.start, 120.0),
    Step("steps", WEEK.start, 5000.0),
)
SHORT_NIGHTS = (Step("sleep_minutes", WEEK.start, -80.0),)
BUSY = {"after_hours_minutes": 45.0, "meeting_minutes": 90.0}


def wellbeing(effects, seed: int = 0, size: int = 8) -> list[pd.DataFrame]:
    return [generate(START, DAYS, effects, seed=seed * 100 + i).frame for i in range(size)]


def calendars(busy: dict | None = None, seed: int = 0, size: int = 8) -> list[pd.DataFrame]:
    """Made-up calendars; `busy` adds to the week's working days."""
    frames = []
    days = pd.date_range(START, periods=DAYS, freq="D")
    for i in range(size):
        rng = np.random.default_rng(seed * 100 + i)
        rows = []
        for day in days:
            work = day.weekday() < 5
            row = {
                "meeting_minutes": float(rng.normal(120, 15)) if work else 0.0,
                "meetings": float(rng.integers(3, 6)) if work else 0.0,
                "after_hours_minutes": float(rng.normal(10, 3)) if work else 0.0,
                "back_to_back": float(rng.integers(0, 2)) if work else 0.0,
                "focus_minutes": float(rng.normal(180, 20)) if work else 0.0,
                "out_of_office": 0.0,
            }
            if busy and work and WEEK.start <= day.date() <= WEEK.end:
                for metric, extra in busy.items():
                    row[metric] += extra
            rows.append(row)
        frames.append(pd.DataFrame(rows, index=days).clip(lower=0))
    return frames


def lined(effects, calendar: list[pd.DataFrame] | None, seed: int = 0):
    changes = team_statistics(wellbeing(effects, seed), WEEK).changes
    load = team_load(calendar, WEEK) if calendar is not None else []
    return load_sources.breakdown(changes, load, WEEK)


@pytest.mark.parametrize(
    ("effects", "busy", "expected"),
    [
        (TRAINING, None, "activity"),
        (SHORT_NIGHTS, BUSY, "work"),
        (TRAINING + SHORT_NIGHTS, BUSY, "both"),
        (SHORT_NIGHTS, None, "neither"),
    ],
)
def test_it_tells_the_teams_own_activity_from_its_work_calendar(effects, busy, expected):
    record = lined(effects, calendars(busy))

    assert record.stats["lined_up_with"] == expected, record.stats
    assert record.metrics  # a load or recovery figure moved
    sentence = record.stats["sentence"]
    assert "lined up with" in sentence or sentence.startswith("Neither")
    assert not any(word in sentence.lower() for word in ("because", "due to", "caused"))


def test_without_enough_calendars_it_says_the_work_side_cannot_be_read():
    training = lined(TRAINING, calendars(size=4))  # fewer than five calendars
    nights = lined(SHORT_NIGHTS, None)

    assert training.stats["lined_up_with"] == "activity_work_unknown"
    assert training.stats["work_calendar_busier"] is None
    assert nights.stats["lined_up_with"] == "steady_work_unknown"
    assert "too few calendars" in nights.stats["sentence"]


def test_a_steady_team_has_nothing_to_explain():
    record = lined((), calendars())

    assert record.stats["lined_up_with"] == load_sources.NOTHING
    assert record.metrics == ()


def test_calm_teams_are_rarely_given_a_source_over_many_seeds():
    """No planted change: a team is told its activity or work lined up with a move in at most a
    few of 30 made-up teams (the report's own change rule, corrected for its tests)."""
    named = sum(
        lined((), calendars(seed=seed), seed=seed).stats["lined_up_with"]
        in ("activity", "work", "both")
        for seed in range(30)
    )
    assert named <= 2


def test_a_planted_training_week_is_found_over_many_seeds():
    found = [
        lined(TRAINING, calendars(seed=seed), seed=seed).stats["lined_up_with"]
        for seed in range(20)
    ]
    assert found.count("activity") >= 18, found
    assert "work" not in found


def test_a_planted_busy_week_is_never_put_down_to_activity():
    found = [
        lined(SHORT_NIGHTS, calendars(BUSY, seed=seed), seed=seed).stats["lined_up_with"]
        for seed in range(20)
    ]
    assert found.count("work") >= 18, found
    assert not {"activity", "both"} & set(found)


def test_the_summary_keeps_no_sentence_putting_the_load_on_the_wrong_side():
    record = lined(TRAINING, calendars())
    assert record.stats["lined_up_with"] == "activity"

    class Claim:
        text = "Strain rose this week."

    summary = (
        "Strain rose as meetings piled up. Steps and workouts rose the same week. "
        "Meetings were steady."
    )
    kept = sourced_summary(summary, record, [Claim()])

    assert "meetings piled up" not in kept
    assert "workouts rose" in kept and "Meetings were steady." in kept


def test_a_busy_week_keeps_no_sentence_blaming_workouts():
    record = lined(SHORT_NIGHTS, calendars(BUSY))
    assert record.stats["lined_up_with"] == "work"

    class Claim:
        text = "Time asleep fell."

    kept = sourced_summary("Sleep fell as workouts rose. Meetings rose too.", record, [Claim()])

    assert kept == "Meetings rose too."


class Box:
    """The investigation's tool box, as far as place_sources reads it."""

    def __init__(self, record):
        self.record, self.evidence = record, {}

    def sources(self):
        return self.record

    def _keep(self, records):
        for record in records:
            self.evidence[record.id] = record


def claim(text, kind="change", ids=("e1",)):
    return TeamClaim(text=text, kind=kind, evidence_ids=list(ids))


def test_code_leads_the_summary_with_what_lined_up_when_no_finding_shows_it():
    record = lined(TRAINING, calendars())
    box = Box(record)
    found = place_sources([claim("Strain rose this week.")], box)

    summary = lead_with_sources("Watch strain next week.", box, found)

    assert [c.text for c in found] == ["Strain rose this week."]  # no finding's place taken
    assert summary == f"{record.stats['sentence']} Watch strain next week."
    assert record.id in box.evidence  # kept with the report, to be read against it


def test_three_change_findings_keep_their_places_and_the_summary_still_says_what_lined_up():
    record = lined(SHORT_NIGHTS, calendars(BUSY))
    box = Box(record)
    changes = [
        claim("Time asleep fell."),
        claim("Recovery fell."),
        claim("Evening boundary is worth considering.", "action", ("p1",)),
    ]

    found = place_sources(changes, box)

    assert [c.text for c in found] == [c.text for c in changes]
    assert lead_with_sources("", box, found) == record.stats["sentence"]


def test_it_leaves_codes_sentence_to_the_summary_and_drops_a_finding_on_the_wrong_side():
    record = lined(SHORT_NIGHTS, calendars(BUSY))  # work, not activity
    box = Box(record)
    box._keep([record])
    found = [
        claim("Busy week.", "value", (record.id,)),
        claim("Busy week again.", "value", (record.id,)),
        claim("Time asleep fell as workouts rose."),
        claim("Time asleep fell; steps were steady."),
    ]

    placed = place_sources(found, box)

    # Code's sentence goes to the summary (lead_with_sources); the steady-steps finding stays.
    assert [c.text for c in placed] == ["Time asleep fell; steps were steady."]
    assert lead_with_sources("", box, placed) == record.stats["sentence"]


def test_nothing_is_added_when_no_load_or_recovery_figure_moved():
    record = lined((), calendars())
    box = Box(record)

    found = place_sources([claim("Steps held steady.")], box)

    assert [c.text for c in found] == ["Steps held steady."]
    assert lead_with_sources("A steady week.", box, found) == "A steady week."


def test_a_finding_showing_it_is_not_repeated_in_the_summary():
    record = lined(SHORT_NIGHTS, calendars(BUSY))
    box = Box(record)
    box._keep([record])

    found = place_sources([claim("Busy.", "value", (record.id,))], box)  # the only finding

    assert [c.text for c in found] == [record.stats["sentence"]]
    assert lead_with_sources("Watch sleep.", box, found) == "Watch sleep."


def test_a_run_of_weeks_is_not_read_as_a_workout():
    record = lined(SHORT_NIGHTS, calendars(BUSY))

    kept = sourced_summary("If the run lasts, sleep may keep falling.", record, [])

    assert kept == "If the run lasts, sleep may keep falling."


def test_the_longest_sentence_fits_in_a_finding():
    labels = [team_info(m).label for m in load_sources.WELLBEING]
    changes = [
        Evidence(
            tool="team_change",
            metrics=(metric,),
            windows=(WEEK,),
            n=8,
            sufficient=True,
            stats={},
        )
        for metric in (*load_sources.WELLBEING, *load_sources.ACTIVITY)
    ]
    workouts = [
        Evidence(
            tool="team_change",
            metrics=(metric,),
            windows=(WEEK,),
            n=8,
            sufficient=True,
            stats={"median_change": 30.0, "median_standardized_change": 1.0},
        )
        for metric in load_sources.WORKOUTS
    ]
    with (
        patch.object(load_sources, "_team_change_moved", return_value=True),
        patch.object(load_sources, "_direction", return_value="up"),
        patch.object(load_sources.coach, "moved", return_value=dict.fromkeys(load_sources.BUSIER)),
    ):
        record = load_sources.breakdown(changes, [changes[0]], WEEK)
        with patch.object(load_sources, "_workout_moved", return_value="up"):
            sessions = load_sources.breakdown(changes, [changes[0]], WEEK, workouts)

    assert len(sessions.stats["sentence"]) <= 300 and "own workouts" in sessions.stats["sentence"]
    assert record.stats["lined_up_with"] == "both"
    assert len(record.stats["sentence"]) <= 300
    assert labels[0].lower() in record.stats["sentence"]
    TeamClaim(text=record.stats["sentence"], kind="value", evidence_ids=[record.id])


# Workout sessions (app.sync.daily._workouts): Fitbit's exercise log, when synced


def with_workouts(frames, seed: int = 0, trained: int = 0, start: date | None = None):
    """Made-up workout minutes a day: a session on about a third of days (40 min, half of them
    walks and runs); from `start`, `trained` more members out of each frame's own on most days."""
    out = []
    for i, frame in enumerate(frames):
        rng = np.random.default_rng(10_000 + seed * 100 + i)
        days = len(frame)
        session = rng.random(days) < 0.33
        minutes = np.where(session, np.clip(rng.normal(40, 10, days), 10, None), 0.0)
        on_foot = np.where(rng.random(days) < 0.5, minutes, 0.0)
        frame = frame.copy()
        frame["workout_minutes"], frame["on_foot_minutes"] = minutes, on_foot
        if start is not None and i < trained:
            later = frame.index >= pd.Timestamp(start)
            extra = np.where(
                rng.random(days) < 0.85, np.clip(rng.normal(50, 10, days), 20, None), 0
            )
            frame.loc[later, "workout_minutes"] += extra[later]
            frame.loc[later, "on_foot_minutes"] += extra[later]
        out.append(frame)
    return out


def lined_with_workouts(effects, calendar, seed=0, trained=0, size=8):
    frames = with_workouts(wellbeing(effects, seed, size), seed, trained, WEEK.start)
    changes = team_statistics(frames, WEEK).changes
    load = team_load(calendar, WEEK) if calendar is not None else []
    workouts = load_sources.workout_changes(frames, WEEK)
    return load_sources.breakdown(changes, load, WEEK, workouts)


STRAIN_UP = TRAINING  # workouts raise heart-rate zones, so strain and AZM rise with them


def test_a_week_of_more_workouts_is_named_as_the_teams_own_workouts():
    record = lined_with_workouts(STRAIN_UP, calendars(), trained=8)

    assert record.stats["lined_up_with"] == "activity", record.stats
    assert "a rise in its own workouts, including walks and runs" in record.stats["sentence"]
    assert record.stats["own_activity"]["Workout time"] == "up"
    assert record.stats["workouts_read"] is True


def test_more_workouts_are_found_over_many_seeds_and_never_put_down_to_work():
    found = [
        lined_with_workouts(STRAIN_UP, calendars(seed=seed), seed=seed, trained=8)
        for seed in range(20)
    ]
    named = [r for r in found if "own workouts" in r.stats["sentence"]]
    assert len(named) >= 18, [r.stats["sentence"] for r in found]
    assert not any(r.stats["lined_up_with"] in ("work", "both") for r in found)


def test_ordinary_workout_weeks_are_rarely_named_over_many_seeds():
    """Workouts as usual and a busier calendar with shorter nights: workouts named in at most 2
    of 30 teams, and the week still put down to the calendar."""
    found = [
        lined_with_workouts(SHORT_NIGHTS, calendars(BUSY, seed=seed), seed=seed)
        for seed in range(30)
    ]
    assert sum("own workouts" in r.stats["sentence"] for r in found) <= 2
    assert sum(r.stats["lined_up_with"] == "work" for r in found) >= 27


def test_with_too_few_members_syncing_workouts_it_reads_azm_and_steps_as_before():
    frames = wellbeing(TRAINING, size=8)
    frames = [*with_workouts(frames[:4], trained=4, start=WEEK.start), *frames[4:]]
    workouts = load_sources.workout_changes(frames, WEEK)
    record = load_sources.breakdown(
        team_statistics(frames, WEEK).changes, team_load(calendars(), WEEK), WEEK, workouts
    )

    assert record.stats["workouts_read"] is False  # four members with workouts: no team figure
    assert "Active Zone Minutes and steps" in record.stats["sentence"]
    assert "workouts" not in record.stats["sentence"]


def test_fewer_than_five_members_give_no_workout_figure_at_all():
    assert load_sources.workout_changes(with_workouts(wellbeing((), size=4)), WEEK) == []
