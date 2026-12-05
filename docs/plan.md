# What is left (team product)

Updated **2026-12-04**. Presentations are on **5 December**; December 1–4 are for the report, the
demo and the rehearsal. The product is the team product ([pivot.md](pivot.md)): a supervisor's
weekly team figures, the Monday briefing and coach, the team metric explorer, the MCP server, and
the check-in alert to HR only (`checkin-v4` with the two-night alert, live since 2026-12-03;
[escalation.md](escalation.md)). Production runs `main` `275f3e2` (2026-12-04). What is true now,
with the revision behind every result, is in [current.md](current.md); the working log is
[status.md](status.md).

The individual app (the chat and its experts, PHIA, memory, logging, reminders, personal
experiments) was retired on 2026-11-25. Its code stays behind `FA_PERSONAL_FEATURES` (off) with its
tests, and tag `v0.9-personal` holds it whole, but **none of its work is planned**: not the blind
grading of its answers, a fresh conversation set, PHIA or memory re-runs, or its deferred issues.
Its old plan is kept as history in [plan-individual-history.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/plan-individual-history.md).

Each item is its own small PR, per [AGENTS.md](../AGENTS.md).

## Karim

| What | Notes |
|---|---|
| Tell the pilot members who had check-in alerts on to agree again | `checkin-v4` merged 2026-12-03 (#329) and the two-night rule adds its own consent version (`checkin-v4+two-nights`): every earlier consent is paused until renewed; an alert already waiting keeps its deadline. One pilot membership had alerts on (production, 2026-12-03, counts only); on 2026-12-04 it is still paused on its older version ([pilot counts](current.md#the-pilot-counts-only-2026-12-04)) |
| ~~Deploy `checkin-v4`~~ | Live since 2026-12-03 20:21 with the two-night alert (#329, #332, with #326). Dr. Romani's thresholds, HR only ([evaluation.md](evaluation.md#checkin-v4-dr-romanis-thresholds-2026-12-03)) |
| Sick-style alert on Dr. Romani's review | built as `two-nights-v1` after #330's evaluation: about 8x the detection of the reviewed proposal at the same firing; 1 in 1,000 not decidable on 51 people |
| Weekly label band | #301 missed 80% steady because real weeks drift (mostly resting heart rate), not the weights she approved; decide whether to widen the band (0.70 meets it on 30 and 21) or rescale, each with its own run |
| Review Jad's PRs | #265, #270, #295, #303, #340 and #341 are merged; #271 closed, replaced by structured team events (#246, #346); #347 approved 2026-12-04, open |
| Decide what waits on the owner | the one-night message's width (live 0.5; the corrected rerun of #304 picks 1.0); the experimental weekly score (merged as isolated analysis in #300, with #301/#310 evaluations; no app/MCP exposure), and the evaluated but unbuilt sick-style alert (#302/#330) |
| ~~The pilot report, for the team product~~ | `python -m app.teams.pilot` (counts only: weekly reports, check-ins, consents, syncs), run inside Railway on 2026-12-04; results in [current.md](current.md#the-pilot-counts-only-2026-12-04) |
| Agree the final version with Jad | proposed: `488cebc`, the deployed app code; every matrix row and threat has a result on it. Left: an independent rerun of [technical-report.md section 5](technical-report.md#5-rerunning-the-main-result-and-a-failure-case) on it (criterion 13) |
| ~~Final technical report~~ | [technical-report.md](technical-report.md), final on `488cebc` (2026-12-04): remeasured results, errors grouped by consequence, how to rerun the main result and a failure case |
| Demo script with failure cases, final rehearsal on production, the presentation, a `v1.0-demo` tag | The captioned demo video is done ([docs/demo/patterns-demo.mp4](demo/patterns-demo.mp4), #351); team events are a type and dates since #346 (#246); left: rehearsal on production, the tag, refreshing the demo weeks the night before |
| ~~Load test on the ten-metric app~~ | done 2026-12-04 on `e648435`, mains power: 5/5 with the runner updated, 3/5 as first written ([evaluation.md](evaluation.md#run-again-on-the-ten-metric-release-2026-12-04)) |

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
| ~~Fix #271 (#246, the note screen)~~ | Done differently (#346): no words are screened; an event is a type and dates with a private memo, and no reader gets the memo |
| Bring the drafts up to the final version | checkin-v3 and its consent pause, the team metric explorer, the real-data checks |
| Run, on the final version | the 30 security scenarios, 10 fault cases, 5 load stages (targets agreed first), 11 contract groups (10 original plus the explorer), the 20 app QA checks in light and dark mode, and a fresh clone through the README |
| ~~Threat model and Failure Matrix~~ | Every row has a result on `488cebc` (2026-12-04), with a threat → control → test → final state table ([threat-model.md](threat-model.md#results-on-the-release-2026-12-04), [failure-matrix.md](failure-matrix.md#results-on-the-release-2026-12-04)) |
| The AUBMC doctors' review | his examples and feedback record, adapted with Karim; the doctors' feedback recorded as given |
| His sections of the report, and the demo's failure cases | |


## Done on 2026-12-05

- **The Monday investigation agent** (#360, deployed `24c3a52`): after the report, an agent
  investigates each team's week with read-only tools and writes "What the agent found" under the
  briefing, in the app and MCP; golden set held out 27/34 with no wrong or private finding. Run
  once on production (6 teams, 5 with checked findings, $0.045); the Monday job runs it from now
  on ([investigation-agent.md](investigation-agent.md)).
- **Rules pick the findings, the agent words the summary** (#366): a rule template over the
  agent's tools, committed before its run, passed 46/46 held-out cases against the agent's 39/46
  (never a wrong finding shown; the load cases were used to adjust the rules), so code now picks the findings every Monday, largest change first in
  members' own usual spread, and the agent's summary is kept only where they back it
  ([investigation-agent.md](investigation-agent.md#rules-against-the-agent)).
- **Suggestions from the team's own history** (#361): a team's own past change followed by a
  better week is suggested again, one that was not never is; fresh held-out cases 12/12.
- **Its own activity or its work** (#364): when load or recovery moved, code says whether that
  lined up with the team's own activity, its work calendar, both or neither, and the agent's
  summary leads with it; held out 12/15, shown 15/15 ([load-sources.md](load-sources.md)).
- The final technical report and the core documents updated for both.

- **The team's workouts** (#365): the sync reads Fitbit's exercise log as daily workout minutes,
  checked against Fitbit's own export, and the load breakdown names the team's workouts when they
  moved ([metrics.md](metrics.md#workouts), [load-sources.md](load-sources.md)).

## Done since 2026-12-03

- Deployed with `main` `275f3e2` (2026-12-04): `checkin-v4` and the two-night alert, HR only
  (#326, #329, #332); email switches and the "members stopped syncing" email (#335); Overview,
  Metrics and Actions with evidence and usual levels (#339, #343, #345); removing someone who
  left (#342); research-participant teams (#336); Grafana's alerts fitted to the team product,
  with the briefing-outcome fix in migration 0054 (#349); structured team events (#346, #350,
  migration 0055). See [current.md](current.md#production-on-2026-12-04).
- The captioned demo video (#351).
- The report, briefing, supervisor, score, sick-style alert and one-night evaluations rerun on
  the ten-metric app with zero breathing rates missing; every decision stands
  ([rerun-2026-12-04.md](rerun-2026-12-04.md)).
- The team pilot report, counts only (`python -m app.teams.pilot`).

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
