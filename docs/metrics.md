# Daily metrics

> Which of these the live sync provides, and which the team product uses, metric by metric: [team-metrics.md](team-metrics.md).

Every column in the daily table produced by `backend/app/ingest/takeout.py`, where it comes from in
a Google Takeout ("Google Health") export, and how it was checked against what Fitbit reports.

**Fitbit** means the value is one Fitbit itself computes and shows in its app. **Derived** means we
compute it from Fitbit data; derived columns are data-quality signals or convenience features, not
Fitbit metrics.

Paths are relative to `Google Health/`. `PA/` is `Physical Activity_GoogleData/`, `GED/` is
`Global Export Data/`. Intraday values are timestamped in UTC and summed per day in the user's
timezone; daily values are keyed by calendar date.

## Activity

| Column | Unit | Source | Kind | How it is built |
|---|---|---|---|---|
| `steps` | steps | `PA/Steps` | Fitbit | intraday, summed per local day |
| `calories` | kcal | `PA/Calories` | Fitbit | intraday, summed per local day (includes resting burn) |
| `distance_km` | km | `PA/Distance` | Fitbit | intraday meters, summed per local day, / 1000 |
| `active_zone_minutes` | min | `PA/Active Zone Minutes` | Fitbit | intraday, summed; cardio and peak minutes already count 2 in the export; 0 on worn days with no zone minutes |
| `cardio_load` | load | `PA/Cardio Load` | Fitbit | intraday `total` (workout + background), summed per local day |
| `sedentary_minutes` | min | `GED/sedentary_minutes-*.json` | Fitbit | Fitbit's daily total; days with a full 1440 sedentary minutes mean no device data and are dropped |
| `lightly_active_minutes` | min | `GED/lightly_active_minutes-*.json` | Fitbit | Fitbit's daily total |
| `moderately_active_minutes` | min | `GED/moderately_active_minutes-*.json` | Fitbit | Fitbit's daily total |
| `very_active_minutes` | min | `GED/very_active_minutes-*.json` | Fitbit | Fitbit's daily total |
| `wear_minutes` | min | `PA/Activity Level` | Derived | count of minutes with an activity level, which is only recorded while the device is worn and the user is awake |

## Heart and recovery

| Column | Unit | Source | Kind | How it is built |
|---|---|---|---|---|
| `resting_hr` | bpm | `PA/Daily Resting Heart Rate` | Fitbit | daily value |
| `hrv_ms` | ms | `PA/Daily Heart Rate Variability` | Fitbit | daily `average heart rate variability milliseconds` (RMSSD during sleep) |
| `respiratory_rate` | breaths/min | `PA/Daily Respiratory Rate` | Fitbit | daily value during sleep |
| `readiness` | 0-100 | `PA/Daily Readiness` | Fitbit | Daily Readiness score |
| `skin_temp_variation_c` | °C | `PA/Daily Sleep Temperature Derivations` | Fitbit | nightly skin temperature minus personal baseline, as the app shows it; missing until a baseline exists |

## Sleep

From the main sleep log of each night (`GED/sleep-*.json`); naps are ignored and, if a night has
several main sleeps, the longest is used.

| Column | Unit | Kind | How it is built |
|---|---|---|---|
| `sleep_minutes` | min | Fitbit | `minutesAsleep` |
| `time_in_bed` | min | Fitbit | `timeInBed` |
| `sleep_efficiency` | % | Fitbit | `efficiency` |
| `sleep_score` | 0-100 | Fitbit | `overall_score` from `Sleep Score/`, matched to the sleep log by log id |
| `deep_sleep_minutes`, `light_sleep_minutes`, `rem_sleep_minutes`, `awake_in_bed_minutes` | min | Fitbit | stage minutes; missing for "classic" logs, which have no stages |
| `bedtime_hour` | hours | Derived | sleep start relative to midnight (23:30 is -0.5, 01:00 is 1.0) |

## Verification against Fitbit's own daily values

The export also contains Fitbit's legacy per-minute and daily files in `GED/`. On a real export
(111 days, Asia/Beirut), per local day:

| Column | Result |
|---|---|
| `steps` | within 1% on 98% of days |
| `calories` | median difference of a few kcal per day (the legacy file stores calories in local time, steps in UTC) |
| `distance_km` | same daily average as Fitbit's legacy distance (stored there in centimeters) |
| `resting_hr` | within 2 bpm on every day |
| activity minutes | now taken directly from Fitbit's daily totals |

Before this check, activity minutes were counted from the per-minute `Activity Level` labels, which
use a different classification and overstated moderate minutes by about 80%.

## Present in the export but not used

| Data | Reason |
|---|---|
| SpO2 (`Oxygen Saturation (SpO2)/`) | only README files, no data |
| `GED/estimated_oxygen_variation-*.csv` | raw infrared/red signal ratio, not a metric |
| `Stress Score/` | almost every day is `NO_DATA` or requires Premium consent |
| Weight | too few readings to analyze |
| `Biometrics/` (glucose) | medical data, outside the project's scope |
| Profile, account, social and notification files | personal data, never read |

## From the Google Health API

Live data (`backend/app/sync/daily.py`) fills the same columns, so the analysis does not depend on
the source. Days are the device's local calendar days.

| Column | API data type | How it is built |
|---|---|---|
| `steps`, `distance_km`, `calories` | `steps`, `distance`, `total-calories` | daily roll-up (`countSum`, `millimetersSum` / 10⁶, `kcalSum`) |
| `active_zone_minutes` | `active-zone-minutes` | daily roll-up, fat-burn + cardio + peak; the cardio and peak sums already count double |
| `lightly_`, `moderately_`, `very_active_minutes` | `active-minutes` | daily roll-up by level `LIGHT`, `MODERATE`, `VIGOROUS`; an absent level is 0 |
| `wear_minutes` | `activity-level` | minutes of activity-level intervals per day, as in Takeout |
| `resting_hr`, `hrv_ms`, `respiratory_rate` | `daily-resting-heart-rate`, `daily-heart-rate-variability`, `daily-respiratory-rate` | daily value |
| `skin_temp_variation_c` | `daily-sleep-temperature-derivations` | nightly minus baseline temperature |
| `sleep_minutes`, stage minutes | `sleep` | longest main sleep, dated by the local day it ended; stages from the summary, none on `CLASSIC` nights |
| `time_in_bed` | `sleep` | length of the sleep session |
| `sleep_efficiency` | `sleep` | **our definition**: minutes asleep / time in bed; the API has no efficiency |
| `bedtime_hour` | `sleep` | session start in local time |
| `hr_zone_light_`, `_moderate_`, `_vigorous_`, `_peak_minutes` | `time-in-heart-rate-zone` | daily roll-up, seconds per zone / 60; an absent zone is 0. Fitbit's own zones from heart-rate reserve: `MODERATE + 2 × VIGOROUS + 2 × PEAK` equals Active Zone Minutes within 1 minute on 44 of 52 days, so they are fat burn, cardio and peak; `LIGHT` is below fat burn |
| `workout_minutes`, `on_foot_minutes` | `exercise` | **API only** (since 2026-12-05): active minutes (`activeDuration`, pauses left out) of the sessions in Fitbit's exercise log, on the local day each started; walks, runs and hikes alone in the second. 0 on a worn day with no session, missing on an unworn day or when the sessions could not be read. Time two sessions share is counted once. See "Workouts" below |
| `still_minutes`, `still_hr_above_resting` | `activity-level`, `heart-rate` | **ours**: awake minutes labeled `SEDENTARY`, not within 10 minutes after a moderately or very active minute, that have a heart rate (60 s roll-ups, about one request per day); and their mean heart rate minus that day's resting rate. Inputs of the stress score ([scores.md](scores.md)) |

**Not available from the API:** `cardio_load`, `readiness` and `sleep_score` (no such data types),
and `sedentary_minutes`: the API's `sedentary-period` counts bouts of sitting, which no formula
turned into Fitbit's daily sedentary total (26% off), so it is left out rather than passed off as
the same metric.

### Verification against Takeout

`python -m app.sync compare --export <dir>` compares the two sources column by column. On the
real export (111 days):

| Column | Result |
|---|---|
| `steps`, `distance_km` | within 1% on 99% of days |
| `active_zone_minutes`, `resting_hr`, `hrv_ms`, `respiratory_rate`, `skin_temp_variation_c` | within 1% on every day |
| activity minutes, `wear_minutes` | within 5% on 95% or more of days |
| `calories` | within 5% on 99% of days |

**Sleep uses a newer algorithm.** The API returns Google's current sleep sessions; the legacy Fitbit
file in Takeout (`GED/sleep-*.json`) holds the old ones, which count about 38 more minutes asleep a
night and split the stages differently. Against the current sessions, which newer Takeout exports
also contain (`UserSleeps`, `algorithm_version` `sleep_session_v2`), over 114 nights: time in bed
matches exactly on every night, minutes asleep within 2 minutes on 82% (median difference 0), and
each stage within a median of 1 to 2 minutes; the rest are nights rescored after the export.
**A history must come from one source**: stitching legacy and current sleep would show the switch
as a change in the person's sleep.

## Workouts

**Daily workout time, from the API** (`_workouts` in `backend/app/sync/daily.py`, 2026-12-05). The
sync reads the sessions in Fitbit's exercise log, which come three ways:
- **Detected on its own (SmartTrack):** at least 15 minutes of continuous movement by default
  (adjustable down to 10), for walks, runs, outdoor rides, the elliptical, sports, aerobic
  workouts and, on some devices, swims; each kind can be turned off. Recorded as
  `PASSIVELY_MEASURED`.
- **Started on the watch or phone (Exercise mode):** recorded as `ACTIVELY_MEASURED`.
- **Logged by hand** in the app.

Each counts with its active minutes. Types are the API's codes (`WALKING`, `RUNNING`, …), the same
in every language; the legacy export names them in the account's language. Only the load breakdown
reads these columns ([load-sources.md](load-sources.md)); they are not report metrics and raise no
alert.

**Checked against Fitbit's own log** (`eval/workouts_api_vs_takeout.py`, the owner's account, 107
days of the legacy export):
- **The export's start times are in UTC**, like its steps file: 48 of its 61 records start within
  2 minutes of an API session in UTC, and none in local time.
- **Matched one to one within 10 minutes**, 51 of the 61 records have an API session, and 43 of
  those 51 have the same active minutes to within a minute.
- **The differences are sessions detected on their own, as with sleep.** The API has 45 more
  sessions (43 of them detected on their own), 21% of its minutes. The export has 10 detected
  sessions the API does not.
- **Double recording is rare.** Over 240 days the API had 241 sessions (202 detected, 37 started on
  the device, 2 unknown) and 2 overlapping pairs, both started on the device, one entirely inside
  the other. Counting shared time once trims 0.8% of the minutes.

**A history must come from one source**, as for sleep: teams read API data only.

**Members synced before 2026-12-05** have no workout figures. Their next sync rereads 35 days once
(`WORKOUT_CATCHUP_DAYS` in `app/sync/connections.py`): the 28 days a team change is measured
against, and the week. It is needed while they have worn days in that window with no workout
figure. Once read, a worn day holds one (0 without a session); a failed read stores none, so the
catch-up is tried again. Later syncs reread 3 days, as before.

When the retired individual app logged a workout, the server read minute-level steps, distance,
calories, heart rate and zones over its interval; see [workouts.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/workouts.md).

## Derived

`recovery_score` (0-100) is computed from the daily table, not read from Fitbit: the mean of the
shares of the 28 days before that last night's HRV, resting heart rate (inverted) and time asleep
beat, with at least two of the three. See [architecture.md](architecture.md)
for where it is served; it is not validated yet (status.md, issue 24).
