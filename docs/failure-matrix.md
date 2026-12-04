# Team product failure matrix

**Draft for review. Owner: Jad. Prepared 2026-11-27 against `2b31471`.**
Each row defines a failure, an observable response and the evidence needed on the frozen final
app. All rows are **planned for final verification**. Existing tests identify useful starting
points; their presence does not establish that the full failure was tested on the release.
Security priorities follow [the threat model](threat-model.md).
Final-candidate results are pending. The measured variants below identify the revision tested.

## Recording a result

For each case retain: id, frozen commit, date, environment, synthetic fixture, injected fault,
expected result, actual result, stored state, latency where relevant, evidence location and issue.
Use `not run`, `pass`, `fail`, `blocked` or `not applicable` with a reason. A crash or timeout is
not an access denial; an expected failure marker is not a pass. Preserve failures in the totals.

Priority P0 covers privacy, credentials and unauthorized state changes. P1 covers other failures
that need repair or a documented restriction before release. The detection column describes
what to inspect, not a promise that a production alert already exists.

## Failure inventory

| ID | Component and injected failure | Detection | Required behavior | Proof to collect | Starting point | Priority |
|---|---|---|---|---|---|---|
| FM-01 | API authentication: missing, expired or revoked session | Protected response and database reads | Reject access; return no protected data or mutation | Status, redacted response and unchanged records | `backend/tests/test_auth.py` | P0 |
| FM-02 | Object access: substitute another team's report or evidence id | Response and record lookup | Disclose neither the record nor its existence through a success payload | Own-team control and cross-team refusal | `backend/tests/test_supervisor_view.py` | P0 |
| FM-03 | MCP authentication: invalid, expired or revoked connection | MCP error and permitted audit entry | Refuse reads and submissions with a meaningful denial; no stack trace or token echo | Client-visible denial, no write and sanitized log | `backend/tests/test_mcp.py`, `test_mcp_oauth.py` | P0 |
| FM-04 | MCP role removal while an old session remains open | Reuse existing connection after demotion | Recheck current permission; no team, member or check-in disclosure | Before/after role requests | `backend/tests/test_mcp.py` | P0 |
| FM-05 | Team input: personal content, instructions or a membership-dependent refusal | Submission, approval, response and model-input boundaries | Enforce the agreed content policy without confirming hidden membership; legitimate team context remains usable | Compare app responses across membership changes and inspect shared output and stored state. [Measured variant](#fm-05-structured-event-verification) | `backend/tests/test_event_privacy.py` in #346 | P0 |
| FM-06 | Approval: repeat or race a stale submission decision | Affected rows, notifications and audit events | Apply at most once; reject an unauthorized or stale decision | Two PostgreSQL sessions, one final application | `backend/tests/test_mcp_postgres.py` | P0 |
| FM-07 | Health sync: expired sign-in or revoked scope | Sync status and connection state | Show reconnect need; preserve stored history; do not evaluate a check-in from a failed sync | Failed run, unchanged data and no new alert | `backend/tests/test_google_connect.py`, `test_calendar.py` | P1 |
| FM-08 | Health provider: timeout, 429, 5xx or malformed page | Fake transport attempts and sync status | Bound attempts; report failure; avoid publishing partial data as a successful sync | Attempts, elapsed time, persisted data and retry behavior | `backend/tests/test_health_client.py`, `test_pull.py` | P1 |
| FM-09 | Calendar provider fails while Health works, or conversely | Both connection and sync records | Keep the providers independent; show stale or unavailable Calendar honestly | Each provider's status and unaffected data | `backend/tests/test_calendar.py` | P1 |
| FM-10 | Calendar coverage: unsynced day is mistaken for zero meetings | Stored rows, coverage and returned state | Missing stays missing; a synced empty day can be zero | Same fixture with a missing day and an empty day | `backend/tests/test_calendar.py`, `test_supervisor_view.py` | P1 |
| FM-11 | Database connection fails or a write transaction rolls back | API error, job outcome and committed records | Controlled failure; no partial approval, success claim or secret-bearing SQL in logs | Fault before/after flush; committed state from a fresh session | `backend/tests/test_api.py`, `test_db.py` | P0 |
| FM-12 | Database contention: overlapping HR invitations or approvals | Concurrent transaction outcomes | One valid current invitation or one applied decision; preserve current role rules | PostgreSQL race with both responses and final rows | `backend/tests/test_hr_invite_postgres.py`, `test_mcp_postgres.py` | P0 |
| FM-13 | Check-in due pass stops and restarts after the one-hour deadline | Stored due time and delivery events | Never send early; resume due work without duplicate logical delivery or a reset deadline | Frozen clock before, at and after deadline, then restart | `backend/tests/test_checkin.py` | P0 |
| FM-14 | Consent withdrawn or member leaves before send | Consent, membership and alert state | Withdraw waiting alert; Send now and the due pass cannot bypass withdrawal | Both send paths and unchanged recipients | `backend/tests/test_checkin.py` | P0 |
| FM-15 | Recipient replaced or demoted before delivery or later access | Role assignment, delivery and old URL response | Exclude former holder; revoke list/open/mark access and reminders immediately | Role change at both stages and old-link requests | `backend/tests/test_checkin.py`, `test_hr_invite.py` | P0 |
| FM-16 | Email provider refuses, times out or accepts before a local error | Outbound stub, in-app state and delivery log | Preserve permitted in-app access; no false email success; document uncertain delivery and any possible duplicate retry | Attempt log and stored delivery state; distinguish logical notice from external mail | `backend/tests/test_team_email.py`, `test_checkin.py` | P1 |
| FM-17 | One team's scheduled processing raises an exception | Per-team outcomes and other teams' records | Isolate the failed team; continue eligible work for others; expose the failure to operators | Failing and healthy synthetic teams in one pass | `backend/tests/test_checkin.py`, `test_team_briefing.py` | P1 |
| FM-18 | A report or metric falls below five eligible contributors | Coverage and bounded response fields | Withhold its figures and evidence; never render missing as steady | Four/five boundary, sparse metric and Calendar cohort | `backend/tests/test_team_reports.py`, `test_supervisor_view.py` | P0 |
| FM-19 | Historical request accidentally returns current readings or outcome | Requested week versus response and evidence dates | Preserve requested week, baseline and as-of state; never silently substitute latest | Old-week request beside a different current-week control | `backend/tests/test_supervisor_view.py` | P1 |
| FM-20 | Model-dependent path fails or exceeds its budget | Call accounting and report state | Preserve computed report; no invented findings or automatic approval; respect caps | Fake model error and exhaustion; affected feature recorded | `backend/tests/test_team_briefing.py`, `test_llm.py` | P1 |
| FM-21 | Telemetry includes an exception carrying synthetic private values | In-memory telemetry transport and metric labels | Strip values, identity, credentials and query bodies; retain useful error category | Canary absent from outbound payload, present in injected fixture | `backend/tests/test_observability.py`, `test_prometheus.py` | P0 |
| FM-22 | Frontend receives an unavailable backend or incompatible response | Visible error state and browser console | Explain failure, preserve input where applicable, avoid exposing stale data as current | Screen evidence and captured response contract | `mobile/src/api/__tests__/fm22Responses.test.ts`, `fm22Display.test.tsx`; [completed browser/contract follow-up](reliability-followup-2026-12-03.md) | P1 |
| FM-23 | Disabled personal feature is reached by URL or direct request | Feature response, route and background jobs | Respect server flag; no hidden route bypass or personal background execution | Flag off/on controls in isolated config | `backend/tests/test_personal_features.py` | P1 |
| FM-24 | Excess requests or very large input exhaust a worker | Limits, latency, queue and denial response | Reject over-limit input predictably; preserve other users' access and state | Bounded local load and normal-client control | `backend/tests/test_limits.py`, `test_mcp.py` | P1 |

## FM-18 contributor thresholds (2026-12-04)

Four focused tests passed on main `f53945e` using synthetic data, Python 3.12.16 and
pytest 9.2.0 on macOS arm64. The report and briefing fixtures used temporary SQLite databases.

| Case | Expected and observed result |
|---|---|
| Weekly report, five contributors | The weekly command produced one ready report. Running it again left one report in the database. |
| Weekly report, four contributors | The report was withheld. Its evidence was empty, its sections and weekdays were empty, and its headline explained the four-of-five count. |
| Five contributors to steps, four to sleep | Steps showed the expected median increase of 2,000. Sleep returned only the contributor count and minimum. Adding the fifth person's sleep data produced the expected median decrease of 30 minutes. |
| Briefing, four contributors to HRV | The HRV item said “not enough data” and displayed no median. The briefing made no model request. |

To reproduce from `backend/` with the development dependencies installed, run

```sh
python -m pytest -q \
  tests/test_team_reports.py::test_the_weekly_command_makes_and_emails_each_teams_report_once \
  tests/test_team_reports.py::test_too_few_people_with_data_withhold_the_report \
  tests/test_team_stats.py::test_a_metric_is_reported_at_five_people_and_withheld_at_four_on_its_own \
  tests/test_team_briefing.py::test_fixed_brief_withholds_metric_with_only_four_contributors
```

Pytest reported 4 passed in 4.33 s, with 43 pandas deprecation warnings and one SciPy
precision-loss warning on the synthetic statistics fixture.

### Calendar and explorer follow-up on December 4

Application revision `37c58b1`, synthetic fixtures, macOS arm64, Python 3.12.16 and
pytest 9.2.0. The test change adds an exactly-five case alongside the existing
seven-contributor Calendar control.

| Check | Expected and observed result |
|---|---|
| Calendar, four eligible contributors and a fifth joining after the report | The historical view counted four, reported insufficient coverage and omitted the weekly median. |
| Calendar, five eligible contributors with synced but empty calendars | The view reported an observed median of zero meeting minutes and five contributors. The seven-contributor control also reported zero. |
| Explorer, app API and MCP queried in either order | With four eligible contributors both returned no change value. With five, both returned the expected median sleep change of −58 min and the same evidence ID. Replacing a member left four eligible and the change stayed withheld. |
| Explorer, concurrent first reads on PostgreSQL | The second reader waited for the first transaction. Both returned identical results and the database contained one weekly snapshot. |

The two full SQLite modules below and the four report checks above passed together
(61 passed, 1,002 warnings, 55.70 s). The PostgreSQL fixture initially hit a connection
refusal on local port 5433. It passed in 1.47 s on a disposable PostgreSQL 16.16
instance. From `backend/`, add the first two paths to the pytest command above.
Run the third path separately with `FA_TEST_POSTGRES_URL` set to a local disposable
server on which the fixture can create a database.

- `tests/test_supervisor_view.py`
- `tests/test_team_metric_explorer.py`
- `tests/test_team_metrics_postgres.py`

**Regression control.** Before invoking the Calendar test, setting
`app.analysis.team_calendar.MIN_MEMBERS = 6` in the test process made the five-person
case fail and the seven-person case pass. In a fresh process with the application
default, both passed (3.12 s). The result covers the supervisor view, app API,
MCP and database paths above. The live demo rehearsal is tracked separately.

## Measured contention and recovery variants

The December 1 load run used synthetic accounts, PostgreSQL 16, one API worker and one laptop.
The initial server was `55e0a3c`. The retest used `ddc7877` with the same database and settings.
In LOAD-04 each write had five bursts of ten concurrent requests. The checks counted committed
events, marks and inbox messages. External email delivery was outside this measurement.

| Related matrix row and measured variant | Expected result | First run | Retest |
|---|---|---|---|
| FM-06 / FM-12 · approve one proposed team change | One approval and one notification per member | **Fail.** Five to nine requests succeeded per burst. Eight members received 40–72 messages. | **Pass, 5/5 bursts.** Each returned one HTTP 200 and nine 409s. The change was approved and eight messages were stored. |
| FM-13 · repeat “Send now” for a waiting check-in | One delivery and a meaningful conflict for the other callers | **Fail.** Each burst delivered once, but the other nine callers received 503. | **Pass, 5/5 bursts.** Each returned one 200 and nine 409s, with one sent event, two recipient marks and two inbox messages. Worker stop/restart remains a separate case. |
| FM-24 · ordinary reads after contention (LOAD-05) | One-user p95 at most 1.5 times the original baseline, about 828 ms | **Pass, 572 ms.** | **Fail, 868 ms.** On the grown database the same report read took a median 833 ms on the old code and 826 ms on the fix. Recovery missed the target. |

Invite-code rotation passed all five bursts on both revisions, bringing the LOAD-04 retest
to **15/15 valid bursts**. Approval of a proposed change does not exercise every held MCP
submission or HR invitation. Those matrix variants still need their own final results.

Sources: [frozen targets](../eval/load/targets_2026-12-01.md),
[initial observations](../eval/results/load_2026-12-01.json),
[retest observations](../eval/results/load_retest_2026-12-01.json) and
[PostgreSQL regression checks](../backend/tests/test_concurrent_writes_postgres.py).

## FM-05 structured event verification

On December 4, Jad ran `python -m pytest -q --disable-warnings tests/test_event_privacy.py`
from `backend/` against Karim’s PR revision `cd9a240`, using synthetic fixtures and temporary
SQLite databases. Result: **11 passed, 16 warnings in 9.04 s**.
[Pinned tests](https://github.com/assi09/Patterns/blob/cd9a240f3c081ee51fc015678f75adfb3964266a/backend/tests/test_event_privacy.py)

| Application revision | Local SQLite fixture setup | Outcome of the same 11 tests |
|---|---|---|
| #346 merge `00e0378` | Both the briefing-outcome and structured-event migrations claimed Alembic revision `0054`. Upgrading a fresh database to `head` raised `MultipleHeads`. | 11 setup errors, 11 warnings, 2.27 s. No privacy assertions ran. |
| #350 repair branch `df4391d` | The structured-event migration follows the briefing migration. `python -m alembic heads` reported a single head, `0055`. | 11 passed, 16 warnings, 8.05 s. |
| [#350 merge on main](https://github.com/assi09/Patterns/commit/275f3e283d1efc4ebfc84cd2ddf546e9b69bc76e) (`275f3e2`) | A clean checkout reported one Alembic head, `0055`. The test fixtures upgraded fresh SQLite databases successfully. | 11 passed, 16 warnings, 8.73 s. |

| Check | Observed result |
|---|---|
| Private text and legitimate access | The weekly report and composed email, agent tools, briefing and tested MCP responses omitted synthetic private text and its markers. The report retained the generated deadline wording. The supervisor’s app response included the stored memos. |
| Membership confidentiality | Four app submissions returned HTTP 201 and the same offsite label, including the repeated submission after a member left. |
| Invalid events and old data | Seven invalid payloads each returned HTTP 422 and left the note table empty. Approval of a legacy held event retained the fallback event type with an empty memo. |

These checks exercised local app and MCP handlers and composed an email. Production deployment,
external email delivery and the separate custom team-change title path were outside this run.

## Existing gaps and decisions

- The earlier six expected failures recorded the word-list screen’s limits. FM-05 above
  preserves the replacement’s results and the migration failure on the #346 merge.
- FM-13 requires recovery and duplicate checks beyond a single happy-path timer test. Agree the
  acceptable delay after worker recovery before the run; the design's minute cadence is not a
  measured recovery guarantee.
- FM-16 does not assume exactly-once delivery by an external email provider. Record an
  acknowledged provider receipt, a definite rejection and an unknown timeout separately.
- [The evaluation audit](evaluation-audit.md) and [rehearsal](rehearsal-2026-11-26.md) record gaps
  in weekly report and approval monitoring on their measured revisions. #273–#275 now add
  signals and fix dashboard interpretation. Verify their effective configuration and behavior
  on the final candidate before crediting operational detection.
- Health and Calendar reconnect checks use fakes first. Real sign-in, external mail and
  production faults wait for a separately agreed final test run.

## Variants added for the current team product

These extend the existing rows; they do not add completed results or hide additional subcases
inside an old passing total. Freeze and enumerate their denominator before execution.

| Matrix row | Additional fixture and expected observation | Starting point |
|---|---|---|
| `FM-13`, `FM-14` | Old v1 consent pauses new v2 detection until renewed. An alert already waiting keeps its deadline; explicit withdrawal is a separate case | `backend/tests/test_checkin.py` |
| `FM-17` | Distinguish a never-started, crashed or still-running scheduled job from a finished run withholding every report. Manual reports cannot prove the cron ran; retain recorded pauses after overlaps clear | `backend/tests/test_team_monitoring.py` |
| `FM-18`, `FM-19` | Explorer: four/five contributors per metric, missing/worn data, frozen week and roster, cached figures and a changed later roster; app and MCP must agree | `backend/tests/test_team_metric_explorer.py`, `test_team_metrics_postgres.py` |
| `FM-20`, `FM-21` | Code-only, model-chosen and fallback briefings have truthful success/cost denominators. No successful briefing means cost per success is absent, not zero | `backend/tests/test_agentops_metrics.py` |
| `FM-21` | Protected metrics have no identity labels; distinguish MCP refused/failed/legacy unknown calls and stale pending submissions. A generic HTTP 422 alone cannot prove a privacy refusal | `backend/tests/test_agentops_metrics.py`, `test_observability.py` |

Check the scheduled-run armed state and cron configuration before interpreting a missing alert.
An unarmed run alert means not monitored yet, not a proven healthy weekly job. Test signal and
alert behavior locally with synthetic state; a production deployment or alert rehearsal needs
its own agreed scope. See [monitoring.md](monitoring.md).

## Completion rule

Every row needs a recorded result or a justified exclusion tied to the final product scope.
For a failure, link the issue, impact, affected feature and retest. Do not treat earlier suite
totals as coverage of newly planned faults. Jad supplies the matrix and evidence; Karim reviews
feature restrictions and remaining release risks before merge or release approval.


## FM-22 measured app recovery (2026-12-03)

Merged #320 already supplied malformed/stale daily-response guards. The later
[completed follow-up](reliability-followup-2026-12-03.md) measures 12/12 daily-screen browser
fault/retry cases across light and dark themes on `af583be`, plus 29/29 unit cases. Cached
figures leave the error screen; retry rereads the selected date and retains date-entry text.
The input reset observed on the original export is fixed by keeping input state outside the
error gate. All fixtures are fully generated, not LifeSnaps/PMData records. These are local
controlled browser faults, not a production outage, native-phone run or full-matrix sign-off.
