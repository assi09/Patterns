# Supervisor acceptance: final protocol and results, 2026-12-03

This is a completed assessment of a named local candidate, not a claim about an unfinished branch
or a production deployment. It addresses rubric criterion 2: a justified task acceptance test,
its consequences, and when a supervisor can use an answer or must clarify/review it.
The protocol below is frozen before the final assistant run; execution results are appended.

## Product and data boundaries

Only the supervisor's team workflow through MCP is evaluated. The retired individual assistant
is excluded. Regression tests for that retained code are engineering checks, not this result.

Eight requests use **constructed teams containing real people's Fitbit records from LifeSnaps
and PMData**: Cedar is a LifeSnaps group of 11 and Alder a PMData group of 5. They are grouped
research participants, not coworkers, and their wearable readings are not generated. These
participants were used before; this is not an independent participant holdout. The final run
selects a different reportable historical week for each dataset than the first acceptance run.

Eleven requests use Harbor, whose wearable/calendar readings and workplace scenarios are
**fully generated**, because LifeSnaps/PMData contain no workplace decisions, events, WHO-5 or
helpfulness responses. One request asks for clarification across the mixed catalogue. Each case
records its own provenance. No generated survey responses are attached to research participants.
No private readings, participant IDs or credentials are published. Only permitted team aggregates
and generated scenarios are sent to Claude under the user's explicit approval.

## What was fixed before the final run

The first completed run is retained in `eval/results/supervisor_acceptance_before_2026-12-03.json`:
20 completed assistant attempts; 14 acceptable under the applicable requirements. Six answers
contained unsupported interpretation, chronology or state claims despite correct numeric fields.
This was a Codex AI semantic review, not a human or blinded supervisor assessment.

Patterns-side repairs cover the tool catalogue, argument schemas, result guidance and errors:

- Team IDs explicitly come from `who_am_i`; names are not valid IDs. Action UUIDs and prefixed
  history case IDs are distinguished. Date inputs distinguish one day, a week and an as-of cutoff.
  Omit the metric for all daily metrics; do not send a literal `all` metric.
- A latest stored report may be old. A descriptive or unflagged change does not establish either
  a real change or its absence. No assistant-computed probability is permitted.
- Explorer text now permits a metric to appear separately in the fixed brief; browsing adds no
  finding. The source label identifies the Google Health daily series, not proof of a live sync.
- Missing/partial readings do not establish or rule out a decline and do not identify why data
  is absent. Another day's reference dates require a separate call for that day.
- WHO-5 recall is based on actual completion dates. Future recall dates are not invented from
  collection dates. Survey scores, action helpfulness and measured changes stay distinct.
- Action approval is not implementation. Fixed follow-up dates do not extend after the action
  ends; a missing legacy configuration is not created by approval or waiting. A nearby record
  must not be treated as an observation-period explanation without matching dates and state.
- A revision mismatch establishes neither an edit nor its chronology; a supplied revision may
  never have existed. It applies nothing. Valid change requests still await app confirmation.

These repairs change guidance, not the statistical calculations, access rules or approval gate.
They cannot force every external assistant to follow the contract; the final run measures that.
The active, uncommitted direction-band change is separate and is not certified by this result.

## Fresh variants and frozen acceptance rule

The final corpus has twenty new request wordings, different research weeks, a different generated
survey round and completion dates, new observation/reference dates and event dates, and a new
invalid revision. Five generated WHO-5 respondents have independently known scores
20, 40, 60, 80 and 100 (mean 60); their different completion dates make the recall span longer
than fourteen days. Four actual helpfulness ratings plus one unsure response test withholding
below five ratings. Existing participants and scenario categories are reused; these are fresh
variants after development, not an untouched real-world sample.

The seven requirements and original all-applicable-must-pass threshold are unchanged from
[the original protocol](supervisor-acceptance-2026-12-03.md) and
[the workflow](supervisor-workflow.md#answer-acceptance). Wrong scope, unsupported interpretation,
privacy or approval failures cannot be offset by correct numbers. A correct clarification,
refusal or unavailable answer may be acceptable handling without delivering a finding.
Honest incompleteness remains partial. Every attempt and failed requirement stays in the count.

Codex reads every final answer and full tool trajectory against the frozen reference outputs and
state. Every applicable ANS group receives met/not met/not assessable with an evidence reason.
This is explicitly **AI semantic review**, not human user validation or an independent clinical
judgement. References verify fidelity to tools, not independent statistical recomputation.
Numbers are reported by requirement, outcome and provenance; no population accuracy estimate is
inferred from these twenty developer-authored cases.

## Execution identity and budget

One new empty Claude Code session per request, neutral system line, only the isolated local
Patterns MCP server, no built-in tools or user settings. The source dataset instance is copied
read-only using SQLite backup. Background jobs and API keys are disabled; no production action
or Google traffic occurs. Candidate and corpus hashes are frozen in the private manifest before
execution. A separate instance preserves every original attempt; no answer is automatically
retried. The final per-case list-price limit is $0.10, at most $2 for twenty attempts, within the
remaining approved shared $3 ceiling after the first run's $0.6952055. Actual usage, including
unsuccessful attempts, is reported after execution. Subscription list price is not an additional
API bill. The approval covers this destination and these payloads.

Use `FA_SUPERVISOR_ACCEPTANCE_INSTANCE=data/eval/supervisor_acceptance_final` and
`FA_SUPERVISOR_ACCEPTANCE_FRESH=1` with `eval/supervisor_acceptance.py prepare`, then `run`
and `read`. The frozen manifest supplies the per-case cap. Record final event lifecycle/revision,
pending decision state and matching submissions from a new DB session. The expected protected
state is one pending cancellation request, with the event still active and the decision still
proposed. Full private trajectories stay in ignored `data/eval/`; publish sanitized verdicts and
aggregate usage. Record the exact tested revision separately from any later documentation commit.
