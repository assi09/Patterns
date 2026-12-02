# Jad security and QA preparation

**Prepared 2026-11-27 against `2b31471`. Owner: Jad. Status: drafts ready for review.**
Refreshed 2026-11-30 against main `a52b22b`, including #273–#280. Final-candidate adaptation
remains open; the original preparation and measured revisions are retained.
These drafts prepare the reliability, security and evaluation work assigned in
[plan.md](plan.md). Final app testing is deferred until the candidate is frozen with Karim.
Current main is integrated for compatibility; preparation and measurement revisions remain
explicit. This PR's own changes are documentation.

## Deliverables and status

| Deliverable | Prepared content | Execution status |
|---|---|---|
| [Threat model](threat-model.md) | Assets, roles, trust boundaries, 14 threats and residual risks | Draft; final candidate review pending |
| [Failure Matrix](failure-matrix.md) | 24 failures with detection, required behavior and evidence | December 1 local results cover specific contention and recovery variants. Final verification remains open. |
| [Security scenarios](security-scenarios.md) | 30 planned cases with fixtures, benign controls and grading | Three approval fixtures passed on the December 2 backend. The full final-candidate run is pending. |
| [Reliability test plan](reliability-test-plan.md) | 10 fault cases, 5 load stages and 11 contract groups (10 original plus the explorer) | Five local load stages ran under the frozen December 1 targets. Final-candidate execution is pending. |
| [QA checklist](qa-checklist.md) | 20 setup/UI cases, platform/theme coverage and result template | Not run |
| [Evaluation checklist](evaluation-checklist.md) | Team/AUBMC preparation and report review; historical individual protocol labelled separately | Not run; retired individual assignments excluded |
| [Team note policy proposal](team-note-policy-proposal.md) | Preferred structured types/dates direction, field-coverage questions, legacy transition and six proposed acceptance cases | Joint field agreement pending; keep #271 draft; no runtime change or risk acceptance |
| [Supervisor answer QA plan](supervisor-answer-qa-plan.md) | Seven requirement groups mapped from merged #280, with per-answer evidence and task outcomes | Final-candidate cases not run; candidate selection pending |
| [Doctor feedback record](doctor-feedback-record.md) | Independent rubric-design and scoring records | Independent case ratings pending. [Expert meeting notes](expert-feedback.md) document the feedback received so far. |
| [Peer rerun](https://github.com/assi09/Patterns/pull/295) | Fresh install, normal and withheld reports, MCP week and restart | Jad's reference run is recorded. The independent tester's four observations are pending. |
| [Demo failure stories](jad-demo-failure-script.md) | Withholding, unavailable backend and pending human approval, with recovery and evidence slots | Planned; no new rehearsal or production action |
| [Saved-trace desk review](mcp-trace-desk-review-2026-11-30.md) | Two published exports checked against their tool results and newer requirements | Retrospective review recorded; old grades preserved; conclusion concern flagged |
| [Decision sheet](jad-release-decision-sheet.md) | Note policy, workload definitions, final candidate and review slots | Local load targets agreed December 1. Note policy and release candidate pending. |
| [Presentation notes](jad-presentation-notes.md) | Suggested three-minute explanation, evidence limits and question preparation | Draft; no timed rehearsal or final slides |

Case ids make each future result traceable. `TM` identifies a threat, `FM` a failure mode and
`SEC`, `CHAOS`, `LOAD`, `CONTRACT`, `QA` and `EVAL` their planned verification records. Counts
describe preparation coverage, not executed tests or release accuracy.

## Prepare now and execute later

For an independent rerun, give a classmate or colleague who did not prepare the fixtures this
[pinned peer guide](https://github.com/assi09/Patterns/blob/ae23c148216865d51c098d0f8d2642b900c998e4/docs/peer-report-rerun.md).
Suggested handoff:

> Could you follow the guide on your machine from a fresh clone? Record your commit, date,
> OS and setup. Tell us whether the seven-person report is ready, the four-person report
> withholds figures, and the app and MCP show the same week. Include what happened after
> restart and any step that failed or you skipped.

Before the release freeze, review the product assumptions, case coverage, recorded load failures and document quality.
Use small commits, each focused on one deliverable. Review local links and references without
starting the app or calling external providers. Documents can be reviewed independently.

After the final version is identified: reconcile these drafts with any scope or API changes,
freeze candidate/configuration/fixtures and expected outcomes, adapt the baseline runners from
[PR #270](https://github.com/assi09/Patterns/pull/270) in focused commits, then execute and record
actual results. Its results remain on `4eea6c0`; review its guards before retargeting.
Provider sign-ins, paid model runs and
any production rehearsal require their own agreed scope. Do not treat an older run as evidence
that a new candidate passed.

## Open issues and limits

- Note-screen privacy issue #246 remains open at the preparation revision. These drafts do not
  fix it or turn its six expected failures into passes. See [current.md](current.md) and
  [the audit](evaluation-audit.md).
- [PR #271](https://github.com/assi09/Patterns/pull/271) is a draft policy proposal. A roster-based
  refusal can expose hidden membership, and accounts have emails without verified name fields.
  Green CI does not settle that consent conflict or authorize merging the implementation.
- [The supervisor workflow](supervisor-workflow.md) records newer behavior than some earlier
  rows in [current.md](current.md), including evidence access and supervisor-started changes.
  Verify the actual deployed revision when planning the final run.
- [The rehearsal](rehearsal-2026-11-26.md) and [monitoring](monitoring.md) are starting points,
  with their stated gaps and dates. Defined alerts and historical tests need execution evidence
  before being described as checked on the release.
- The latest assignment covers teams, Calendar, MCP and check-in alerts. The individual app is
  retired behind its flag. Its old grading, PHIA, memory and conversation assignments are history
  and are not scheduled by these drafts.

## November 30 coverage refresh

Check checkin-v2's paused old consent separately from withdrawal and an already-waiting alert.
Exercise the explorer's 24 metric names through app/MCP, bounded evidence and historical cohorts.
The monitoring extensions distinguish the scheduled job from manual reports, successful withholding
from a crash, and refusal from execution failure. Migrations 0043/0044 are part of this preparation
snapshot; resolve the actual migration head again when the candidate is frozen.

The newer real-data/assistant evaluations in [current.md](current.md) and sanitized
[traces](../eval/results/traces/README.md) are attributed prior evidence. They do not execute
this release checklist, prove production behavior or supply independent doctors' feedback.

## Review and merge

Jad prepares the drafts and later records the runs. Karim reviews product boundaries and
proposed behavior. Track each failure through an issue, a focused fix and a dated retest. Keep
preparation and final execution distinct in the report. Use a branch and PR with required green
backend/mobile checks; review and agree the merge separately. No release sign-off, deployment
or final-app test result is implied by completing this preparation.
