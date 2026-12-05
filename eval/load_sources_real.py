"""Does "the team's own activity rose" (app.teams.load_sources) match what real people logged?

PMData's participants logged every training session with its effort and minutes (pmsys/srpe.csv),
which the app never reads: an outside check. All PMData people with enough days form one team;
for every week with a 28-day history, code decides as in the app whether the team's own activity
(Active Zone Minutes, steps) clearly rose, and what lined up with any load or recovery move. The
logged training of that week, against each person's own previous four weeks, is the outside truth.

Free (no model). Nothing personal is written: counts, medians and a test per label.

    PYTHONPATH=backend:eval python eval/load_sources_real.py
"""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import mannwhitneyu, spearmanr

from app.analysis.evidence import Window
from app.analysis.team import team_statistics
from app.teams import load_sources
from app.teams.agent import _direction, _team_change_moved
from real_data import MIN_DAYS, PMDATA, load_pmdata, training_load

OUT = Path(f"eval/results/load_sources_real_{date.today():%Y-%m-%d}.json")
HISTORY = 28


# Fitbit's activity type ids for walks, runs and hikes (the export's names follow the account's
# language; the ids do not).
ON_FOOT_IDS = {90013, 90009, 90012}


def with_workouts(person: str, frame: pd.DataFrame) -> pd.DataFrame:
    """The person's Fitbit exercise log as the sync stores it (app.sync.daily._workouts): active
    minutes a day by start day, 0 on a day with steps and no session. PMData's start times carry no
    offset and are taken as the day written."""
    path = PMDATA / person / "fitbit" / "exercise.json"
    frame = frame.copy()
    if not path.exists():
        return frame
    minutes: dict[pd.Timestamp, float] = {}
    on_foot: dict[pd.Timestamp, float] = {}
    for row in json.loads(path.read_text()):
        day = pd.Timestamp(row["startTime"][:10])
        active = (row.get("activeDuration") or 0) / 60000
        minutes[day] = minutes.get(day, 0.0) + active
        if row.get("activityTypeId") in ON_FOOT_IDS:
            on_foot[day] = on_foot.get(day, 0.0) + active
    worn = frame["steps"].notna()
    for column, values in (("workout_minutes", minutes), ("on_foot_minutes", on_foot)):
        series = pd.Series(values, dtype=float).reindex(frame.index)
        frame[column] = series.where(series.notna(), np.where(worn, 0.0, np.nan))
    return frame


def logged_change(load: pd.Series, week: Window) -> float | None:
    """A person's logged training that week minus their weekly average of the four weeks before;
    None without any log in those five weeks."""
    if load.empty:
        return None
    start, end = pd.Timestamp(week.start), pd.Timestamp(week.end)
    before = load[(load.index >= start - timedelta(days=HISTORY)) & (load.index < start)]
    this = load[(load.index >= start) & (load.index <= end)]
    if before.empty and this.empty:
        return None
    return float(this.sum() - before.sum() / 4)


def own_change(frame: pd.DataFrame, metric: str, week: Window) -> float | None:
    """A person's daily average that week minus their daily average of the four weeks before."""
    start, end = pd.Timestamp(week.start), pd.Timestamp(week.end)
    values = frame[metric]
    before = values[(values.index >= start - timedelta(days=HISTORY)) & (values.index < start)]
    this = values[(values.index >= start) & (values.index <= end)]
    if before.count() < 14 or this.count() < 4:
        return None
    return float(this.mean() - before.mean())


def main() -> None:
    people = {
        p: with_workouts(p, f)
        for p, f in load_pmdata().items()
        if f["steps"].notna().sum() >= MIN_DAYS
    }
    logs = {p: training_load(p) for p in people}
    first = min(f.index.min() for f in people.values()).date() + timedelta(days=HISTORY)
    last = max(f.index.max() for f in people.values()).date()
    monday = first + timedelta(days=(7 - first.weekday()) % 7)
    weeks = []
    while monday + timedelta(days=6) <= last:
        week = Window(start=monday, end=monday + timedelta(days=6))
        monday += timedelta(days=7)
        stats = team_statistics(list(people.values()), week)
        if not stats.changes:
            continue  # fewer than five members with data that week
        workouts = load_sources.workout_changes(list(people.values()), week)
        record = load_sources.breakdown(stats.changes, [], week, workouts)
        rose = any(
            e.metrics[0] in load_sources.ACTIVITY and _team_change_moved(e) and _direction(e) == "up"
            for e in stats.changes
        )
        change = {
            e.metrics[0]: e.stats.get("median_change")
            for e in [*stats.changes, *workouts]
            if e.metrics and e.metrics[0] in (*load_sources.ACTIVITY, *load_sources.WORKOUTS)
        }
        logged = [c for p in people if (c := logged_change(logs[p], week)) is not None]
        weeks.append(
            {
                "week": week,
                "rose": rose,
                "label": record.stats["lined_up_with"],
                "members": record.n,
                "logged_median": float(np.median(logged)) if len(logged) >= 5 else None,
                "activity": record.stats["own_activity"],
                **{
                    f"{m}_change": change.get(m)
                    for m in (*load_sources.ACTIVITY, *load_sources.WORKOUTS)
                },
                "workouts_read": record.stats["workouts_read"],
                "workouts_named": "own workouts" in record.stats["sentence"],
            }
        )
    read = [w for w in weeks if w["logged_median"] is not None]
    up = [w["logged_median"] for w in read if w["rose"]]
    other = [w["logged_median"] for w in read if not w["rose"]]
    test = (
        mannwhitneyu(up, other, alternative="greater")
        if up and other
        else None
    )
    # Without the threshold: does the team's weekly change in activity follow what people logged?
    follows = {}
    for metric in (*load_sources.ACTIVITY, *load_sources.WORKOUTS):
        pairs = [
            (w[f"{metric}_change"], w["logged_median"])
            for w in read
            if w[f"{metric}_change"] is not None
        ]
        if len(pairs) >= 5:
            rho = spearmanr([a for a, _ in pairs], [b for _, b in pairs])
            follows[metric] = {
                "weeks": len(pairs),
                "spearman_rho": round(float(rho.statistic), 3),
                "p": round(float(rho.pvalue), 4),
            }
    # The same per person-week: the input itself, with many more pairs.
    for metric in (*load_sources.ACTIVITY, *load_sources.WORKOUTS):
        pairs = []
        for p, frame in people.items():
            for w in weeks:
                week = w["week"]
                a, b = own_change(frame, metric, week), logged_change(logs[p], week)
                if a is not None and b is not None:
                    pairs.append((a, b))
        rho = spearmanr([a for a, _ in pairs], [b for _, b in pairs])
        follows[f"{metric}_per_person_week"] = {
            "pairs": len(pairs),
            "spearman_rho": round(float(rho.statistic), 3),
            "p": float(f"{rho.pvalue:.2g}"),
        }
    labels = {}
    for w in weeks:
        labels[w["label"]] = labels.get(w["label"], 0) + 1
    result = {
        "run": datetime.now(UTC).isoformat(timespec="seconds"),
        "people": len(people),
        "weeks": len(weeks),
        "weeks_with_logs": len(read),
        "activity_rose_weeks": len(up),
        "other_weeks": len(other),
        "logged_change_median_when_rose": float(np.median(up)) if up else None,
        "logged_change_median_otherwise": float(np.median(other)) if other else None,
        "mann_whitney_greater_p": float(test.pvalue) if test else None,
        "labels": labels,
        "weeks_with_team_workout_figures": sum(w["workouts_read"] for w in weeks),
        "weeks_workouts_named": sum(w["workouts_named"] for w in weeks),
        "activity_when_a_source_was_named": [w["activity"] for w in weeks if w["activity"]],
        "team_activity_change_follows_logged_training": follows,
        "note": "Logged training: effort x minutes (session RPE), team median of each person's "
        "week minus their weekly average of the four weeks before. One team, every PMData person "
        "with 28+ days of steps; no calendars, so the work side is never read. Workouts: each "
        "person's Fitbit exercise log (exercise.json), as the sync stores it.",
    }
    for w in weeks:
        w.pop("week")
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    main()
