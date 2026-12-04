# What is left (team product)

Updated **2026-12-03**. Presentations are on **5 December**; December 1–4 are for the report, the
demo and the rehearsal. The product is the team product ([pivot.md](pivot.md)): a supervisor's
weekly team figures, the Monday briefing and coach, the team metric explorer, the MCP server, and
the check-in alert to HR (to the supervisor and HR until `checkin-v4`, not yet deployed;
[escalation.md](escalation.md)). What is true now,
with the revision behind every result, is in [current.md](current.md); the working log is
[status.md](status.md).

The individual app (the chat and its experts, PHIA, memory, logging, reminders, personal
experiments) was retired on 2026-11-25. Its code stays behind `FA_PERSONAL_FEATURES` (off) with its
tests, and tag `v0.9-personal` holds it whole, but **none of its work is planned**: not the blind
grading of its answers, a fresh conversation set, PHIA or memory re-runs, or its deferred issues.
Its old plan is kept as history in [plan-individual-history.md](legacy/plan-individual-history.md).

Each item is its own small PR, per [AGENTS.md](../AGENTS.md).

## Karim

| What | Notes |
|---|---|
| Tell the pilot members who had check-in alerts on to agree again | `checkin-v4` merged 2026-12-03 (#329) and the two-night rule adds its own consent version (`checkin-v4+two-nights`): every earlier consent is paused until renewed; an alert already waiting keeps its deadline. One pilot membership had alerts on (production, 2026-12-03, counts only) |
| Deploy `checkin-v4` | merged (#329, with #326); deploys with main. Dr. Romani's thresholds, HR only ([evaluation.md](evaluation.md#checkin-v4-dr-romanis-thresholds-2026-12-03)) |
| Sick-style alert on Dr. Romani's review | built as `two-nights-v1` after #330's evaluation: about 8x the detection of the reviewed proposal at the same firing; 1 in 1,000 not decidable on 51 people |
| Weekly label band | #301 missed 80% steady because real weeks drift (mostly resting heart rate), not the weights she approved; decide whether to widen the band (0.70 meets it on 30 and 21) or rescale, each with its own run |
| Review Jad's PRs | #265 and #270 are merged; #271 closed, replaced by structured team events (#246, #PRNUM); #295 and #303 are drafts |
| Decide what waits on the owner | the one-night message's width (live 0.5; the corrected rerun of #304 picks 1.0); the experimental weekly score (merged as isolated analysis in #300, with #301/#310 evaluations; no app/MCP exposure), and the evaluated but unbuilt sick-style alert (#302/#330) |
| The pilot report, for the team product | aggregates only, computed inside Railway; `python -m app.pilot_report` was written for the chat, so the team parts (weekly reports, check-ins, consents, syncs) are what to report |
| Agree the final version with Jad | one named revision, so his QA runs once on what is presented |
| Final technical report | results from [evaluation.md](evaluation.md) and [current.md](current.md), with Jad's sections |
| Demo script with failure cases, final rehearsal on production, the presentation, a `v1.0-demo` tag | Dec 1–4; team events are a type and dates since #PRNUM (#246) |

**Only if there is time:** a live Claude run through MCP against production (Codex ran once on
2026-11-27); write down why the live wear time is longer than Fitbit's; the briefing's
choice of priority on real data (a paid run, under $0.50, needs approval); the timezone test flake
from #263.

## Jad

Reliability, QA and security (15% of the grade). The drafts are in #265 and his first QA run, on
`4eea6c0`, is in #270.

The draft documents are indexed in [qa-preparation.md](qa-preparation.md). They retain their
preparation revisions and do not mark final-candidate checks as executed or close #246. The
evaluation checklist labels the retired individual assignments as history; only the team
product and the agreed AUBMC review belong to current preparation.

| What | Notes |
|---|---|
| ~~Fix #271 (#246, the note screen)~~ | Done differently (#PRNUM): no words are screened; an event is a type and dates with a private memo, and no reader gets the memo |
| Bring the drafts up to the final version | checkin-v3 and its consent pause, the team metric explorer, the real-data checks |
| Run, on the final version | the 30 security scenarios, 10 fault cases, 5 load stages (targets agreed first), 11 contract groups (10 original plus the explorer), the 20 app QA checks in light and dark mode, and a fresh clone through the README |
| Threat model and Failure Matrix | each row with its measured result |
| The AUBMC doctors' review | his examples and feedback record, adapted with Karim; the doctors' feedback recorded as given |
| His sections of the report, and the demo's failure cases | |


## Done since 2026-12-01

- [PR #307](https://github.com/assi09/Patterns/pull/307): weekly WHO-5, action follow-ups,
  supervisor survey and follow-up reads (individual check-in alerts are now HR-only, with no MCP tool),
  and event changes confirmed in the app ([who5.md](who5.md), [mcp.md](mcp.md)). Merged and
  deployed on 2026-12-02 with migrations 0047–0049, after #306 (Expo 58 patches).
- #296: simultaneous approvals and "send now" lock the row (LOAD-04 15/15 after the fix).
- The designed load-label extension, offline only: #308–#315
  ([extensions/load-label.md](extensions/load-label.md)). The health trigger stays today's rule.


## Completed supervisor acceptance evidence, 2026-12-03

Criterion 2's [completed local assessment](supervisor-acceptance-final-2026-12-03.md), candidate
`2165c37`: supervisor tool/schema/guidance fixes, twenty fresh request/state variants, 17
acceptable and three requiring review. Constructed LifeSnaps/PMData groups contain **real Fitbit
records**; workplace scenarios are **fully generated** and labelled. This is AI semantic review,
not human user validation. Both runs total $1.5148961 at subscription list price within $3;
no further model run is planned. This does not execute the broader final-release checklist,
deploy changes, or certify the separate direction-band work.


### Supervisor contract follow-up completed

[Latest measured evidence](supervisor-contract-followup-2026-12-03.md), `094335c`: 13/14
acceptable, one default-week generalization requiring review. General metadata distinguishes
counts from withheld averages, coverage from uncomputed sensitivity, and weekly tool defaults
from selected dates. Research groups contain **real LifeSnaps/PMData Fitbit records**; workplace
scenarios are **fully generated** and labelled. All three runs total $2.0540797 under the shared
$3 authorization. Criterion 2's bounded acceptance/review evidence is complete; merge remains
conditional on verification and the required backend/mobile checks. This is not release-wide
QA sign-off, production verification or human user validation.
