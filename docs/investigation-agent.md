# The Monday investigation agent

Added 2026-12-05. Code: `backend/app/teams/investigation.py`; tests: `backend/tests/test_investigation.py`;
golden set: `eval/investigation_golden.py` and `eval/investigation_golden.json`.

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
| **Planning and tool use** | Decides where to look among 9 read-only tools: `team_week`, `team_overview`, `team_calendar`, `team_actions`, `action_result`, `note_aftermath`, `team_pulse`, `team_notes`, `change_options`; then hands in `answer_team` |
| **Memory** | Reads the team's memory: dated notes and what followed similar ones (`note_aftermath`), changes the team ran and their measured results (`team_actions`, `action_result`) |
| **Self-correction** | Every finding is checked against the evidence it cites (`check_answer`, the team agent's checker): a wrong number, direction, metric, a claim about one person, health or an instruction is sent back once with the reasons; what still fails is dropped |
| **Human in the loop** | It may name a playbook change worth considering, citing it; nothing is created. The supervisor starts a change ("Plan a change"), as before ("No automatic scheduling proposals", [supervisor-workflow.md](supervisor-workflow.md)) |
| **Guardrails** | No write tools are offered (notes, proposals and the alert list are left out, and refused if named); it sees team figures from at least 5 people only, never a member, a check-in or a value; the model computes nothing |
| **Budget and fallback** | At most 8 model turns, 12 tool calls and `FA_TEAM_BRIEFING_CAP_USD` ($0.10) per team; a model error, the budget or no checked finding leaves the fixed briefing exactly as it was |
| **Observability** | Each run stores its trace (model and tool calls, repairs, rejected claims, cost, latency) where the team agent's go, so AgentOps metrics and the Grafana "team agent" view count it; the report keeps the tools it chose (`looked_at`) |

## Where it shows

- **App:** Overview, under the Monday briefing: "What the agent found · <day>", the findings, a
  "Suggestion" label on a playbook change, and a footnote naming what it looked at.
- **MCP:** `team_overview` returns `agent_investigation` (null when nothing checked out), labelled
  as the agent's; with `as_of`, an investigation made after that day is left out.
- **API:** `GET /teams/{id}/reports/{week}` returns `investigation`.

## Commands

```bash
python -m app.teams weekly --agent            # Mondays; investigates when FA_TEAM_INVESTIGATION=true
python -m app.teams investigate [--team ID]   # once, on each team's latest ready report without one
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
