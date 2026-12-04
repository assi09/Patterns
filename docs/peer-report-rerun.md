# Fresh-clone peer check of the weekly report

For a new peer run, use `17ce95854396617d12ef1bc9c1ce7ad547ecfdad`. It includes the
Docker report checks and MCP week comparison for the December 2 application baseline `ff047d0`.
The only difference in application code is the weekly command's help text.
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
   git switch --detach 17ce95854396617d12ef1bc9c1ce7ad547ecfdad
   git rev-parse HEAD
   ```

2. Follow the [README Quickstart at that commit](https://github.com/assi09/Patterns/blob/17ce95854396617d12ef1bc9c1ce7ad547ecfdad/README.md#quickstart).
   Use the whole-stack local setup with a synthetic account and the frontend pointed at the local API.
   On first sign-in, finish the tour or press **Skip** to reach the Team tab.
   Record whether you could sign in after approval, open a report from the backend, then restart
   and open it again. If a step fails, record the step and error before trying a workaround.
   You can run the two fixtures even if a browser step is blocked.

3. From the repository root, use `docker compose run --rm report-check` if you built the
   quickstart API image. Each test should print `PASSED`. If you installed the README's
   backend virtual environment instead, run each case directly:

   ```sh
   cd backend
   ../.venv/bin/python -m pytest -q tests/test_team_reports.py::test_a_report_holds_aggregates_with_every_figure_from_its_evidence
   ../.venv/bin/python -m pytest -q tests/test_team_reports.py::test_too_few_people_with_data_withhold_the_report
   ```

   Each command should report `1 passed`. A passing second command means the report correctly withheld figures.

4. With the local stack running, follow the [MCP read check](mcp.md#try-a-local-read-with-the-synthetic-team).
   Pass the start date shown on the Team tab as `--expect-week YYYY-MM-DD`. Record both
   the date and the result.

## Reference run on December 2, 2026

Fresh GitHub clone of main `ff047d041c4c3bfb9e8e2d1aeb4ec3c0012139da`.
Environment: macOS 27.2.1 arm64, Python 3.12.16, Docker Compose 5.7.0, Chrome 157,
MCP Python SDK 2.3.0. The README's container setup built the API and web app and started
PostgreSQL in a new volume. The host virtual environment was created from scratch for pytest.

| Check | Expected | Observed |
|---|---|---|
| Weekly report fixtures | Seven contributors produce an evidenced report. Four produce a withheld report. | Both passed on `ff047d0` and on the peer checkout `ae1271e`. Each run emitted 14 pandas deprecation warnings. |
| Docker report fixtures | The same two tests run with Docker as the only host prerequisite. | With the README API image already built, `docker compose run --rm report-check` reported both tests passed, 14 pandas deprecation warnings, 3.05 s in pytest (Linux, Python 3.12.16, pytest 9.2.0). The container downloaded pytest and used temporary SQLite databases. |
| Browser and local backend | Pending signup can be approved and promoted to supervisor. Team tab loads a ready report. | Chrome signup returned 201/pending. After CLI approval and role assignment, sign-in returned 200. The Team tab requested the weekly report from the local API (200, ready, with briefing). |
| Synthetic demo and briefing | Eight made-up members produce a ready report and a briefing without email or model credentials. | The documented demo command and `weekly --agent --no-email` produced one ready report and one briefing for the week of November 23. The CLI reported $0.0000. The existing no-credentials briefing test also passed. |
| MCP read over HTTP | The supervisor can discover both read tools, identify their role, and read the same report week as the browser. | With the check from `ae1271e`, the host SDK and the API container each read the ready report for November 23. The local test token was revoked afterward. |
| MCP week comparison | A matching week passes. A different week fails and identifies the discrepancy. | The MCP check from `9ab3622` exited 0 for the browser's week (2026-11-23) and exited 1 when given 2026-11-16. The original command without a date also exited 0. |
| Restart | The same report remains available after the containers are recreated with their database volume. | A fresh browser session signed in and fetched the ready report again. Its week, creation timestamp and headline matched the first response. |

The original README incorrectly required an OpenAI key for this briefing and its demo command
omitted the briefing flag. The peer checkout includes the verified command above.

## Reference run on December 1, 2026

Both commands ran from a fresh GitHub clone at `6c78d10fd711c8c56bf6e97c931330b4e83afa9e` with a new Python 3.12.16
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

Jad sent the guide to a classmate, who returned the results below. Jad confirmed the
MacBook belonged to that classmate. The forwarded write-up describes a Docker-only run
from a fresh clone at `17ce958` on macOS 27.2.1 arm64 with Docker 29.9.3 and Compose 5.7.0.
The write-up does not give the execution date or distinguish steps performed by the
classmate from any performed by tooling. November 23 is the synthetic report week.

| Check | Reported observation | Matches expectation? |
|---|---|---|
| README setup, sign-in, report request and restart | Signup and approval worked. The Team tab showed a ready eight-member synthetic demo report for 2026-11-23. After stopping and restarting the stack and signing in again, the week, creation time and headline matched. | Yes, as reported |
| Normal weekly report | The seven-person fixture passed with `docker compose run --rm report-check`. | Yes, as reported |
| Below the reporting threshold | The four-person withholding fixture passed in the same invocation. Combined output reported for both fixtures was `2 passed`, 14 pandas warnings, in 3.6 seconds. | Yes, as reported |
| Local MCP supervisor read and report week | MCP printed PASS for the app's week, 2026-11-23. The deliberately incorrect week, 2026-11-16, failed as expected. The tester reported deleting the test token and confirming it no longer worked. | Yes, as reported |

The tester reported completing all checks. After signing in again, opening Team returned the
browser to the welcome tour until the tester selected **Skip**, an option covered in step 2.
Opening Settings logged one “not found” console error. The page remained usable.
