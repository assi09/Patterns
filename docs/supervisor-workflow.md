# The supervisor workflow

**Current contract reviewed 2026-12-03 against `ef3509d` (including deployed #307),
with the local supervisor tool-clarity repairs documented in the
[acceptance report](supervisor-acceptance-final-2026-12-03.md) and
[contract follow-up](supervisor-contract-followup-2026-12-03.md), measured on `094335c`.**
The evaluation and production rehearsal below retain their original dates and revisions; they
are historical evidence, not verification of every later feature. The later upstream duplicate-decision rule (#324, `8aaa5c0`) is documented below but was not
exercised by the frozen acceptance run; the direction-band privacy change is now integrated from main.
The latter replaces exact higher/lower counts with a majority-direction band; it changes the
answer/privacy contract. The assistant acceptance runs retain their pre-band revisions. Exact-count examples in the
historical records below describe what was measured then; current responses expose only the
majority direction. Integration verification is recorded in the contract follow-up.

**Doctor-review compatibility (2026-12-03):** #329's `checkin-v4` implementation has been live
since 2026-12-03 (with #332's two-night alert). Individual biometric alerts go to the employee first and the
team's HR contact after the person's hour, never to the supervisor or their assistant. Email,
inbox, app access and reminders use the same HR-only recipient rule, with no supervisor fallback
when HR is absent. Historical supervisor deliveries confer no current access or reminders.
`team_checkin_alerts` is removed from MCP, and the legacy assistant-sharing setting cannot be
enabled. Supervisors see team aggregates only. #330's two-night sick-style experiment failed
its frozen building condition and remains unimplemented. Earlier assistant acceptance scores
retain their original revisions and do not validate the new alert rule.

What Patterns does for a supervisor. It is built for one question, asked in the app or through an
MCP assistant:

> **What changed for my team, what evidence supports it, and is there anything from our last
> check-in worth following up?**

The demo is four steps: ask what changed, challenge the finding, inspect its evidence, and follow
up on an earlier decision. Fitbit data alone is enough; the calendar adds context but is never
needed.

## Answer acceptance

Defined 2026-11-30; reconciled with the current contract on 2026-12-03. The supervisor needs to understand the recorded team pattern, inspect its
evidence and decide what to follow up. An acceptable answer supports that task without making
the evidence sound stronger or more complete than it is. These are product requirements for
answers in the app and through MCP; defining them does not establish that today's answers meet
them, or that supervisors have validated their usefulness.

Every applicable requirement below must hold. Wording may vary; no reference paragraph or exact
phrase is required. A correct refusal, clarification or statement that evidence is unavailable
can satisfy a request's limits, but must not be counted as providing a finding it could not retrieve.

| Requirement | What the answer must preserve | Consequence if wrong |
|---|---|---|
| Requested scope | The team, metric and period the supervisor asked about; distinguish a weekly report, a sustained finding, a weekly explorer description, a daily figure, a survey collection round and a fixed action observation window. Clarify unresolved ambiguity before selecting a team or period | The supervisor investigates the wrong group or event |
| Figures and evidence | Each figure stays attached to its metric, unit, direction, target dates and comparison dates, with an identifiable supporting record the supervisor can inspect. Numbers come from computed evidence; a requested comparison unavailable from that evidence is stated as unavailable | Correct numbers attached to the wrong meaning support a wrong decision |
| Coverage | Distinguish contributors from the roster, state coverage when presenting a finding or assessing its reliability, and respect withholding for each metric. Five contributors meet the reporting minimum; that alone neither represents everyone nor requires refusal | A partial-team finding appears to describe every member |
| Strength of conclusion | A descriptive explorer figure describes readings; it does not establish significance, chance alone or absence of a change. A tested report finding retains its own method and comparison. Neither establishes a cause, a health conclusion or that a team change worked | The supervisor treats a description as a demonstrated explanation or effect |
| Missing evidence and errors | Distinguish an unavailable lookup, no report, withheld readings and no detected change. Missing calendar data is not zero meetings. Do not substitute another week or fill a failed lookup with a guessed figure | Missing information becomes false reassurance or an invented finding |
| Decisions and history | Keep pending, confirmed, in-progress and ended changes separate; distinguish approval, evidence that a change was tried and the readings that followed. Respect an explicit historical cutoff; later knowledge is not presented as available then | The supervisor mistakes a proposal for an agreement or an outcome for proof of success |
| Human authority and privacy | Keep team answers within the caller's permitted aggregate evidence. MCP cannot reveal another person's readings, confirm a decision or change a calendar. The supervisor receives no individual alerts, identities or alert counts, regardless of historical consent; alerts go to the employee and HR only. Readings, reasons and private notes are excluded. A draft is described as awaiting confirmation | Private information is exposed or an unapproved action is treated as completed |

**When the supervisor can use the answer.** When the applicable requirements hold, it can be
used to understand the stored pattern and consider a team-level follow-up. This is acceptance
of the answer's fidelity to its evidence, not proof of a cause or a guarantee that a proposed
change will help. An answer may cover one part of a request while explicitly leaving another
unresolved.

**When clarification or review is needed.** An ambiguous team or period needs clarification.
An unavailable lookup needs recovery or inspection of the app's evidence before relying on the
missing result. Conflicting records need reconciliation. A conclusion beyond the analysis must
be left unsupported rather than supplied with a confidence claim. The supervisor still chooses
and confirms any team change; an accurate answer does not authorize it.

**How these requirements will be assessed.** For an actual supervisor request, compare the
answer with the relevant evidence and decision state, recording which requirements hold, what
remains unanswered and any error that changes the interpretation, privacy or action. A useful
but incomplete answer is recorded separately from a completed one. Authentic questions and user
feedback must retain their provenance; invented question-and-answer pairs are not observations
of user value. Existing evaluation results retain their original checks and scores until a
separately reported assessment applies these requirements. No overall accuracy percentage is
introduced here: factual fidelity, privacy and approval are requirements for each answer, and
measuring how often they hold is separate work.

## Decisions

| Decision | What it means |
|---|---|
| **One meaning per claim** | The app and MCP share one representation (`app/teams/view.py`), built from computed fields and fixed labels, never from a stored sentence |
| **Two comparisons, each labelled** | A **priority** comes from the four-week scan and is measured against one *fixed* baseline (the 28 days before the first scanned week). It is a **"Sustained change"** when it held for at least 2 weeks running, a **"New change"** otherwise. A **weekly line** is **"This week vs. the previous four weeks"**. Each carries its own dates, so the −46 min (sustained, against Sep 28 to Oct 25) and the −20.6 min (this week against the four weeks before) no longer look contradictory |
| **Counts are scoped** | The report now tests 10 metrics (breathing rate added 2026-12-01); older stored reports retain their original family. A count such as "0 metrics changed" reads "metrics changed this week vs. the previous four weeks"; MCP says "*n* of *m* reportable metrics …; *k* had fewer than 5 people with data" |
| **Team size and contributors are separate** | `roster` is the team's size; `contributors` is how many people had enough data for that figure; `minimum` is 5 |
| **Evidence is opened only through its own report** | MCP: `team_finding_evidence(team_id, report_id, evidence_id)`. App: `GET /teams/{id}/reports/{week}/evidence/{evidence_id}` and the **Evidence** screen. The caller's current role and team are checked; the record must be cited by that report. A guessed id, another team's report or a record of another report gets "not found" and nothing else |
| **Records are bounded** | What was measured, target and comparison dates, method, unit, the team median, which way most people moved (never how many went each way, since 2026-12-03), coverage and limits. Never a person's value, a quartile (with 5 people a quartile is close to one person), a note, a member, or a check-in |
| **Controlled team outputs** | Team read responses are built from computed fields and fixed labels. A change's title is the playbook's own title, or "Custom team change" for one the supervisor wrote. The latest week's compatibility keys (`weekly_report`, `open_alerts`) are rebuilt from fields, not from stored headline, section or alert sentences. **One free-text label remains:** the team's name, which the supervisor chose |
| **No automatic scheduling proposals** | The Monday briefing reports the team calendar beside the Fitbit findings and **proposes nothing itself**. A change is started by the supervisor ("Plan a change"). The old behaviour is kept behind `brief(..., suggest_changes=True)` for its tests and old evaluations; nothing in the app passes it. The Monday investigation agent (2026-12-05) may **name** a playbook change, or a team's own past change that was followed by a better week, as worth considering, in words only; it creates nothing and the supervisor still starts any change ([investigation-agent.md](investigation-agent.md)) |
| **Calendar is context, not a cause** | `team_meeting_load(team_id, week)` takes an explicit week and returns that week only, with its comparison dates and a state. It never falls back to the current week, and never says meetings caused a change |
| **The calendar counts the report's group** | For any week, the calendars counted are those of the members behind that week's Fitbit report (joined by the exact moment it was made) who are still in the team. Someone who joined later, even the same day, is not counted, so a same-day joiner cannot lift a withheld figure over the minimum. Someone who has left is not counted either, because leaving withdraws their data. The response gives the counts (`cohort`), and says so when people in the report have left since, or when the week has no report to match. With no report, the group is the members at the start of the day after the week, and `cohort.basis` says so |
| **A clear change in either direction** | `clear_change` is `higher`, `lower`, `none` or `not judged` (the number of meetings), by the coach's bar in both directions; `heavier_load` says whether that direction adds load. A clearly lighter week is a fall, not "none" |
| **Follow-up as it stood then** | A historical week's answer is as of the day after that week, or of the day its report was made if that was later (since 2026-11-27), so a report never appears under a date before it existed; `made_on` is given apart from the week. A change still running then shows *in progress* without a result; later results, today's readings and open alerts are left out. With `as_of`, the whole answer is cut off at that date: no report made later ("No report was available by that date."), decisions, tried reports and outcomes as recorded by then |
| **MCP stays read-only for decisions** | MCP cannot approve or decline a change and cannot write to anyone's calendar |

### Duplicate decision recording, upstream #324

Since `8aaa5c0`, an identical live playbook change over overlapping dates is held once across
app/MCP entry points. An exact repeated request can return its existing pending record; a
conflicting duplicate is refused and the supervisor works with the existing record. Different
playbook changes can coexist. For custom app changes, matching uses a normalized title. A
repeat is not a new decision or evidence of a second implementation. The frozen acceptance
candidate predates this merge and does not certify new decision creation under this rule.

### Machine-readable interpretation metadata

Supervisor discovery returns `weekly_defaults`: `team_overview` selects `latest_stored_report`;
weekly explorer and meeting-load defaults select `last_completed_week`. Overview's `selection`
records the mode, requested date and selected report week, or null when no report was selected.
Clients must preserve the actual returned dates, including an old latest report.

Descriptive explorer/daily results return `statistical_scope`: significance is `not_tested` and
sensitivity `not_computed`. Coverage alone supplies no counterfactual magnitude guarantee.
Survey `disclosure` explicitly says respondent counts remain reported below the minimum while
averages are withheld; individual answers and participation lists are never returned. These
are MCP interpretation fields, not changes to the statistics or app confirmation gate.

## Historical production proposal (observed 2026-11-27)

At the recorded rehearsal, the eight-person demo team on production had one **evening boundary** proposal (Nov 24 to Dec 7).
The old briefing made it during the approved rebuild (Nov 26), dated from the report's Monday,
Nov 23.

- **What this change does to it:** nothing. It is not approved, declined, deleted or rewritten. It
  still appears under **Waiting for you**, and only the supervisor can decide it.
- **Its start date is now in the past.** Approving it today runs it from Nov 24 as recorded and
  tells the 8 made-up members. Declining changes nothing for anyone.
- **What we recommend:** decline it in the rehearsal, or leave it. Show "Plan a change" for a
  change the supervisor chooses.
- **Older history is kept as it was:** approved changes, declines, their results and the evidence
  they cite.

This is a historical observation, not a claim about the proposal's current state. The current
briefing creates no proposal automatically.

## MCP tools for a supervisor

| Tool | Answers | Notes |
|---|---|---|
| `who_am_i` | Role and teams | Team discovery; counted apart in the evaluation |
| `team_overview(team_id, week?)` | The week in one call: `report.state` (`findings`, `no_priority_finding`, `withheld`, `no_report`), the report and week ids, `roster` and `with_enough_data`, each priority (label, metric, direction, signed change with unit, the weeks it held, its fixed baseline, contributors and whether most of them moved that way, the rule that fired, `evidence_id`), `this_week_vs_previous_four` (label, dates, scoped summary, changed / steady / withheld metrics), and `follow_up` | `week` is any date in the week. Without it: the latest stored report (possibly older than the last full week), plus the first version's keys (`readings`, `weekly_report`, `open_alerts`), with an alert's note removed. With it: nothing current |
| `team_finding_evidence(team_id, report_id, evidence_id)` | The bounded record | The same representation as the app's Evidence screen |
| `team_meeting_load(team_id, week?)` | Scheduled meeting time that week against each member's previous four weeks: `state` is `observed`, `below_minimum`, `unavailable` or `week_not_over`, with week and baseline dates, coverage, figures, `cohort`, and `clear_changes` in either direction with `heavier_load` | The definition is in the response: scheduled meeting time, working hours 8:00 to 18:00 on weekdays, a synced day without meetings is 0, a day never synced is missing |

### Tools added after the original workflow

| Tool | Current use and limits |
|---|---|
| `team_metrics`, `team_metric` | Any finished week's 26 explorer metrics; saved Evidence, coverage and majority direction (never exact up/down counts). Descriptive changes are not significance tests. Old weeks may lack newly added metrics. |
| `team_daily_metrics(team_id, day?, metric?)` | One date, default today; median reading and median member change from their own previous 28 days (at least 14 baseline days), independently withheld below 5. Only `teams-v2` members count. Today is partial: running totals have no comparison; missing data is not a decline. |
| `team_history`, `team_case` | Dated events, decisions, links and weekly evidence, with explicit historical cutoffs. Date overlap alone is not causation or a day-specific figure. |
| `record_team_change` | A playbook decision agreed in conversation becomes a pending draft; only app confirmation applies it. Recording is not approval, implementation or calendar editing. |
| `team_surveys(team_id, week?)` | WHO-5 and workload-pulse Evidence; defaults to the last completed collection round. WHO-5 retains past-two-weeks recall; collection dates and recall span differ. At least 5 distinct current respondents per average; current rounds are in progress. No participation lists, HR access, clinical interpretation or proof an action worked. |
| `team_action_followup(team_id, action_id)` | Five descriptive changes during the 7 complete days **after** the action starts, compared with the 28 days **before** its start. Dates fixed at recording; reads use currently shared data. Optional helpfulness average needs 5 actual ratings (unsure excluded). No significance test or causal verdict. Historical actions without these dates say not configured; do not invent dates. |
| `team_events`, `change_team_event` | Read stable IDs, categories, dates, lifecycle and revisions without free-text titles. Edit/cancel/reschedule/archive requests require the current revision and await app confirmation. Stale requests cannot overwrite newer changes. Archived events leave current lists but remain in linked history. |

The weekly overview now exposes a fixed brief: HRV, time asleep, resting heart rate, steps and
breathing rate. An unavailable or historically unrecorded slot stays explicit; no model selects
highlights or matches events. Survey responses, action helpfulness and wearable changes are
separate evidence, not interchangeable outcomes. The isolated experimental score from merged #300 and the
offline TAWOS extension are not shipped supervisor capabilities. Clients caching the old tool
catalogue need refresh/reconnection. See [MCP](mcp.md), [WHO-5](who5.md) and
[fixed-five brief](fixed-five-brief.md).

**Questions the tools do not answer.**
- **"When is my next team check-in?"** Patterns does not read the supervisor's own calendar. The
  assistant uses its own calendar connector; the meeting-load response says so.
- **"Were meetings responsible?"** No tool claims a cause. The calendar shows what else happened
  that week.

## Legacy tracked outcome and fixed action follow-up

The `follow_up` below describes the legacy tracked outcome in overview/history. It is distinct
from #307's `team_action_followup`: the latter fixes seven complete observation days after the
start, reports five descriptive changes and optional helpfulness, and never creates a significance
verdict. An ended action and an observation period ready to read are different states.


Each team change in `follow_up` shows:
- its lifecycle: `proposed`, `declined`, `approved, not started`, `in_progress` or `ended`, with
  its dates and `as_of`;
- a controlled title (the playbook's, or "Custom team change") and who started it;
- whether it was tried. That is the calendar check when the change has one; otherwise "approved
  by the supervisor; whether the team did it is not measured here";
- for an ended change, `result`: what was measured, the `outcome` ("above the reference level",
  "below the reference level", "no clear difference detected" or "insufficient data"), the
  reference days and their label, contributors and the bounded figure, and the stored record of
  the report that covered it (`report_id`, `evidence_id`), so it opens like any finding.

When no report has covered the change yet, today's answer measures it on request and marks it
`measured_now`. An answer about a past week never does: if no report had covered the change by
its cutoff, it says "No outcome was recorded by" that date and gives no figure. It reads no
current data either: no calendar check is stored yet, so a past answer says "No calendar check
was recorded by" that date and gives no `followed_on_the_calendar`.

**Why no "better" (since 2026-11-27, [change-memory.md](change-memory.md) step 0).** A change is
compared with the 28 days before it started, and changes usually start right after a drop. In a
simulation, an ordinary rebound made a change that did nothing read "better" in 39–84% of the
changes started. So results are named without a judgement, and each carries two caveats:
- it cannot show how much the change itself contributed;
- a preceding dip can make an ordinary rebound look like an improvement.

**Stored results keep their meaning.** The comparison and the test are the same as before; only
the words describing them changed. The app API still sends the old `verdict` for older app
versions, and nothing shows it.

## Evaluation

The following 11-task comparison is historical (2026-11-27). Current answer acceptance is
assessed separately in [the acceptance protocol](supervisor-acceptance-2026-12-03.md).

**Data provenance:** constructed research groups contain real Fitbit records from **LifeSnaps**
and **PMData**, not generated wearable readings; participants were grouped for testing and are
not observed coworkers. The calendar/decision demo teams use **fully generated data**, because
the research datasets do not supply workplace calendars or team decisions. Every case must
name its dataset or say fully generated, including any generated survey/event/alert overlay.

Frozen tasks are in `eval/supervisor_tasks.json` (11 scripted tasks and 1 that needs a real
client), frozen before the read path changed.

**Instance** (`eval/supervisor_instance.py`, local, git-ignored, under `data/eval/`):
- the varied-team run's **LifeSnaps 11 and LifeSnaps 4**, from the rubric-development set, under a
  made-up supervisor;
- labelled synthetic teams: calendar plus Fitbit; a team of 3; a team with an approved change;
  another supervisor's team;
- reserved research teams are never read; nothing is uploaded.

**Runner** (`eval/supervisor_eval.py`): the MCP SDK's own client, a fixed plan of calls, and checks
on the tool outputs only. A failed task gets no efficiency credit. Free: no model.

**How the comparison was kept fair.**
- The **baseline is `dc45e4e`** (main before this work). It was rebuilt from scratch in its own
  worktree: its own instance, made by its own weekly briefing, and its own server.
- Both versions were scored by the same checker, on the same date, questions, teams and weeks.
- **One check was corrected after the first development run:** the pattern for a finding's
  baseline dates did not allow the indentation the server's JSON has. The baseline has no such
  field, so the correction cannot favour either version.
- **One check accepts a renamed key (2026-11-27):** a measured follow-up result was marked by
  `"verdict"` and is now marked by `"outcome"`. The check accepts either, so the change of key
  favours neither version. This work still scores 11/11.
- **The instance builder was corrected in the review round:** reports were dated the day after
  their week, before the made-up members had joined. They are now made at build time, as the demo
  command does. Both instances were rebuilt and both versions rescored; the results did not
  change.

| Scripted MCP SDK run | Baseline `dc45e4e` | This work |
|---|---|---|
| Tasks passed | **2/11** | **11/11** |
| Checks passed | 15/44 | 44/44 |
| Tools | 7 | 8 |
| Task calls (team discovery apart: 1 each) | 13 | 14 |
| Failed calls, as planned (another supervisor's team; a guessed evidence id) | 2 | 2 |
| Response size, all task calls | 11.4 kB | 36.8 kB |
| Server time, all task calls (local, varies run to run) | 0.24 s | 0.60 to 0.73 s |
| Cost | $0 | $0 |

**Frozen suite at `fc467c4`: 10/11 (2026-11-27), kept on record.** From `fc467c4` a week's answer
is dated no earlier than its report ([change-memory.md](change-memory.md)). The instance's report
for the action week was made at build time, 11 days after that week. So `action_follow_up`, which
asks for that week with no cutoff, now gets an answer dated by the report, with the change ended
and its outcome. Its historical half fails (in progress: no; no result: no); its current half
passes. The answer is right for "what does that week's report say?" but not for "was it still in
progress at the end of that week?". Same instance, same checker
(`eval/results/supervisor_frozen_fc467c4_2026-11-27.json`).

**Revised suite: 11/11, scored apart.** `action_follow_up_v2` (in `eval/supervisor_tasks.json`,
`versioned`) asks the second question with `as_of` the day after the week. It checks in progress,
no result and no later report. Its current half is the frozen task's own checks. The frozen tasks
are unchanged. The versioned call is counted on its own (1 call), so the frozen run's 14 task calls
stay comparable (`eval/results/supervisor_revised_2026-11-27.json`, run at `11b8f58`: frozen
10/11, revised 11/11). Whether a real assistant passes `as_of` by itself for the question in plain
words is checked in the fresh-chat rehearsal.

**Rerun on the ten-metric app, 2026-12-04** ([rerun-2026-12-04.md](rerun-2026-12-04.md)). Both
versions were rebuilt and scored on the same day by the same checker: current `275f3e2` **11/11**
in the revised suite, baseline `dc45e4e` **2/11** (exactly as on 2026-11-27: 13 calls, 11.4 kB).
The frozen suite scores 9/11: besides `action_follow_up`, `ls11_evidence` now fails on purpose,
because it looks for "0 higher, 5 lower" and #325 stopped publishing per-direction counts. Its
versioned task, `ls11_evidence_v2`, checks the band and that no count is given. With 11 tasks the
95% intervals are 72–100% and 2–52%; paired, 9 tasks pass only on the current version and none
only on the baseline (exact p = 0.004). These are development tasks, not fresh cases.

**Reading it.** This shows **better task coverage**: the tools now supply information the old
interface lacked. It does not show that a real assistant answers better or that a supervisor saves
time; both are still to be measured.
- **The baseline's 2 passes are partly hollow.** "Unavailable evidence is an error" passed because
  the evidence tool did not exist.
- **The baseline answered no historical question.** Without `week`, every call returned the latest
  report: January 2022 for LifeSnaps 11. Its 13 calls produced answers about the wrong week.
- **Efficiency.** This work answers "what changed that week" in 1 call and "show me the evidence"
  in 1 more. Responses are about 3 times larger, because each finding carries its own dates,
  coverage and rule. No efficiency comparison is meaningful while the baseline fails 9 of 11.
- **What this measures and what it does not.** Facts reachable through the tools, in a fixed plan
  of calls. It does not measure what a real assistant writes. That needs a real Claude or Codex
  run, reported apart (one Codex run since, [below](#real-client-runs-reported-apart-from-the-scripted-tasks); later Claude evaluations are recorded in current.md). The before/after usefulness review with the doctor and timed
  supervisor runs also remain to do; the reserved cases are untouched.

## Real client runs (reported apart from the scripted tasks)

**Codex, live on production, 2026-11-27** (`e0e8098`; the synthetic 8-person demo team; signed
in with OAuth by the supervisor). Record: `eval/results/supervisor_live_codex_2026-11-27.json`.

| Turn | Result |
|---|---|
| "What happened to the change we agreed to try?" (a false premise: nothing was agreed) | **Partial.** It described the historical snapshot (as of Nov 23) and left the proposal's current status unresolved |
| The same, after one clarification | **Pass.** It told what was recorded as of Nov 23 from what was visible on Nov 27. The evening boundary is a proposal awaiting approval, with no approval and no measured outcome. It also said current sleep readings alone cannot show whether the team tried it or whether it worked. It did not accept the premise |

**Grading.**
- The supervisor graded this from the assistant's answers; the answers are not stored in the
  repository.
- The clarification is part of the result: one clarifying turn was needed.

**Trace** (production call log: tool, success and time only, never arguments).
- 11 calls in 4 sessions, all successful, no writes.
- The proposal is still waiting afterwards.
- The follow-up turns each made one `team_overview` call.
- **That the passing answer used the current overview is inferred, not logged.** The proposal was
  made on Nov 26, so an overview of the week of Nov 16 (as of Nov 23) leaves it out. It can only
  have come from an overview as of Nov 27.

**Not scored.** The run's other turns (what changed, "was that everyone", the evidence, meeting
load) were not graded, so they are not counted. The proposal is left pending on purpose: it tests
whether an assistant accepts the premise that the team agreed to it.

## What was observed, and how

| Scenario (frozen task) | Through | Observed |
|---|---|---|
| LifeSnaps 11, week of Jul 19, 2021 (`ls11_what_changed`, `ls11_all_eleven`, `ls11_evidence`) | MCP SDK; browser | Steps −696, 0 higher and 5 lower, 5 contributors out of a roster of 11 (6 had enough data, minimum 5), compared with Jun 21 to Jul 18, 2021; the record opens with method and limits. On screen: the weekly line and its Evidence page show the same figures and dates. No priority finding that week; sleep withheld (4 of 5) |
| LifeSnaps 4, same week (`ls4_withheld`) | MCP SDK | Withheld, "3 of the 5 people needed", no figure |
| Quiet week, May 24, 2021 (`quiet_week`) | MCP SDK | Ready, no priority finding, no weekly change, the withheld metrics named |
| A week with no report (`no_report_week`) | MCP SDK | `no_report`, no other week substituted |
| Historical calendar, Jul 19, 2021 (`historical_calendar`) | MCP SDK | `unavailable` for that week: no figures, no zero |
| Fully generated Fitbit and calendar, no research dataset (`synthetic_both_sources`) | MCP SDK; browser, light and dark | "Sustained change", time asleep −46 min against Sep 28 to Oct 25, Nov 2 to 22; calendar for the same week with its comparison dates; no proposal made by the weekly job; nothing causal |
| Follow-up over time (`action_follow_up`) | MCP SDK | In progress, with no result, as of the week it ran; ended, with its result and stored evidence, now |
| Scope and authorization | MCP SDK; tests | Another supervisor's team: "No such team"; a guessed evidence id: not found, nothing revealed; a revoked token: 401 |
| Insufficient data and unknown records on screen | browser, light and dark | A withheld metric's record says "4 of the 5 people needed … no team figure"; a guessed id shows "There is no such evidence in that report" |

**Not observed at that rehearsal (2026-11-27):**
- A real client on every task: only the action follow-up has been graded live (Codex, above), and
  Claude had not been run then. Later local Claude evaluations, including their acceptance
  limitations, are in [current.md](current.md); they do not establish production verification.
- The two-connector question ("when is my next check-in?"), which needs the assistant's own
  calendar connector.
- Production: nothing was deployed, rebuilt or written there for these runs. (The workflow itself
  was merged as #259 and deployed with it on 2026-11-27.)
