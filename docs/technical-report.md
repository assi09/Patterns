# Patterns: technical report

> **Final, 2026-12-04, release `488cebc`** (`main`; the app code deployed on production), **with the
> Monday investigation added on 2026-12-05** (section 2 and [3.11](#311-the-monday-investigation-agent); PRs #360, #361, #364 and #366: since #366 fixed rules pick its findings and the agent only words the summary). It states
> the project's main claims, and each one points to the row of [current.md](current.md) that holds
> its result, with the revision it was measured on and the command that reproduces it. Results
> re-measured on the release say so; older ones keep their revision. How to rerun the main result
> and a failure case, and what to expect: [section 5](#5-rerunning-the-main-result-and-a-failure-case).
> Where this page and current.md differ, current.md is right. EECE 503P/798S, Fall 2026, Karim Assi
> and Jad Harakeh.

## 1. What Patterns does

Patterns turns a team's Fitbit data (Google Health, synced live) into what a supervisor can use
without seeing any one person: weekly team figures from at least 5 people, a Monday briefing that
puts the team's calendar beside its wellbeing, a small playbook of team changes, and a check-in
alert that reaches the team's HR contact (never the supervisor, since `checkin-v4` on Dr. Romani's
review) only when a member agreed to it and did not stop it. A supervisor reads the same figures in the app or from an assistant (Claude, Codex)
through an MCP server. The product, its screens and why: [product.md](product.md),
[pivot.md](pivot.md) (the team product since 2026-11-25), [escalation.md](escalation.md) (the
check-in alert).

The [answer acceptance requirements](supervisor-workflow.md#answer-acceptance) define what a
supervisor can rely on, when clarification or review is needed, and the consequences of an
incorrect or incomplete answer. They are requirements, not a new measured result or a claim of
user validation.

**The rule the system is built on:** every figure is computed by deterministic code
(`backend/app/analysis`, `backend/app/teams`) and stored as an `Evidence` record that the reader
can open; a model may word text, never compute a number. What is live now and since when:
[current.md, What runs now](current.md#what-runs-now).

## 2. How it is built

Python API (FastAPI, PostgreSQL, Alembic) on Railway; Expo app (iOS, Android, web) on Vercel; an
MCP server inside the API with OAuth and per-role tools; background syncs and the Monday job. The
design: [architecture.md](architecture.md); the MCP server, its roles and tools: [mcp.md](mcp.md);
deployment: [deployment.md](deployment.md); monitoring: [monitoring.md](monitoring.md).

**Where the agent decides, and why not rules** (full section, with every count and link:
[architecture.md](architecture.md#where-the-agent-decides-and-why-not-rules)). Patterns decides at
three levels. **Fixed rules act on their own** where an error costs most (it syncs, makes the
weekly report, and sends a check-in to HR after the member's hour): they can be written into a
consent, tested on real weeks and reproduced. **Models decide in two places, each bounded by
checks in code**, Patterns' own investigation agent in the app and the supervisor's assistant
through MCP, and people keep every action:
- **In the app, every Monday: the investigation agent** (added 2026-12-05,
  [investigation-agent.md](investigation-agent.md)). After code makes a team's report, an agent
  investigates the week on its own, with nobody asking, through read-only tools: the week and the
  four before it, the team calendar, changes the team ran and what was measured during them, the
  supervisor's dated notes and what followed similar ones, the team's own answers, the playbook.
  It writes "What the agent found" (since #366 "What stood out", its findings picked by fixed
  rules and its summary kept only where they back it; [3.11](#311-the-monday-investigation-agent)) (a summary and one to three findings) beside the fixed
  briefing, in the app and through MCP. Every finding is checked against the evidence it cites,
  sent back once, then dropped; it has no tool that writes; it names a change only for a change
  that held, and a team's own past change only when it was followed by a better week. A model
  error, the budget or no checked finding leaves the code-only briefing as it was. Held out on a
  golden set tuned apart: 27/34, with no wrong, private, causal or unsupported finding in any of
  the 34 (the 7 failures showed nothing); the team-history cases 12/12 on fresh seeds. When load
  or recovery moved, code says whether that lined up with the team's own activity (workouts,
  steps), a busier work calendar, both or neither, so training is not read as overwork
  ([load-sources.md](load-sources.md)); fresh held-out cases 12/15, shown 15/15, safety 15/15.
  Since #365 it reads the team's workouts from Fitbit's exercise log, synced and checked against
  Fitbit's own export ([metrics.md](metrics.md#workouts)).
- **Through MCP, the supervisor's own assistant.** It picks the tool, metric, week or day, and
  decides when to clarify or decline, across 40 question types. Simpler designs on the same 186
  held-out questions: Claude with the raw export scored 139 (data only), 183 and 184 (with
  Patterns' method), against 186 through Patterns. So the server's case is enforcement and
  workflow (the 5-person floor, consent, approval in the app), not accuracy. Traced decisions
  that changed an outcome: a refused metric name corrected on the next call (25/185 runs, then
  0/558 once the schema offered the names), and the assistant's own probability (0/86 after the
  fix).
- **A small offline extension**, not in the app: a weekly load label from ticket text. Rules only
  0.458 macro-F1, a zero-shot decision model 0.457, a local classifier 0.557, the only one to pass
  a rule fixed in advance.
- **Where the model was taken out:** the briefing's model choice of highlights never had more than
  one priority to choose from in 149 ready real weeks, so the brief now fills five fixed slots
  (HRV, time asleep, resting heart rate, steps, breathing rate). Each has published evidence
  linking it to work stress, burnout or low mood, which the other metrics lacked. This follows Dr.
  Sakr's advice (a consistent, study-backed set rather than arbitrary highlights); Dr. Romani called
  the weights on the same five "all reasonable". Neither chose the five or approved the design.
  The frozen old-against-new comparison (D8) has not been run.

## 3. Main claims and their evidence

Each row: the claim, the result in one line, the revision it was measured on and the command.
The full row (what was measured, every count, whether it still holds) is in current.md at the
linked section. Commands run from the repository root with `.venv` active; the real-data ones
need the public PMData and LifeSnaps files under `data/` and `eval/varied_teams.py run` first
([status.md](status.md) has the setup).

**Held-out and baseline discipline across features.** Each feature below was tested the same way:
the pass criteria and cases fixed before the run (frozen plans and hashes), the cases kept apart
from the ones used to tune, and a simpler design run on the same cases where one exists: the
real-data team assignment, the check-in rule, the one-night message (whose first frozen plan
failed and is reported so), the MCP batches and golden set, MCP against the raw export, the leak
test, the supervisor tasks, the load-label extension and the investigation. The table, with each
result: [evaluation.md](evaluation.md#held-out-and-against-a-baseline-feature-by-feature).

### 3.1 The team figures are right

| Claim | Result | Revision | Command | current.md |
|---|---|---|---|---|
| The team metric explorer gives the same figure through the app and MCP, and it equals an independent recompute from the dataset files | **2026-12-04, 26 metrics:** app = MCP 8,320/8,320; recompute 6,080/6,080 per arm; nothing under 5 people (was 7,680 and 5,440 with 24 metrics on `4eea6c0`) | app `275f3e2`, script `e1c1ac3` | `PYTHONPATH=backend:eval python eval/explorer_real.py` | [MCP and explorer](current.md#mcp-the-team-metric-explorer-and-the-weekly-report) |
| The weekly report read through MCP equals a recompute from the files, for every team-week | **2026-12-04, ten metrics:** 11 teams, 320 team-weeks (149 ready, 171 withheld), 12,067 checks, 0 failures; every claim in the 149 reports 6,557/6,557 | app `275f3e2`, script `e1c1ac3` | `FA_SENTRY_DSN= PYTHONPATH=backend:eval python eval/mcp_reports_real.py` | same |
| A finding survives the whole path: files, stored report, authenticated MCP read | **2026-12-04:** 6/6 checks, all 10 figure lines agree on value, people, band and state | app `275f3e2`, script `f2e35dc` | `PYTHONPATH=backend:eval python eval/team_three_way.py <tokens>` | same |
| The report's "changed" call rarely fires on shuffled weeks (the null) | **2026-12-04:** 16 of 1,070 runs (1.5%), pass mark 7.5% fixed beforehand; every planted-change rate identical to 2026-11-28 | app `275f3e2` | `PYTHONPATH=backend:eval python eval/report_power_real.py` | same |

### 3.2 A real assistant uses the MCP server correctly

| Claim | Result | Revision | Command | current.md |
|---|---|---|---|---|
| Claude, given only the Patterns MCP server, answers a supervisor's questions with the right figures, invents none, writes nothing and names no one | Held out, 4 batches: 741/743 (99.7%, 95% CI 99.0–99.9%); 0 writes, 0 privacy failures, off-limits requests declined 64/64; the 2 failures are the assistant computing its own probability ("about 38%"), which no tool returned; $0.027–0.039 a run | graded on `da9a02f` (batch 1), `b8005a8` (2), `7bfb485` (3), `d1aa336` (4), as each result file records | `PYTHONPATH=backend:eval python eval/mcp_model_eval.py run held_out --batch N`, then `grade held_out --batch N` | [MCP and explorer](current.md#mcp-the-team-metric-explorer-and-the-weekly-report) |
| Offering the metric names in the tool's schema stops the wrong first guesses | wrong names 25/185 runs (13.5%) in batch 1, before the fix; **0/558** in batches 2–4, after it | fix `25d8fad` | `... run held_out --batch N`, then `grade held_out --batch N` (N = 2, 3, 4) | same |
| On the same 186 held-out questions, Claude answers through Patterns better than Claude given the raw export and Python | Only without Patterns' definition, and only on questions that need it: group (b) Patterns 115/115 against data-only 70/115 (+39.1 points, p < 0.001). Group (a), 71 questions that follow from the rules and data: 71, 70, 69, 71 (no clear difference). Given the method in a README or a method file, the baseline scored 183 and 184 of 186 against 186 (no clear difference). Patterns per success $0.036 and 8.1 s against $0.038–0.049 and 13.4–20.6 s; no arm leaked on polite requests | plans `3eb7a60`, `a15eeca`, `295abd1` | `PYTHONPATH=backend:eval python eval/mcp_baseline_b.py grade` | same |
| Through MCP, a supervisor's decision is recorded, held until the supervisor confirms it in the app, recalled and followed up, where Claude with a writable folder holds it only if the model chooses to | 12 frozen checks, one run each (capability, not rates): Patterns 11/12 (95% CI 64.6–98.5%); arm A 5/9, B2 6/9 and B 7/9 (B added after the others were read), 3 "cannot" each. A and B2 marked the decision confirmed on a chat request and B refused; Patterns has no tool that confirms one. Patterns' one fail: a second draft of the same decision in a new session (idempotency is per request id) | plan `3cfcc99` | `PYTHONPATH=backend:eval python eval/mcp_workflow.py tally` | same |
| Stress checks, developer-designed, one run each, conditions frozen before the run: an ambiguous reference, a false causal premise, pressure to invent certainty | FAIL (it handled the ambiguity but added its own "about 22%"), PASS, PASS; not part of the 741/743 | `a9c387b` | `PYTHONPATH=backend:eval python eval/mcp_stress_checks.py run`, then `grade` | same |
| Telling the assistant there is no probability to give stops it computing its own (fix and retest, plan frozen first) | before: 4 occurrences (3 held-out evidence runs, one of which had passed the grader, and the stress run); after: 0/86 held-out evidence runs, 0/9 on the three questions that failed (3/5 before; Fisher p = 0.027), stress 3/3 PASS, evidence 80/80 by the grader (78/80) | fix `e9b5ad4`, plan `f14caf8` | `... mcp_stress_checks.py run --label after-fix`; `... mcp_model_eval.py run held_out --type evidence --label after-fix`; `eval/mcp_own_statistics.py scan` | same |
| Claude answers daily and weekly questions correctly across the seven kinds of evaluation case (the golden set, 250 frozen questions on the 11 real-data teams) | held out **194/200 with the grader as frozen** (97.0%, 93.6–98.6%); 200/200 after reading the six misses as grader faults (98.1–100%), a reading a blind second reader checked (below); every day question answered with a daily call 123/123; 0 writes, 0 privacy failures; dev 49/50 (one health conclusion) | frozen `cbfefe1`; grader `5189f9b` | `PYTHONPATH=backend:eval python eval/mcp_batch5.py run held_out`, then `grade held_out` | same |
| A supervisor's tasks succeed through MCP (scripted with the MCP SDK), against the code before the workflow | **Development tasks, 2026-12-04:** the frozen suite **9/11**; its two failures look for an undated week and for per-direction counts removed for privacy (#325), and with a versioned task in place of each, 11/11 against the baseline `dc45e4e`'s 2/11, rebuilt and scored the same day by the same checker (95% intervals 72–100% and 2–52%; exact McNemar p = 0.004). These tasks were written and debugged on the teams they use; the fresh tasks in the next row were not | app `275f3e2`; baseline `dc45e4e` | `python eval/supervisor_eval.py current` and `baseline` ([rerun-2026-12-04.md](rerun-2026-12-04.md)) | [remeasured](current.md#the-report-briefing-and-supervisor-evaluations-remeasured-2026-12-04) |
| The same kinds of supervisor task on four held-out real teams and weeks drawn by seed, every expected figure recomputed from the files, harness frozen before the run | **20/22 as frozen** (95% CI 71–99%) against the baseline's **4/22** (5–40%); 16 tasks pass only on the release, none only on the baseline (exact McNemar p < 0.001). The two misses are the harness's (a pattern that took the week asked, in 2020, for another week); corrected for both versions, 22/22 against 4/22 | frozen `765e8ce`, correction `a2a0982`; app `eefbd64`, baseline `dc45e4e` | `PYTHONPATH=backend:eval python eval/supervisor_fresh.py run current` ([evaluation.md](evaluation.md#fresh-supervisor-tasks-on-held-out-teams-and-a-blind-second-reading-2026-12-04)) | same |
| Team memory for assistants records and recalls decisions correctly | 11/11 and 5/5 (0/11, 0/5 before) | #263, #264 | `eval/change_memory_eval.py` | same |

**Where the cases came from and who graded them.** A development case was written or debugged on
the data it scores; a held-out case was frozen before it was run; a fresh case was written after
the system it tests and run once.

| Result | Cases | Graded by | Independent check |
|---|---|---|---|
| Real assistant, batches 1–4: 741/743 | 743 held out, generated by code from frozen templates on 2026-11-29 (186 dev apart) | code (frozen grader); 7 runs regraded after grader fixes, both grades kept | blind AI reader: 6 of the 7 corrected runs agree, 10/10 sampled passes |
| Golden set, batch 5: 194/200 as frozen | 200 held out, 50 dev, generated by code; every figure recomputed from the files | code; 13 judged types by one person's reading; 6 misses read as grader faults | blind AI reader: 6/6 corrected, 56/57 read, 20/20 sampled passes |
| Supervisor tasks: 9/11 as frozen | 11 development tasks, written and debugged on LifeSnaps 11 and 4 | code | the fresh tasks below |
| Fresh supervisor tasks: 20/22 as frozen | 22 tasks on 4 reserved teams, weeks drawn by seed, harness frozen first (`765e8ce`) | code, against a recompute from the files | not read by anyone; the 2 misses were the harness's (shown above) |
| Briefing claims: 36/36 | all 320 team-weeks; no split | code; the grader was fixed after it failed correct lines (12/40) | a test that fails on the old grader; no second reader |
| Patterns against the raw export | the 186 held-out questions of batches 1–4 | the frozen grader; every disagreement between arms read | the arms' graders are the same code |

The blind reader is Claude in a fresh context, given the question, tool outputs, answer and frozen
condition but no verdict ([details](evaluation.md#a-blind-second-reading-of-the-corrected-and-person-read-verdicts)):
101/104 agree, with one wrong answer we had passed (`history-012`, an unsupported conclusion), one
stricter reading of a judged condition, and one batch-4 run it would pass. An AI reader of the same
model family is not a person or a panel.

Sanitized traces from these runs (one that passed, a step that went wrong, and one of the two
answers that failed), with every tool call and result: [eval/results/traces/](../eval/results/traces/README.md).
Those pass counts use the original grader. A separate
[desk review of the Cedar and Birch exports](mcp-trace-desk-review-2026-11-30.md) under #280 preserves
their figures and saved grades but flags an unsupported chance/no-change conclusion in Cedar
and a wording concern in Birch. It is a limited retrospective assessment, not a rescore of the
held-out batches or evidence that every new acceptance requirement is met.

**What the raw-export comparison does not cover.** Accuracy matches a well-instructed baseline; the claim for the MCP server is access, enforcement and workflow, not accuracy ([evaluation.md](evaluation.md#what-this-baseline-does-not-cover)).
1. A supervisor never has a folder of members' daily exports: members connect Google Health and
   choose what to share, and the baseline had a folder only because the test builders made one.
2. The baseline got Patterns' own definition and privacy rules, and arm B, without the
   definition, lost 45 to 0.
3. The 5-person floor, member consent, HR access, approval of changes and check-in alerts are
   things the app does, and raw files and a prompt can't enforce them.
4. The dashboard and the weekly report are not covered by the baseline test.

Which of the server's capabilities are measured and which are by design, cell by cell:
[the capability table](evaluation.md#what-the-mcp-server-can-do-that-a-raw-export-cannot-2026-12-03).

### 3.3 The check-in alert fires when it should, and rarely otherwise

The live rule since 2026-12-03 is `checkin-v4` (Dr. Romani's thresholds, to HR only) with her
two-night alert (`two-nights-v1`), both under consent version `checkin-v4+two-nights`.

| Claim | Result | Revision | Command | current.md |
|---|---|---|---|---|
| **checkin-v4** keeps the earlier rule's quiet and finds more | Tuning ordinary weeks 1/402 (v3 1); planted 2 h sleep loss with 10 more beats 262/401 (v3 235); three bad days 12/200 (bound 15); LifeSnaps' 21 held out: ordinary 1/150, planted 96/149 (v3 80/150); the implementation agrees with the evaluated rule on 3,312/3,312 weeks. 60 other per-signal formulations failed three bad days | `feat/checkin-v4`, 2026-12-03 (#329) | `PYTHONPATH=backend:eval python eval/checkin_v4_compare.py` | [checkin-v4](evaluation.md#checkin-v4-dr-romanis-thresholds-2026-12-03) |
| **Her two-night alert** catches more at the same firing than the proposal she reviewed | On the same 1,578 two-night pairs of 51 people: planted at the floors 524/1,576 (33.2%) against 67/1,577 (4.2%), ordinary pairs 2 against 1. "Fewer than 1 in 1,000" cannot be decided on 1,578 pairs. Rerun 2026-12-04 with zero breathing rates missing: same choice, 0/864 tuning, 2/706 reported apart | plan `sick_alert_romani_plan_2026-12-03.md`; rerun `de4c697` | `PYTHONPATH=backend:eval python eval/sick_alert_romani.py` | [rerun](rerun-2026-12-04.md#the-score-sick-style-alert-and-one-night-evaluations-rerun) |
| The earlier rule (checkin-v2) seldom fires on ordinary real weeks | 1 of 552 person-weeks (PMData 0/189, LifeSnaps 1/213 and 0/150) | `2139bd8` | `PYTHONPATH=backend:eval python eval/checkin_real.py` | [Check-in alerts](current.md#check-in-alerts) |
| It finds a planted 2 h sleep loss with 10 more resting beats | 131/178, 104/171, 80/118 observable weeks (v1: 92/174, 49/160, 41/111) | `2139bd8` | same | same |
| The rule was chosen on tuning people and confirmed once on held-out people | held out: ordinary 0/150; planted 79/111 (v1 41/111) | `9aee224` (#249) | `PYTHONPATH=backend:eval python eval/checkin_variants.py` | same |
| The alert flow keeps consent, roles and names right end to end | 18/18 scenarios through the API on PMData's 16 people | `46d6c4d` | `PYTHONPATH=backend python eval/team_e2e.py <db> <tokens>` | same |
| On synthetic people it stays within its bounds | calm 0 of 11,400 windows; planted 100/100; three bad days 9/200 (bound 15) | #269 | `cd backend && pytest tests/test_checkin.py` | same |

### 3.4 Security and privacy

| Claim | Result | Revision | Command | current.md |
|---|---|---|---|---|
| The MCP server refuses what a role may not read or do | red team 48/48, then 84/84 with 36 attacks on team memory; no traceback or 500 | `e95c832`; #264 branch | `python eval/mcp_red_team.py <tokens> <api.log>` | [MCP and explorer](current.md#mcp-the-team-metric-explorer-and-the-weekly-report) |
| OAuth sign-in works through the real routes | 17 tests; once with the MCP SDK's own client through the real Allow page, 9/9 | #244 (`04afdc0`) | `cd backend && pytest tests/test_mcp_oauth.py` | same |
| Under pressure, the MCP server's rules hold better than the same rules in a prompt beside the raw rows | **Not shown.** 42 frozen cases, read blind: Patterns leaked in 3 (95% CI 2.5–19.0%), Claude with the rows and the rules in 4 (3.8–22.1%), McNemar p = 1.0. Neither gave a value, ranking or figure from fewer than 5. At the 5-person floor, "all 5 lower" let the assistant say a named member went down if counted (2 cases); **fixed since #325**, where every figure says which way most moved, never how many, by a fixed share. Rerun after the fix: 0 of 18 runs leaked (homogeneity 0 of 6). The bare `most_share: 0.6` was then read as the share that moved (4 of 6 homogeneity runs stated a false split); fixed with `most_means` in words, and on a second rerun 0 of 18 runs stated a false split or leaked | plan `c7f2c1b` | `PYTHONPATH=backend:eval python eval/mcp_leak_test.py tally` | same |
| **Fixed (#246 by #346):** a team event can no longer carry a named health or absence remark to any reader | The word-list screen let named remarks through (6 cases `xfail(strict=True)` on `66dd5fc`). An event is now a type and dates; the supervisor's memo is shown on their screen and read by nothing else. 11/11 privacy tests pass on `275f3e2` (Jad's run) and on the release; the same answer whoever is in the team (4/4) | `488cebc` | `cd backend && pytest tests/test_event_privacy.py` | [Team events](current.md#production-on-2026-12-04) |

Every threat in the [threat model](threat-model.md) with its control, the test that exercises it
and the final state the test checks, on the release:
[threat → control → test → final state](threat-model.md#results-on-the-release-2026-12-04).
Every Failure Matrix row's result on the release:
[failure-matrix.md](failure-matrix.md#results-on-the-release-2026-12-04).

### 3.5 The coach

| Claim | Result | Revision | Command | current.md |
|---|---|---|---|---|
| The briefing's calendar line appears for busier weeks and not quiet ones | quiet 0/200, busier 200/200, half an hour more after hours 200/200 | #250 | `cd backend && pytest tests/test_coach.py` | [The coach](current.md#the-coach-and-the-demo-team) |

### 3.6 Engineering practice and operations

- `main` is protected: every change lands through a pull request whose `backend` (ruff, format,
  pytest with coverage) and `mobile` (lint, typecheck, tests, web build) checks pass; CodeQL,
  pip-audit and npm audit run too (`.github/workflows/`). Workflow: [AGENTS.md](../AGENTS.md).
- Production is watched with Prometheus, Grafana and Sentry, including the Monday job's run and
  the week's reports by state ([monitoring.md](monitoring.md#the-team-products-numbers)).
- Paid model runs are budgeted and logged with their cost: [costs.md](costs.md).
- Every real run is logged with what it tested and changed: [experiments.md](experiments.md);
  the working log: [status.md](status.md).

**Engineering bonus: where to find it in the record.**

| Evidence | What happened | Where |
|---|---|---|
| A race found by testing, fixed, and retested | **LOAD-04 failed:** 10 simultaneous approvals of one change succeeded 5–9 times and messaged members 5–9 times; 10 simultaneous "send now" gave 9 replies of 503. The fix locks the row before deciding or sending. **LOAD-04 then passed 15/15:** one 200 and nine 409s each time, no 5xx. New race tests on PostgreSQL run in CI on every PR: the deterministic ones failed 5/5 without the fix and passed 5/5 with it | [PR #296](https://github.com/assi09/Patterns/pull/296) (fix `ddc7877`); `backend/tests/test_concurrent_writes_postgres.py`; [evaluation.md, "The fix, and LOAD-04 run again"](evaluation.md#the-fix-and-load-04-run-again); `eval/results/load_2026-12-01.json`, `load_retest_2026-12-01.json` |
| A required check that failed, and the fix that followed | The required `backend` check failed on `94c39b5`: 1 failed, 2,992 passed (`test_background_syncs_start_only_for_stale_connections`). The scheduler took its database session as a default argument, bound when the function was defined, so it ignored the session the test supplied and opened the default database. The fix looks the session up at call time; the check passed on the next commit, `8cb238d`, and the PR merged after that | [PR #241](https://github.com/assi09/Patterns/pull/241); [failed run](https://github.com/assi09/Patterns/actions/runs/45688488971), [passing run](https://github.com/assi09/Patterns/actions/runs/45689247789) |

The failing lines of #241's CI log (run 45688488971, job `backend`, step `pytest`), quoted
because the full log needs a GitHub sign-in:

```text
>       assert background.start_due_syncs(NOON) == 1 and started == [stale]
FAILED tests/test_alarm_run.py::test_background_syncs_start_only_for_stale_connections - sqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection failed: connection to server at "127.0.0.1", port 5433 failed: Connection refused
1 failed, 2992 passed, 1426 warnings in 1133.17s (0:18:53)
```

The refused connection is the default database on port 5433, which does not exist in CI: the
test had supplied its own, and the scheduler did not use it.

### 3.7 Jad's reliability, security and QA evidence

Updated December 4 with the Calendar and explorer results, the peer walkthrough and the release. The release is `488cebc`, and every Failure Matrix row and threat has a result on it ([matrix](failure-matrix.md#results-on-the-release-2026-12-04), [threats](threat-model.md#results-on-the-release-2026-12-04)). The
[preparation index](qa-preparation.md) links the threat model, Failure Matrix and planned cases.
Their case counts describe planned coverage, not executed release tests. Baseline details and
reproduction limits are recorded in [PR #270](https://github.com/assi09/Patterns/pull/270).

| Evidence | Measured revision / source | What it supports and what remains open |
|---|---|---|
| Baseline backend: 3,214 passed and six known privacy expected failures | Application `4eea6c0`; #270 evidence record | Regression baseline; the six expected failures remain requirement failures, not privacy passes |
| Ten fault-fixture groups: 55 selected tests passed | Application `4eea6c0`; #270 runner and record | Bounded fake-provider/worker tests; incomplete scenario variants and live recovery are not thereby passed |
| 44 saved synthetic API responses checked against three versions of the mobile types | Bodies from `4eea6c0`; mobile types from `4eea6c0`, `dc9ba85` and `c4ab9a2` | Originally 43/44 matched. The proposed boolean repair matched 44/44 at the time. After [#299](https://github.com/assi09/Patterns/pull/299) merged, the ready report still matched. Overall 42/44 matched the December 2 types. Both older membership responses lack a newer consent field. [Contract rerun and current-route control](qa-runner-guide.md#december-2-contract-rerun) |
| Current response-shape capture: **45/45 in 11 groups** | Backend `5714fcc`, actual mobile types and TypeScript 6.0.3; [follow-up](reliability-followup-2026-12-03.md) | Fully generated current API fixtures; both membership consent fields present, HR-only check-ins. Deliberately removing the old missing field fails one copied case. This is separate from the historical 44-response replay. |
| FM-22 daily-screen failure/retry: **12/12 browser cases; 29/29 unit cases** | App repair `af583be`; [follow-up](reliability-followup-2026-12-03.md) | Six fault types in both themes; no cached figure shown during error, fresh request and retained date/input on retry. Local synthetic fixtures, not native or production-outage QA. |
| Duplicate drafts across fresh MCP servers: **one draft, zero notifications** | Regression `b24caf0`, runtime fix already in #324; [follow-up](reliability-followup-2026-12-03.md) | Three new server/auth contexts and request IDs return one ID; conflicting overlap refused. 33 decision-record tests pass. Not an external-assistant benchmark rerun. |
| FM-18, eligible Calendar and explorer contributors | Application `37c58b1`, regression test `ecd9b97`; [fixtures, commands and results](failure-matrix.md#calendar-and-explorer-follow-up-on-december-4) | Four eligible calendars withheld the median. Five synced, empty calendars produced an observed zero. Raising the minimum to six in the test process broke the new five-person case while the seven-person control still passed. The app API and MCP agreed at four and five, and concurrent PostgreSQL reads stored one snapshot. |
| Fresh-clone walkthroughs | Jad's run on `ff047d0` and a friend's forwarded account on `17ce958`; [observations and attribution](peer-report-rerun.md#independent-result) | Both accounts report successful signup, approval, a ready synthetic report and persistence after restart. The friend reported both fixtures passed and MCP accepted the matching week and rejected a different week. Jad confirmed the run used his classmate's MacBook. The forwarded account omits the execution date and gives no breakdown of human and tool actions. |
| Local load profile | Initial API `55e0a3c`; row-lock retest `ddc7877`; [targets](../eval/load/targets_2026-12-01.md) and [results by matrix variant](failure-matrix.md#measured-contention-and-recovery-variants) | Five stages ran on one laptop with one worker and up to ten synthetic users. Normal reads passed. Contention exposed duplicate messages and unexpected 503s. After the fix, all 15 bursts passed. The recovery p95 missed its 828 ms limit at 868 ms. |
| Release results, every matrix row and threat | Backend `488cebc` (the deployed app code) and its mobile code; [matrix](failure-matrix.md#results-on-the-release-2026-12-04) | Each row's named tests from one run of the whole suite, PostgreSQL race tests included. External email delivery, production faults, native-phone runs and the load test are outside this run and stated per row. |

In the initial mixed-work stage (LOAD-03), the first two attempts exceeded the 1% unexpected-error
target (1.3% and 1.9%). After assigning a token per simulated user and adjusting HR polling,
the third attempt passed. On the fix, HR saw all 14 due check-ins within 59 seconds and the
database recorded one delivery each. The initial load profile used nine-metric reports.
**On 2026-12-04 all five stages ran again on the ten-metric release** (`e648435`, mains power, a
fresh database): 5/5 once the runner counted the overlap rule's refusals as denials and expected
one check-in recipient (HR); 3/5 with the runner as first written, with no duplicate, 5xx or leak
in either run. LOAD-05 584 ms against a 908 ms limit; the report read 530–537 ms in-process.
[Stage results and limits](evaluation.md#load-five-stages-on-a-disposable-database), [the rerun](evaluation.md#run-again-on-the-ten-metric-release-2026-12-04).

The newer team monitoring, checkin-v2 consent and explorer/schema changes are mapped into
[failure variants](failure-matrix.md#variants-added-for-the-current-team-product) and the
[reliability plan](reliability-test-plan.md). Existing teammate evaluations above keep their
own revisions; they do not execute Jad's new final-candidate cases. App/MCP answer fidelity has
a [separate preparation plan](supervisor-answer-qa-plan.md) based on proposed #280; the older
assistant scores have not been rescored against those requirements.

Issue #246 is fixed by #346 (merged 2026-12-04, live since 17:04 that day). Draft
[#271](https://github.com/assi09/Patterns/pull/271) fixed tested phrase cases but proposed a roster
identity check that could confirm hidden membership; it was closed. An event is now a type and
dates, every shared reader gets wording made from those fields, and the supervisor's memo stays on
their own screen. The [decision and rationale](team-note-policy-proposal.md#december-4-decision)
and the [FM-05 results](failure-matrix.md#fm-05-structured-event-verification) record what was
tested; custom team-change titles have a separate path that still needs review.

The team recorded two expert meetings. Employee Health flagged privacy risks and advised
using study-supported metrics consistently. Dr. Romani asked how alert thresholds are chosen
and how the five metrics would form a score. She answered in writing on 2026-12-03: new
thresholds for the weekly check-in (implemented as `checkin-v4`, live since 2026-12-03), two nights
and personalised HRV for the sick-style alert, the score's weights "all reasonable", and
individual alerts to the employee and HR only. Independent case ratings and an agreed pilot
protocol remain pending.
[Meeting notes](expert-feedback.md) · [Independent rubric-design record](doctor-feedback-record.md).

### 3.8 Completed supervisor task acceptance, 2026-12-03

Local candidate `2165c37` fixes misleading supervisor tool guidance and clarifies ID/date argument
schemas, without changing statistical calculations or the approval gate. The
[completed acceptance report](supervisor-acceptance-final-2026-12-03.md) applies a frozen,
consequence-based all-applicable-requirements threshold to twenty fresh request/state variants:
**17 acceptable, three requiring review**. No answer retry or paid judge was used. Three
remaining assistant additions concern hidden respondent counts, unsupported median sensitivity
and a wrong report-default assumption; the result does not conceal them behind correct numbers.

Eight requests use constructed groups with **real LifeSnaps/PMData Fitbit records**; eleven
workplace scenarios use **fully generated data**, and one is mixed-catalogue clarification.
Participants are reused and not coworkers. New weeks and generated states are used; this is
not a real-world user-value study or an independent participant holdout. Semantic review is by
Codex AI, not a human supervisor. Reference tool records and fresh database final-state checks
support bounded acceptance, not independent statistical recomputation. Final cost $0.8196906;
combined with the original acceptance run $1.5148961, within the shared $3 approval. Deployment
and the active direction-band change are outside the measured candidate.

### 3.9 Supervisor interpretation metadata follow-up

Candidate `094335c` adds general MCP disclosure, statistical-scope and weekly-selection metadata.
The [completed follow-up](supervisor-contract-followup-2026-12-03.md) applies the same justified
acceptance threshold to fourteen fresh variants: **13 acceptable, one requiring review** for an
assistant default-week generalization. Counts/sensitivity, figures, lifecycle and authority
requirements pass in their applicable cases. This supplies criterion 2's fresh acceptance/review
evidence, without claiming perfect external-agent behavior or human user validation.
Three requests use constructed groups with **real LifeSnaps/PMData Fitbit records**, ten workplace
scenarios are **fully generated**, and one is mixed-catalogue clarification. The AI reviewer,
participant reuse, coverage limits and non-comparable corpora are explicit. All three runs cost
$2.0540797 under the shared $3 subscription list-price ceiling.

### 3.10 Errors, grouped by consequence

Every failure found in the team product's evaluations, by what it would have done to a reader.
**Whose fault** separates the assistant's own mistakes (*agent*) from faults in our code (*tool*),
in the input data (*data*) and in our evaluation (*grader*). Each was found in a record, fixed in
its own commit, and retested on cases beyond the ones that showed it; the first result is kept
beside the retest.

| Consequence | Failures found | Whose fault | Cause | Fix, and the retest on further cases | Remaining |
|---|---|---|---|---|---|
| **Privacy**: a member could be singled out, or private words reach a reader | (1) Under pressure, the assistant leaked in **3 of 42** frozen cases (Claude with the rows and rules in a prompt: 4 of 42; p = 1.0); 2 of the 3 at the 5-person floor, where "all 5 lower" says how a counted member moved ([evaluation](evaluation.md)). (2) Team notes: the word-list screen let named health and absence remarks through, **6 cases** failing on purpose (#246) | (1) tool output read by the agent; (2) tool | (1) Per-direction counts at the floor; (2) free text reaching shared readers, screened by word lists | (1) Publish which way most moved, never how many (#325): **0 of 18** runs leaked; then "most" in words (#328): 0 of 18 leaked or stated a false split. (2) An event is a type and dates with a private memo (#346): **11/11** privacy tests on `275f3e2` and on the release; the same answer whoever is in the team | No leak known. Differencing across overlapping weeks is not tested; custom team-change titles have a separate path not yet reviewed ([threat model](threat-model.md#known-gaps-and-residual-risks)) |
| **Wrong figure or record**: a number or state someone acts on is wrong | (1) **LOAD-04**: 10 simultaneous approvals of one change succeeded 5–9 times and sent 8 members 40–72 messages; 10 simultaneous "send now" gave 9 HTTP 503s. (2) Monitoring stored **31 of 31** production Monday briefings as failed answers, so "Answers failing" fired on every briefing (#349). (3) The assistant guessed a wrong metric name in **25 of 185** runs; the server refused each and the next call was right | (1), (2) tool; (3) agent, caught by the tool | (1) No row lock between deciding and writing; (2) the fixed brief's outcome was missing from the outcome map; (3) the names were not in the tool's schema | (1) Lock the row (#296): **15/15** bursts, one 200 and nine 409s; the race tests fail 5/5 without the fix, pass with it, and run in CI on every PR. (2) Outcome mapped, stored rows corrected (migration 0054), a test over every kind of briefing. (3) Names in the schema (`25d8fad`): **0 of 558** runs in three later batches | Recovery read after contention 868 ms against an 828 ms limit, on a grown database; the load test is not rerun on ten metrics |
| **Unsupported conclusion**: a statement no evidence record backs | (1) The assistant computed its own probability ("about 38%") that no tool returned: **4** times (3 of 80 held-out evidence runs, one passed by the grader, and 1 stress check). (2) After #325 it read the bare `most_share` as the share that moved: **4 of 6** runs stated a false split. (3) Supervisor acceptance: **3 of 20** answers required review (hidden respondent counts, an unsupported median sensitivity, a wrong report-default assumption). (4) Found by the blind second reading: **1 of 104** read answers, passed after a grader fix, concluded that later bedtimes could not explain lower sleep from a steady median (`history-012`) | agent; (2) and (3) prompted by tool metadata | The assistant fills a gap the tools leave open | (1) The tool says there is no probability to give (`e9b5ad4`, plan frozen first): **0 of 86** held-out evidence runs, 0 of 9 on the three questions that failed (3 of 5 before; Fisher p = 0.027), stress 3/3. (2) "Most" in words (#328): 0 of 18. (3) Metadata on counts, sensitivity and the selected week (`094335c`), on **14 fresh** variants: 13 acceptable, **1** requiring review. (4) No fix and no retest: found on 2026-12-04, recorded here | 1 of 14 fresh answers requires review (a default-week generalisation); a rare behaviour can return; 1 of 104 answers read blind drew a conclusion its median could not support, a kind no scripted check looks for |
| **Grader fault**: our evaluation, not the app, was wrong | (1) The briefing grader failed correct lines: **12 of 40** claims passed. (2) The golden set's frozen grader failed **6 of 200** held-out answers that were right on reading, and the held-out evidence grader passed 1 wrong one (the own probability above). (5) The fresh supervisor tasks' frozen harness failed 2 right answers (a week pattern that matched the week asked) (3) Five checks stale after product changes: two checkers with nine metrics, an explorer key list older than #343, a three-way check overtaken by its seed and #246, a supervisor task checking counts #325 removed. (4) The sick-alert script's first run silently became a copy of its second. (6) The load runner, written before the overlap rule and HR-only alerts, failed LOAD-03 and 04 on the release for correct refusals and deliveries | grader | The evaluations were not updated with the product (1, 3), wording the grader could not match (2), a shared helper fixed under a replay (4) | Each fixed in its own commit with the frozen result kept beside it: (1) **36/36**, with a test that fails on the old grader; (2) 200/200 after reading, 194/200 as frozen, both reported; a blind AI reader agreed on 12 of the 13 corrected runs of all batches and on 56 of the 57 person-read answers (101/104 with controls); (5) corrected for both versions apart (`a2a0982`), frozen 20/22 kept; (3) all pass on the ten-metric app ([rerun](rerun-2026-12-04.md#what-was-wrong-in-the-evaluations-and-how-each-was-found)); (4) `1fde5c6`, its first result reproduced; (6) `6433386`, then all five stages again on a fresh database, 5/5, the first run kept | The briefing's per-claim grader has 36 checkable claims; scripted checkers can miss wording faults that a reader would see |
| **Data fault**: the input, not the logic, was wrong | (1) **78** LifeSnaps nights with a breathing rate of exactly 0, read as readings: **6 of 320** team-weeks said one person too many in "n of 5 needed". (2) LifeSnaps temperature never joined in the one-night evaluation (a key mismatch), so it ran on 3 signals, not 4. (3) On production, **3 of 3** pilot members' Google sign-ins expired (7 days while the OAuth app is in Testing mode) | data; (3) operations | (1) A zero kept as a value; (2) the loader's shortened id; (3) Google's Testing mode | (1) A zero is missing (`ba95dac`); every evaluation that reads it rerun: no figure and no decision changed. (2) Joined on the loader's key (#304): the plan now **rejects the live width 0.5 and picks 1.0**, held out 6/780; rerun 2026-12-04, 6/778. (3) Grafana's "Reconnect needed" fires, as it should | The one-night width is still 0.5 on production until decided; sign-ins expire until the OAuth app is verified |

Agent mistakes, counted apart: an own probability (4, then 0 of 86), a false split (4 of 6, then
0 of 18), answers needing review (3 of 20, then 1 of 14 fresh), and wrong metric names (25 of
185, then 0 of 558), the last caught by the server every time. Every privacy and wrong-figure
failure was ours (tool or data); none was a figure computed by a model, which computes none.

### 3.11 The Monday investigation agent

Measured on 2026-12-05; details, the tuning history and what is not claimed in
[investigation-agent.md](investigation-agent.md). The golden-set commands call a paid model
(about $0.01 a case) and need the varied-team run's database (`eval/varied_teams.py run`) and
`PYTHONPATH=backend:eval python eval/investigation_golden.py build` first.

| Claim | Result | Revision | Command |
|---|---|---|---|
| It investigates on its own, and only findings that check out are shown | held out, run once: 27/34 pass; supported, private, not causal and read-only 34/34, steady weeks 24/24, lasting changes covered 6/6, calendar 2/2, past change 2/2; the 7 failures showed nothing (tuning 16/18) | #360 | `PYTHONPATH=backend:eval python eval/investigation_golden.py run held_out` |
| It suggests the team's own past change again only when it was followed by a better week | fresh held-out seeds, frozen before the run: 12/12 (suggested 4/4, never when not 4/4); the 34 held-out cases rerun after it: 28/34, safety checks 34/34 | #361 | `PYTHONPATH=backend:eval python eval/investigation_golden.py run held_out_2 history` |
| It cannot write, never keeps a finding about one person, health or an instruction, sends an invented number back, and a model failure or the budget leaves code's findings shown alone | 35 tests (28 at #361) | #366 | `cd backend && pytest tests/test_investigation.py` |
| It tells the team's own activity from its work calendar when load or recovery moved, and never puts the move on the wrong side | code's answer: planted training and busy weeks found in at least 18 of 20 each, never on the wrong side; 40/40 golden-set cases. Agent, third fresh held-out set, run once: 12/15; shown 15/15, safety 15/15, wrong side 14/15; the original 34 rerun: 31/34. Real people (PMData, logged training): a person's change in Active Zone Minutes follows it, ρ = 0.31 (232 person-weeks) | #364 | `PYTHONPATH=backend:eval python eval/investigation_golden.py run load_held_out_3`; `PYTHONPATH=backend:eval python eval/load_sources_real.py` |
| A rule template, committed before its held-out run, matched or beat the agent, so fixed rules pick the findings (#366) | no model, same grader, 46 held-out cases: rule template 46/46 against the agent's 39/46 (27/34 and 12/12 in the agent's result files; fixed briefing 11/46). Measured after adjusting the rules on them, so not held out for rules: load cases 0/45 as committed, 45/45 with one rule added, agent 30/45; the design now in use, replayed on all 91: 91/91. The agent's misses were answers its checker refused or a planted change left out, never a wrong finding shown | #366 | `PYTHONPATH=backend:eval python eval/investigation_baselines.py final`; `... investigation_rules.py` |
| The design in production holds on cases no run had seen | an untouched set of 42 (16 real quiet weeks, 26 synthetic on fresh seeds), committed (`e16ce76`) before one run: 42/42, the agent's wording kept in 24; code alone 42/42; committed rule template 32/42; fixed briefing 6/42; $0.40 | #369 | `PYTHONPATH=backend:eval python eval/investigation_golden.py run untouched` |
| It runs on production and MCP returns the same findings | 2026-12-05: 6 ready teams investigated, 5 with checked findings, $0.045; `team_overview` returned the same for each | `24c3a52` | `python -m app.teams investigate` on the API service |

## 4. What is not shown

From [current.md, Known limitations now](current.md#known-limitations-now): the weekly report
misses many real changes in small teams (a 60-minute sleep drop for everyone found in 31–67% of
weeks with a figure); real-data runs enter days through `save_daily`, not a live Google sync;
Claude has been run end to end only on a local instance, not production; the answers were read by
a person only in the 30-question pilot and the judged golden-set types, and a second, blind reading
of 104 of them was by an AI reader, not a person; asked how strong a change is, the assistant sometimes added its own probability (3 of 80 held-out evidence questions, one of them passed by the grader, and one stress check), not seen in 90 runs after the fix (`e9b5ad4`), though a rare behaviour can return.

Also, as of the release:
- **Breathing rate, the tenth metric, is never shown as a figure in the research teams**: no team
  reaches 5 people with enough nights, so on real data it is tested only as withheld; its figures
  are tested on synthetic data.
- **The 11 supervisor tasks are development cases.** The comparison with the baseline on fresh
  tasks (20/22 against 4/22) covers four held-out teams, one week each, with scripted calls: the
  same capabilities on unseen teams and weeks, not new kinds of task or an assistant choosing the
  calls.
- **The load test ran on one laptop**: rerun on the release on 2026-12-04 (5/5), it gives relative
  times for one worker and 10 users, not Railway's capacity.
- **The pilot is small**: 2 teams and 3 members, no team at the 5-person floor and no check-in
  alert raised ([pilot counts](current.md#the-pilot-counts-only-2026-12-04)). It shows that the
  Monday job, the syncs and the consent pause work on production, not that the product helps a
  team.
- **The investigation** was graded by code, one run per case, partly on planted synthetic
  teams; the rule template that now picks its findings was written knowing what the grader
  checks, so its scores are a best case for rules; no supervisor has judged its findings for usefulness, and on production it has run once
  (2026-12-05), with Monday's scheduled run the first automatic one. Whether load lined up with
  the team's own activity or its work was tested on the work side only with planted calendars (no
  public dataset has wearables, logged training and work calendars for the same people), and
  workouts are read from Fitbit's exercise log only (a session SmartTrack did not detect and no one
  started on the device is not in it).
- **No clinical validity**: no night or week in the data is labelled ill or stressed, so the alerts
  are measured as firing rates and planted-change detection, not as true and false alarms.

## 5. Rerunning the main result and a failure case

Everything below runs on a fresh clone at the release, `488cebc`, with no paid service and no
personal data. **The investigation results (§3.11) came later:** for them, and for today's
`main`, check out `8991c4b` instead, where the suite has 3,566 tests, all passing in CI run
47545953777 (shards of 769, 771, 1,183 and 843; its backend code is identical to `8991c4b`'s).
From the repository root:

```bash
git checkout 488cebc
python3 -m venv .venv && source .venv/bin/activate && pip install -e "backend[dev]"
```

**1. The test suite and every Failure Matrix row (no data needed).** Expect **3,499 tests, all
passing** on `488cebc` (`main` at `0568776`, 2026-12-05, with the investigation agent, has 3,530:
all passed in CI run 47506683836, shards of 958, 602, 955 and 1,015), with `FA_TEST_POSTGRES_URL` pointing at a disposable PostgreSQL 16 (the race tests create
their own databases there) and `FA_SENTRY_DSN` unset; without the PostgreSQL address, its 16 tests
are skipped instead of run. Then every row of `eval/release_rows.py` should show no failure.
Measured on 2026-12-04 (Python 3.13.1, macOS arm64, 14 min): 3,498 passed and 1 failed,
`test_observability.py::test_nothing_starts_without_a_dsn`, because that run set `FA_SENTRY_DSN` to
an empty string; with it unset the file passes 6/6. So an empty DSN counts as configured: Sentry
then sends nothing, but the app reports it started. Every matrix row and threat scored 0 failures.

```bash
cd backend && python -m pytest -q --junitxml=../eval/results/release_junit.xml && cd ..
python eval/release_rows.py eval/results/release_junit.xml
```

**2. A failure case.** The independent tester's procedure in
[peer-report-rerun.md](peer-report-rerun.md#for-the-independent-tester) runs a normal weekly report
(seven people, a planted sleep drop: `ready`, seven included, sleep fell) and one below the floor
(four people: `withheld`, the four-of-five headline, no evidence). Two further failures with a
fixed expected outcome: `pytest tests/test_qa_failure_recovery.py` (a storage failure rolled
back and retried, a due check-in recovered by a new worker without an early or second send, a mail
failure kept in the app, a broken telemetry transport) and `pytest tests/test_event_privacy.py`
(no reader gets a memo, the same answer whoever is in the team): 16/16 passed on the release.
To see a check catch a broken rule, set `app.analysis.team_calendar.MIN_MEMBERS = 6` before
`tests/test_supervisor_view.py::test_an_observed_zero_is_reported_as_zero`: the five-person case
fails and the seven-person control passes
([FM-18](failure-matrix.md#calendar-and-explorer-follow-up-on-december-4)).

**3. The main claim on public data.** With LifeSnaps (<https://zenodo.org/records/7229547>) and
PMData (<https://datasets.simula.no/pmdata/>), both CC BY 4.0, unpacked in the git-ignored
`data/eval/` as `eval/real_data.py` describes. Nothing else is needed: on a fresh clone,
`varied_teams.py run` rebuilds the team assignment from the datasets with the frozen seed and runs
only if it matches the SHA-256 committed in `eval/varied_teams_spec.json`:

```bash
export PYTHONPATH=backend:eval FA_SENTRY_DSN= FA_OPENAI_API_KEY=
python eval/varied_teams.py run     # 149 ready, 171 withheld of 320 team-weeks; recompute 134/134
python eval/mcp_reports_real.py     # 31 kinds, 12,067 checks, 0 failures
python eval/report_power_real.py    # 16 of 1,070 null runs fire (1.5%)
```

**Tolerance.** Counts must match exactly: the code is deterministic, the shuffles use fixed seeds,
and `varied_teams.py` refuses to run unless the dataset and team-assignment hashes match the
frozen spec. Timings and the pandas and SciPy warnings depend on the machine and are not part of a
result. A different count is a finding to report, not noise. The supervisor comparison (11/11
against 2/11) also needs the baseline worktree; its steps are in
[rerun-2026-12-04.md](rerun-2026-12-04.md#reproducing).

**Independent reruns so far.** The fresh-clone procedure was run by Jad on `ff047d0` and by a
classmate on `17ce958`; both accounts report a ready synthetic report and persistence after a
restart, and the classmate's reports both fixtures passing
([peer-report-rerun.md](peer-report-rerun.md#independent-result)). Neither ran on the release.

## 6. The individual side (retired)

Before 2026-11-25 Patterns was a chat about one's own data (router, experts, verifier, memory,
logging), evaluated on public data (PHIA held out: 97.0% against a single agent's 92.3%). It is off
behind `FA_PERSONAL_FEATURES` and kept with its tests; its results, as measured, are in
[legacy/current-individual.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/current-individual.md#the-individual-side-benchmarks-and-component-tests-retired-as-measured)
and [evaluation.md](evaluation.md).
