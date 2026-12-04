"""The bundle of real research participants for the production demo (app/teams/research.py).

Run from the repository root, on the machine that holds the datasets:

    PYTHONPATH=backend:eval python eval/demo_research_bundle.py [--today YYYY-MM-DD]

It writes `data/demo/research_bundle.json.gz` (git-ignored: it holds the participants' days) and
prints counts only. `python -m app.teams research-teams <bundle>` makes the teams from it.

Fixed before any team, report or alert was looked at (2026-12-03):

- **Datasets**: LifeSnaps (Yfantidou et al., Scientific Data 2022; CC BY 4.0;
  https://zenodo.org/records/7229547), everyone with enough sleep and steps (`real_data`), with
  skin temperature as in `sick_alert_real`; PMData (Thambawita et al., MMSys 2020; CC BY 4.0;
  https://datasets.simula.no/pmdata/), all 16. The people were never coworkers: we form the
  teams, as in `eval/varied_teams.py`.
- **The week shown as last week**: per dataset, the Monday-to-Sunday week in which the most
  people are covered, where covered means at least 5 days worn 10 hours or more in the week and
  at least 14 nights of sleep in the 28 days before. The week needs 28 days of the dataset
  before it and 6 days after it (data to the day before the demo). Ties go to the later week.
  Nothing about reports or alerts enters the choice.
- **Dates**: every day of a dataset moves forward by the same whole number of weeks, so that
  week becomes the last full week before `--today`; weekdays stay right. Days from `--today` on
  are dropped. Values are never changed; missing readings stay missing.
- **Teams**: the covered people of each dataset, sorted by key, shuffled with `SEED`, then cut
  in the order of `TEAMS`. People not covered, and covered people past the last team, are left
  out. Nobody is in two teams. The sizes were first 4, 6, 13 and 20 (LifeSnaps) and 10 (PMData);
  only 30 LifeSnaps and 15 PMData people are covered in their chosen weeks, so they were set to
  4, 6, 8 and 12, and 15, before any team was made.
- **Changed 2026-12-04, after the teams had been shown** (so not a rule fixed beforehand):
  Fitbit records heart rate variability, breathing rate and skin temperature only on some
  devices, so in a random cut most LifeSnaps teams fell below 5 people on them and the demo
  never showed them. Now each LifeSnaps team says whether it needs those three night metrics
  (`NIGHT`): such a team is cut first, from the covered people who have all three in the shown
  week and the 28 days before (the app's own rule, `member_means`); the other teams are cut from
  everyone left. The shuffle and `SEED` are unchanged. 16 of the 30 covered people have all
  three, so the sizes are Elm 10 and Douglas 6 (all three), Birch 10 and Aspen 4 (any). Values
  are still never changed and missing readings stay missing.
- **Columns**: the metrics the app reads, as the datasets name them; no score is carried over
  (the app computes its own) and PMData's reported training load is left out.
"""

import argparse
import gzip
import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import real_data
from app.analysis.team import member_means, prepare, week_of
from app.teams import explorer, reports, research
from sick_alert_real import temperature_by_key

SEED = 20261205
OUT = Path("data/demo/research_bundle.json.gz")
# (name, member email prefix, dataset, size, needs the night metrics), cut in this order from
# each dataset's shuffle: the teams that need the night metrics first.
TEAMS = [
    ("Elm (LifeSnaps research data)", "demo-elm", "lifesnaps", 10, True),
    ("Douglas (LifeSnaps research data)", "demo-douglas", "lifesnaps", 6, True),
    ("Birch (LifeSnaps research data)", "demo-birch", "lifesnaps", 10, False),
    ("Aspen (LifeSnaps research data)", "demo-aspen", "lifesnaps", 4, False),
    ("Cedar (PMData research data)", "demo-cedar", "pmdata", 15, False),
]
# Recorded only by some Fitbit devices: a team that needs them is made of people who have all three.
NIGHT = ("hrv_ms", "respiratory_rate", "skin_temp_variation_c")
WORN_MINUTES = 600
MIN_WORN = 5
MIN_NIGHTS = 14
BEFORE, AFTER = 28, 6
COMPUTED = {"strain", "stress_score", "recovery_score"}
KEEP = ({m.key for m in explorer.CATALOG} - COMPUTED) | {
    "wear_minutes",
    "sedentary_minutes",
}


def covered(frame: pd.DataFrame, monday: date) -> bool:
    week = frame.loc[pd.Timestamp(monday) : pd.Timestamp(monday + timedelta(days=6))]
    before = frame.loc[
        pd.Timestamp(monday - timedelta(days=BEFORE)) : pd.Timestamp(
            monday - timedelta(days=1)
        )
    ]
    worn = int((week.get("wear_minutes", pd.Series(dtype=float)) >= WORN_MINUTES).sum())
    return worn >= MIN_WORN and int(before["sleep_minutes"].notna().sum()) >= MIN_NIGHTS


def choose_week(people: dict[str, pd.DataFrame]) -> tuple[date, list[str]]:
    first = min(f.index.min() for f in people.values()).date()
    last = max(f.index.max() for f in people.values()).date()
    monday = first + timedelta(days=(7 - first.weekday()) % 7)
    while monday - timedelta(days=BEFORE) < first:
        monday += timedelta(days=7)
    best: tuple[int, date, list[str]] | None = None
    while monday + timedelta(days=6 + AFTER) <= last:
        keys = sorted(k for k, f in people.items() if covered(f, monday))
        if best is None or len(keys) >= best[0]:  # ties go to the later week
            best = (len(keys), monday, keys)
        monday += timedelta(days=7)
    if best is None:
        raise SystemExit("No week has enough data before and after it.")
    return best[1], best[2]


def moved(frame: pd.DataFrame, shift: timedelta, today: date) -> pd.DataFrame:
    frame = frame[[c for c in frame.columns if c in KEEP]].copy()
    frame.index = frame.index + shift
    frame = frame[frame.index < pd.Timestamp(today)]
    frame = frame.dropna(how="all")
    full = pd.date_range(frame.index.min(), frame.index.max(), freq="D")
    return frame.reindex(
        full
    )  # one row per day, so the bundle stores a start and a length


def has_night(frame: pd.DataFrame, last_week: date) -> bool:
    """Whether a moved person has every night metric in the shown week and the 28 days before,
    by the same rule the app's figures use."""
    prepared = prepare(frame)
    week = week_of(last_week)
    return all(member_means(prepared, metric, week) is not None for metric in NIGHT)


def member(frame: pd.DataFrame) -> dict:
    values = {
        c: [None if pd.isna(v) else float(v) for v in frame[c]] for c in frame.columns
    }
    return {
        "first": frame.index[0].date().isoformat(),
        "days": len(frame),
        "values": values,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--today", type=date.fromisoformat, default=date.today())
    args = parser.parse_args()
    last_week = reports.last_full_week(args.today).start
    data = {
        "lifesnaps": temperature_by_key(real_data.load_lifesnaps()),
        "pmdata": real_data.load_pmdata(),
    }
    summary, teams = {}, []
    for dataset, people in data.items():
        monday, keys = choose_week(people)
        random.Random(SEED).shuffle(keys)
        shift = timedelta(days=(last_week - monday).days)
        assert shift.days % 7 == 0 and week_of(monday + shift).start == last_week
        wanted = [t for t in TEAMS if t[2] == dataset]
        if sum(t[3] for t in wanted) > len(keys):
            raise SystemExit(
                f"{dataset}: {len(keys)} covered, fewer than the teams need."
            )
        frames_of = {k: moved(people[k], shift, args.today) for k in keys}
        left = list(keys)  # in shuffle order; nobody is in two teams
        at = 0
        for name, prefix, _, size, night in wanted:
            pool = (
                [k for k in left if has_night(frames_of[k], last_week)]
                if night
                else left
            )
            if len(pool) < size:
                raise SystemExit(
                    f"{name}: {len(pool)} people qualify, fewer than {size}."
                )
            chosen = pool[:size]
            left = [k for k in left if k not in chosen]
            frames = [frames_of[k] for k in chosen]
            at += size
            teams.append(
                {
                    "name": name,
                    "prefix": prefix,
                    "dataset": dataset,
                    "members": [member(f) for f in frames],
                }
            )
        summary[dataset] = {
            "people": len(people),
            "covered_in_chosen_week": len(keys),
            "used": at,
            "chosen_week_moved_forward_by_weeks": shift.days // 7,
        }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(OUT, "wt", encoding="utf-8") as handle:
        json.dump({"version": research.BUNDLE_VERSION, "teams": teams}, handle)
    summary["teams"] = {t["name"]: len(t["members"]) for t in teams}
    summary["last_full_week"] = last_week.isoformat()
    summary["bundle_bytes"] = OUT.stat().st_size
    json.dump(summary, sys.stdout, indent=2)
    print()


if __name__ == "__main__":
    main()
