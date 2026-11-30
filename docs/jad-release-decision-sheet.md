# Decisions for Jad and Karim before final execution

**Prepared 2026-11-30, snapshot main `a52b22b`. Joint decisions remain pending; Jad's note-format preference is recorded.**
This is a discussion sheet, not consent, risk acceptance, deployment approval or authorization
to run load. Record an actual agreed choice, approver and date before implementing or measuring.

## 1. Team note policy

**Decision needed:** how should the team retain useful event context without storing arbitrary
identifying text or confirming whether a guessed person joined?

The current consent hides membership. The draft #271 roster check changes accept/refuse behavior
when a known identity belongs to the team. Accounts store emails without a separate verified-name
field. A generic error message cannot remove that membership-inference channel.

**Jad's preferred direction, recorded November 30:** the [structured-event proposal](team-note-policy-proposal.md):
reviewed event kinds, dates and status, with server-generated wording. This reduces flexibility
and needs a coordinated app/MCP contract and legacy-data transition. It is not implemented.
Keeping all free text out of every model/assistant input is a separately described alternative
with its own storage, display and data-flow obligations.

| Choice to record | Proposed direction | Actual agreement / approver / date |
|---|---|---|
| Note format and vocabulary | Structured event types and dates are Jad's preference; confirm the workflow coverage, date rules and any optional status | Preference recorded 2026-11-30; joint field agreement pending; keep #271 draft |
| Hidden-membership boundary | Same authorized note request must not become a membership test | Pending |
| Legacy notes, held events and history | Review all model/assistant consumers; no unchecked legacy bypass or unapproved deletion | Pending |
| Client compatibility and rollout | Agree new schema, error codes, old-client behavior and affected regression cases | Pending |

Keep #271 a draft and #246 open until the agreed policy and resulting implementation are
reviewed. If unresolved, any fail-closed feature restriction needs an explicit scope decision
and tests. Do not silently waive a P0 failure or mark the issue completed.

## 2. Load profile, in plain English

The existing [reliability plan](reliability-test-plan.md) proposes five local/staging stages.
Agree the machine, fixture sizes, request mix and exact definitions before measuring. A number
chosen after seeing performance cannot be treated as a pre-agreed pass mark.

| Question | Existing proposal and meaning | Actual agreement / approver / date |
|---|---|---|
| How many people at once? | At most 10 concurrent synthetic users/sessions in the disposable profile; this is not a measured production capacity | Pending |
| How fast should normal reads be? | p95 below 2 seconds: roughly 95 of 100 completed normal reads finish within that limit. Define reads and measurement boundaries; this is not a promise every request is under 2 seconds | Pending |
| How many unexpected failures are acceptable? | Under 1% of attempted normal requests. Include timeouts/crashes and record wrong payloads as failures; list intentional permission/validation/limit denials separately | Pending |
| What counts as a read's duration? | Propose client request start through complete response body in the isolated environment. Report status, throughput, unsent/dropped iterations and timeouts alongside successful-read percentiles | Pending |
| How soon must a due check-in be available? | Proposed within 120 seconds after its original one-hour deadline during normal operation. Agree whether the measure is authorized in-app availability; mail outbox/provider acknowledgment is separate from external delivery | Pending |
| What should happen after a stopped worker resumes? | Measure recovery separately from normal-operation delay; agree the backlog/recovery limit and observation window | Pending; no numerical recovery limit agreed |
| Which failures stop a stage immediately? | Any privacy leak, unauthorized write or duplicate logical approval/delivery; also stop uncontrolled queue growth or sustained 5xx per the agreed rule | Pending; do not average a privacy failure into a performance pass |

The stages are proposed as baseline (1 user), ordinary use (5 then 10), mixed reads/writes
(10), bounded contention (at most 10), and recovery (1). See the plan for proposed durations.
No executable load runner or completed stage is claimed by this sheet. Provider syncs and model
turns are outside the ordinary-read latency target and need their own scope and budget.

Use fake providers, synthetic accounts, an email sink and disabled Google writes. Do not point
this profile at production. Resolve affected privacy or feature-scope gates before a mixed-write
run. Preserve failed stages and retests; a stalled runner with few successful requests is not fast.

## 3. Candidate, ownership and review slots

| Decision | Actual agreed record |
|---|---|
| Final application revision/tag and frontend/backend pair | Not selected |
| Environment, schema head, flags, timezone, machine resources and fixture seed | Not frozen |
| Owners and dates for final security, fault, contract, README and UI cases | Not recorded |
| Agreed load profile, runner choice and targets | Not recorded |
| Local demo rehearsal and any separately approved production rehearsal | Not scheduled here |
| AUBMC rubric-design packet/version, review slot and independent-answer lock | Not recorded |
| Final report/presentation review and remaining issue decisions | Not recorded |

After agreement, freeze expected outcomes and case variants before executing. If application
behavior changes, retain the earlier record and retest the affected areas on the new named
revision. Keep the doctors' rubric-design questions separate from later app scoring; actual
feedback belongs in [the feedback record](doctor-feedback-record.md), with original answers kept.

The decision request can be discussed as: "Can we agree the note policy, final candidate and
load targets before I run acceptance? The draft notes proposal and workload definitions are
here; all decision fields are still pending." Preparing this wording does not send a message
or imply that Karim has accepted a policy or threshold.
