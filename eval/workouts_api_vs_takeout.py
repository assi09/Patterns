"""Do the API's workout minutes per day match Fitbit's own records in the Takeout export?

The sync reads exercise sessions from the Google Health API (`app.sync.daily._workouts`); the
legacy Takeout export has Fitbit's own log of the same sessions (`Global Export Data/exercise-*.json`,
start time, active duration in milliseconds). Over the export's days, this matches each of
Fitbit's records to an API session and compares their active minutes. Read-only; needs a sign-in (`python -m app.sync
connect`). Prints and writes aggregates only: counts and agreement rates, never a day or a value.

    PYTHONPATH=backend python eval/workouts_api_vs_takeout.py
"""

import json
import sys
from collections import Counter
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd

from app.config import settings
from app.sync.client import HealthClient
from app.sync.daily import _seconds
from app.sync.google_auth import token_provider

EXPORT = Path("Takeout/Google Health/Global Export Data")
OUT = Path(f"eval/results/workouts_api_vs_takeout_{date.today():%Y-%m-%d}.json")
MATCH = timedelta(minutes=10)  # an export record and an API session starting this close are one


def _utc(value: str) -> datetime:
    return pd.Timestamp(value).tz_convert("UTC").tz_localize(None).to_pydatetime()


def main() -> int:
    if not EXPORT.exists():
        sys.exit(f"no legacy export at {EXPORT}")
    # The legacy export's exercise start times are in UTC (as its steps file), not local: lined up
    # with the API's sessions, 48 of 61 start within 2 minutes in UTC and none in local time.
    export = [
        (
            datetime.strptime(r["startTime"], "%m/%d/%y %H:%M:%S"),
            (r.get("activeDuration") or 0) / 60000,
            r.get("logType"),
        )
        for f in sorted(EXPORT.glob("exercise-*.json"))
        for r in json.loads(f.read_text())
    ]
    start = min(e[0] for e in export).date() - timedelta(days=1)
    end = max(e[0] for e in export).date() + timedelta(days=2)
    health = HealthClient(token_provider(settings.google_token_file))
    field = "exercise.interval.civil_start_time"
    query = f'{field} >= "{start}T00:00:00" AND {field} < "{end}T00:00:00"'
    api = [
        (
            _utc(p["exercise"]["interval"]["startTime"]),
            (_seconds(p["exercise"].get("activeDuration")) or 0) / 60,
            p.get("dataSource", {}).get("recordingMethod"),
            p["exercise"].get("exerciseType"),
        )
        for p in health.list_points("exercise", filter=query)
    ]
    used: set[int] = set()
    pairs = []
    for record in export:
        near = [(abs(a[0] - record[0]), i) for i, a in enumerate(api) if i not in used]
        best = min(near, default=None)
        if best and best[0] <= MATCH:
            used.add(best[1])
            pairs.append((record, api[best[1]]))
    api_only = [a for i, a in enumerate(api) if i not in used]
    matched = {id(r) for r, _ in pairs}
    export_only = [r for r in export if id(r) not in matched]
    total = sum(a[1] for a in api)
    result = {
        "run": datetime.now(UTC).isoformat(timespec="seconds"),
        "days": (end - start).days,
        "fitbit_records": len(export),
        "api_sessions": len(api),
        "fitbit_records_matched": f"{len(pairs)}/{len(export)}",
        "matched_active_minutes_within_1": f"{sum(abs(r[1] - a[1]) <= 1 for r, a in pairs)}/{len(pairs)}",
        "api_only_sessions": len(api_only),
        "api_only_by_recording": dict(Counter(a[2] for a in api_only)),
        "api_only_share_of_api_minutes": round(sum(a[1] for a in api_only) / total, 3)
        if total
        else None,
        "fitbit_only_records": len(export_only),
        "fitbit_only_by_log_type": dict(Counter(r[2] for r in export_only)),
        "note": "Fitbit's own log (legacy Takeout export) against the API's exercise sessions, "
        "matched one to one by UTC start within 10 minutes. Counts and rates only.",
    }
    OUT.write_text(json.dumps(result, indent=1) + "\n")
    print(json.dumps(result, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
