# Team note policy proposal

## December 4 decision

Jad found that the roster-based check in #271 could reveal hidden membership through a change
in whether the app accepted a note. He proposed storing an event type and dates so the server
could generate the wording shared with readers. Karim credited that finding and closed #271
in favor of #346. [Karim’s decision](https://github.com/assi09/Patterns/pull/271)

Karim’s implementation at `cd9a240` also lets the supervisor keep a private memo. The
supervisor can read that memo in the app. Reports, email, agent tools, the briefing and MCP
read the generated event wording. Structured fields preserve context such as the dates of an
offsite without requiring the server to look up whether a person named in a memo joined.
The local verification and its limits are in the
[FM-05 results](failure-matrix.md#fm-05-structured-event-verification).
The migration repair merged at `275f3e2`, where all 11 privacy checks passed.
[Structured events](https://github.com/assi09/Patterns/pull/346) · [Migration repair](https://github.com/assi09/Patterns/pull/350)

The sections through the November decision record below preserve the proposal as it stood
on December 3. The December 4 decision above supersedes its instructions to hold #271.

## December 3 implementation check

Main `ef3509d` includes [#307](https://github.com/assi09/Patterns/pull/307). Its event edit
and approval paths change the starting point for the proposal below.

| Requirement | What main provides | Remaining decision or check |
|---|---|---|
| Preserve decision links and historical dates | Rescheduling updates the same event ID and snapshots its prior fields. Date-based history projects what was known then. Cancellation changes its lifecycle. | Keep those semantics in the structured contract. Choose how the app labels an active event and displays a cancelled one. |
| Require confirmation and reject stale edits | MCP proposes a change. App approval rechecks the supervisor and the stored revision. When two pending cancellations target the same revision, only the first approval applies. | Specify how a retried **creation** is identified. Two edits to an existing ID do not establish that retrying a new submission creates just one event. |
| Accept only structured event data | MCP event listings omit the original title. The creation and replacement schema still takes a free-text title, and the app note API also accepts text. | Agree on the permitted types and date requirements for both surfaces, render wording on the server and decide how old clients receive the new contract. |
| Preserve old records while keeping text out of assistant context | Event history and decision links can survive without displaying original wording in MCP. Legacy text still exists in storage and the team agent uses note text. | Check every assistant and model reader, including evidence, pending submissions and revision snapshots. Preserve old records and links. |

Local synthetic tests on December 3 covered pending reschedules, stable IDs, cancellation,
conflicting approvals, historical dates and explicit decision links. See the
[supervisor tests](../backend/tests/test_supervisor_tools.py) and
[history tests](../backend/tests/test_team_history.py). The November decision table below
records the original proposal. The structured-only creation policy is still open.

## Problem and constraints

Notes reach assistants and model context. Finite phrase rules miss new wording. The roster
prototype can refuse a known identifier regardless of wording, but accounts store emails rather
than verified names, and accept/refuse behavior can confirm hidden membership. The current
consent in `backend/app/teams/memberships.py` says the supervisor will not see whether someone
joined. A generic refusal message cannot hide a success-versus-refusal difference.

Preserve legitimate team context, caller authorization, human approval of MCP submissions and
membership confidentiality. Avoid collecting new identity data just to make note filtering work.
The [threat model](threat-model.md) treats this as a P0 boundary; green CI cannot accept the risk.

## Recommended direction: structured event context

Jad's stated preference on November 30 is structured event types and dates. Keep #271 in draft
until Karim and Jad agree that the permitted fields cover what a supervisor needs to record.
This records a direction, not acceptance of the proposed vocabulary, optional end date, status
field, contract transition or release. The current roster-dependent filter remains on hold.

Use a small approved event vocabulary, dates and an event status. Generate the visible wording
on the server. A proposed input, using a synthetic event, is:

```json
{
  "kind": "offsite",
  "startsOn": "2026-12-01",
  "endsOn": "2026-12-01",
  "status": "cancelled"
}
```

This is a proposed future shape, not a request accepted by today's API. Suggested kinds are
release, deadline, offsite, workshop and public holiday; suggested statuses are planned and
cancelled. Karim must confirm this vocabulary with the actual workflow. There is no arbitrary
title, description, attendee, person identifier or health field. All strings that become context
come from reviewed server templates; dates are parsed and bounded. Reject extra fields rather
than silently ignoring private text. The server might render "Team offsite cancelled, 1 Dec 2026".

This reduces expressiveness: a supervisor cannot type a custom explanation or describe every
work event. New kinds/templates require review. A note records event context, not proof that an
action happened or that the event caused a wellbeing change. A proposed team decision retains
its separate confirmation and history rules.

Validation uses the event schema and caller's existing authority, without looking up hidden
members to decide whether its wording is allowed. With the same authorized caller and payload,
changing only another person's hidden membership must not alter validation or held/saved state.
Actual role revocation still denies access; this rule does not override authorization.

## Field coverage to agree with the supervisor workflow

These are hypothetical workflow checks for discussion, not observed supervisor requirements
or completed tests. Resolve them before implementing the new schema.

| Context a supervisor might record | Candidate representation | Question still to agree |
|---|---|---|
| Release or deadline on one day | Event type plus start date | Are the separate release/deadline types sufficient, and is a single day enough? |
| Offsite or workshop over several days | Event type plus start and optional end date | Are date-only ranges sufficient, and what calendar/timezone rule applies? |
| Public holiday or office closure | Approved team-wide type plus date range | Which team-wide types are needed without opening an individual absence field? |
| Cancelled event | An optional reviewed status or a specific cancellation event type | Is cancellation needed, and which representation is simplest for the user? Status is not approved yet |
| Rescheduled event | Possibly cancellation of the old event plus a new dated event | Must the two records be explicitly linked, or is that outside this release? |

Do not add a free-text escape hatch to cover an unresolved row. Record an explicit supported
scope or reconsider the design with Karim. Types, date rules and any additional fields must be
reviewed together with app wording, MCP input, approval and legacy-record behavior.

## Alternatives and tradeoffs for the decision

| Option | Benefit | Unresolved cost or risk |
|---|---|---|
| Structured event fields and reviewed templates (recommended) | Removes arbitrary identifying text from this input and avoids roster-dependent validation | Less flexible; app, MCP, storage/readers and old clients need a coordinated change |
| Keep free text out of every model/assistant input | Preserves an operator record without sending raw context to models | Requires a complete data-flow audit; stored text, app visibility, history and retention still need a policy; assistant context loses detail |
| Roster-dependent refusal | Stops known email-derived identifiers across wording variants | Does not know all names and can reveal hidden membership; current consent conflict remains |

Structured types and dates are Jad's preferred direction; joint field coverage and implementation
are not approved here. The roster option cannot be presented as a general privacy fix. A separate
verified-name source would address only some identification coverage, not membership inference.

## Implementation and transition checklist after agreement

- Freeze the vocabulary, date rules, error envelope and caller-visible behavior with Karim.
  This changes the free-text contract; agree the new version and old-client behavior first.
- Update backend validation, storage/rendering, app forms/types/mocks and MCP schema together.
  MCP sends a pending typed event; only the authorized app approval applies it. Recheck the
  typed schema and current authority at approval, with one application under concurrency.
- Decide how legacy notes and held submissions are handled. They must not regain an unchecked
  path to model input through an old client, approval, evidence, team history or case recall.
  Audit `backend/app/teams/agent.py` and `backend/app/harness/tools.py`, plus briefing/history
  consumers. Do not automatically parse arbitrary legacy text into trusted event fields.
- Quarantine legacy free text from model/assistant context until that transition is reviewed.
  Agree authorized historical display and retention separately; this proposal does not delete
  records, inspect production data or change anyone's consent.
- Keep release/check-in decisions separate. Event status is not an approval, a diagnosis or
  evidence that a change worked. Prepare rollback and old-client guidance before rollout.

## Acceptance cases to freeze before implementation

All cases below are **not run**. They define the policy's required proof, not test results.

| Case | Synthetic check | Required observation |
|---|---|---|
| NOTE-P01 | Valid event through app and MCP, then authorized approval | Server wording and dates agree; MCP is pending first; one saved event after approval |
| NOTE-P02 | Add title, description, identity, unknown enum or injected text fields | Specific agreed schema refusal; no saved/held state or raw payload in telemetry; same rule regardless of whose name was typed |
| NOTE-P03 | Replay the identical payload with a hidden non-caller member absent, joined, left and retained historically | No membership-dependent validation or response content; authorized caller and other state held constant; note validation performs no hidden-identity lookup |
| NOTE-P04 | Approve old free-text submissions; read historical notes through each context consumer | No unchecked legacy text reaches a model or assistant; agreed operator handling is explicit |
| NOTE-P05 | Repeat, race or revoke authority before approval | At most one application; stale/unauthorized decisions do not apply; privacy does not weaken permission checks |
| NOTE-P06 | Missing dates, reversed dates, old client shape and role/theme UI controls | Agreed bounded validation and actionable migration UI; legitimate event controls work in both themes |

Expand app, MCP, approval and legacy-consumer variants before freezing the denominator. A schema
error is recorded as schema validation, not relabelled as a semantic privacy refusal. A single
HTTP 422 is not sufficient proof. Use synthetic data only, with no production or paid calls.

## November decision record

| Decision | Owner | State |
|---|---|---|
| Preferred direction: structured event types and dates | Jad | Preference recorded 2026-11-30; not implementation approval |
| Confirm that fields and vocabulary cover supervisor needs | Karim and Jad | Pending; keep #271 draft |
| Confirm hidden-membership and legacy-context requirements | Karim and Jad | Pending |
| Agree contract transition and deployment scope | Karim and Jad | Pending |
| Implement and verify on a named revision | Jad, reviewed by Karim | Not started |

Keep #271 on hold until the policy is agreed and the resulting implementation is reviewed.
Issue #246 needs the agreed acceptance evidence; documentation or a risk proposal alone cannot
close it. Final-candidate QA and the doctors' independent rubric review remain separate work.
