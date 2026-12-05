"""What lined up with a week's change in the team's load and recovery: the team's own activity, its
work calendar, both or neither (docs/load-sources.md).

A rise in strain or resting heart rate, or a drop in HRV, sleep or recovery, can come from a hard
training week as easily as from work. Before a supervisor reads it as work, this says whether the
team's own activity (active zone minutes, steps) clearly moved the same week, and whether its work
calendar was clearly busier (more time in meetings, after hours or back to back, less focus time).

Code decides everything here, from team figures of at least five people, by the rules the report
and the coach already use: a wellbeing or activity metric counts only when it moved for the team
(`_team_change_moved`: real, and big and broad enough), and the calendar only when it clearly moved
(`coach.moved`). The sentence is written here too, and says "lined up with", never "because": two
things moving in the same week is not a cause. The investigation agent may show it, never reword
it (app.teams.investigation).
"""

import pandas as pd

from app.analysis.evidence import Evidence, Window
from app.analysis.screen import FDR, benjamini_hochberg
from app.analysis.team import (
    MIN_MEMBERS,
    WORTHWHILE_SD,
    member_change,
    team_change,
    team_info,
)
from app.analysis.team_calendar import LOAD
from app.teams import coach
from app.teams.agent import _direction, _team_change_moved

TOOL = "team_load_sources"
# Load and recovery figures a supervisor might read as work: what is explained.
WELLBEING = (
    "strain",
    "stress_score",
    "hrv_ms",
    "resting_hr",
    "recovery_score",
    "sleep_minutes",
)
ACTIVITY = ("active_zone_minutes", "steps")  # the team's own activity, from every member's Fitbit
# Workout sessions from Fitbit's exercise log (app.sync.daily._workouts), read where at least five
# members have them; then they name the activity. Not report metrics, so they raise no alert.
WORKOUTS = ("workout_minutes", "on_foot_minutes")
WORKOUT_LABELS = {"workout_minutes": "Workout time", "on_foot_minutes": "Walks and runs"}
# The smallest team change worth telling, as the report's floors (team.WORTHWHILE_FLOOR): ten
# minutes a day on average, seventy a week, about one more session of a usual length.
WORKOUT_FLOOR = {"workout_minutes": 10.0, "on_foot_minutes": 10.0}
LABELS = ("activity", "work", "both", "neither", "activity_work_unknown", "steady_work_unknown")
NOTHING = "nothing_moved"
BUSIER = {  # how each calendar figure reads when it moved the loading way (coach.WATCHED)
    "meeting_minutes": "more time in meetings",
    "after_hours_minutes": "more meetings after hours",
    "back_to_back": "more back-to-back meetings",
    "focus_minutes": "less focus time",
}


def _lower(label: str) -> str:
    """'Time asleep' -> 'time asleep', but 'Active Zone Minutes' stays."""
    return label[0].lower() + label[1:] if label[1:] == label[1:].lower() else label


def _listed(labels: list[str]) -> str:
    labels = [_lower(label) for label in labels]
    if not labels:
        return ""
    return ", ".join(labels[:-1]) + (" and " if len(labels) > 1 else "") + labels[-1]


def workout_changes(frames: list[pd.DataFrame], week: Window) -> list[Evidence]:
    """The team's change in workout time and in walks and runs, as the report's team changes:
    each member's week against their 28 days before, tested across members and corrected for the
    two tests. A member without the columns, or with no workout at all in those 28 days (no spread
    to scale by), is not counted. Nothing below MIN_MEMBERS."""
    if len(frames) < MIN_MEMBERS:
        return []
    found = []
    for metric in WORKOUTS:
        changes = [c for frame in frames if (c := member_change(frame, metric, week)) is not None]
        found.append(team_change(changes, metric, week))
    tested = [e for e in found if e.sufficient]
    adjusted = dict(
        zip(
            (e.id for e in tested),
            benjamini_hochberg([e.stats["p_value"] for e in tested]),
            strict=True,
        )
    )
    return [
        e.model_copy(update={"stats": {**e.stats, "p_value_adjusted": round(adjusted[e.id], 6)}})
        if e.id in adjusted
        else e
        for e in found
    ]


def _workout_moved(record: Evidence) -> str | None:
    """ "up" or "down" when the team's workouts moved by the report's rule (real after correction,
    big and broad), else None."""
    stats = record.stats
    if not record.sufficient or stats.get("p_value_adjusted", 1.0) >= FDR:
        return None
    way = "up" if stats["median_change"] > 0 else "down"
    big = abs(stats["median_change"]) >= WORKOUT_FLOOR[record.metrics[0]]
    typical = abs(stats.get("median_standardized_change", 0.0)) >= WORTHWHILE_SD
    return way if big and typical and stats.get("most_moved") == way else None


def breakdown(
    changes: list[Evidence],
    load: list[Evidence],
    week: Window,
    workouts: list[Evidence] | None = None,
) -> Evidence:
    """One record for the week: which load and recovery figures moved, and what lined up with them.

    `changes` are the week's team_change records (team_statistics), `load` its calendar records
    (coach.week_load), `workouts` the team's workout changes (workout_changes), when synced."""
    moved = {e.metrics[0]: e for e in changes if e.metrics and _team_change_moved(e)}
    wellbeing = [m for m in WELLBEING if m in moved]
    activity = {m: _direction(moved[m]) for m in ACTIVITY if m in moved}
    sessions = {e.metrics[0]: way for e in workouts or () if (way := _workout_moved(e))}
    read_sessions = any(e.sufficient for e in workouts or ())
    calendars = any(e.sufficient for e in load)
    busier = list(coach.moved(load)) if calendars else []
    members = max((e.n for e in changes), default=0)

    if not wellbeing:
        lined, say = NOTHING, "No load or recovery figure moved for the team this week."
    else:
        labels = [team_info(m).label for m in wellbeing]
        if len(labels) > 3:  # a finding holds 300 characters
            labels = [*labels[:2], f"{len(labels) - 2} more load and recovery figures"]
        what = _listed(labels)
        if sessions:  # the workouts themselves, more telling than their traces in AZM and steps
            ways = set(sessions.values())
            went = "a rise" if ways == {"up"} else "a drop" if ways == {"down"} else "a change"
            walks = ", including walks and runs" if "on_foot_minutes" in sessions else ""
            own_said = f"{went} in its own workouts{walks}"
            activity = {**activity, **sessions}
        else:
            ways = set(activity.values())
            went = "a rise" if ways == {"up"} else "a drop" if ways == {"down"} else "a change"
            own = _listed([team_info(m).label for m in activity]) if activity else ""
            own_said = f"{went} in its own activity ({own})"
        work_said = f"a busier work calendar ({_listed([BUSIER[m] for m in busier])})"
        if not calendars:
            if activity:
                lined = "activity_work_unknown"
                say = (
                    f"The week the team's {what} moved lined up with {own_said}; too few "
                    "calendars were connected to read the work side."
                )
            else:
                lined = "steady_work_unknown"
                say = (
                    f"The team's own activity was steady the week its {what} moved; too few "
                    "calendars were connected to read the work side."
                )
        elif activity and busier:
            lined = "both"
            say = f"The week the team's {what} moved lined up with both {own_said} and {work_said}."
        elif activity:
            lined = "activity"
            say = (
                f"The week the team's {what} moved lined up with {own_said}; its work calendar "
                "was steady."
            )
        elif busier:
            lined = "work"
            say = (
                f"The week the team's {what} moved lined up with {work_said}; its own activity "
                "was steady."
            )
        else:
            lined = "neither"
            say = (
                f"Neither the team's own activity nor its work calendar clearly moved the week "
                f"its {what} moved."
            )
    return Evidence(
        tool=TOOL,
        metrics=tuple(wellbeing),
        windows=(week,),
        n=members,
        sufficient=members > 0,
        stats={
            "lined_up_with": lined,
            "moved": [team_info(m).label for m in wellbeing],
            "own_activity": {
                WORKOUT_LABELS.get(m) or team_info(m).label: way for m, way in activity.items()
            },
            "workouts_read": read_sessions,
            "work_calendar_busier": [LOAD[m][0] for m in busier] if calendars else None,
            "calendars_connected": calendars,
            "sentence": say,
        },
    )
