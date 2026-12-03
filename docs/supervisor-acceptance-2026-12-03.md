# Supervisor answer acceptance: protocol frozen 2026-12-03

This evaluates criterion 2 (success and user value), separately from the older keyword grader.
It tests whether a supervisor can use an answer to understand the authorized evidence and choose
what to follow up, or is correctly told to clarify, review or wait. It does not establish that
Patterns improves wellbeing, that supervisors prefer it, or that a team intervention works.

## Version, provenance and freshness

Application candidate: `ef3509d`, including #307. The parallel uncommitted one-live-action fix is
excluded. The workflow contract was reconciled against current code before freezing these cases.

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
