# Fresh-clone peer check of the weekly report

Use application commit `6c78d10fd711c8c56bf6e97c931330b4e83afa9e` for both runs.
The fixtures create made-up teams in temporary SQLite databases. This is a pre-final
comparison. The full [Failure Matrix](failure-matrix.md) awaits the agreed application revision.

## What the two cases should do

| Case | Fixture | Expected result |
|---|---|---|
| Normal weekly report | Seven contributors with a planted drop in time asleep | Status is `ready` and seven contributors are included. The report says sleep fell. Its change and count match the stored evidence, and the stored report contains no fixture email or member identifier checked by the test. |
| Below the reporting threshold (part of FM-18) | Four contributors where five are required | Status is `withheld`. The headline explains the four-of-five shortfall. Sections and weekdays are empty and there is no evidence payload. |

## For the independent tester

1. On your own machine, clone the repository into a new directory and select the commit.

   ```sh
   git clone https://github.com/assi09/Patterns.git Patterns-peer-check
   cd Patterns-peer-check
   git switch --detach 6c78d10fd711c8c56bf6e97c931330b4e83afa9e
   git rev-parse HEAD
   ```

2. Follow the [README Quickstart at that commit](https://github.com/assi09/Patterns/blob/6c78d10fd711c8c56bf6e97c931330b4e83afa9e/README.md#quickstart).
   Use the whole-stack local setup with a synthetic account and the frontend pointed at the local API.
   Record whether you could sign in after approval, open a report from the backend, then restart
   and open it again. If a step fails, record the step and error before trying a workaround.
   Run the two fixtures separately even if the walkthrough is blocked, provided the backend
   development dependencies installed.

3. From the repository root, use the README's backend virtual environment to run each case.

   ```sh
   cd backend
   ../.venv/bin/python -m pytest -q tests/test_team_reports.py::test_a_report_holds_aggregates_with_every_figure_from_its_evidence
   ../.venv/bin/python -m pytest -q tests/test_team_reports.py::test_too_few_people_with_data_withhold_the_report
   ```

   Each command should report `1 passed`. A passing second command means the report correctly withheld figures.

## Reference run on December 1, 2026

Both commands ran from a fresh GitHub clone at the commit above with a new Python 3.12.16
virtual environment on macOS 27.2.1 (arm64). The README's backend development dependencies
installed successfully. The measurements below cover the SQLite fixtures. The browser
walkthrough, sign-in and restart are still pending independent execution.

| Case | Observed pytest result | Comparison with expectation |
|---|---|---|
| Normal weekly report | `1 passed, 14 warnings in 21.51s`; all warnings concerned pandas deprecating `DatetimeIndex.dayofweek` | Matched. The test verified the ready report, its contributor count and its figures against stored evidence. |
| Below the reporting threshold | `1 passed in 2.67s` | Matched. The test verified withholding, the four-of-five explanation and the empty report fields. |

FM-18 also covers the exact five-person boundary, sparse metrics and other views. Its full
release result is pending. The separate team-note privacy [issue #246](https://github.com/assi09/Patterns/issues/246)
was open on the date of this run.

## Independent result

Tester, date, commit, OS, Python and Node versions: pending.

| Check | Actual result or first error | Matches expectation? |
|---|---|---|
| README setup, sign-in, report request and restart | Pending peer run | — |
| Normal weekly report | Pending peer run | — |
| Below the reporting threshold | Pending peer run | — |

Record any workaround separately. Share only sanitized output. Leave a blocked step visible even if the two fixture tests pass.
