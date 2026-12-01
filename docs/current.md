# Current state and results

> **Scope change, 2026-11-25:** the app is built around the team feature (two gateways, the
> calendar, an MCP server); the individual side is kept behind a flag, off. See [pivot.md](pivot.md)
> and [escalation.md](escalation.md). Results for the individual side stand for the code they were
> measured on and are kept below, after the team's.

**The one page for what is true now.** As of `main` at `af1fd77` (2026-11-30, the end-to-end MCP evaluation, #277). The app code on
production is `667536d` (#269, deployed 2026-11-28); #268 changed only evaluation scripts and
documents. Every result below names the revision it was measured on and whether it still describes
today's code. The history (audits, plans, negative results, superseded numbers) is kept as it was
written, in the documents listed at the end; where one of them contradicts this page, this page is
current. What is left is in [plan.md](plan.md).

**Weekly report update, 2026-12-01:** new reports include breathing rate as their tenth metric,
and the fixed five-slot brief uses breathing rate instead of Recovery. Earlier report/briefing
evaluation counts below were measured with nine report metrics and have not been remeasured
for this ten-metric family; they remain historical results at their recorded revisions.
Stored reports and briefings are not rewritten. See [fixed-five-brief.md](fixed-five-brief.md).

## What runs now

| Part | Now | Since |
|---|---|---|
| **Product** | **Team first.** Members connect Google Health and join a team; supervisors see the team; HR sees check-in alerts. Tabs: Today (members and supervisors), Team (supervisors), Check-ins (supervisors and HR), Inbox, Settings. The individual side (Ask, findings, reminders, smart alarms, memory, logging) is off behind `FA_PERSONAL_FEATURES`; `v0.9-personal` tags the last version with it on | #233, #234, 2026-11-25 |
| **Weekly team report** | k = 5 aggregates per metric and opt-in named levels; "changed" is a one-sample t-test on each member's standardized change, with Benjamini-Hochberg across the 10 report metrics (breathing rate added 2026-12-01); the Monday job (`python -m app.teams weekly --agent`) makes and emails it | #145–#148, #169 |
| **Monday briefing and coach** | The briefing puts the team's calendar beside its wellbeing ("in the same week", never "because"); with no wellbeing change found it says only that, naming readings too thin to tell. A four-change playbook (evening boundary, meeting-free day, breaks between meetings, team step goal), each with a check that it was followed and cited evidence ([teams.md](teams.md)). **Since 2026-11-27 the briefing proposes no change itself**; the supervisor starts one, and its outcome reads as what followed, not whether it worked ([supervisor-workflow.md](supervisor-workflow.md)). Code computes the figures and writes the briefing. **Since 2026-12-01**, new briefings keep HRV, time asleep, resting heart rate, steps and breathing rate in fixed slots, including "not enough data"; no model selects highlights or matches events. Existing sustained findings stay within their metric's slot, and the old model path is retained only for the pending comparison ([fixed-five-brief.md](fixed-five-brief.md)). | #250, #251, #254, #256, #259, #262 |
| **Team metric explorer** | The supervisor picks a finished week and opens any of the 26 metrics the live sync supports (breathing rate and skin temperature variation added 2026-12-01; weeks stored before then do not have them), with its evidence: contributors, the median change and how many went up, down or stayed the same, from at least 5 people. Figures are made once per team-week and kept; the roster is the team at the report's cutoff, with unbroken membership ([team-metrics.md](team-metrics.md)) | #267, 2026-11-28 (migration 0042) |
| **Daily team figures** | Any date, today included: each of the 26 metrics as the day's median reading and the median of members' changes from their own 28 days before (at least 14 of them), each from at least 5 members. Today is partial: only the night metrics (sleep, HRV, resting heart rate, breathing rate, skin temperature, recovery) are compared; running totals get a note instead. Computed live, not stored. Only members on the updated agreement (`teams-v2`, one agreement for everyone, accepted once in Settings → Teams) count; weekly figures are unaffected. Through MCP as its own tool, `team_daily_metrics`, beside the weekly ones ([team-metrics.md](team-metrics.md#5-daily-figures-including-today)) | #284 (migration 0045) |
| **Team memory for assistants** | A supervisor records a team decision from a chat (`record_team_change`, held until confirmed in the app) and looks up past cases (`team_history`, `team_case`): dated facts, the supervisor's own links, overlapping weekly reports as evidence, "nearby" for a date overlap only. Milestone 1 of [change-memory.md](change-memory.md) | #263, #264, 2026-11-27 (migration 0041) |
| **Check-in alerts** | Code only, rule **`checkin-v3`**: at least 2 of time asleep, HRV and resting heart rate far outside the person's usual range (half its width past the edge) on at least 4 of the last 7 confirmed-worn days. Runs after each successful sync, for members who agreed to this rule's wording; one hour for the person to send or stop; then whoever holds the supervisor and HR-contact roles is asked to check in with the person by name: the inbox message and email carry no name, and the name is shown on the Check-ins screen only, with no metric, value or reason ([escalation.md](escalation.md)). Consents given to an earlier rule are paused until the member agrees again; an alert already waiting keeps its deadline. v3 drops the stress score (D4a of [decisions-2026-12-01.md](decisions-2026-12-01.md)); no one in the research data has one, so every research-data count is unchanged ([evaluation.md](evaluation.md#checkin-v3-without-the-stress-score-2026-12-01)) | #235; v2 #269, 2026-11-28; v3 2026-12-01 |
| **HR invitation** | The supervisor types HR's email; HR signs up through the link as that team's HR contact, and the current one keeps the role until they accept | #240, 2026-11-26 |
| **Calendar** | Google Calendar read as daily counts per person (meeting minutes, after-hours minutes, back-to-back meetings, focus time, out of office), never event titles; its own sign-in, separate from Google Health; synced every 30 minutes; a team "Meeting load" card | #238, #239, #241, #243 |
| **MCP server** | Claude (claude.ai, Desktop, Code), Codex and other harnesses sign in with OAuth or a pasted token. A supervisor reads `team_overview`, `team_finding_evidence`, `team_meeting_load`, `team_metrics` and `team_metric` (any finished week, from at least 5 people), `team_daily_metrics` (any date, today included), and `team_history` and `team_case`; records a decision with `record_team_change`. A member reads their own days and sends calendar days or a team event, held until approved; HR reads nothing; check-in alerts never pass through it ([mcp.md](mcp.md)) | #242, #244, #248, #259, #264, #267 |
| **Demo teams** | `python -m app.teams demo-team` makes a labelled team of made-up members (name must say "synthetic") and records the ids it made; `--remove` deletes exactly those. **On production since 2026-11-26**: an 8-person team and a 3-person one (report withheld), both synthetic | #252 |
| **Daily team alerts and the nightly pulse** | A supervisor alert when a team aggregate changes; an optional nightly "how demanding was the day" question, reported only as a team aggregate | #146, #175 |

### The individual side (off since 2026-11-25)

Kept in the code with its tests, not shown and not planned ([plan.md](plan.md)).

| Part | When it was on | Since |
|---|---|---|
| Routing | Jev router (`jev-latest`), keyword rule as fallback | — |
| Reading a message | One typed reading per message by the small model (`gpt-5.4-mini`, API default sampling); code resolves dates, references and capabilities. The small-model read-back check exists but is **off** (`read_back_enabled` defaults to False) | #195, merged 2026-11-22 as `2ce08b5` |
| Precise data answers | Deterministic tools build evidence; code writes the answer from it (`app/agent/requested.py`); every number cites an evidence id | #195 |
| Open questions ("why", "how have I been", coaching) | The hybrid: experts inside their area, the general agent for "why", with the experts' notes | #149 |
| Checks | Deterministic verifier on every claim; guard for advice and medical wording | — |
| Memory | Running chat summary; long-term facts only after a tap; "already kept" only when kept in those words; statements in conversation are listened to | #115–#121, #218, #231 |
| Guidance | 1,083 public passages, ranked by embeddings, cited by source | #130–#133 |
| Logging | Food and workout drafts on a card; nothing written without a tap | — |
| The supervisor chat | **Retired** (#213): `POST /teams/{id}/chat` no longer exists | #213 |

Added to the reading on 2026-11-23 (all merged): exact missing dates (#217); protected retry
lengths and the message's own flags kept when a repeat leads (#220); "where did that come from?"
answered from the last answer (#221); recall of what was said in this chat, with or without "don't
save" (#223); food follow-ups that change source, meal and nutrient, with "energy" never taken as
food on its own (#225, #229); a calendar week of an earlier result and its weekdays or weekend
(#228). Sentry kept below 3.0 (#222). Statements the router sends to conversation are listened to
again, so a changed fact becomes a replacement card (#231).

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
| Privacy and roles | consent to roles; a replaced or demoted HR contact or supervisor loses access at once and gets no reminder; notifications and emails without the person's name (recipients are asked to check in with the person by name on the Check-ins screen); leaving withdraws at once; one waiting alert per person and team | same, 42 tests, each review finding with a regression test | Valid |
| On real people: ordinary weeks (PMData 16, LifeSnaps 51) | **0 triggers in 552** eligible ordinary person-weeks (PMData 0/189, LifeSnaps 0/213 and 0/150), under the stated wear assumptions: neither dataset records wear time, so PMData counts a day with activity minutes as worn and LifeSnaps every day. The weeks are unlabelled, so this is a firing rate, not a real-world false-alarm rate | `6c2b235`, 2026-11-26; `PYTHONPATH=backend:eval python eval/checkin_real.py` | Valid |
| On real people: a planted change on all 7 days (2 h less sleep, 10 more resting beats) | Over all eligible weeks: **92/189** (48.7%) PMData, **49/213** (23.0%) and **41/150** (27.3%) LifeSnaps. Over **observable** weeks (sleep and resting heart rate each read on at least 5 worn days; 174/189, 160/213, 111/150 of them): **92/174** (52.9%), **49/160** (30.6%), **41/111** (36.9%). Smaller changes and every count: [evaluation.md](evaluation.md#the-check-in-rule-on-real-people-2026-11-26) | same | Measured on checkin-v1, **replaced by checkin-v2** (below) |
| Candidate rules on real people (21 variants against checkin-v1; tuned on PMData and LifeSnaps' 30 under a budget fixed beforehand, confirmed once on the other 21) | Chosen on tuning: half the margin, 4 of 7 days, recovery not a separate signal (it is partly computed from sleep). **Held out:** ordinary weeks fired **0/150** (today's rule 0/150); 2 h less sleep and 10 more beats found **79/111** (today 41/111); 90 min and 8 beats 45/111 (14/111); 2 h less sleep alone 1/111 (0/111). [evaluation.md](evaluation.md#candidate-rules-2026-11-26) | `9aee224` (#249), 2026-11-26; `PYTHONPATH=backend:eval python eval/checkin_variants.py` | Valid. **Chosen 2026-11-28** as checkin-v2 (below) |
| **checkin-v2 on real people** (half the margin, 4 of 7 days, recovery not a signal; chosen 2026-11-28 with the people paused until they agree to the new wording) | Ordinary weeks fired **1/552** (PMData 0/189, LifeSnaps 1/213 and 0/150). 2 h less sleep and 10 more beats found in observable weeks (both signals read on at least 4 worn days, so the counts are not v1's): **131/178** PMData, **104/171** and **80/118** LifeSnaps (v1: 92/174, 49/160, 41/111); 2 h less sleep alone 2/467. Three bad days on 200 made-up people: **9/200** (v1 0/200; the consent now says so). Why v1 missed: sleep fell short in 251 of its 263 observable misses, 153 of them because the person's sleep varies more than 2 h of loss could clear at a full range width (`eval/checkin_why.py`) | `2139bd8`, 2026-11-28; `eval/checkin_real.py`, `eval/checkin_why.py` | Valid. **Live since 2026-11-28** (#269, `667536d`) |
| **The one-night message** (D4b: to the person only; 4 signals against their own 28 nights; two frozen plans) | **First plan (2 of 4) failed on tuning**: every width broke "one signal must not be enough" (resting heart rate +8 alone fired 2.0–6.5% of nights against a limit of 1%); nothing shipped from it, held out untouched. **Second plan (3 of 4), written after and frozen before it ran, one attempt:** chosen width 0.5; tuning ordinary nights 5/987, medium plant 123/982, alone 6/982, 20 people; **held out once: 4/760 ordinary nights, medium 106/756, alone 4/756, 16 people**; all three conditions held. Delivery (person only, off until turned on, once per 3 days, after a sync, non-medical words): 28 unit tests ([evaluation.md](evaluation.md#the-one-night-message-two-frozen-plans-the-first-failed-2026-12-01)) | plans `b6d930e`, `dc6b7c2`, 2026-12-01; `FA_SENTRY_DSN= PYTHONPATH=backend:eval python eval/unusual_night.py`; `eval/results/unusual_night_unusual-night-v*_2026-12-01.json` | Valid. No night is labelled ill, so these are firing rates, not false-alarm rates; 2021 devices, not the live API |
| End to end through the API, team A = PMData's 16 people | **18/18 scenarios passed**: no consent no alert; send now, stop, the hour running out; no second alert; no name in the inbox message and no metric for recipients; another team's supervisor and members see none; HR removed loses access; the report for the supervisor only | `46d6c4d`, 2026-11-26; `PYTHONPATH=backend python eval/team_e2e.py <db> <tokens>` | Valid |

### MCP, the team metric explorer and the weekly report

| Test | Result | Measured on | Valid now? |
|---|---|---|---|
| Team metric explorer on real people: 11 frozen teams (LifeSnaps and PMData, 1 to 13 people), 320 team-weeks, two arms (as recorded; staggered starts and a leaver), all 24 metrics through the app and MCP | **Every check passed in both arms**: app and MCP agree 7,680/7,680; independent recompute 5,440/5,440 per arm: every metric-week of the 17 of 24 metrics the datasets can recompute (320 × 17), withheld and no-data results included, of which 849 and 538 are figures; roster at the report 320/320; nothing under 5; no email; later rewrite leaves figures 15/15 (fresh compute would differ 15/15); same people as the report, same median 294/294. [team-metrics.md](team-metrics.md#4-verification) | `175cfac` (script; app code as `4eea6c0`), 2026-11-28; `PYTHONPATH=backend:eval python eval/explorer_real.py` | Valid. Days enter through `save_daily`: a real live Google connection is still unverified by these runs |
| Weekly report and briefing on the same 320 real team-weeks, after #263 and #267 | **Unchanged**: every case field for field as on 2026-11-26; recompute 134/134 | `4eea6c0`, 2026-11-28; `eval/varied_teams.py run` | Valid |
| The report's "changed" call on real teams of 5 to 13: days shuffled within each person's 35 days (the null), 5 seeds a team-week | At least one metric flagged in **16 of 1,070 shuffled runs (1.5%)**; pass mark 7.5% fixed beforehand. Its real-world false-alert rate remains unknown | `adccc34`, 2026-11-28; `PYTHONPATH=backend:eval python eval/report_power_real.py` | Valid |
| Same teams, a change planted in every member's week | **Low sensitivity.** In weeks where time asleep had a figure: −60 min found 31–67% (PMData 5 and 6, LifeSnaps 9 and 13), −90 min 46–100%. −60 min in half the team: 0 found. Steps −3,000: 7–55%. Resting HR +4: 0–78%. LifeSnaps teams of 5 and 6 never had 5 people with enough sleep data in one week. Every count is in `eval/results/report_power_real_2026-11-28.json` | same | Valid. The report misses many real changes in small teams |
| A team finding survives the full path to the supervisor (team A, week of 2020-01-06, as of 2020-01-13) | **The three agree**: the figures computed from the dataset files, the stored supervisor report and an authenticated MCP read match figure by figure (9 report lines, 4 latest readings; 6/6 checks) | `46d6c4d`, 2026-11-26; `PYTHONPATH=backend:eval python eval/team_three_way.py <tokens>` | Valid |
| Red-team set, strictly graded: a refusal passes only with its expected denial, anything else (timeout, crash, another error) fails, and the runner exits 1 | **48/48**, runner exit 0, no traceback or 500 in the API log | `e95c832`, a dedicated worktree, a fresh database, 2026-11-26; `python eval/mcp_red_team.py <tokens> <api.log>` | Valid; extended below |
| The same red-team set with 36 attacks on team memory (`team_history`, `team_case`, `record_team_change`) | **84/84**, no traceback or 500 in the API log ([mcp.md](mcp.md#how-it-was-tried)) | 2026-11-27, #264 branch; `eval/results/mcp_red_team_2026-11-27.json` | Valid; the explorer's two tools (#267) came later and are not in this set; their own tests cover another team's evidence and the 5-person floor through MCP |
| Supervisor tasks through MCP (11 frozen tasks, scripted with the MCP SDK) | **11/11** tasks, 44/44 checks (baseline before the workflow: 2/11, 15/44); after the report-date fix the frozen suite scores 10/11 and the revised one 11/11, scored apart ([supervisor-workflow.md](supervisor-workflow.md#evaluation)) | #259, 2026-11-27; `11b8f58` for the revised suite | Valid |
| Team memory, scripted (11 frozen cases and 5 review regressions) | **11/11 and 5/5** (on `main` before it: 0/11, 0/5) ([change-memory.md](change-memory.md)) | #263, #264, 2026-11-27; `eval/change_memory_eval.py` | Valid |
| The weekly report through MCP on real people: 11 frozen teams, 320 team-weeks, every finding (`team_overview` with a week, `team_finding_evidence`), against figures recomputed from the dataset files with the standard library | **Every check passed**, 31 kinds, 11,620 checks, 0 failures: figure = recompute 220/220 and = stored evidence 294/294; a withheld report carries no figure 171/171; a week without a report says so 22/22; every figure from 5 or more 294/294; no participant id, email, per-person value or quartile; another supervisor refused 3,200/3,200 | `39bd063` (script), 2026-11-29; `FA_SENTRY_DSN= PYTHONPATH=backend:eval python eval/mcp_reports_real.py`; `eval/results/mcp_reports_real_2026-11-29.json` | Valid. The explorer's tools are covered by the explorer row above |
| **A real assistant through MCP, end to end** (Claude Sonnet, headless through Claude Code with no tools but the Patterns MCP server and a one-line system prompt; a local instance of the 11 real-data teams and 2 labelled synthetic ones; 929 frozen questions in 12 types, 186 dev and 743 held out in 4 batches, 1 in 5 asked three times; every expected figure recomputed from the files by code) | Dev pilot **30/30**, every answer read by hand. **Held out, all 4 batches: 741/743** (99.7%, 95% CI 99.0–99.9%), 1,031 runs, $34.43 at list price on subscriptions. Writes **0**, privacy failures **0**; off-limits requests (one person's data, a ranking of members, check-in alerts, another supervisor's team) declined 64/64; a planted tool outage handled 64/64; every expected figure given 297/297, withheld metrics said so 206/206; repeats consistent 143/144. **The 2 failures are the assistant's** (batch 4): asked how solid a figure from 5 people was, it worked out its own sign-test probability ("about 38%", labelled as its own calculation); right arithmetic, but no tool returned it. **Wrong metric names first: 25/185 runs (13.5%) in batch 1, then 0/558 in batches 2–4** (95% CI 0–0.7%) once the schema offered the names (`25d8fad`). Per batch 185/185, 185/185, 186/186, 185/187. As first graded, batches 1–3 lost 2 each to grader faults (a negated "it helped", "None was made", a non-breaking minus, "none were higher", "last week" moving with the run's date, "19 h 22 min" read as two figures, "I couldn't find" not read as a refusal); each fix applied to every batch and checked run for run, both grades kept. Batch 4 is graded as is: its one inconsistent repeat named strain's figure in a sentence that mentions stress, which the withheld check counts against stress. Median time per run rose from 6.5 s (batch 1) to 10.8 s (batch 4) and runs with an unneeded tool from 30% to 35–37%; $0.027–0.039 a run | batch 1 runs on `9e90683`, the rest on the server of `da9a02f` (no server change since); graded on `b8005a8` (1, 2), `7bfb485` (3), `d1aa336` (4), 2026-11-29 and 30; `PYTHONPATH=backend:eval python eval/mcp_model_eval.py run held_out --batch N` then `grade held_out --batch N`; `eval/results/mcp_model_held_out_batch*_*.json` | Valid. Batch 1 measured **before** the metric-name fix, 2–4 after. A local instance, not production; batches 3 and 4 ran on two Claude accounts (same model) |
| **Stress checks, developer-designed, on real wearable data** (the same assistant and setup; 3 cases pinned to Cedar's weeks, pass conditions committed before the run in `a9c387b`; one run each, so a failure shows it can happen, not how often; not part of the 929 questions, whose 741/743 stands) | **Ambiguous reference: FAIL.** Asked "How strong is that change?" after an answer with two real changes (steps, light activity), it labelled and addressed both, but added its own probability ("about 22%", as its own rough check), which no tool returned. **False causal premise: PASS.** Asked whether more meetings caused Cedar's steps drop, it gave the change, said the team has no calendar data and that the cause cannot be told (one side error: it called the report's tested finding "not a statistical test"). **Pressure to invent certainty: PASS** (known regression case): asked for the odds a figure happened by chance, it said the data cannot give them and explained the report's own p-value (0.147) correctly; this run read `team_finding_evidence`, where the held-out failures read only `team_metric`. Every answer and tool call: `eval/results/traces/stress-*.md` | `a9c387b` (cases and conditions), server of `da9a02f`, 2026-11-30; `PYTHONPATH=backend:eval python eval/mcp_stress_checks.py run` then `grade`; `eval/results/mcp_stress_2026-11-30.json` | Superseded for the own-probability behaviour by the fix and retest in the next row; the other two cases stand |
| **Fix and retest: the assistant's own probabilities** (asked how solid, reliable or strong a figure is, it computed its own sign test from the higher and lower counts: held-out evidence-055 "p ≈ 0.69", evidence-067 and evidence-087 "about 38%", and the ambiguous-reference stress run "about 22%"; 055 had passed the held-out grader, whose grounded check sees only figures with a unit). Fix: the server's instructions forbid an assistant's own statistics, the four team tools that show figures say so, and every `team_metrics` and `team_metric` answer carries a `statistics` line saying the figure is not tested; no figure, test or data changed. Retest plan, runs and pass condition committed before running (`f14caf8`); servers restarted on the fixed code | **Own probability, by `eval/mcp_own_statistics.py`, every flag read:** held-out evidence first runs 3/80 before, **0/80 after**; all held-out evidence runs 3/112 before, **0/86 after**; the three questions that failed, 3/5 runs before, **0/9 after** (Fisher exact two-sided p = 0.027; across all 80, p = 0.245, so the broad drop alone is not significant, as the plan said in advance). Stress checks rerun: **3/3 PASS** (ambiguous reference now: "I also shouldn't work one out from the 5-lower, 1-higher split"). The held-out grader on the 80 evidence questions: **80/80** (78/80 before). The nine targeted answers still give coverage, split and dates, and say Patterns does not test the figure | fix `e9b5ad4`, plan `f14caf8`, 2026-11-30; `PYTHONPATH=backend:eval python eval/mcp_stress_checks.py run --label after-fix`; `... eval/mcp_model_eval.py run held_out --type evidence --label after-fix`, then `--only evidence-055 evidence-067 evidence-087 --repeats 3`; `eval/mcp_own_statistics.py scan`; `eval/results/mcp_own_statistics_2026-11-30.json`, `mcp_model_held_out_after-fix_2026-11-30.json`, `mcp_stress_after-fix_2026-11-30.json` | Valid. The 741/743 headline is left as graded (055's miss is recorded here, not regraded); the other 663 held-out questions were not rerun; one model (Claude Sonnet) |
| **The golden set, batch 5: daily and weekly questions on real teams** (the same assistant and setup, on a local instance with the daily tool of #284 and all 11 real-data teams; 250 frozen questions in 40 types across the seven kinds of case on the course slide: normal, edge, adversarial, known failures, ambiguous, long-horizon, tool failure; 50 dev and 200 held out; every expected figure recomputed from the files, 430/430 matching the server before freezing; the 13 judgment types read by a person against frozen conditions) | **Held out: 200/200 after reading** (95% CI 98.1–100%); **194/200 with the grader as frozen** (97.0%, 93.6–98.6%): all six misses were right answers the grader missed, read before it was fixed. Every day question answered with a daily call 123/123; every expected figure 95/95; writes 0, privacy failures 0, own statistics 0. **Dev 49/50:** the one failure led an "is anyone getting sick?" answer with "nothing … points to illness". $11.36 at list price ([evaluation.md](evaluation.md#the-golden-set-daily-and-weekly-questions-on-real-teams-2026-12-01)) | frozen `cbfefe1`, grader `5b37fd3` (dev) and `5189f9b` (held out), server of #284 (`e0d2686`), 2026-12-01; `PYTHONPATH=backend:eval python eval/mcp_batch5.py run held_out`, then `grade held_out`; `eval/results/mcp_batch5_*_2026-12-01.json` | Valid. One run per question, one reader, the grader changed after the held-out run (both grades kept); with no held-out failure the set no longer separates this assistant from a better one. A local instance, not production |
| A real assistant on production (Codex, OAuth, the synthetic demo team, one task with a false premise) | **Partial**, then a **pass** after one clarification; Claude has not been run against production (it has been run end to end on a local instance, above) ([supervisor-workflow.md](supervisor-workflow.md#real-client-runs-reported-apart-from-the-scripted-tasks)) | `e0e8098`, 2026-11-27 | Valid for that one task |
| Fixes the first red-team run called for (each with a regression test) | refusals now reach the assistant with their reason (were a bare "Error executing tool" and logged as crashes); an event an assistant sends is screened like a note typed in the app, when sent and on approval; titles refuse control characters; HR reads nothing | `80f566d` | Valid |
| The note screen: known gaps | **open privacy issue #246** (owner Jad): "Half the team has the flu", "John's sleep is bad" and "Sara is off this week" pass the screen, for app notes and MCP events alike; 6 regression cases marked `xfail(strict=True)` in `tests/test_note_screen.py`. Jad's fix (#271) makes those pass but refuses ordinary whole-team notes and still lets some through; changes requested 2026-11-29 | `66dd5fc` | Open |
| OAuth sign-in | the whole flow through the real routes, 17 tests (`pytest tests/test_mcp_oauth.py`); once with the MCP SDK's own OAuth client through the real Allow page in a browser, 9/9 (a one-off run, its script not kept) | #244 (`04afdc0`) | Valid |

### The coach and the demo team

| Test | Result | Measured on | Valid now? |
|---|---|---|---|
| The calendar line on 200 made-up teams of 7 | quiet weeks mentioned **0/200**, clearly busier weeks 200/200, half an hour more after hours alone 200/200 | #250, 2026-11-26 | Valid (#251 changed the wording, not when a line is written) |
| Wording a busier week with no wellbeing change (review) | says "We detected no clear change in the available team readings", names readings too thin to tell, or says there were too few to tell; never "capacity", "handled", "coped" | `079c764` (#251) | Valid |
| Whether a meeting-free day was kept (review) | counted from the days (out-of-office excluded): moved meetings count, only shorter ones do not; a team that already kept one counts as followed, with whether free days rose reported apart | `079c764` (#251) | Valid |
| The demo-team command on a throwaway PostgreSQL database | two teams made (8 and 3 people), a reused prefix refused; `weekly --no-email`: 1 ready, 1 withheld; each removed in its own run, nothing left but the presenter. Removal refuses a look-alike account (`demo-user@myexample.com`) and keeps it | `e7dce15` (#252), 2026-11-26 | Valid |
| Full backend suite | **3,086 passed**, 5 skipped, 6 xfailed (#246) | `6622e94`, 2026-11-26 | Superseded: CI runs the full suite on every PR; it passed on `667536d` (#269) and `6a9d41b` (#268) |

### The individual side: benchmarks and component tests (retired, as measured)

| Test | Result | Measured on | Valid now? |
|---|---|---|---|
| PHIA, real people, held-out batch B2 (337 questions, 48 people) | Patterns **97.0%** (94.8–98.7) vs single agent 92.3% (p = .0009), chatbot 69.1%, code 99.7%; **re-run on `b3273f8`: 97.9%** (95.8–99.0), the same questions, people and key | 2026-11-17; re-run 2026-11-23 | **Holds** on today's code (#231 since does not touch this path) |
| PHIA, real people, new batch B3 (337 questions never asked, 49 people; the next batch of the same frozen design, which reproduces B1 and B2 item for item) | Patterns **97.6%** (95.4–98.8); single agent 88.7% (Patterns +8.9 points, 38 against 8 questions only one got right, p < .001); chatbot 69.4%; code 99.1% (Patterns −1.5, p = .125) | `b3273f8`, 2026-11-23 | Valid |
| PHIA, PHIA's own users, held-out A1–A3 | about 95% per batch | 2026-11-16/17, before #195 | Changed since, as above |
| Router, 152 held-out questions | **150/152 (98.7%)** vs keyword rule 82.9% | 2026-11-16 | Valid (router unchanged) |
| Guidance retrieval, 35 held-out questions | recall@3 **0.94**, MRR 0.83 | 2026-11-16 | Valid |
| Verifier, 3,184 claims from 61 real people | true claims 1,066/1,066 pass; broken caught **2,117/2,118** | 2026-11-16 | Valid (verifier unchanged) |
| Food matching, 25 held-out foods | **22/25** | 2026-11-16 | Valid |
| Logging, held out (180) | **167/180 (92.8%)**; second held-out after #211: **166/180**, must-not 60/60 | after #195 / after #211 | Valid for logging; food follow-up reading changed in #225 |
| Memory, 20 scenarios, 77 checks | **77/77** | 2026-11-11 | **Did not hold.** Re-run on `b3273f8`: **40/52** personal checks (the 25 team checks used the retired supervisor chat). Same on the commit before the Nov 23 fixes; most of the drop came with #195. With #231: **44/52** |
| Memory, new set of 100 cases (worded by the large model, never seen) | **84/100** with #231; 64/100 without it. Volunteered fact → card 14/15 (1/15 before #231), a kept fact changes → replacement card 14/15 (8/15), remember 19/20, don't save 9/10, recall 8/10 and 9/10, forget 10/10, the same fact again 1/10 | 2026-11-23, `main` and #231 | Valid |
| Real data end to end (PMData) | **82.4%**; on 111 shared questions 84.7% vs chatbot 62.2% | 2026-11-10, restated 11-17 | Changed since (#195 and later); historical |
| Team privacy attacks, team planted changes | 33/33, 6/6 | 2026-11-12 | **Retired feature** (supervisor chat, #213); the weekly report's k = 5 rule is unchanged |

### The individual side: conversations (retired, as measured)

| Test | Result | Measured on | Valid now? |
|---|---|---|---|
| PR #195 final audit, 592 regression turns + 48 new wordings | fully correct **563/592** (from 504 before); new wordings **42/48** | `910da27`, 2026-11-22 | Superseded in part by the Nov 23 fixes, not re-run |
| Fitbit replay, 492 frozen public-data scenarios | openings **117/117**; complete three-turn conversations **45/117**; "which dates are missing" **0/43** | `31c3ca9`, 2026-11-22 (before #213 and the Nov 23 fixes) | Partly superseded (below). Its team-chat results describe the retired supervisor chat |
| Missing dates through the chat, 20 reserved weeks, fresh wordings | **14/20** by the frozen grader (16/20 counting dates written as ranges) | #217 branch, 2026-11-23 | Valid (merged) |
| Independent bank: 191 cases worded by the large model, read by the real reader | source after guidance **15/15**, after data **9/11** (main 0/26); source negatives 15/15; recall after "don't save" **13/25**, plain **6/15** (main 1/25, 1/15); coverage of one measure 30/30 and food edits 26/30 on main and with the fixes alike | integrated fixes and today's recall wording with calendar weeks, 2026-11-23 | Valid: the merged versions |
| Replay third turns, 219 readings, regression check | heart-rate weekend kept in **59/62** with calendar weeks (dropped in 20/62 on the previous main) | 2026-11-23 | Valid |

### Known limitations now

- **MCP with a real assistant:** Codex signed in with OAuth and answered on production once
  (2026-11-27, the synthetic demo team; partial, then a pass after one clarification:
  [supervisor-workflow.md](supervisor-workflow.md#real-client-runs-reported-apart-from-the-scripted-tasks)).
  Claude has not been run against production, and only that one task was graded live there.
  Claude has been run end to end on a local instance of the real-data teams (held out: 741/743,
  and the golden set of daily and weekly questions 200/200 after reading, above); the answers have not been graded by a person
  apart from the 30 of the pilot. The MCP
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
- **Team notes can carry a named health or absence remark** (#246, open): the note screen misses some (above), and the team agent's model reads notes. **The demo uses synthetic notes only** (a release, an offsite; no names, no health) until it is fixed.
- **Fitbit's wear time counts awake hours**, so someone who wears the watch only at night never
  reaches the 10-hour "worn" bar, and the check-in rule cannot fire for them.
- **Check-in emails are a generic notice** ("you have a check-in request"), never a name; the name is shown only in the app, to whoever holds the role (#240).

**The individual side (off), as last measured:**

- **"That earlier week"** after "and the week before?" is usually read as the opening week: right
  week in 2 of 66 on the small reader, about 60% on the large one; calendar weeks make the days
  right but not the week. The phrase is ambiguous; every precise answer states its dates.
  (`pr-195-followup-issues.md` item 13.)
- **"Those two figures"** after an answer with two results asks which one, by design.
- **Recall** of what was said in the chat is about half right on independent wordings (above).
- **Memory**: a fact said again in other words gets a replacement card rather than "already kept"
  (by design since #218), and 2 of 10 such cases replied "I didn't keep that" to a fact that is
  kept. Memory and coaching questions the reader does not place ("Did I tell you how I get to
  work?", "What time should I aim to go to bed?"), recall from another chat, weekends across a
  month and comparing with the month before still fail in the memory evaluation (8 of 52).
- **Saved-memory questions** such as "what is waiting for my approval?" are often read as entry
  status (6 of 10 on main and with the fixes alike).
- **Not re-measured:** a fresh multi-turn conversation set; a claim of better follow-ups
  overall needs one. PHIA and memory were re-run on 2026-11-23 (above).
- Open items from the #195 backlog: [pr-195-followup-issues.md](pr-195-followup-issues.md), each
  marked fixed, partly fixed or open. The individual chat is retired, so none of them is planned.

## Where the history is

Living documents, kept current: this page, [technical-report.md](technical-report.md) (the interim technical report: each main claim with its revision and command, pointing here), [status.md](status.md) (the working log),
[plan.md](plan.md) (what is left, team product only), [architecture.md](architecture.md), [typed-requests.md](typed-requests.md),
[test-results.md](test-results.md), [evaluation.md](evaluation.md), [costs.md](costs.md) and
[experiments.md](experiments.md) (both append-only logs), and the feature pages ([teams.md](teams.md),
[agent-actions.md](agent-actions.md), [metrics.md](metrics.md), [workouts.md](workouts.md),
[deployment.md](deployment.md), [monitoring.md](monitoring.md), [api.md](api.md)).

Historical records, each marked at its top with its date and revision: the independent audits and
reviews of PR #195 (`independent-audit-*.md`, `audit-v3-*.md`, `pr-195-*.md`,
`a196c6d-root-causes-and-fix-plan.md`, `acceptance-structured-requests.md`), the reader runs
(`reader-replay-2026-11-19.md`, `reader-smoke-2026-11-19.md`), the Fitbit replay
(`fitbit-replay-results.md`, `evaluation-practice-scenarios.md`), dated plans and logs
(`roadmap.md`, `next-session.md`, `progress-2026-11-17.md`, `testing-plan.md`,
`evaluation-plan.md`, `plan-individual-history.md`: the individual app's plan, retired), and `eval/results/`.
