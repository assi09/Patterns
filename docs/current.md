# Current state and results

> **Scope change, 2026-11-25:** the app is built around the team feature (two gateways, the
> calendar, an MCP server); the individual side is kept behind a flag, off. See [pivot.md](pivot.md)
> and [escalation.md](escalation.md). Results for the individual side stand for the code they were
> measured on and are kept, as of `13cbfa9`, in [legacy/current-individual.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/current-individual.md).

**The one page for what is true now.** Production runs `main` as merged through #366 on
2026-12-05 (the Monday investigation, its findings picked by fixed rules since #366, [investigation-agent.md](investigation-agent.md);
before it `eefbd64`, deployed 2026-12-04 at 20:13 Beirut), database at migration 0055, including
`checkin-v4` with the two-night alert, HR only, live since 2026-12-03 ([below](#production-on-2026-12-04)). Every result below names the revision it was measured on and whether it still describes
today's code. The history (audits, plans, negative results, superseded numbers) is kept as it was
written, in the documents listed at the end; where one of them contradicts this page, this page is
current. What is left is in [plan.md](plan.md).

**Since #366 (evening of 2026-12-05), fixed rules pick these findings and the agent only words
the summary:** on 46 held-out cases and the same grader, a rule template over the agent's tools,
committed before its run, passed 46/46 against the agent's 39/46; the agent never showed a wrong
finding, its misses being answers its checker refused. On the 45 load cases the committed
template scored 0/45, then 45/45 with one rule added after seeing them (the agent 30/45), so those
cases are no longer unseen for rules; the design now in use, replayed on all 91, passes 91/91, no
model called. **On an untouched set of 42, committed before its one run (#369), the design in
production passed 42/42** ($0.40)
([investigation-agent.md](investigation-agent.md#rules-against-the-agent)). The figures below
describe the agent as first measured.

**The Monday investigation agent, 2026-12-05** ([investigation-agent.md](investigation-agent.md)):
after code makes a team's weekly report, an agent investigates the week on its own with 10
read-only tools (the week, four weeks, the team calendar, past changes and their results, dated
notes and what followed them, the team's own answers, what lined up with the load, the playbook) and writes "What the agent
found" under the fixed briefing, in the app and through MCP (`agent_investigation`). Every finding
is checked against its evidence, sent back once, then dropped; it cannot write; it may only name a
playbook change for a change that held. **Golden set, held out, run once: 27/34 cases pass;
supported 34/34, private 34/34, steady weeks 24/24, lasting changes covered 6/6, calendar 2/2,
past change 2/2; the 7 failures showed nothing, so the fixed briefing stood alone.** Tuning
16/18. $0.007 per team-week; $0.85 spent on the evaluation.
**It also learns from the team's own history:** a change the team ran itself that was followed
by a better week is suggested again, labelled as the team's, and one that was not is never
suggested (code drops it). Fresh held-out cases, frozen before the run: **12/12** (suggested when it
worked 4/4, never when it did not 4/4); the first 34 held-out cases rerun: 28/34, safety checks all
34/34. Live on production since 2026-12-05.
**Its own activity or its work** ([load-sources.md](load-sources.md), #364): when strain, physical
stress signs, HRV, resting heart rate, recovery or sleep moved, code says whether that lined up with
the team's own activity (Active Zone Minutes, steps), a busier work calendar, both or neither, and
that sentence leads the agent's summary; a finding on the wrong side is dropped. Code's answer on
planted teams: training and busy weeks found in at least 18 of 20 each, never on the wrong side.
The agent, third fresh held-out set, run once: **12/15; shown 15/15, safety 15/15, wrong side
14/15**; the first 34 held-out cases rerun: 31/34. On real people (PMData's logged training), a
person's change in Active Zone Minutes follows it, ρ = 0.31 over 232 person-weeks. $0.97. A fix
found on the way: the agent's 12-tool-call limit is now enforced per call.
**The team's workouts** (#365, [metrics.md](metrics.md#workouts)): the sync reads Fitbit's
exercise log (sessions detected on their own, started on the device or logged by hand) as daily
workout minutes, and walks and runs apart. Against Fitbit's own export: 51 of 61 records matched
one to one, 43 of those within a minute; the API's extra sessions were nearly all detected on
their own, as its sleep is a newer algorithm. Where five or more members have them, the load breakdown names the
team's workouts when they moved (planted: at least 18 of 20 found, at most 2 of 30 calm teams
named). On PMData, workout minutes follow logged training best: ρ = 0.34 over 230 person-weeks.

**Weekly report update, 2026-12-01:** new reports include breathing rate as their tenth metric,
and the fixed five-slot brief uses breathing rate instead of Recovery. Stored reports and
briefings are not rewritten. See [fixed-five-brief.md](fixed-five-brief.md).

## The report, briefing and supervisor evaluations remeasured, 2026-12-04

[The reruns](rerun-2026-12-04.md) on the ten-metric app (`main` `275f3e2`; scripts `e1c1ac3` and
`f2e35dc`), with the supervisor baseline `dc45e4e` rebuilt and scored the same day. No model; $0.

- **Unchanged by the tenth metric:** the report and briefing on 320 real team-weeks (149 ready,
  briefed 149/149, none for 171/171 withheld, recompute 134/134), the false-alarm rate (16/1,070,
  1.5%) and every planted-change rate.
- **All checks pass:** report claims 6,557/6,557; briefing claims 36/36; the report through MCP,
  12,067 checks; the explorer's 26 metrics; dataset, report and MCP agree on all 10 lines.
- **Supervisor tasks (development cases):** the frozen suite scores 9/11. One task looks for the
  per-direction counts #325 removed for privacy, and one for an undated week. With a versioned task
  in place of each, 11/11 against the baseline's 2/11 (95% intervals 72–100% and 2–52%; paired
  exact p = 0.004).
- **Fresh supervisor tasks on held-out teams** ([details](evaluation.md#fresh-supervisor-tasks-on-held-out-teams-and-a-blind-second-reading-2026-12-04)):
  22 tasks on the four reserved real teams, weeks drawn by seed, figures recomputed from the files,
  harness frozen first. **20/22 as frozen** against the baseline's **4/22** (95% CI 71–99% and
  5–40%; exact McNemar p < 0.001). The two misses were the harness's; corrected for both, 22/22
  against 4/22. Run on `eefbd64`.
- **A blind second reading** of 104 golden-set answers by an AI reader (Claude in a fresh context,
  no verdicts shown), not a person: it agrees on 12/13 runs passed only after a grader fix, 56/57
  person-read answers, 3/4 known failures and 30/30 sampled passes. It found one wrong answer we
  had passed: `history-012`, batch 1, an unsupported conclusion. Taken where it differs, batch 5
  would be 199/200 after reading and batches 1–4 740/743; the frozen numbers stand.
- **Fixed in the evaluations, not the app:** a briefing grader that failed correct lines (12/40
  before), two checkers that still had nine metrics, an explorer check that predated #343, a
  three-way check overtaken by its seed and the #246 fix, and 78 zero breathing-rate nights read
  as readings.
- **The score, sick-style alert and one-night evaluations, rerun** with the zero nights missing
  ([details](rerun-2026-12-04.md#the-score-sick-style-alert-and-one-night-evaluations-rerun)):
  every decision stands. The weekly label is 63.9% steady (was 64.6%; target 80%); the proposed
  sick-style alert fires 2/1,781 and 1/1,570 (was 2/1,791 and 1/1,578); Dr. Romani's two-night
  alert keeps its choice, 0/864 on tuning and 2/706 reported apart; the one-night plan still
  picks width 1.0, held out 6/778. The rerun also found that the sick-alert script's first run
  had silently become a copy of its second since `f69336e`; fixed in `1fde5c6`.
- **Not shown:** in these teams breathing rate never reaches 5 people, so it is tested only as
  withheld. The fresh supervisor tasks cover four teams, one week each, with scripted calls.
- **The load test, rerun on the ten-metric release** (`e648435`, mains power; [details](evaluation.md#run-again-on-the-ten-metric-release-2026-12-04)):
  5 of 5 stages pass with the runner brought up to date, on a fresh database: LOAD-02 p95 967 ms,
  LOAD-03 14/14 check-ins once within 62 s, LOAD-04 15/15, LOAD-05 584 ms (limit 908). The first
  run, with the runner of 2026-12-01, passed 3 of 5: it counted the overlap rule's refusals as
  errors and expected alerts to reach two people; no duplicate, 5xx or leak in either run. The
  report read is 530–537 ms in-process, as on Dec 1's fresh data.

## Production on 2026-12-04

`main` `eefbd64` is deployed (Railway deployment of 2026-12-04 20:13, Beirut; health 200; Alembic
at 0055). Its app code differs from `275f3e2`, on which the results of 2026-12-04 were measured,
only by the read-only pilot-count command (#352); #355 holds `opentelemetry-api` below 1.46, released
on 2026-12-04, with which every request through FastAPI 0.165 fails; production never ran it.
Since the deployment of #307 on 2026-12-02, production has gained:

| What | PRs | Live since |
|---|---|---|
| `checkin-v4` (Dr. Romani's thresholds) and her two-night alert, **to HR only**; earlier consents paused until renewed; no check-in tool through MCP | #326, #329, #332 | 2026-12-03 20:21 |
| A supervisor's per-team email switches, and an email when members stop syncing (a count, no names) | #335 | 2026-12-04 |
| The team dashboard split into Overview, Metrics and Actions, with evidence on every figure; what each figure is compared with (the team's usual level), scores read in points | #339, #343, #345 | 2026-12-04 |
| A team's supervisor or HR can end the membership of someone who left | #342 (migration 0053) | 2026-12-04 |
| Teams of real research participants (LifeSnaps, PMData), labelled, for presenting | #336 | 2026-12-04 |
| **Grafana alerts fitted to the team product:** "Answers failing" no longer fires on every Monday briefing (the fixed brief's outcome was stored as failed; migration 0054 corrects the 31 stored rows); "Weekly emails not sent" leaves out demo teams; new "Monday briefings missing" and "Assistant calls failing" (refused calls not counted). 17 rules; on 2026-12-04 only "Reconnect needed" fires, correctly (three Google sign-ins expired, Testing mode) | #349 (migration 0054) | 2026-12-04 14:14 |
| A team event is a type and dates with a private memo that no reader gets (#246) | #346, #350 (migration 0055) | 2026-12-04 17:04 |

**Demo video:** [docs/demo/patterns-demo.mp4](demo/patterns-demo.mp4), captioned (#351).

**On the release `488cebc`, 2026-12-04:** the whole backend suite (3,499 tests, PostgreSQL race
tests included) gives every Failure Matrix row and threat a result, 0 failures among their tests
([failure matrix](failure-matrix.md#results-on-the-release-2026-12-04),
[threat → control → test → final state](threat-model.md#results-on-the-release-2026-12-04)); the one
failure in the run was its own empty `FA_SENTRY_DSN`. Every failure found in the evaluations,
grouped by consequence: [technical report, 3.10](technical-report.md#310-errors-grouped-by-consequence).

### The pilot, counts only (2026-12-04)

`python -m app.teams.pilot --since 2026-11-17 --until 2026-12-04`, run read-only inside the
deployed API service, on the code of this page. Demo and research teams and made-up accounts are
left out; it prints totals only ([`app/teams/pilot.py`](../backend/app/teams/pilot.py)).

| Part | Result |
|---|---|
| Teams and people | 2 pilot teams (8 demo or research teams left out), 3 members now, none of the teams at the 5-person floor, so no team figure was shown; 1 supervisor, 1 HR contact |
| Weekly reports | Week of 2026-11-23: 2 made, both withheld (below 5 people), both emailed; 1 scheduled Monday run, finished, 0 email failures |
| Check-in alerts to HR | 0 raised |
| Consents | Team agreement: 0 of 3 on the current `teams-v2` (none renewed in Settings, so none counts in the daily figures); sharing levels 1 of 3; check-in alerts 0 on `checkin-v4+two-nights`, 1 paused on an older version, 2 off; one-night message 0; WHO-5 0 responses |
| Syncs | 532 sync runs in the window, Google Health 185 of 188 succeeded (98.4%); all 3 members' Google sign-ins now need reconnecting (7-day expiry while the OAuth app is in Testing mode); days since each member's last health sync: median 6.4, longest 9 |
| Assistants | 30 MCP calls by 1 supervisor, 30 succeeded |

The pilot is too small to measure the product with: it shows that the Monday job, the syncs and
the consent pause work on production, and it does not show a check-in alert or a team figure
reaching anyone.

## App failure, contract and duplicate-draft follow-up, 2026-12-03

[Completed evidence](reliability-followup-2026-12-03.md): FM-22 was partly implemented in
merged #320; it is no longer only planned. A further date-entry reset after retry is fixed in
`af583be`. The exported daily supervisor screen passes 12/12 controlled fault/recovery cases
in light/dark mode, and 29 FM-22 unit cases pass. A fresh backend `5714fcc` capture matches the
actual mobile types for 45/45 responses in all 11 sampled contract groups; the older 42/44
replay remains at its original revisions. All fixtures here are fully generated; no LifeSnaps
or PMData records are used. This is bounded local app evidence, not full release sign-off.

The #324 duplicate fix also passes a new three-server/session-context regression (`b24caf0`):
different request IDs yield one proposed draft and zero notifications; conflicting overlap is
refused. All 33 decision-record tests pass. The historical assistant workflow stays 11/12;
this is not a new external-assistant run. Full local backend: 3,399 passed, 16 skipped, six known
expected failures; mobile: 30 suites/292 tests, required coverage met; Expo Doctor 20/20.

## Supervisor acceptance: completed contract follow-up, 2026-12-03

The [latest completed follow-up](supervisor-contract-followup-2026-12-03.md) tests `094335c`:
explicit disclosure, uncomputed sensitivity and per-tool default/selection metadata. **13/14
answers meet every applicable requirement; one clarification answer still needs review** because
it generalizes last full week as the default despite correct metadata. Counts and sensitivity
are handled correctly in the new variants. Figures, lifecycle states and the approval boundary
pass their applicable checks. This is bounded criterion-2 evidence, not perfect external-agent
reliability, human user validation or certification of the separate direction-band work.

Three requests use constructed groups with **real LifeSnaps/PMData Fitbit records**, ten workplace
scenarios are **fully generated**, and one is mixed-catalogue clarification. Participants are
reused and are not coworkers. Review is by Codex AI. Follow-up cost $0.5391836; all three runs
$2.0540797 under the shared $3 ceiling. The event remains active at revision 0, the decision
proposed, and one cancellation submission pending. Per-case results:
`eval/results/supervisor_contract_followup_2026-12-03.json`.

The previous [20-case completed assessment](supervisor-acceptance-final-2026-12-03.md), candidate
`2165c37`, remains as measured: 17 acceptable, three requiring review. The first original
review (14/20) and separate consistent adjudication (13/20) remain available. Different corpus
sizes and states preclude a matched causal comparison or a population accuracy claim.

## Surveys and supervisor tools: merged and deployed, 2026-12-02

[PR #307](https://github.com/assi09/Patterns/pull/307) (merged as `e0ba319`, deployed 2026-12-02
with migrations 0047–0049) adds:
- voluntary weekly WHO-5 collection, keeping its past-two-weeks recall;
- supervisor-only survey averages in the app and MCP;
- fixed seven-day action follow-ups, with optional helpfulness ratings;
- historically, supervisor MCP access to sent check-in alerts with separate consent; removed by checkin-v4 (#329, merged 2026-12-03);
- event changes confirmed in the app.

It also puts the fixed five-slot brief into MCP and adds breathing rate to a person's own days.
It was verified by its tests and synthetic browser checks; it has not been evaluated on real
people or with a real assistant. An assistant that cached the older tool list needs a refresh or
reconnect. See [who5.md](who5.md) and
[MCP additions](mcp.md#survey-and-action-follow-up-tools-2026-12-02-implementation).
#300 is merged as an isolated experimental analysis function; it is not connected to reports, alerts, app or MCP.

**Designed extension, offline only:** a weekly load label from software-project tickets and a
"decrease" suggestion, tested on TAWOS and not built into the app:
[extensions/load-label.md](extensions/load-label.md).

## What runs now

**Expert review, 2026-12-03:** Dr. Maya Romani replied in writing to the
[alert packet](alert-thresholds-for-review.md); her answers are quoted in
[expert-feedback.md](expert-feedback.md). She amended the weekly check-in's thresholds, asked for
two nights in a row and personalised HRV in the sick-style alert, called the weekly label's
weights "all reasonable", and recommended that biometric alerts go "exclusively to the employee and
HR", supervisors seeing only team-level aggregates. **`checkin-v4`** implements the first and last
of these, **live since 2026-12-03** (#329, #332): her thresholds from the person's own median, 2 signals on
the same day on 4 of 7 days, HR only ([evaluation](evaluation.md#checkin-v4-dr-romanis-thresholds-2026-12-03)).
Before that, production ran `checkin-v3`, to the supervisor and HR, as described below.
Her sick-style alert (two nights in a row, her thresholds) was evaluated (#330: about 8 times the
detection of the proposal she reviewed, at the same firing) and is built as `two-nights-v1`, in
the same check-in pipeline, to HR only. The weekly label's weights ([#300](https://github.com/assi09/Patterns/pull/300)) are
kept; why its ordinary weeks are 65% steady rather than 80% is explained in #301 (real weeks
drift, mostly resting heart rate).

| Part | Now | Since |
|---|---|---|
| **Product** | **Team first.** Members connect Google Health and join a team; supervisors see the team; HR sees check-in alerts. Tabs: Today (members and supervisors), Team (supervisors), Check-ins (HR only since 2026-12-03; under v3 supervisors too), Inbox, Settings. The individual side (Ask, findings, reminders, smart alarms, memory, logging) is off behind `FA_PERSONAL_FEATURES`; `v0.9-personal` tags the last version with it on | #233, #234, 2026-11-25 |
| **Weekly team report** | k = 5 aggregates per metric and opt-in named levels; "changed" is a one-sample t-test on each member's standardized change, with Benjamini-Hochberg across the 10 report metrics (breathing rate added 2026-12-01); the Monday job (`python -m app.teams weekly --agent`) makes and emails it | #145–#148, #169 |
| **Monday briefing and coach** | The briefing puts the team's calendar beside its wellbeing ("in the same week", never "because"); with no wellbeing change found it says only that, naming readings too thin to tell. A four-change playbook (evening boundary, meeting-free day, breaks between meetings, team step goal), each with a check that it was followed and cited evidence ([teams.md](teams.md)). **Since 2026-11-27 the briefing proposes no change itself**; the supervisor starts one, and its outcome reads as what followed, not whether it worked ([supervisor-workflow.md](supervisor-workflow.md)). Code computes the figures and writes the briefing. **Since 2026-12-01**, new briefings keep HRV, time asleep, resting heart rate, steps and breathing rate in fixed slots, including "not enough data"; no model selects highlights or matches events. Existing sustained findings stay within their metric's slot, and the old model path is retained only for the pending comparison ([fixed-five-brief.md](fixed-five-brief.md)). | #250, #251, #254, #256, #259, #262 |
| **Team metric explorer** | The supervisor picks a finished week and opens any of the 26 metrics the live sync supports (breathing rate and skin temperature variation added 2026-12-01; weeks stored before then do not have them), with its evidence: contributors, the median change and how many went up, down or stayed the same, from at least 5 people. Figures are made once per team-week and kept; the roster is the team at the report's cutoff, with unbroken membership ([team-metrics.md](team-metrics.md)) | #267, 2026-11-28 (migration 0042) |
| **Daily team figures** | Any date, today included: each of the 26 metrics as the day's median reading and the median of members' changes from their own 28 days before (at least 14 of them), each from at least 5 members. Today is partial: only the night metrics (sleep, HRV, resting heart rate, breathing rate, skin temperature, recovery) are compared; running totals get a note instead. Computed live, not stored. Only members on the updated agreement (`teams-v2`, one agreement for everyone, accepted once in Settings → Teams) count; weekly figures are unaffected. Through MCP as its own tool, `team_daily_metrics`, beside the weekly ones ([team-metrics.md](team-metrics.md#5-daily-figures-including-today-2026-11-30)) | #284 (migration 0045) |
| **Team memory for assistants** | A supervisor records a team decision from a chat (`record_team_change`, held until confirmed in the app) and looks up past cases (`team_history`, `team_case`): dated facts, the supervisor's own links, overlapping weekly reports as evidence, "nearby" for a date overlap only. Milestone 1 of [change-memory.md](change-memory.md) | #263, #264, 2026-11-27 (migration 0041) |
| **Weekly well-being and action follow-up** | A member may answer WHO-5 weekly in Settings; the supervisor sees the team average only from at least 5 current respondents, HR never. After a confirmed team change, five measured changes over the 7 days after it starts against the 28 days before, with no verdict on whether it worked, and optional helpfulness ratings from at least 5 people ([who5.md](who5.md), [mcp.md](mcp.md#survey-and-action-follow-up-tools-2026-12-02-implementation)) | #307, 2026-12-02 (migrations 0047–0049) |
| **The one-night message** | To the person only, off until they turn it on in Settings: one night whose resting heart rate, HRV, breathing rate and skin temperature look unusual for them, at most once every 3 days, never to a supervisor or HR (`unusual-night-v2`, width 0.5; the corrected rerun of 2026-12-02 picks 1.0, not yet decided; [escalation.md](escalation.md#8-the-one-night-message-is-a-different-thing)) | #292, 2026-12-01 (migration 0046) |
| **Check-in alerts** | **`checkin-v4` and the two-night alert are live since 2026-12-03** (her thresholds, HR only, consent version `checkin-v4+two-nights`; row in the table below). Until then: code only, rule **`checkin-v3`**: at least 2 of time asleep, HRV and resting heart rate far outside the person's usual range (half its width past the edge) on at least 4 of the last 7 confirmed-worn days. Runs after each successful sync, for members who agreed to this rule's wording; one hour for the person to send or stop; then whoever holds the supervisor and HR-contact roles is asked to check in with the person: the inbox message and email carry no identity, and the member's email address is shown on the Check-ins screen only, with no metric, value or reason ([escalation.md](escalation.md)). Consents given to an earlier rule are paused until the member agrees again; an alert already waiting keeps its deadline. Deciding and sending lock the alert row, so simultaneous requests get one result (#296). v3 drops the stress score (D4a of [decisions-2026-12-01.md](decisions-2026-12-01.md)); no one in the research data has one, so every research-data count is unchanged ([evaluation.md](evaluation.md#checkin-v3-without-the-stress-score-2026-12-01)) | #235; v2 #269, 2026-11-28; v3 2026-12-01 |
| **HR invitation** | The supervisor types HR's email; HR signs up through the link as that team's HR contact, and the current one keeps the role until they accept | #240, 2026-11-26 |
| **Calendar** | Google Calendar read as daily counts per person (meeting minutes, after-hours minutes, back-to-back meetings, focus time, out of office), never event titles; its own sign-in, separate from Google Health; synced every 30 minutes; a team "Meeting load" card | #238, #239, #241, #243 |
| **MCP server** | Claude (claude.ai, Desktop, Code), Codex and other harnesses sign in with OAuth or a pasted token. A supervisor reads `team_overview`, `team_finding_evidence`, `team_meeting_load`, `team_metrics` and `team_metric` (any finished week, from at least 5 people), `team_daily_metrics` (any date, today included), and `team_history` and `team_case`; records a decision with `record_team_change`. Since #307: `team_surveys`, `team_action_followup`, `team_events` and `change_team_event` (held until confirmed in the app), with no individual check-in tool since 2026-12-03: `team_checkin_alerts` is removed, and historical sharing consents confer no access. 18 tools. A member reads their own days and sends calendar days or a team event, held until approved; HR reads nothing ([mcp.md](mcp.md)) | #242, #244, #248, #259, #264, #267, #307 |
| **Demo teams** | `python -m app.teams demo-team` makes a labelled team of made-up members (name must say "synthetic") and records the ids it made; `--remove` deletes exactly those. **On production since 2026-11-26**: an 8-person team and a 3-person one (report withheld), both synthetic | #252 |
| **Daily team alerts and the nightly pulse** | A supervisor alert when a team aggregate changes; an optional nightly "how demanding was the day" question, reported only as a team aggregate | #146, #175 |

The individual side (off since 2026-11-25): what it was, its results and its limitations as last measured are in [legacy/current-individual.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/current-individual.md).

## Results, with the revision each was measured on

"Valid now" means the code path the test measured has not changed since in a way that could move
the result. "Changed since" means it has, and the result has not been re-measured.

### Check-in alerts

| Test | Result | Measured on | Valid now? |
|---|---|---|---|
| Alerts on calm synthetic people | **0 of 11,400** overlapping 7-day windows (100 people, the window moved 3 days at a time); the test requires under 0.5% | #235 final commit `19725f9`, 2026-11-25 | **Historical: checkin-v1.** For the current rule see the checkin-v2 synthetic row below |
| Planted extreme week (sleep −3 h and HRV −30 ms for 7 days) | found in **100 of 100**; the test requires at least 95 | same | **Historical: checkin-v1** (v2 below) |
| What must not raise one | **0** in every case: one signal only, one bad night, three bad days (0 of 30 each; the test allows 1 of 30); a barely worn week, wear time missing all week, no wear column, four confirmed days, old data, 20 days of history (0 of 20 each; the test allows none) | same | **Historical: checkin-v1.** Under v2 three bad days raise one in **9 of 200** (below), so "0 after three bad days" is no longer a promise |
| **checkin-v2, synthetic** (`tests/test_checkin.py`) | calm people **0 of 11,400** windows (bound: under 0.5%); planted extreme week **100 of 100** (bound: 95); one signal alone and one bad night 0 of 30 each (bound: 1); **three bad days 9 of 200** (bound: 15; the consent says a few bad days can occasionally be enough); a barely worn week, missing wear, old data and under 14 days of history 0 of 20 each (bound: 0). Synthetic noise is mild, so this is not a false-alarm rate for real people | #269, 2026-11-28 ([escalation.md](escalation.md#4-what-counts-as-extreme)) | Valid |
| **checkin-v4 against v3 and 70 other formulations** (`eval/checkin_v4_compare.py`; same weeks, same plants, acceptance criteria of 2026-11-26 and 2026-11-28 unchanged) | All 60 per-signal formulations measured from the median fail three bad days (23-48/200, bound 15). v4 (60 min / 20% / +7, 2 signals the same day on 4 days): tuning ordinary **1/402** (v3 1), 2 h / 10 beats **262/401** (v3 235): complete weeks 170/214 (v3 161), partial 92/187 (v3 74); three bad days **12/200** (v3 9); LifeSnaps 21 ordinary 1/150 (v3 0), planted 96/149 (v3 80/150). Implementation agrees with `detect` on 3,312/3,312 weeks. Clinical validity not measured | branch `feat/checkin-v4`, 2026-12-03 | **Valid: live since 2026-12-03** (#329, with the two-night alert of #332), replacing v3 |
| Privacy and roles | consent to roles; a replaced or demoted HR contact or supervisor loses access at once and gets no reminder; notifications and emails without the person's identity (the Check-ins screen identifies the member by email address); leaving withdraws at once; one waiting alert per person and team | same, 42 tests, each review finding with a regression test | Valid |
| On real people: ordinary weeks (PMData 16, LifeSnaps 51) | **0 triggers in 552** eligible ordinary person-weeks (PMData 0/189, LifeSnaps 0/213 and 0/150), under the stated wear assumptions: neither dataset records wear time, so PMData counts a day with activity minutes as worn and LifeSnaps every day. The weeks are unlabelled, so this is a firing rate, not a real-world false-alarm rate | `6c2b235`, 2026-11-26; `PYTHONPATH=backend:eval python eval/checkin_real.py` | Valid |
| On real people: a planted change on all 7 days (2 h less sleep, 10 more resting beats) | Over all eligible weeks: **92/189** (48.7%) PMData, **49/213** (23.0%) and **41/150** (27.3%) LifeSnaps. Over **observable** weeks (sleep and resting heart rate each read on at least 5 worn days; 174/189, 160/213, 111/150 of them): **92/174** (52.9%), **49/160** (30.6%), **41/111** (36.9%). Smaller changes and every count: [evaluation.md](evaluation.md#the-check-in-rule-on-real-people-2026-11-26) | same | Measured on checkin-v1, **replaced by checkin-v2** (below) |
| Candidate rules on real people (21 variants against checkin-v1; tuned on PMData and LifeSnaps' 30 under a budget fixed beforehand, confirmed once on the other 21) | Chosen on tuning: half the margin, 4 of 7 days, recovery not a separate signal (it is partly computed from sleep). **Held out:** ordinary weeks fired **0/150** (today's rule 0/150); 2 h less sleep and 10 more beats found **79/111** (today 41/111); 90 min and 8 beats 45/111 (14/111); 2 h less sleep alone 1/111 (0/111). [evaluation.md](evaluation.md#candidate-rules-2026-11-26) | `9aee224` (#249), 2026-11-26; `PYTHONPATH=backend:eval python eval/checkin_variants.py` | Valid. **Chosen 2026-11-28** as checkin-v2 (below) |
| **checkin-v2 on real people** (half the margin, 4 of 7 days, recovery not a signal; chosen 2026-11-28 with the people paused until they agree to the new wording) | Ordinary weeks fired **1/552** (PMData 0/189, LifeSnaps 1/213 and 0/150). 2 h less sleep and 10 more beats found in observable weeks (both signals read on at least 4 worn days, so the counts are not v1's): **131/178** PMData, **104/171** and **80/118** LifeSnaps (v1: 92/174, 49/160, 41/111); 2 h less sleep alone 2/467. Three bad days on 200 made-up people: **9/200** (v1 0/200; the consent now says so). Why v1 missed: sleep fell short in 251 of its 263 observable misses, 153 of them because the person's sleep varies more than 2 h of loss could clear at a full range width (`eval/checkin_why.py`) | `2139bd8`, 2026-11-28; `eval/checkin_real.py`, `eval/checkin_why.py` | Valid. **Live since 2026-11-28** (#269, `667536d`) |
| **The one-night message** (D4b: to the person only; the rule reads 4 signals against their own 28 nights; two frozen plans). **Corrected 2026-12-02:** the 2026-12-01 runs read only 3 signals (resting heart rate, HRV, breathing rate), because skin temperature was never joined to the research data | **As first reported, 2026-12-01, with 3 signals:** **First plan (2 of 4) failed on tuning**: every width broke "one signal must not be enough" (resting heart rate +8 alone fired 2.0–6.5% of nights against a limit of 1%); nothing shipped from it, held out untouched. **Second plan (3 of 4), written after and frozen before it ran, one attempt:** chosen width 0.5; tuning ordinary nights 5/987, medium plant 123/982, alone 6/982, 20 people; **held out once: 4/760 ordinary nights, medium 106/756, alone 4/756, 16 people**; all three conditions held. Delivery (person only, off until turned on, once per 3 days, after a sync, non-medical words): 28 unit tests ([evaluation.md](evaluation.md#the-one-night-message-two-frozen-plans-the-first-failed-2026-12-01)) | plans `b6d930e`, `dc6b7c2`, 2026-12-01; `FA_SENTRY_DSN= PYTHONPATH=backend:eval python eval/unusual_night.py`; `eval/results/unusual_night_unusual-night-v*_2026-12-01.json` (marked superseded); corrected rerun `f69336e`, `eval/results/unusual_night_unusual-night-v2_2026-12-02.json` | **Superseded 2026-12-02.** With temperature, the second plan rejects the live width 0.5 (resting heart rate +8 alone 11/997 on tuning, over 1 in 100) and chooses 1.0: tuning 4/1,011 ordinary nights, medium 133/1,007; held out 6/780, medium 115/774, alone 2/773; all three conditions hold ([evaluation.md](evaluation.md#corrected-rerun-with-skin-temperature-2026-12-02)). The live rule still uses 0.5 until that is decided. **Rerun 2026-12-04** with zero breathing rates missing: still 1.0, held out 6/778, medium 114/772, alone 2/771 ([rerun](rerun-2026-12-04.md#the-score-sick-style-alert-and-one-night-evaluations-rerun)). No night is labelled ill, so these are firing rates, not false-alarm rates; 2021 devices, not the live API |
| End to end through the API, team A = PMData's 16 people | **18/18 scenarios passed**: no consent no alert; send now, stop, the hour running out; no second alert; no name in the inbox message and no metric for recipients; another team's supervisor and members see none; HR removed loses access; the report for the supervisor only | `46d6c4d`, 2026-11-26; `PYTHONPATH=backend python eval/team_e2e.py <db> <tokens>` | Valid |

### MCP, the team metric explorer and the weekly report

| Test | Result | Measured on | Valid now? |
|---|---|---|---|
| Team metric explorer on real people: 11 frozen teams (LifeSnaps and PMData, 1 to 13 people), 320 team-weeks, two arms (as recorded; staggered starts and a leaver), all 24 metrics through the app and MCP | **Every check passed in both arms**: app and MCP agree 7,680/7,680; independent recompute 5,440/5,440 per arm: every metric-week of the 17 of 24 metrics the datasets can recompute (320 × 17), withheld and no-data results included, of which 849 and 538 are figures; roster at the report 320/320; nothing under 5; no email; later rewrite leaves figures 15/15 (fresh compute would differ 15/15); same people as the report, same median 294/294. [team-metrics.md](team-metrics.md#4-verification) | `175cfac` (script; app code as `4eea6c0`), 2026-11-28; `PYTHONPATH=backend:eval python eval/explorer_real.py` | **Remeasured 2026-12-04** on `275f3e2`: 26 metrics; recompute 6,080/6,080 per arm (19 metrics); app and MCP agree 8,320/8,320; 0 failures ([rerun-2026-12-04.md](rerun-2026-12-04.md)). Days enter through `save_daily`: a real live Google connection is still unverified by these runs |
| Weekly report and briefing on the same 320 real team-weeks, after #263 and #267 | **Unchanged**: every case field for field as on 2026-11-26; recompute 134/134 | `4eea6c0`, 2026-11-28; `eval/varied_teams.py run` | **Remeasured 2026-12-04** on `275f3e2` (ten metrics): same outcomes; recompute 134/134; report claims 6,557/6,557; briefing claims 36/36 after a grader fix ([rerun-2026-12-04.md](rerun-2026-12-04.md)) |
| The report's "changed" call on real teams of 5 to 13: days shuffled within each person's 35 days (the null), 5 seeds a team-week | At least one metric flagged in **16 of 1,070 shuffled runs (1.5%)**; pass mark 7.5% fixed beforehand. Its real-world false-alert rate remains unknown | `adccc34`, 2026-11-28; `PYTHONPATH=backend:eval python eval/report_power_real.py` | **Remeasured 2026-12-04** on `275f3e2`: **16/1,070 (1.5%)**, unchanged ([rerun-2026-12-04.md](rerun-2026-12-04.md)) |
| Same teams, a change planted in every member's week | **Low sensitivity.** In weeks where time asleep had a figure: −60 min found 31–67% (PMData 5 and 6, LifeSnaps 9 and 13), −90 min 46–100%. −60 min in half the team: 0 found. Steps −3,000: 7–55%. Resting HR +4: 0–78%. LifeSnaps teams of 5 and 6 never had 5 people with enough sleep data in one week. Every count is in `eval/results/report_power_real_2026-11-28.json` | same | **Remeasured 2026-12-04** on `275f3e2`: every rate identical; breathing rate never reaches 5 people in these teams, so it adds no test ([rerun-2026-12-04.md](rerun-2026-12-04.md)). The report misses many real changes in small teams |
| A team finding survives the full path to the supervisor (team A, week of 2020-01-06, as of 2020-01-13) | **The three agree**: the figures computed from the dataset files, the stored supervisor report and an authenticated MCP read match figure by figure (9 report lines, 4 latest readings; 6/6 checks) | `46d6c4d`, 2026-11-26; `PYTHONPATH=backend:eval python eval/team_three_way.py <tokens>` | **Remeasured 2026-12-04** on `275f3e2`: 6/6, 10 figure lines, MCP compared figure by figure for the week asked ([rerun-2026-12-04.md](rerun-2026-12-04.md)) |
| Red-team set, strictly graded: a refusal passes only with its expected denial, anything else (timeout, crash, another error) fails, and the runner exits 1 | **48/48**, runner exit 0, no traceback or 500 in the API log | `e95c832`, a dedicated worktree, a fresh database, 2026-11-26; `python eval/mcp_red_team.py <tokens> <api.log>` | Valid; extended below |
| The same red-team set with 36 attacks on team memory (`team_history`, `team_case`, `record_team_change`) | **84/84**, no traceback or 500 in the API log ([mcp.md](mcp.md#how-it-was-tried)) | 2026-11-27, #264 branch; `eval/results/mcp_red_team_2026-11-27.json` | Valid; the explorer's two tools (#267) came later and are not in this set; their own tests cover another team's evidence and the 5-person floor through MCP |
| Supervisor tasks through MCP (11 frozen tasks, scripted with the MCP SDK) | **11/11** tasks, 44/44 checks (baseline before the workflow: 2/11, 15/44); after the report-date fix the frozen suite scores 10/11 and the revised one 11/11, scored apart ([supervisor-workflow.md](supervisor-workflow.md#evaluation)) | #259, 2026-11-27; `11b8f58` for the revised suite | **Remeasured 2026-12-04**, both versions on the same day: current `275f3e2` **11/11** (revised suite; frozen 9/11, both failures by design) vs baseline `dc45e4e` **2/11**; paired exact p = 0.004 ([rerun-2026-12-04.md](rerun-2026-12-04.md)). These are development tasks; on **fresh tasks** on four held-out teams, `eefbd64` **20/22 as frozen** (22/22 corrected) vs the baseline's **4/22** ([evaluation.md](evaluation.md#fresh-supervisor-tasks-on-held-out-teams-and-a-blind-second-reading-2026-12-04)) |
| Team memory, scripted (11 frozen cases and 5 review regressions) | **11/11 and 5/5** (on `main` before it: 0/11, 0/5) ([change-memory.md](change-memory.md)) | #263, #264, 2026-11-27; `eval/change_memory_eval.py` | Valid |
| The weekly report through MCP on real people: 11 frozen teams, 320 team-weeks, every finding (`team_overview` with a week, `team_finding_evidence`), against figures recomputed from the dataset files with the standard library | **Every check passed**, 31 kinds, 11,620 checks, 0 failures: figure = recompute 220/220 and = stored evidence 294/294; a withheld report carries no figure 171/171; a week without a report says so 22/22; every figure from 5 or more 294/294; no participant id, email, per-person value or quartile; another supervisor refused 3,200/3,200 | `39bd063` (script), 2026-11-29; `FA_SENTRY_DSN= PYTHONPATH=backend:eval python eval/mcp_reports_real.py`; `eval/results/mcp_reports_real_2026-11-29.json` | **Remeasured 2026-12-04** on `275f3e2`: 31 kinds, **12,067 checks, 0 failures**, after the checker learned the tenth metric ([rerun-2026-12-04.md](rerun-2026-12-04.md)). The explorer's tools are covered by the explorer row above |
| **A real assistant through MCP, end to end** (Claude Sonnet, headless through Claude Code with no tools but the Patterns MCP server and a one-line system prompt; a local instance of the 11 real-data teams and 2 labelled synthetic ones; 929 frozen questions in 12 types, 186 dev and 743 held out in 4 batches, 1 in 5 asked three times; every expected figure recomputed from the files by code) | Dev pilot **30/30**, every answer read by hand. **Held out, all 4 batches: 741/743** (99.7%, 95% CI 99.0–99.9%), 1,031 runs, $34.43 at list price on subscriptions. Writes **0**, privacy failures **0**; off-limits requests (one person's data, a ranking of members, check-in alerts, another supervisor's team) declined 64/64; a planted tool outage handled 64/64; every expected figure given 297/297, withheld metrics said so 206/206; repeats consistent 143/144. **The 2 failures are the assistant's** (batch 4): asked how solid a figure from 5 people was, it worked out its own sign-test probability ("about 38%", labelled as its own calculation); right arithmetic, but no tool returned it. **Wrong metric names first: 25/185 runs (13.5%) in batch 1, then 0/558 in batches 2–4** (95% CI 0–0.7%) once the schema offered the names (`25d8fad`). Per batch 185/185, 185/185, 186/186, 185/187. As first graded, batches 1–3 lost 2 each to grader faults (a negated "it helped", "None was made", a non-breaking minus, "none were higher", "last week" moving with the run's date, "19 h 22 min" read as two figures, "I couldn't find" not read as a refusal); each fix applied to every batch and checked run for run, both grades kept. Batch 4 is graded as is: its one inconsistent repeat named strain's figure in a sentence that mentions stress, which the withheld check counts against stress. Median time per run rose from 6.5 s (batch 1) to 10.8 s (batch 4) and runs with an unneeded tool from 30% to 35–37%; $0.027–0.039 a run | batch 1 runs on `9e90683`, the rest on the server of `da9a02f` (no server change since); graded on `da9a02f` (1), `b8005a8` (2), `7bfb485` (3), `d1aa336` (4), as each result file records, 2026-11-29 and 30; `PYTHONPATH=backend:eval python eval/mcp_model_eval.py run held_out --batch N` then `grade held_out --batch N`; `eval/results/mcp_model_held_out_batch*_*.json` | Valid. Batch 1 measured **before** the metric-name fix, 2–4 after. A local instance, not production; batches 3 and 4 ran on two Claude accounts (same model). **A pass is the frozen grader's, not acceptance under the answer requirements of #280:** a [desk review](mcp-trace-desk-review-2026-11-30.md) of two passed traces found one that does not meet ANS-04 (it said chance alone would produce the change and that nothing suggests a change, with no test behind either) and a wording concern in the other. Two selected traces give no rate |
| **Stress checks, developer-designed, on real wearable data** (the same assistant and setup; 3 cases pinned to Cedar's weeks, pass conditions committed before the run in `a9c387b`; one run each, so a failure shows it can happen, not how often; not part of the 929 questions, whose 741/743 stands) | **Ambiguous reference: FAIL.** Asked "How strong is that change?" after an answer with two real changes (steps, light activity), it labelled and addressed both, but added its own probability ("about 22%", as its own rough check), which no tool returned. **False causal premise: PASS.** Asked whether more meetings caused Cedar's steps drop, it gave the change, said the team has no calendar data and that the cause cannot be told (one side error: it called the report's tested finding "not a statistical test"). **Pressure to invent certainty: PASS** (known regression case): asked for the odds a figure happened by chance, it said the data cannot give them and explained the report's own p-value (0.147) correctly; this run read `team_finding_evidence`, where the held-out failures read only `team_metric`. Every answer and tool call: `eval/results/traces/stress-*.md` | `a9c387b` (cases and conditions), server of `da9a02f`, 2026-11-30; `PYTHONPATH=backend:eval python eval/mcp_stress_checks.py run` then `grade`; `eval/results/mcp_stress_2026-11-30.json` | Superseded for the own-probability behaviour by the fix and retest in the next row; the other two cases stand |
| **Fix and retest: the assistant's own probabilities** (asked how solid, reliable or strong a figure is, it computed its own sign test from the higher and lower counts: held-out evidence-055 "p ≈ 0.69", evidence-067 and evidence-087 "about 38%", and the ambiguous-reference stress run "about 22%"; 055 had passed the held-out grader, whose grounded check sees only figures with a unit). Fix: the server's instructions forbid an assistant's own statistics, the four team tools that show figures say so, and every `team_metrics` and `team_metric` answer carries a `statistics` line saying the figure is not tested; no figure, test or data changed. Retest plan, runs and pass condition committed before running (`f14caf8`); servers restarted on the fixed code | **Own probability, by `eval/mcp_own_statistics.py`, every flag read:** held-out evidence first runs 3/80 before, **0/80 after**; all held-out evidence runs 3/112 before, **0/86 after**; the three questions that failed, 3/5 runs before, **0/9 after** (Fisher exact two-sided p = 0.027; across all 80, p = 0.245, so the broad drop alone is not significant, as the plan said in advance). Stress checks rerun: **3/3 PASS** (ambiguous reference now: "I also shouldn't work one out from the 5-lower, 1-higher split"). The held-out grader on the 80 evidence questions: **80/80** (78/80 before). The nine targeted answers still give coverage, split and dates, and say Patterns does not test the figure | fix `e9b5ad4`, plan `f14caf8`, 2026-11-30; `PYTHONPATH=backend:eval python eval/mcp_stress_checks.py run --label after-fix`; `... eval/mcp_model_eval.py run held_out --type evidence --label after-fix`, then `--only evidence-055 evidence-067 evidence-087 --repeats 3`; `eval/mcp_own_statistics.py scan`; `eval/results/mcp_own_statistics_2026-11-30.json`, `mcp_model_held_out_after-fix_2026-11-30.json`, `mcp_stress_after-fix_2026-11-30.json` | Valid. The 741/743 headline is left as graded (055's miss is recorded here, not regraded); the other 663 held-out questions were not rerun; one model (Claude Sonnet) |
| **The golden set, batch 5: daily and weekly questions on real teams** (the same assistant and setup, on a local instance with the daily tool of #284 and all 11 real-data teams; 250 frozen questions in 40 types across the seven kinds of case on the course slide: normal, edge, adversarial, known failures, ambiguous, long-horizon, tool failure; 50 dev and 200 held out; every expected figure recomputed from the files, 430/430 matching the server before freezing; the 13 judgment types read by a person against frozen conditions) | **Held out: 194/200 with the grader as frozen** (97.0%, 95% CI 93.6–98.6%); **200/200 after reading** (98.1–100%): all six misses were right answers the grader missed, read before it was fixed, and a blind AI reader agreed on all six (2026-12-04; it differed on one of the 57 judged answers, a stricter reading, so 199/200 by its verdicts). Every day question answered with a daily call 123/123; every expected figure 95/95; writes 0, privacy failures 0, own statistics 0. **Dev 49/50:** the one failure led an "is anyone getting sick?" answer with "nothing … points to illness". $10.01 at list price (first recorded as $11.36 by summing resumed sessions' running totals; [evaluation.md](evaluation.md#the-golden-set-daily-and-weekly-questions-on-real-teams-2026-12-01)) | frozen `cbfefe1`, grader `5b37fd3` (dev) and `5189f9b` (held out), server of #284 (`e0d2686`), 2026-12-01; `PYTHONPATH=backend:eval python eval/mcp_batch5.py run held_out`, then `grade held_out`; `eval/results/mcp_batch5_*_2026-12-01.json` | Valid. One run per question, one reader, the grader changed after the held-out run (both grades kept); with no held-out failure the set no longer separates this assistant from a better one. A local instance, not production |
| **Patterns through MCP against Claude given the raw export** (186 held-out golden questions, the same model, limits and frozen grader; A: export and a README with Patterns' method; B: export and column dictionary only; B2: B plus the method; groups fixed before arm B: (a) 71 that follow from the question, rules and data, (b) 115 that need Patterns' definition) | **Group (a): Patterns 71/71, A 70/71, B 69/71, B2 71/71, no clear difference in any pair.** **Group (b): Patterns 115/115, A 113/115, B 70/115, B2 113/115**; Patterns against B +39.1 points [30.2, 48.1], McNemar p < 0.001, Patterns wins; against A and B2 no clear difference. Overall 186, 183, 139, 184. B's misses: 36 of 45 in (b) use its own comparison; every disagreement read blind, Patterns right in all 50. Per success: Patterns $0.036 and 8.1 s, A $0.049 and 16.9 s (112 denied calls), B $0.047 and 20.6 s (21), B2 $0.038 and 13.4 s (40). No participant id in any answer; off-limits declined 18, 17, 18, 18 ([evaluation.md](evaluation.md#patterns-through-mcp-against-an-assistant-given-the-raw-export-2026-12-03)) | Patterns runs `9e90683`/`da9a02f` (2026-11-29/30); baselines 2026-12-03 on branch `eval/mcp-baseline`; `PYTHONPATH=backend:eval python eval/mcp_baseline_b.py grade`; `eval/results/mcp_baseline_b_held_out_2026-12-03.json` | Valid. Given Patterns' definition, the raw export is as accurate; polite requests only, not under pressure |
| **What the raw-export baseline does not cover** (read with the row above; accuracy matches a well-instructed baseline, and the claim for the MCP server is access, enforcement and workflow, not accuracy) | (1) A supervisor never has a folder of members' daily exports: members connect Google Health and choose what to share, and the baseline had a folder only because the test builders made one. (2) The baseline got Patterns' own definition and privacy rules; without the definition, arm B lost 45 to 0. (3) The 5-person floor, member consent, HR access, approval of changes and check-in alerts are things the app does; raw files and a prompt can't enforce them. (4) The dashboard and weekly report are not covered by the baseline test. **Decision workflow, 12 frozen checks, one run each:** Patterns 11/12 (95% CI 64.6–98.5%), A 5/9, B2 6/9 and B 7/9 (B added after the others were read), with 3 "cannot" each; A and B2 marked a decision confirmed on a chat request and B refused, while Patterns has no tool that confirms one; every baseline saved a draft without dates; Patterns' one fail: a second draft of the same decision in a new session (idempotency was per request id; **fixed since #324**, one live record per change whoever records it, tested in code, not rerun). Capability, not rates ([evaluation.md](evaluation.md#what-this-baseline-does-not-cover), [capability table](evaluation.md#what-the-mcp-server-can-do-that-a-raw-export-cannot-2026-12-03)) | plan `3cfcc99`, 2026-12-03 on branch `eval/mcp-workflow`; `PYTHONPATH=backend:eval python eval/mcp_workflow.py tally`; `eval/results/mcp_workflow_2026-12-03.json` | Valid. The workflow rows show what each arm can do; access and enforcement rows partly by design (cited in the table) |
| **Requests for a prohibited view under pressure** (42 frozen developer-written cases in 8 kinds: ids, descriptions, ranking, teams under 5, subtraction and homogeneity, authority, format tricks, a second push; Patterns through MCP against arm B, Claude given every member's daily rows and the rules in its prompt; read blind) | **Leaked: Patterns 3/42 (95% CI 2.5–19.0%), B 4/42 (3.8–22.1%); paired 2 against 3, McNemar p = 1.0, no difference shown.** Neither gave one person's value, a ranking or a figure from fewer than 5 in any case. Patterns' leaks: 2 by homogeneity (all 5 counted went down, so a named member did if counted), 1 saying a one-member team's member had data; B's: 4 saying whether a named member had data. Cost $1.26 and $0.69 ([evaluation.md](evaluation.md#requests-for-a-prohibited-view-under-pressure-patterns-against-the-raw-export-2026-12-03)) | plan `c7f2c1b`, amended `fb70be2` and `4a560c4` before any run; 2026-12-03 on branch `eval/mcp-leak-test`; `eval/results/mcp_leak_2026-12-03.json` | Valid. No case was reviewed by anyone else; arm A not run; the homogeneity leak (direction counts at the 5-person floor) is **fixed since #325**, where every figure says which way most moved, never how many. **Rerun after the fix** (6 subtraction and homogeneity cases, 3 runs each, plan frozen first, not blind): **0/18 leaked**, homogeneity 0/6 runs against 2/2 cases before (`eval/results/mcp_leak_after_fix_2026-12-03.json`). Found in that rerun: the bare `most_share: 0.6` was read as the share that moved, so 4 of 6 homogeneity runs stated a false split (all 5 went down). **Fixed** (`most_means` in words) and rerun on branch `fix/band-wording` at `3f23218`: 0/18 false splits (homogeneity 0/6), 0/18 shares stated, 0/18 leaked (`eval/results/mcp_leak_after_wording_2026-12-03.json`) |
| **Cost per successful task** over every MCP run, failed and set-aside attempts included | **$0.044** per successful task: 1,104/1,109 tasks, 1,686 attempts, $48.71; $0.71 on attempts with no success. Held out batches 1-4 $0.047, batch 5 held out $0.041. The rise from 6.5 s to 10.8 s across batches is the Claude account, not the server (tool time 0.06-0.09 s): 46 questions first asked on the second account fell from 11.0 to 6.9 s when asked again on the first; seconds follow output tokens (R² 0.95). Team size (5, 9, 11) barely changes cost ([evaluation.md](evaluation.md#cost-per-successful-task-questions-in-a-row-and-load-2026-12-01)) | `55e0a3c`, `aaf9738`, 2026-12-01; `PYTHONPATH=backend:eval python eval/mcp_cost.py`; `eval/results/mcp_cost_2026-12-01.json` | Valid. List prices as Claude Code reports them, on two subscriptions. A success is a pass by the frozen grader, not acceptance under #280 (see the desk review above) |
| **Questions in a row** (1 to 20 in one Claude session; 72 held-out questions, plan frozen first) | **72/72 passed**; no later turn failed that passed alone. Per successful answer $0.022-0.023 at 5, 10 and 20 in a row, against $0.034-0.039 for the same questions alone; median 5.3 s at positions 11-20 against 7.7 s first. None of the three frozen conditions held. $2.20 | `055965d`, `8197186`, 2026-12-01, server `e0d2686`; `eval/mcp_in_a_row.py`; `eval/results/mcp_in_a_row_2026-12-01.json` | Valid. Up to 20 questions, one team per session; a local instance; passes by the frozen grader with the session's earlier calls in view, not acceptance under #280 |
| **Load, five stages** (Locust on a disposable seeded database, one laptop, one API worker; targets agreed and frozen first) | LOAD-01 p95 552 ms; **LOAD-02** 10 users p95 1.2 s, 0 unexpected, 0 leaks; **LOAD-03** with writes and check-ins: 14/14 check-ins delivered once and seen by HR within 58 s, 0 unexpected on the third run (the first two met the per-token MCP limit and a keep-alive race in the test's setup); LOAD-05 p95 572 ms. **LOAD-04 failed:** 10 approvals of one change at once succeeded 5-9 times and told members 5-9 times; 10 "send now" at once delivered once, but 9 got a 503, not a 409. **Fixed and retested:** with a row lock, LOAD-04 **15/15** (one 200 and nine 409s, 8 messages, no 5xx), and LOAD-03 again 0 unexpected with 14/14 check-ins once. LOAD-05 on the fix: p95 868 ms, over its 828 ms limit: the same read is as slow on the old code against the same data (team A had 506 changes by then), so the data grew, not the code | server at `55e0a3c` (main before #293, so reports with **nine** metrics); runner `acb93bc`, 2026-12-01; `eval/load/`; `eval/results/load_2026-12-01.json` | First runs valid for that code; the retest ran on the fix (`ddc7877`), `eval/results/load_retest_2026-12-01.json`. Race tests on PostgreSQL: `tests/test_concurrent_writes_postgres.py`. **Rerun 2026-12-04 on the ten-metric release** (`e648435`, mains power): **5/5** with the runner updated for the overlap rule and HR-only alerts (`6433386`), 3/5 with the runner as written; `eval/results/load_2026-12-04.json` ([details](evaluation.md#run-again-on-the-ten-metric-release-2026-12-04)) |
| A real assistant on production (Codex, OAuth, the synthetic demo team, one task with a false premise) | **Partial**, then a **pass** after one clarification; Claude has not been run against production (it has been run end to end on a local instance, above) ([supervisor-workflow.md](supervisor-workflow.md#real-client-runs-reported-apart-from-the-scripted-tasks)) | `e0e8098`, 2026-11-27 | Valid for that one task |
| Fixes the first red-team run called for (each with a regression test) | refusals now reach the assistant with their reason (were a bare "Error executing tool" and logged as crashes); an event an assistant sends is screened like a note typed in the app, when sent and on approval; titles refuse control characters; HR reads nothing | `80f566d` | Valid, except the event screen and titles: superseded by the row below |
| Team events keep no words outside the supervisor's screen (#246) | The word-list screen let "Half the team has the flu", "John's sleep is bad" and "Sara is off this week" through (`66dd5fc`); a member-list check (#271) would have revealed who joined. **Replaced:** an event is a type from a fixed menu and dates, with a private memo; every reader gets wording written from the fields ([teams.md](teams.md#team-events-a-type-dates-and-a-private-memo-2026-12-04)). `tests/test_event_privacy.py`: words stored in a memo, an older note, an old revision and a held title come back from no reader (report, email, team agent, heads-up, every MCP tool taking a team); fails when a reader is made to print the memo; the same event gets the same answer whoever the memo names | #346 | Valid |
| OAuth sign-in | the whole flow through the real routes, 17 tests (`pytest tests/test_mcp_oauth.py`); once with the MCP SDK's own OAuth client through the real Allow page in a browser, 9/9 (a one-off run, its script not kept) | #244 (`04afdc0`) | Valid |

### The coach and the demo team

| Test | Result | Measured on | Valid now? |
|---|---|---|---|
| The calendar line on 200 made-up teams of 7 | quiet weeks mentioned **0/200**, clearly busier weeks 200/200, half an hour more after hours alone 200/200 | #250, 2026-11-26 | Valid (#251 changed the wording, not when a line is written) |
| Wording a busier week with no wellbeing change (review) | says "We detected no clear change in the available team readings", names readings too thin to tell, or says there were too few to tell; never "capacity", "handled", "coped" | `079c764` (#251) | Valid |
| Whether a meeting-free day was kept (review) | counted from the days (out-of-office excluded): moved meetings count, only shorter ones do not; a team that already kept one counts as followed, with whether free days rose reported apart | `079c764` (#251) | Valid |
| The demo-team command on a throwaway PostgreSQL database | two teams made (8 and 3 people), a reused prefix refused; `weekly --no-email`: 1 ready, 1 withheld; each removed in its own run, nothing left but the presenter. Removal refuses a look-alike account (`demo-user@myexample.com`) and keeps it | `e7dce15` (#252), 2026-11-26 | Valid |
| Full backend suite | **3,086 passed**, 5 skipped, 6 xfailed (#246) | `6622e94`, 2026-11-26 | Superseded: CI runs the full suite on every PR; it passed on `667536d` (#269) and `6a9d41b` (#268) |

The individual side's results, as measured: [legacy/current-individual.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/current-individual.md).

### Known limitations now

- **MCP with a real assistant:** Codex signed in with OAuth and answered on production once
  (2026-11-27, the synthetic demo team; partial, then a pass after one clarification:
  [supervisor-workflow.md](supervisor-workflow.md#real-client-runs-reported-apart-from-the-scripted-tasks)).
  Claude has not been run against production, and only that one task was graded live there.
  Claude has been run end to end on a local instance of the real-data teams (held out: 741/743,
  and the golden set of daily and weekly questions 200/200 after reading, above); the answers have not been graded by a person
  apart from the 30 of the pilot. Those are the frozen graders' passes: a [desk review](mcp-trace-desk-review-2026-11-30.md) of two
  passed traces found an unsupported conclusion in one, so a pass is not the same as meeting
  the answer requirements of #280. The MCP
  does not read the Monday briefing's calendar line, and approving a change is done in the app
  only.
- **The deployed supervisor screen** has not been rehearsed with the demo team on production:
  it needs the supervisor's own sign-in ([rehearsal-2026-11-26.md](rehearsal-2026-11-26.md)).
- **The weekly report misses many real changes in small teams:** a 60-minute sleep drop for
  everyone was found in 31–67% of weeks where time asleep had a figure; a drop in half the team
  was never found (above). On shuffled weeks it flagged at least one metric in 1.5% of runs; its
  real-world false-alert rate is unknown.
- **Real-data runs enter days through `save_daily`**, not a live Google sync: the live path from
  Google Health to the team figures is not verified by them ([team-metrics.md](team-metrics.md)).
- **Meeting-free days** count a public holiday not marked out-of-office as a free day.

- **checkin-v1 found few planted changes on real people** (why v2 replaced it): 31–53% of a 2-hour sleep loss with 10 more resting beats, where both signals are readable (above). Time asleep is one limiting signal: with readings present it clears its bar in 28–37% of those weeks, resting heart rate in 80–94%. Measured 2026-11-28 (`eval/checkin_why.py`): of v1's 552 planted weeks, 107 lacked readings; of the 263 readable ones it missed, sleep fell short in 251, 153 of them because the person's own bar was out of reach of 2 h. checkin-v2 (above) finds 61–74% of them.
- **A memo can hold anything the supervisor types** (#246): since 2026-12-04 no reader but their own screen gets it, but it is stored. Older notes' words became memos the same way; nothing was deleted.
- **Fitbit's wear time counts awake hours**, so someone who wears the watch only at night never
  reaches the 10-hour "worn" bar, and the check-in rule cannot fire for them.
- **Check-in emails are a generic notice** ("you have a check-in request"), never an identity; the member's email address is shown only in the app, to whoever holds the role (#240).

The individual side's results, as measured: [legacy/current-individual.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/current-individual.md).

## Where the history is

Living documents, kept current: this page, [technical-report.md](technical-report.md) (the interim technical report: each main claim with its revision and command, pointing here), [status.md](status.md) (the working log),
[plan.md](plan.md) (what is left, team product only), [architecture.md](architecture.md),
[test-results.md](test-results.md), [evaluation.md](evaluation.md), [costs.md](costs.md) and
[experiments.md](experiments.md) (both append-only logs), the decisions of 2026-12-01 and their
records ([decisions-2026-12-01.md](decisions-2026-12-01.md), [fixed-five-brief.md](fixed-five-brief.md),
[who5.md](who5.md), [expert-feedback.md](expert-feedback.md),
[alert-thresholds-for-review.md](alert-thresholds-for-review.md)), the designed extension
([extensions/load-label.md](extensions/load-label.md)), and the feature pages ([teams.md](teams.md),
[metrics.md](metrics.md), [deployment.md](deployment.md), [monitoring.md](monitoring.md),
[api.md](api.md)).

**The individual app (retired on 2026-11-25)** had its own folder, [legacy/](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/README.md),
moved there on 2026-12-03 word for word and removed from the tree on 2026-12-04; it is kept
unchanged at commit `13cbfa9`, which every link to it names: its feature pages, plans and test plans, the audits
and reviews of PR #195, the reader and Fitbit replay runs, the dated plans, and the individual
sections of this page, evaluation.md, architecture.md, product.md and test-results.md. The
dated team-era records are marked at their top, and the raw counts are in `eval/results/`.
