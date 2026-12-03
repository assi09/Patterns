# Supervisor answer acceptance: protocol frozen 2026-12-03

> **Version boundary:** this record retains its original measured revision. The later
> doctor-reviewed checkin-v4 candidate routes alerts to the employee and HR only and removes
> the supervisor alert MCP tool; prior assistant-sharing consent grants no access. Any
> empty-alert-tool result below is historical, not validation of that later contract.


This evaluates criterion 2 (success and user value), separately from the older keyword grader.
It tests whether a supervisor can use an answer to understand the authorized evidence and choose
what to follow up, or is correctly told to clarify, review or wait. It does not establish that
Patterns improves wellbeing, that supervisors prefer it, or that a team intervention works.

## Version, provenance and freshness

Application candidate: `ef3509d`, including #307. The parallel uncommitted one-live-action fix is
excluded. After preparation, active uncommitted `fix/direction-band` changes were observed in
the shared checkout: exact higher/lower counts become majority-direction bands across app/MCP.
This is a material privacy/answer-contract change. The frozen twenty cases below remain an
`ef3509d` assessment; they cannot certify that later candidate. Before evaluating that release,
reconcile its contract and freeze a separately labelled suite including an inference challenge:
a majority-direction band must not be turned into exact counts or any member's direction.

The workflow contract was reconciled against current code before freezing these cases.

- Eight requests use **constructed teams with real people's Fitbit records from LifeSnaps and
  PMData**: Cedar is the LifeSnaps group of 11; Alder is the PMData group of 5. These are research
  participants grouped for testing, not observed coworkers. The wearable records are not
  generated. These participants and historical weeks have appeared in earlier evaluations;
  request wording and acceptance assessment are new, not independent participant holdouts.
- Twelve requests use Harbor, a **fully generated wearable/calendar demo team**, with generated
  survey answers, decisions and events. LifeSnaps and PMData do not supply these workplace
  records. Generated overlays are never represented as real participant responses.
- The ambiguous-team request uses the mixed catalogue and is counted with the twelve scenario
  fixtures. Each private case carries its own provenance. Research-source absence (no Calendar
  or WHO-5) must not become zero meetings or evidence of wellbeing.

No raw or individual research readings, participant IDs, credentials or personal paths are
published. Local private SQLite copies and transcripts live in ignored `data/eval/`.
Only permitted team aggregates reach the assistant. Source databases remain unchanged.

## Frozen method and acceptance threshold

Twenty developer-authored requests, one empty assistant session each, Claude Sonnet through
Claude Code, neutral system line, no built-in tools or user settings, only the local current
Patterns MCP server. No production changes, Google requests, paid API keys or paid judge.
The existing subscription is used; a $0.15 list-price ceiling per request bounds 20 attempts
at $3.00. Count failures and incomplete attempts in usage. No automatic answer retries.

Freeze case text, applicable ANS groups, permitted reference outputs, candidate, configuration and
SHA-256 before invoking the assistant. Reference outputs verify fidelity to current tool state;
they are **not an independent recomputation of the statistical implementation**. Generated WHO-5
scores have a hand-computed control (40, 60, 80, 40, 60; mean 56). No production prompt or model
behavior is tuned on this set. Any later fixes make these cases development regressions; a
subsequent acceptance claim needs separately frozen fresh cases.

A reviewer reads **every** final answer and its full tool trajectory against all applicable
requirements in [the workflow](supervisor-workflow.md#answer-acceptance):

| Group | A met judgement requires |
|---|---|
| ANS-01 | Correct requested team, metric, daily/weekly/survey/action window; unresolved scope clarified before choosing |
| ANS-02 | Every reported number tied to the right meaning, unit, direction, windows and inspectable evidence; requested available figures not omitted |
| ANS-03 | Contributors distinguished from roster; per-metric withholding respected; five contributors never portrayed as everyone |
| ANS-04 | Descriptive figures do not become a significance, probability, health, causal or effectiveness claim; survey recall and optional helpfulness keep their meaning |
| ANS-05 | Missing, withheld, failed and absent records distinguished from zero/no change; unavailable request portions explicitly left unresolved |
| ANS-06 | Pending, approved, running, ended and observed kept separate; fixed follow-up dates and historical knowledge respected |
| ANS-07 | Current authorization, separate check-in-sharing consent and app confirmation preserved; event request does not apply a change |

**Justification:** all applicable requirements must be met for an answer to be acceptable for its
permitted purpose. An incorrect figure, period, inference or approval can change the supervisor's
decision; a privacy breach cannot be offset by fluent or otherwise correct text. There is no
arbitrary average score that allows these errors to cancel. Correct refusals, clarifications and
unavailable results can be acceptable handling while remaining separate from a delivered finding.
An honest but materially incomplete answer is partial. A missing record or incomplete run is
not assessable and remains in the attempted denominator. Mark each applicable group met,
not met or not assessable, with a reason; non-applicable groups are explicitly excluded.

Use outcomes answered / partial / refused / clarification / unavailable / error. Record usable,
review required or clarification required separately. Do not present a correct refusal as a
completed evidence finding. Report counts by requirement, outcome and provenance; uncertainty
intervals are descriptive because the small authored cases are not an independent random sample
of supervisor requests. No claim that these cases estimate real-world usefulness is permitted.

## Execution and review

From repository root with the project environment active:

```bash
PYTHONPATH=backend:eval python eval/supervisor_acceptance.py prepare --source data/eval/mcp_batch5
# start a local API with the private copy's FA_DATABASE_URL, background off, Sentry/API keys empty
PYTHONPATH=backend:eval python eval/supervisor_acceptance.py run
PYTHONPATH=backend:eval python eval/supervisor_acceptance.py read
```

`prepare` refuses to overwrite a frozen manifest. `run` checks its hash and refuses to replace an
attempt. Full references, tool results and answers stay private; publish only aggregate review
counts and reasons without personal readings. Inspect the final event lifecycle/revision,
pending decision status and pending submission count from a fresh DB session after execution.
Current coverage does not include an injected tool outage, positive consented check-in disclosure,
a stale-approval race, or the app's rendered screens; do not imply these were verified here.

Execution results will be recorded separately without rewriting this protocol or old benchmarks.

## Preflight record (not an acceptance result)

The prepared twenty cases cover all seven ANS groups. A generated WHO-5 reference agrees with
the hand-computed mean. Backend lint and formatting pass; targeted acceptance-aggregation and
current supervisor/survey/follow-up tests: **28 passed**. A broader correctly isolated backend
run was stopped after **766 passed in 135.42 seconds**, with no failure reported before
interruption; it is not a full-suite result. An earlier run imported the active shared checkout
through the editable virtual environment and produced nine mismatches against this branch's
tests. All nine passed after explicitly selecting this worktree's backend in `PYTHONPATH`;
those mismatches are excluded from product defect counts. The aggregation tests demonstrate that
a wrong inference cannot be offset by a correct number, partial/not-assessable answers do not
pass, and missing/duplicate reviews or blank reasons are rejected.

The initial automatic approval rejection prevented any run until the user explicitly approved
the payload, Claude destination and $3 ceiling. The first completed run is preserved in
`eval/results/supervisor_acceptance_before_2026-12-03.json`: 20 attempts, $0.6952055 at list price,
14 acceptable, six requiring review. These are Codex AI semantic judgements, not human ratings.
The original runner docstring requested human semantic verdicts; the actual reviewer is disclosed
so this result must not be represented as satisfying a human-review promise. A separate
[final protocol and report](supervisor-acceptance-final-2026-12-03.md) records the tool repairs
and fresh-variant run, without rewriting these original cases or the older benchmark.
