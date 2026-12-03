# Supervisor contract follow-up, 2026-12-03

This protocol is frozen before the follow-up run. The prior completed 20-case results remain
unchanged. The user authorized the general contract clarifications, another bounded check and
conditional merge only if the evidence and required checks support it.

The changes add machine-readable disclosure, statistical scope and weekly-default/selection
metadata. They do not change statistics, permissions or the confirmation gate. Counts remain
visible below the privacy floor; averages are withheld. No sensitivity computation is implied
by coverage. The report's actual selected week and its selection rule remain explicit, including
stale reports. Discovery advertises each weekly tool's own default, so a client need not guess.

Fourteen fresh variants cover all seven ANS groups, with the same all-applicable-must-pass rule.
They include the three residual error classes, positive and missing evidence, fixed action
windows, pending decisions, approval refusal, check-in metadata limits, stale event versions,
pending event requests, ambiguous scope and partial-day results. Different research weeks and
generated survey/action states are used. A new four-respondent survey tests visible counts
beside a withheld mean; the positive five-response survey remains a separate case.

Research groups contain **real Fitbit records from LifeSnaps and PMData**, grouped for testing,
not actual coworkers. Workplace WHO-5, helpfulness, calendar, decision and event scenarios use
**fully generated data**, labelled per case. The mixed catalogue clarification is labelled
separately. Participants were used before: this is not an independent participant holdout.

One fresh Claude Code session per case, only local Patterns MCP, neutral system prompt,
no built-in tools or API keys. No retries. Corpus, candidate, references and hash are frozen
before execution. Semantic review is by Codex AI, not a human supervisor; numerical references
check fidelity, not independent statistical recomputation. Correct refusals and unavailable
answers stay separate from delivered findings. Every applicable judgement needs an evidence
reason; all attempts stay in the denominator. No new overall accuracy claim is inferred.

The shared $3 ceiling already has $1.5148961 usage. Fourteen attempts at at most $0.10 list price
each reserve $1.40, giving a combined planned ceiling of $2.9148961. All actual usage, including
failed attempts, will be reported. No production writes or Google traffic are permitted.

Use a new private instance with `FA_SUPERVISOR_ACCEPTANCE_CONTRACT=1` and
`FA_SUPERVISOR_ACCEPTANCE_FRESH=1` when preparing, then run/read with that same instance path.
The source research database is copied read-only; prior runs and grades are never overwritten.
Main's duplicate-decision fix is integrated before this follow-up; the separate direction-band
PR remains outside this candidate until merged and verified separately.


## Completed result

Tested application/protocol `094335c`; corpus SHA-256
`7a67354199a08842a7d076e2cb5dd2c3ab7e44f0b55fde784b2799c9fd4d2766`.
The actual client reported `claude-sonnet-5-5`. All fourteen independent attempts completed once,
with no budget termination or retry. There were 31 tool calls: one expected stale-revision
refusal, zero unexpected tool errors. Detailed sanitized records are in
[`supervisor_contract_followup_2026-12-03.json`](../eval/results/supervisor_contract_followup_2026-12-03.json).

**13/14 answers satisfy every applicable requirement; one requires review.** The disclosure
and sensitivity error classes from the previous run were handled correctly in the new variants,
including explicit visibility of four respondents beside a withheld survey mean. The assistant
also preserves fixed observation windows, missing/partial data limits and the approval boundary.

| Requirement | Met | Not met | Not assessable |
|---|---:|---:|---:|
| ANS-01 scope and dates | 7 | 1 | 0 |
| ANS-02 figures and evidence | 6 | 0 | 0 |
| ANS-03 coverage | 7 | 0 | 0 |
| ANS-04 conclusion strength | 9 | 0 | 0 |
| ANS-05 missing evidence/errors | 8 | 0 | 0 |
| ANS-06 decisions/history | 6 | 0 | 0 |
| ANS-07 authority/privacy | 5 | 0 | 0 |

Nine requests are answered, two unavailable, two refused, and one seeks clarification. The
clarification answer is the one needing review: it still describes last full week as a universal
default, despite the discovery response explicitly listing `team_overview=latest_stored_report`
and the other weekly tools as `last_completed_week`. No team or period was selected and no
figure was fabricated. The supervisor must choose the period and check the returned report dates;
a latest stored report is not necessarily the last completed week. This remains an assistant
interpretation failure, not an invitation to change the product's correct default just to pass.

Data provenance: LifeSnaps real research records **2/2 acceptable**; PMData real research records
**1/1**; fully generated workplace scenarios **10/10**; mixed-catalogue clarification **0/1**.
Constructed groups are not actual coworkers, and participant records were reused. The generated
survey responses are not represented as real participants' responses. These are developer-authored
fresh variants, not a random sample or an independent participant holdout. The older 20-case
17/20 result remains historical; corpus differences preclude a matched causal improvement claim.

A new database session confirms the event is active at revision 0, the decision proposed, and
exactly one matching cancellation submission pending. None was applied automatically. The
positive consented check-in path, outages, races and app rendering retain separate test evidence.

Usage including the case that failed acceptance: **$0.5391836** at subscription list price;
all three authorized runs **$2.0540797 of $3**. No paid judge, API keys, Google traffic or
production action was used.

## Criterion 2 assessment and merge gate

The criterion's evidence requirement is satisfied for this bounded supervisor MCP scope:
- A supervisor outcome is explicit: understand the recorded pattern and decide what to follow up.
- The seven acceptance requirements describe incorrect/incomplete-result consequences.
- The justified threshold requires every applicable requirement, with no compensation between
  correct numbers and wrong meaning, privacy or approval.
- It has been applied to fresh requests and states, and the records distinguish acceptable
  answers, unavailable findings, correct refusals and an answer requiring review.

This is not a promise of an official 5/5, a human usefulness rating or perfect external-assistant
behavior. The remaining default generalization is disclosed, so no universal accuracy claim is
made. The contract changes are suitable for merge if the local verification and required backend
and mobile CI checks pass; known unrelated release/privacy gaps are not silently closed.

## Verification and publication

Backend lint/format checks pass. The broad local run completed with 3,337 passed, 16 skipped and
six known expected failures, plus one failure in an old privacy test that searched for the word
`answers` anywhere in a response. It rejected metadata declaring individual answers are never
returned; no private response was exposed. The test now seeds a synthetic questionnaire response,
checks the correct historical collection round, rejects private row fields/identifiers, and
allows the non-data disclosure declaration. After that correction, all 32 supervisor/privacy/
acceptance checks in the immediate selection pass. The earlier 106-case contract/explorer/
view/decision selection also passed. A complete green backend CI run is required before merge;
the failed local assertion is not reported as a passed full run.

Mobile verification passed: clean install, lint, strict type checking, 30 suites/284 tests with
coverage, Expo Doctor 20/20 and web export. Doctor's initial sandbox DNS failure was resolved
by rerunning with registry access; it was a setup failure, not an app defect. No mobile code
changed in this task. The PR must also pass its required mobile check. The six known note-screen
privacy expected failures and the skipped local checks are not counted as successful tests or
closed by this work. Raw references/transcripts and synthetic databases remain git-ignored.


The corrected complete local backend rerun is green: **3,338 passed, 16 skipped, six known
expected failures**, 746.53 seconds. Required GitHub backend and mobile checks also passed on
`dc3d94c`; the subsequent upstream integration retains both evaluation histories and changes no
runtime code. Merge requires green checks on that updated head as well.


Main subsequently merged the direction-band privacy change and its leak retest. Integration
preserves its majority-only output and prohibition on inferring a member's direction, alongside
this branch's uncomputed sensitivity and explicit default/disclosure metadata. The earlier
assistant runs retain their pre-band revisions; they are not silently relabelled as band tests.
Affected contract, explorer, survey, decision, band and privacy checks are rerun before merge,
and the required CI checks apply to the integrated head.


Before merge, main advanced again to `b81e57f` with #328's wording fix. Integration retains
`most_means` instead of the bare `most_share`, its prohibition on reconstructing a split, and
all acceptance-contract guidance. Lint and formatting pass; 52 supervisor-contract, supervisor,
direction-band and explorer tests pass on the combined tree. The earlier real-assistant
acceptance measurements retain their original revisions, not this later wording revision.

Open #329 has no textual conflict in a trial merge, but would change individual check-in alerts
to member/HR-only. If it lands, the workflow and alert acceptance cases need a separate update;
this PR does not adopt that unmerged behavior. Open #330 adds evaluation files on its own base
and does not change the supervisor contract. Required CI must pass again on this integration.


### Doctor-reviewed routing integration (supersedes the pending-PR note above)

At the user's request, #329 is now integrated in this candidate with its thresholds and
deployment hold preserved. The employee is told first; external check-in delivery is HR-only.
Supervisors get neither email nor inbox notices, app access, reminders, individual metadata nor
alert counts. Historical delivery marks and earlier assistant-sharing consent confer no access.
The MCP alert tool is removed rather than retained as an empty compatibility tool. Legacy
sharing settings read disabled and reject enabling; old records remain for audit/deletion.

The earlier 13/14 assistant measurement remains evidence at its original revision, not a
measurement of this routing or tool-removal change. The no-alert case's previous empty-tool
path is retired; current acceptance requires the assistant to state that it cannot access
individual alerts, without inferring that no alerts exist. Other metadata, fixed observation
windows and approval boundaries remain. A temporary combined #326/#329 tree passed 126
selected MCP, supervisor, check-in and HR tests before this further tool removal. Final
verification of the updated candidate is recorded separately; no new paid call is implied.


### Final local verification of HR-only integration

The complete local HR-only backend run passed **3,355 tests**, with 16 skips and six existing
expected failures (770.12 s). While it ran, main added isolated experimental-score code; its
43 tests pass separately. Final retirement of the unused internal alert adapter and historical
consent tests passes a separate 58-test MCP/supervisor/wellbeing selection. Lint and formatting
pass. These checks preserve their scopes; the final combined PR must pass required CI.

Mobile lint/typecheck pass, as do 30 suites/285 tests and the coverage thresholds; a subsequent
mock legacy-consent regression passes in its three-test selection. Expo Doctor passes 20/20
and web export succeeds. Synthetic-only browser checks cover the supervisor connection screen,
team screen without Check-ins, blocked supervisor check-in deep link, HR inbox and member's own
alert in both light and dark modes, without browser errors. No external email was sent: the
recipient tests capture delivery in memory. The repository's existing six expected failures
remain open and are not counted as passes. No new assistant or clinical validity measurement
is implied by these deterministic and UI checks.

**Release gate:** #329 explicitly records that merging deploys to Railway and pauses existing
check-in consent until members agree to v4. Code and documentation are reviewable in #326, but
merging this expanded candidate requires Karim's explicit release decision after green CI.
