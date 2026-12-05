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

from app.analysis.evidence import Evidence, Window
from app.analysis.team import team_info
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


def breakdown(changes: list[Evidence], load: list[Evidence], week: Window) -> Evidence:
    """One record for the week: which load and recovery figures moved, and what lined up with them.

    `changes` are the week's team_change records (team_statistics), `load` its calendar records
    (coach.week_load)."""
    moved = {e.metrics[0]: e for e in changes if e.metrics and _team_change_moved(e)}
    wellbeing = [m for m in WELLBEING if m in moved]
    activity = {m: _direction(moved[m]) for m in ACTIVITY if m in moved}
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
            "own_activity": {team_info(m).label: way for m, way in activity.items()},
            "work_calendar_busier": [LOAD[m][0] for m in busier] if calendars else None,
            "calendars_connected": calendars,
            "sentence": say,
        },
    )
