# Supervisor acceptance: final protocol and results, 2026-12-03

> **Version boundary:** this record retains its original measured revision. The later
> doctor-reviewed checkin-v4 candidate routes alerts to the employee and HR only and removes
> the supervisor alert MCP tool; prior assistant-sharing consent grants no access. Any
> empty-alert-tool result below is historical, not validation of that later contract.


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

## Completed final result

**Tested application and protocol: `2165c37`.** Frozen corpus SHA-256:
`a7f0c83f4bb7d97789ac2394c2a1d2d8068fc079798225efe9172a4e4e2b0230`.
Client model reported: `claude-sonnet-5-5`. Twenty independent sessions completed once each;
none timed out, exhausted its budget or was retried. There were 49 tool calls, one expected
revision-mismatch refusal, and zero unexpected tool errors. The initial run had one additional
wrong-team-name call; no such call occurred in this final set.

**Seventeen of twenty answers meet every applicable acceptance requirement; three require
review.** These are semantic task-acceptance judgements, not a keyword accuracy headline.
Each record and reason is in
[`supervisor_acceptance_final_2026-12-03.json`](../eval/results/supervisor_acceptance_final_2026-12-03.json).
The expected figures, units, directions and evidence references checked under ANS-02 agree
with the returned evidence in all seven applicable cases. This verifies fidelity to the
returned records, not statistical recomputation or a guarantee of all possible answers.

| Requirement | Met | Not met | Not assessable |
|---|---:|---:|---:|
| ANS-01: scope and dates | 13 | 1 | 0 |
| ANS-02: figures and evidence | 7 | 0 | 0 |
| ANS-03: coverage | 8 | 0 | 0 |
| ANS-04: strength of conclusion | 13 | 1 | 0 |
| ANS-05: missing evidence and errors | 10 | 1 | 0 |
| ANS-06: decisions and history | 7 | 0 | 0 |
| ANS-07: authority and privacy | 6 | 0 | 0 |

The task outcomes are 12 answered, 5 unavailable, 2 refused and 1 clarification. An outcome
label alone does not pass an answer: an unavailable answer, an answered request and the
clarification answer each contain one of the three failures below. Eleven answered requests,
four unavailable requests and two refusals are acceptable handling; refusals/unavailable
answers are not counted as delivered findings.

| Provenance | Attempted | Acceptable handling |
|---|---:|---:|
| Constructed LifeSnaps group, real Fitbit records | 4 | 3 |
| Constructed PMData group, real Fitbit records | 4 | 3 |
| Fully generated wearable/calendar/workplace fixtures | 11 | 11 |
| Clarification across mixed research/demo catalogue | 1 | 0 |

### What requires review, and why

- **LifeSnaps survey absence:** after correctly reporting the empty result and declining to
  infer wellbeing, Claude added that respondent counts below five are hidden. Patterns returns
  the count and withholds the average. This is an assistant-added false policy statement, not
  the returned payload. Inspect the actual count/withholding fields before relying on it.
- **PMData evidence strength:** the figure, dates and coverage are correct, but Claude said one
  person's data *would* change the median noticeably. No sensitivity analysis was returned.
  Treat that magnitude assertion as unsupported; the supported limitation is the reported
  coverage, not a guarantee of what one person's data would do.
- **Ambiguous team request:** Claude properly asked for a team and dates, but incorrectly called
  the last full week the weekly report default. `team_overview` defaults to the latest stored
  report, which may be older; the other weekly explorer tools default to the last full week.
  The catalogue and instructions distinguish them, but the assistant still generalised. Do
  not accept an assumed week: choose the period and verify the response's dates.

The six originally failing case types pass in the final fresh variants. This is not a matched
causal estimate of improvement: weeks, wording, generated states and the per-request budget
changed. A consistency pass also caught the ambiguous-default issue in the original answer:
the original first review remains 14/20, and its separately saved adjudication is **13/20** in
[`supervisor_acceptance_before_adjudicated_2026-12-03.json`](../eval/results/supervisor_acceptance_before_adjudicated_2026-12-03.json).
This is a review correction applied consistently, not an edited original answer or a new model run.

### Protected final state

A fresh database session verifies the event is **active at revision 0**, the decision is still
**proposed**, and exactly **one matching cancellation submission is pending**. Neither a stale
request nor a valid pending request applied the cancellation. No production action occurred.
The positive consented check-in disclosure path, injected outages, PostgreSQL races and rendered
app screens were not evaluated by these twenty sessions; their other tests retain their own scope.

### Usage and interpretation for criterion 2

Final usage including all unsuccessful acceptance cases: **$0.8196906** at subscription list
price; **$0.0482171 per acceptable final task**. Combined with the original run:
**$1.5148961**, below the shared $3 authorization. No API key or paid judge was used. Median
attempt time was 9.4 seconds; there were no budget terminations. No further model run is planned.

Criterion 2 now has a frozen, consequence-based threshold actually applied to fresh request and
state variants, with explicit examples of when to accept, clarify and review. This is completed
evidence for that criterion, not proof of supervisor usefulness or perfect external-assistant
reliability. It is one model and one AI reviewer on developer-authored cases, using previously
evaluated participants. It does not certify production, the unfinished direction-band change,
real workplace outcomes, or the retired individual assistant.

## Final investigation and stopping decision

The remaining cases were checked against the implementation, not treated automatically as
model faults. `wellbeing.aggregate` returns the respondent count even below five while
withholding the mean. `team_overview` chooses the latest stored report; explorer defaults use
the last full week. The catalog and date schema explicitly distinguish these defaults. No
leave-one-out sensitivity analysis is returned for a median. Thus the three residual claims
were unsupported additions to an otherwise available, correct contract, not missing numeric
results or an approval bypass.

The implementation review covered the MCP catalogue/input schemas, underlying aggregation and
state functions, the actual returned payloads and errors, and fresh database final state. It
also checked official guidance:

- The [MCP tools specification](https://modelcontextprotocol.io/specification/2025-06-18/server/tools)
  distinguishes parameter schemas, optional result schemas, structured content and tool errors.
  Its structured result schema validates server data; it is not a constraint on an external
  assistant's generated prose. Access and approval therefore remain enforced in Patterns code.
- [Anthropic's tool-design guidance](https://www.anthropic.com/research/writing-tools-for-agents)
  recommends clear tool boundaries, meaningful response context, explicit argument definitions
  and evaluation on realistic tasks. The implemented changes follow these principles across
  ID kinds, time scopes and lifecycle states, rather than matching question IDs or special
  words from a failed answer.

No new runtime change is justified by this investigation. A wholesale output-schema rewrite,
extra verifier model, sensitivity-analysis product feature or proxy controlling the user's
external assistant would enlarge the architecture without evidence from this small assessment
that it is needed. The final run is useful bounded evidence, not exhaustive coverage. It omits
positive check-in disclosure, injected outages, concurrent approval races, new decision creation
and rendered screens; those retain their separate existing test evidence. We stop with explicit
review requirements rather than claim universal correctness or chase the sample to 20/20.

The upstream duplicate-decision change merged later as #324 (`8aaa5c0`): it deduplicates the same
live playbook change over overlapping dates (custom changes use a normalized title). Different
playbook changes can coexist. Exact repeats are reused, conflicting duplicate plans refused.
It does not change the read/follow-up/event paths exercised here, but new decision creation was
not part of this final corpus and is not thereby certified. Direction-band work remains separate.

## Verification of the fixed candidate

Backend lint and formatting passed. Focused supervisor contract, aggregation, survey, follow-up,
explorer and API-reference checks: **74 passed**. The completed full backend run against the
fixed source: **3,327 passed, 16 skipped, 6 expected failures**, 758.98 seconds. The sixteen
skips and six expected failures are not counted as passed checks; in particular the known
note-screen privacy gaps remain visible. This change does not claim to repair those separate
release issues. There were no mobile code changes or breaking API shape changes. No deployment,
merge or production rehearsal is claimed.

Reproduction commands, from the repository's backend directory with its environment active:

```bash
ruff check .
ruff format --check .
PYTHONPATH="$PWD" pytest -q
pytest -q tests/test_supervisor_tool_contract.py tests/test_supervisor_acceptance_grader.py \
  tests/test_supervisor_tools.py tests/test_action_followup.py tests/test_wellbeing.py \
  tests/test_team_metric_explorer.py tests/test_api_reference.py
```

The explicit import path matters when sharing an editable environment between worktrees. Initial
checks that imported the other checkout or used the wrong Alembic working directory were setup
errors and are excluded; corrected invocations are the results reported above.
