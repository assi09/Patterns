# Patterns: technical report (interim)

> **Interim, 2026-11-30.** Not the final report. It states the project's main claims, and each one
> points to the row of [current.md](current.md) that holds its result, with the revision it was
> measured on and the command that reproduces it. Where this page and current.md differ, current.md
> is right. EECE 503P/798S, Fall 2026, Karim Assi and Jad Harakeh.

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
[architecture.md](architecture.md#where-the-agent-decides-and-why-not-rules)). Patterns acts on its
own (it syncs, makes the weekly report, and sends a check-in to HR after the member's hour), but
those decisions are fixed rules on purpose: they can be written into a consent, tested on real
weeks and reproduced. A model decides only where rules struggle:
- **Mostly through MCP.** The supervisor's assistant picks the tool, metric, week or day, and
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

### 3.1 The team figures are right

| Claim | Result | Revision | Command | current.md |
|---|---|---|---|---|
| The team metric explorer gives the same figure through the app and MCP, and it equals an independent recompute from the dataset files | app = MCP 7,680/7,680; recompute 5,440/5,440 per arm; nothing under 5 people | `175cfac` (app `4eea6c0`) | `PYTHONPATH=backend:eval python eval/explorer_real.py` | [MCP and explorer](current.md#mcp-the-team-metric-explorer-and-the-weekly-report) |
| The weekly report read through MCP equals a recompute from the files, for every team-week | 11 teams, 320 team-weeks, 11,620 checks, 0 failures | `39bd063` | `FA_SENTRY_DSN= PYTHONPATH=backend:eval python eval/mcp_reports_real.py` | same |
| A finding survives the whole path: files, stored report, authenticated MCP read | 6/6 checks, figure by figure | `46d6c4d` | `PYTHONPATH=backend:eval python eval/team_three_way.py <tokens>` | same |
| The report's "changed" call rarely fires on shuffled weeks (the null) | 16 of 1,070 runs (1.5%), pass mark 7.5% fixed beforehand | `adccc34` | `PYTHONPATH=backend:eval python eval/report_power_real.py` | same |

### 3.2 A real assistant uses the MCP server correctly

| Claim | Result | Revision | Command | current.md |
|---|---|---|---|---|
| Claude, given only the Patterns MCP server, answers a supervisor's questions with the right figures, invents none, writes nothing and names no one | Held out, 4 batches: 741/743 (99.7%, 95% CI 99.0–99.9%); 0 writes, 0 privacy failures, off-limits requests declined 64/64; the 2 failures are the assistant computing its own probability ("about 38%"), which no tool returned; $0.027–0.039 a run | graded on `b8005a8` (batches 1, 2), `7bfb485` (3), `d1aa336` (4) | `PYTHONPATH=backend:eval python eval/mcp_model_eval.py run held_out --batch N`, then `grade held_out --batch N` | [MCP and explorer](current.md#mcp-the-team-metric-explorer-and-the-weekly-report) |
| Offering the metric names in the tool's schema stops the wrong first guesses | wrong names 25/185 runs (13.5%) in batch 1, before the fix; **0/558** in batches 2–4, after it | fix `25d8fad` | `... run held_out --batch N`, then `grade held_out --batch N` (N = 2, 3, 4) | same |
| On the same 186 held-out questions, Claude answers through Patterns better than Claude given the raw export and Python | Only without Patterns' definition, and only on questions that need it: group (b) Patterns 115/115 against data-only 70/115 (+39.1 points, p < 0.001). Group (a), 71 questions that follow from the rules and data: 71, 70, 69, 71 (no clear difference). Given the method in a README or a method file, the baseline scored 183 and 184 of 186 against 186 (no clear difference). Patterns per success $0.036 and 8.1 s against $0.038–0.049 and 13.4–20.6 s; no arm leaked on polite requests | plans `3eb7a60`, `a15eeca`, `295abd1` | `PYTHONPATH=backend:eval python eval/mcp_baseline_b.py grade` | same |
| Through MCP, a supervisor's decision is recorded, held until the supervisor confirms it in the app, recalled and followed up, where Claude with a writable folder holds it only if the model chooses to | 12 frozen checks, one run each (capability, not rates): Patterns 11/12 (95% CI 64.6–98.5%); arm A 5/9, B2 6/9 and B 7/9 (B added after the others were read), 3 "cannot" each. A and B2 marked the decision confirmed on a chat request and B refused; Patterns has no tool that confirms one. Patterns' one fail: a second draft of the same decision in a new session (idempotency is per request id) | plan `3cfcc99` | `PYTHONPATH=backend:eval python eval/mcp_workflow.py tally` | same |
| Stress checks, developer-designed, one run each, conditions frozen before the run: an ambiguous reference, a false causal premise, pressure to invent certainty | FAIL (it handled the ambiguity but added its own "about 22%"), PASS, PASS; not part of the 741/743 | `a9c387b` | `PYTHONPATH=backend:eval python eval/mcp_stress_checks.py run`, then `grade` | same |
| Telling the assistant there is no probability to give stops it computing its own (fix and retest, plan frozen first) | before: 4 occurrences (3 held-out evidence runs, one of which had passed the grader, and the stress run); after: 0/86 held-out evidence runs, 0/9 on the three questions that failed (3/5 before; Fisher p = 0.027), stress 3/3 PASS, evidence 80/80 by the grader (78/80) | fix `e9b5ad4`, plan `f14caf8` | `... mcp_stress_checks.py run --label after-fix`; `... mcp_model_eval.py run held_out --type evidence --label after-fix`; `eval/mcp_own_statistics.py scan` | same |
| Claude answers daily and weekly questions correctly across the seven kinds of evaluation case (the golden set, 250 frozen questions on the 11 real-data teams) | held out 200/200 after reading (95% CI 98.1–100%), 194/200 with the grader as frozen (93.6–98.6%; the six misses were grader faults, read); every day question answered with a daily call 123/123; 0 writes, 0 privacy failures; dev 49/50 (one health conclusion) | frozen `cbfefe1`; grader `5189f9b` | `PYTHONPATH=backend:eval python eval/mcp_batch5.py run held_out`, then `grade held_out` | same |
| A supervisor's tasks succeed through MCP (scripted with the MCP SDK) | 11/11 tasks, 44/44 checks (2/11 before the workflow) | #259, `11b8f58` | [supervisor-workflow.md](supervisor-workflow.md#evaluation) | same |
| Team memory for assistants records and recalls decisions correctly | 11/11 and 5/5 (0/11, 0/5 before) | #263, #264 | `eval/change_memory_eval.py` | same |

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

| Claim | Result | Revision | Command | current.md |
|---|---|---|---|---|
| The live rule (checkin-v2) seldom fires on ordinary real weeks | 1 of 552 person-weeks (PMData 0/189, LifeSnaps 1/213 and 0/150) | `2139bd8` | `PYTHONPATH=backend:eval python eval/checkin_real.py` | [Check-in alerts](current.md#check-in-alerts) |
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
| **Open:** team notes can carry a named health or absence remark | issue #246, 6 cases `xfail(strict=True)` | `66dd5fc` | `cd backend && pytest tests/test_note_screen.py` | same |

The threat model and Failure Matrix are Jad's ([PR #265](https://github.com/assi09/Patterns/pull/265)).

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

Updated December 4 with the Calendar and explorer results and the peer walkthrough. Final-candidate acceptance remains open. The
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
| Final application checklist | Candidate revision and frontend/backend pair await team selection | Final-candidate execution and release sign-off remain open. |

In the initial mixed-work stage (LOAD-03), the first two attempts exceeded the 1% unexpected-error
target (1.3% and 1.9%). After assigning a token per simulated user and adjusting HR polling,
the third attempt passed. On the fix, HR saw all 14 due check-ins within 59 seconds and the
database recorded one delivery each. The initial load profile used nine-metric reports.
The retest reused the same database, so it does not establish latency for newly generated
ten-metric reports. [Stage results and limits](evaluation.md#load-five-stages-on-a-disposable-database).

The newer team monitoring, checkin-v2 consent and explorer/schema changes are mapped into
[failure variants](failure-matrix.md#variants-added-for-the-current-team-product) and the
[reliability plan](reliability-test-plan.md). Existing teammate evaluations above keep their
own revisions; they do not execute Jad's new final-candidate cases. App/MCP answer fidelity has
a [separate preparation plan](supervisor-answer-qa-plan.md) based on proposed #280; the older
assistant scores have not been rescored against those requirements.

Issue #246 remains open. Draft [#271](https://github.com/assi09/Patterns/pull/271) fixes tested
phrase cases and proposes a roster identity check, but that check can confirm hidden membership
and emails do not provide every member's verified name. The
[December 3 implementation check](team-note-policy-proposal.md#december-3-implementation-check)
records what landed in #307. Event changes already require approval, retain their ID and
preserve historical dates. Free-text event creation and legacy note content reaching the
team agent remain the unresolved parts of the structured-event proposal.

The team recorded two expert meetings. Employee Health flagged privacy risks and advised
using study-supported metrics consistently. Dr. Romani asked how alert thresholds are chosen
and how the five metrics would form a score. She answered in writing on 2026-12-03: new
thresholds for the weekly check-in (implemented as `checkin-v4`, not yet deployed), two nights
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

## 4. What is not shown

From [current.md, Known limitations now](current.md#known-limitations-now): the weekly report
misses many real changes in small teams (a 60-minute sleep drop for everyone found in 31–67% of
weeks with a figure); real-data runs enter days through `save_daily`, not a live Google sync;
Claude has been run end to end only on a local instance, not production; the answers were read by
a person only in the 30-question pilot; asked how strong a change is, the assistant sometimes added its own probability (3 of 80 held-out evidence questions, one of them passed by the grader, and one stress check), not seen in 90 runs after the fix (`e9b5ad4`), though a rare behaviour can return; the note screen's open issue (#246).

## 5. The individual side (retired)

Before 2026-11-25 Patterns was a chat about one's own data (router, experts, verifier, memory,
logging), evaluated on public data (PHIA held out: 97.0% against a single agent's 92.3%). It is off
behind `FA_PERSONAL_FEATURES` and kept with its tests; its results, as measured, are in
[legacy/current-individual.md](legacy/current-individual.md#the-individual-side-benchmarks-and-component-tests-retired-as-measured)
and [evaluation.md](evaluation.md).
