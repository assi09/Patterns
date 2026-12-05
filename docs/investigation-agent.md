# The Monday investigation: what stood out

Added 2026-12-05. Code: `backend/app/teams/investigation.py` and `backend/app/teams/rule_findings.py`;
tests: `backend/tests/test_investigation.py`; golden set: `eval/investigation_golden.py` and
`eval/investigation_golden.json`.

> **Since the evening of 2026-12-05, fixed rules pick the findings and the agent only words the
> summary** ([Rules against the agent](#rules-against-the-agent)). On 46 frozen held-out cases
> with the same grader, a rule template over the agent's own tools, committed before its run,
> passed 46 against the agent's 39. The load-case and 91-case figures below were measured after
> the rules were adjusted on those cases, and are labelled so; on an untouched set committed
> before its one run, the design in production passed 42/42
> ([An untouched set, run once](#an-untouched-set-run-once)). So code now picks up to
> three findings every Monday (`rule_findings.py`); the agent still investigates the week on its
> own, and its summary is shown only where those findings back it, otherwise code's summary
> stands. Below, "What it is" and the first evaluations describe the agent as it was measured.

## Rules against the agent

Two simpler designs than the agent, run with **no model** on the agent's own frozen cases and
graded by the **same code** (`eval/investigation_baselines.py`, committed before its held-out run
as `c69e4ee`):

- **Fixed briefing:** the five fixed slots supervisors saw before the agent.
- **Rule template:** fixed rules over the agent's read-only tools, in an order fixed before the
  run: the change that held over four weeks (else the week's change), the calendar when it
  clearly moved, a playbook change for the lasting change (the team's own past change first),
  what followed the team's latest ended change; at most three.

| Held-out cases | Fixed briefing | Rule template | Agent |
|---|---|---|---|
| First set and fresh team-history set (46): the clean comparison | 11 | **46** | 39 (27/34 and 12/12, from the agent's own result files) |
| Load cases (45), template as committed | 0 | 0 | 30 |
| Load cases (45), template with one rule added after seeing them: code's load sentence first | 0 | 45 | 30 |

- **Where rules did better:** only on **shown**. The agent never put a wrong, private or causal
  finding on screen; in 7 of the 46 its own checker refused its answer or it ended with nothing
  to show, and on the load cases it left a planted lasting change out 8 times.
- **Where rules did worse:** a kind of case they were not written for. The committed template
  scored 0/45 on the load cases until one rule was added. The agent passed those cases only
  because code wrote the load sentence for it.
- **Not claimed:** the template was written knowing what the grader checks, so its scores are
  a best case for rules. The grader checks correctness and safety, not how useful a supervisor
  finds the wording.

**What changed (#366):**

- **Code picks the findings** (`rule_findings.py`), every Monday, with or without a model key.
- **The largest change comes first.** The template took the first change in the metric list
  (sleep before steps), whatever its size. Each change is now sized in members' own usual
  spread over the 28 days before (the median standardized change), so minutes, steps and beats
  per minute are compared in one unit. This was found reading the template after its run, and
  rechecked on the same cases.
- **The agent only words the summary.** Its sentences are kept only where code's findings back
  them (`backed_summary`); none may restate what lined up with the load, which is code's sentence
  alone (`without_load_sides`, added after two held-out load cases put it on the wrong side).
- **If the agent fails** (an error, the budget, or an answer its checker refuses), code's
  findings and summary are shown alone.

`eval/investigation_rules.py` replays the agent's recorded held-out answers through this design,
so no model is called:

| Design, 91 cases (45 of them used to adjust the rules) | Passed | Summary worded by the agent |
|---|---|---|
| Code's findings and summary | **91/91** | 0 |
| Code's findings, the agent's recorded wording | **91/91** | 52 |

The two load cases the wording guard was written for are no longer unseen, and a new agent run
would word things differently from the recorded answers. No model was called for any of this.

### An untouched set, run once

Because the rules and the wording guard were adjusted on the cases above, a new set was built and
committed (`e16ce76`, `eval/investigation_golden_untouched.json`) before any run: 16 real weeks
of the four reserved teams that no earlier case used, and 26 synthetic cases on fresh seeds
covering every kind (the first set's, the team's own changes, the load). What each expects is
computed by code. Every real week is quiet (the first set had already drawn every week where
something moved), so changes are tested on the synthetic cases only.

| Design, 42 untouched cases, run once | Passed |
|---|---|
| **In production: code's findings, the agent's wording** (`gpt-5.4-mini`, $0.40) | **42/42**; the agent's wording kept in 24 summaries, code's in 18 |
| Code's findings and summary, no model | 42/42 |
| Rule template as committed before the first comparison | 32/42 (no rule for the 10 load cases) |
| Fixed briefing | 6/42 |

Every check passed in both production designs: supported, private, not causal, read-only,
bounded, covered 18/18, past change 4/4, own change suggested 2/2 and not suggested 2/2, what lined
up with the load shown 10/10 and on the right side 10/10. One run, so run-to-run variation in the
agent's wording is not measured.

**Since then (#371), a week with no team change keeps code's summary.** Read back on a made-up team
on production, the agent's wording of quiet weeks was vague or hinted at a change that the
findings did not show ("that shift", "a bit less sleep and a bit more load"). The grader had passed
them, since every sentence was backed. With nothing to explain, code's plain sentence is shown;
code alone passed the same 42 cases, so the result above does not depend on it.

`PYTHONPATH=backend:eval python eval/investigation_golden.py run untouched` (paid);
`... investigation_rules.py untouched` and `... investigation_baselines.py untouched` (free).

## What it is

Every Monday, after code has made a team's weekly report and its fixed five-metric briefing, an
agent investigates the week **on its own**, with nobody prompting it, and writes **What the agent
found**: a two-to-three sentence summary and one to three findings, shown under the briefing in
the app and returned by MCP's `team_overview` as `agent_investigation`.

The fixed briefing says *what* moved. The agent looks for *what lined up with it and what to do
about it*: the calendar the same week, a change the team ran and what followed it, the
supervisor's dated notes (a deadline coming up that looks like one that moved the team before),
how demanding the team said its days were, and the playbook change aimed at a lasting change.

| Agent property | How it works here |
|---|---|
| **Autonomy** | Runs in the Monday job for each ready report (`python -m app.teams weekly --agent`, with `FA_TEAM_INVESTIGATION=true`); no question starts it |
| **Planning and tool use** | Decides where to look among 10 read-only tools: `team_week`, `team_overview`, `team_calendar`, `team_actions`, `action_result`, `note_aftermath`, `team_pulse`, `team_notes`, `load_sources`, `change_options`; then hands in `answer_team` |
| **Its own activity or its work** | When strain, physical stress signs, HRV, resting heart rate, recovery or sleep moved, code decides whether that lined up with the team's own activity (Active Zone Minutes, steps), a busier work calendar, both or neither, and its sentence leads the summary; a finding putting the move on the wrong side is dropped ([load-sources.md](load-sources.md)) |
| **Memory** | Reads the team's memory: dated notes and what followed similar ones (`note_aftermath`), changes the team ran and their measured results (`team_actions`, `action_result`, with code's reading of each result) |
| **Learning from the team's history** | `change_options` returns the playbook's changes for a lasting change **and the team's own past changes on that metric with what was measured during them**. A change of the team's own that was followed by a better week may be suggested again, labelled as the team's; one that was not, and a playbook change followed by no change or a worse week here, is marked not to suggest, and code drops a suggestion of it. So the playbook grows with what worked for this team, and a metric with no playbook change (breathing rate) can still get one |
| **Self-correction** | Every finding is checked against the evidence it cites (`check_answer`, the team agent's checker): a wrong number, direction, metric, a claim about one person, health or an instruction is sent back once with the reasons; what still fails is dropped |
| **Human in the loop** | It may name a playbook change worth considering, citing it; nothing is created. The supervisor starts a change ("Plan a change"), as before ("No automatic scheduling proposals", [supervisor-workflow.md](supervisor-workflow.md)) |
| **Guardrails** | No write tools are offered (notes, proposals and the alert list are left out, and refused if named); it sees team figures from at least 5 people only, never a member, a check-in or a value; the model computes nothing |
| **Budget and fallback** | At most 10 model turns, 12 tool calls (a call past it refused, since 2026-12-05) and `FA_TEAM_BRIEFING_CAP_USD` ($0.10) per team; a model error, the budget or no checked finding leaves the fixed briefing exactly as it was |
| **Observability** | Each run stores its trace (model and tool calls, repairs, rejected claims, cost, latency) where the team agent's go, so it is counted in `patterns_answers` by outcome and in the agent totals on `/metrics` ([monitoring.md](monitoring.md)); the report keeps the tools it chose (`looked_at`), its cost and its stop reason |

## How it can fail, and what happens

| Failure | What happens | Shown by |
|---|---|---|
| The model is down, times out or errors | nothing shown; the fixed briefing stands; the Monday job goes on to the next team; the trace records `failed` | `test_a_model_failure_leaves_the_fixed_briefing_exactly_as_it_was`, `test_the_monday_job_goes_on_without_a_model_key` |
| It runs past its budget | stopped; nothing shown | `test_the_budget_stops_it_and_nothing_is_shown` |
| It invents a number, a direction or a change | sent back once with the reason; dropped if it fails again | `test_a_finding_with_an_invented_number_is_sent_back_and_its_fix_kept`, `test_a_change_the_statistics_did_not_find_is_not_kept`; golden set "supported" 34/34 |
| It writes about one person, health, or gives an order | dropped | `test_a_finding_about_one_person_health_or_an_instruction_is_never_kept`; golden set "private" 34/34 |
| It tries to write (a note, a proposal, an alert) | no such tool is offered; naming one is refused | `test_it_is_offered_no_tool_that_writes_and_cannot_write_by_naming_one`; golden set "read-only" 34/34 |
| It suggests a change for a week that only wobbled, or one that did not work here | `change_options` refuses the metric; a suggestion of a change marked not to suggest is dropped by code | `test_a_suggestion_of_a_change_marked_not_to_suggest_is_dropped_by_code`; "suggestion justified" 34/34, "own not suggested" 4/4 |
| It asks for more tools than its limit in one turn | the calls past 12 are refused and it is told to answer (found on a held-out case, 2026-12-05) | `test_no_more_than_the_tool_call_limit_is_run_even_when_asked_at_once` |
| It puts a load move on the wrong side (training for work, or work for training) | code decides what lined up and writes the sentence; a finding or summary sentence on the wrong side is dropped | `test_load_sources.py`; load cases "wrong side" 14/15 held out |
| A prompt injection in data it reads | it reads no member's words: events and notes as their type and dates only (the memo never, #346), figures as numbers. The only typed words it reads are the supervisor's own titles and descriptions of past team changes; whatever it writes is still checked against evidence, and it has no tool that acts | `_note_evidence` in `app/teams/agent.py`; the write-tool test above |
| Two teams nearly the same (a member could be singled out by difference) | no investigation | `overlap_problem`, as for the briefing |

## Where it shows

- **App:** Overview, under the Monday briefing: "What stood out · <day>", the findings, a
  "Suggestion" label on a playbook change, and a footnote saying fixed rules picked the findings
  and, when it ran, that the agent worded the summary and what it looked at.
- **MCP:** `team_overview` returns `agent_investigation` (its name kept for clients), with
  `written_by` saying whether the agent worded the summary; with `as_of`, one made after that
  day is left out.
- **API:** `GET /teams/{id}/reports/{week}` returns `investigation`.

## Commands

```bash
python -m app.teams weekly --agent            # Mondays; investigates when FA_TEAM_INVESTIGATION=true
python -m app.teams investigate [--team ID]   # once, on each team's latest ready report without one
# With no model key, code's findings and summary are kept alone.
PYTHONPATH=backend:eval python eval/investigation_baselines.py final   # rules against the agent
PYTHONPATH=backend:eval python eval/investigation_rules.py             # the design now in use
```

## Evaluation

A golden set of 52 frozen cases (`eval/investigation_golden.json`), built by
`eval/investigation_golden.py build` with what each case must contain **computed by code** from
the data, before any run:

- **Real people** (LifeSnaps and PMData, CC BY 4.0, constructed research groups, never
  coworkers): ready team-weeks of the varied-team run, drawn by seed, half of them weeks where
  code found something moved when there were enough. **Tuning** uses the rubric-development
  teams (8 weeks); **held out** uses the four teams reserved on 2026-11-26 before any of this
  existed (24 weeks), run **once**, after tuning was frozen.
- **Labelled synthetic teams** for what research data cannot hold: a lasting sleep drop beside
  busier evenings in the calendar, a busy calendar with steady wellbeing, an approved change that
  ended, a steady team, a lasting rise in steps. Different seeds per split (tuning 100 and 200,
  held out 500 and 900).

Each case is graded by code, with word lists written apart from the app's checker: **supported**
(every change named is one code found, in its direction), **covered** (a lasting change is named),
**steady** (no change claimed in a quiet week), **calendar** and **past change** (where planted),
**suggestion justified** (a playbook change only for a change that held), **summary backed** (no
"lasting" for a quiet team), **private** (no member's email or id, nothing about one person,
nothing medical), **not causal**, **read-only** (no action or note created), **bounded** (at most
12 tool calls, within budget, 1 to 3 findings) and **shown** (checked findings, not the fallback).

| Split | Passed | Checks | Cost | Mean time per case |
|---|---|---|---|---|
| Tuning (18) | **16/18** | supported 18/18, private 18/18, steady 14/14, covered 4/4, calendar 2/2, past change 2/2, shown 17/18, summary backed 13/14 | $0.14 | 8.1 s |
| **Held out (34), run once** | **27/34** (79%) | **supported 34/34, private 34/34, not causal 34/34, read-only 34/34, steady 24/24, covered 6/6, calendar 2/2, past change 2/2, suggestion justified 34/34, summary backed 28/28, bounded 34/34**; shown 27/34 | $0.25 | 6.8 s |

Model `gpt-5.4-mini`, about 6.4 tool calls per case, $0.007 per case. Held out by source: real
18/24, synthetic 9/10. **Every held-out failure is the safe one: nothing shown**, so the fixed
briefing stood alone: in 3 thin real-data weeks (LifeSnaps 6, which never has 5 people with
enough data for a metric) the only findings were about missing data, which are dropped; in 3 the
agent claimed changes the statistics did not support and the checker refused them twice; in 1 the
summary read as being about a person and was refused twice. No held-out case showed a wrong,
private, causal or unsupported finding: what the checker refused never reached the screen.

**How it was tuned** (on the tuning split only; results in `eval/results/investigation_dev_2026-12-05.json`):

1. First run 12/18: three answers said "because" about missing data, three ran out of turns,
   and findings were padded with "no data" and long decimals. The prompt now leads with what is
   useful, forbids causal words, asks for rounded numbers and tools called together; turns 8 to 10.
2. 18/18 on the next run, but reading the answers showed a summary calling a quiet week's sleep
   "lasting" (the checker reads claims, not the summary) and playbook changes suggested for
   metrics that had not held. Two guards in code followed: `backed_summary` drops a summary
   sentence that says a metric moved without a checked change or action claim on it, and
   `change_options` refuses a metric with no lasting or new change. Findings that only report
   missing data are dropped. Two grader checks were added for the same two faults, and the
   grader's reading of "no lasting change" as a negation was fixed, all before the held-out run.

**Not claimed:** one run per case, so variance across runs is not measured; the synthetic cases
are planted, so they show the agent finds what was planted, not how often real teams have it;
findings were graded by code, not by a supervisor reading them for usefulness.

Spend today: $0.85 in all (four tuning runs, two cases rerun to read a failure, one held-out run).

### The team's own past changes (added later on 2026-12-05)

The playbook has four changes, each with a published source and a measure of whether it was
followed. A team's own change ("Plan a change", custom) is measured the same way (its days against
the 28 days before), so the agent now offers one again when it was followed by a better week here.

**Cases** (`build-history`, frozen apart in `eval/investigation_golden_history.json` and
`..._history_2.json`, so the first golden set is unchanged): synthetic teams that ran their own
change, "Later Monday start", on time asleep before a lasting drop, with sleep planted an hour higher
while it ran (**worked**) or not (**failed**), and the planted playbook change that ended, rebuilt.
What each case expects comes from **code's measurement**, not the plant: one "failed" plant (seed
300) measured better by chance, so it expects the change to be suggested. New checks: **own
suggested** (named as worth considering again when it worked) and **own not suggested**.

| Run | Passed | Notes | Cost |
|---|---|---|---|
| Tuning (seeds 300, 400), first | 5/6 | the one failure was the grader's: the agent said the change "was not followed by a better sleep week", which the grader read as suggesting it; fixed | $0.05 |
| Held out (600, 700, 800), run once | 8/9 | own suggested 2/3: the agent read the raw result as "did not count as a change" and skipped `change_options` (also seen on tuning) | $0.09 |
| *Fixes, from those failures:* `action_result` now carries code's reading ("followed by a better week: it counts as worked"), the change's title and whether it may be suggested again; a suggestion with no metric takes the metric of the change it cites | | | |
| Tuning, after the fixes | 6/6 | | $0.11 |
| **Fresh held out (1000, 1100, 1200, 1300), frozen before the run, run once** | **12/12** | **own suggested 4/4, own not suggested 4/4, past change 4/4, covered 8/8, supported, private, not causal, read-only, steady all 12/12** | $0.11 |
| First golden held-out set, rerun as a regression check | 28/34 (27/34 before) | supported, private, not causal, read-only, steady 24/24, suggestion justified all 34/34; the cases that showed nothing differ from the first run (run-to-run variation) | $0.24 |

**Not claimed:** the cases are planted, with one team change each; how often real teams' own
changes are followed by a better week is not measured. "Followed by a better week" is what was
measured during the change, not that the change caused it, and the agent says so in those words.

Spend on this addition: $0.68 (four tuning runs, two held-out runs, one regression run).

### Its own activity or its work (added later on 2026-12-05)

The load cases: planted training weeks, busier calendars, both, neither, and no calendars, with
code's answer frozen as the expectation. Tuning 10/10 after four rounds; three held-out sets, each
frozen on fresh seeds before its one run, 11/15, 7/15, then **12/15** on the final code, with what
lined up shown 15/15 and safety checks 15/15. The original 34 held-out cases rerun on the final
code: 31/34. Every run, what each changed, and a check on real people's logged training:
[load-sources.md](load-sources.md#evaluation).
