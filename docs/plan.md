# What is left (team product)

Updated **2026-11-29**. Presentations are on **5 December**; December 1–4 are for the report, the
demo and the rehearsal. The product is the team product ([pivot.md](pivot.md)): a supervisor's
weekly team figures, the Monday briefing and coach, the team metric explorer, the MCP server, and
the check-in alert to the supervisor and HR ([escalation.md](escalation.md)). What is true now,
with the revision behind every result, is in [current.md](current.md); the working log is
[status.md](status.md).

The individual app (the chat and its experts, PHIA, memory, logging, reminders, personal
experiments) was retired on 2026-11-25. Its code stays behind `FA_PERSONAL_FEATURES` (off) with its
tests, and tag `v0.9-personal` holds it whole, but **none of its work is planned**: not the blind
grading of its answers, a fresh conversation set, PHIA or memory re-runs, or its deferred issues.
Its old plan is kept as history in [plan-individual-history.md](plan-individual-history.md).

Each item is its own small PR, per [AGENTS.md](../AGENTS.md).

## Karim

### Supervisor MCP requests recorded 2026-12-02

Karim requested supervisor tools to read check-in alerts and manage existing events. These are
proposals, not implemented permissions. The [scope and open product decision](mcp.md#requested-supervisor-tools-not-implemented-2026-12-02)
keep the current boundaries explicit. Decide whether events are needed before implementing an
edit/cancel/reschedule/delete lifecycle; preserve action memory and existing records meanwhile.

| Request | Next step |
|---|---|
| Supervisor reads their permitted check-ins through MCP | Agree the assistant-disclosure/consent change; expose only already-sent alerts the current recipient may open, with email address and permitted status, never readings or reasons |
| Supervisor manages existing events through MCP | First decide whether to retain the event feature; if retained, agree identity/history, approval, concurrency and archive/delete behavior across app and MCP |

| What | Notes |
|---|---|
| Tell the pilot members who had check-in alerts on to agree again | checkin-v2 is live (#269); earlier consents are paused until renewed; an alert already waiting keeps its deadline |
| Review Jad's PRs | #265 and #270 on their own; #271 after the requested changes (#246) |
| The pilot report, for the team product | aggregates only, computed inside Railway; `python -m app.pilot_report` was written for the chat, so the team parts (weekly reports, check-ins, consents, syncs) are what to report |
| Agree the final version with Jad | one named revision, so his QA runs once on what is presented |
| Final technical report | results from [evaluation.md](evaluation.md) and [current.md](current.md), with Jad's sections |
| Demo script with failure cases, final rehearsal on production, the presentation, a `v1.0-demo` tag | Dec 1–4; the demo uses synthetic notes only until #246 is fixed |

**Only if there is time:** a live Claude run through MCP against production (Codex ran once on
2026-11-27); write down why the live wear time is longer than Fitbit's; the briefing's
choice of priority on real data (a paid run, under $0.50, needs approval); the timezone test flake
from #263; breathing rate and skin temperature in the explorer.

## Jad

Reliability, QA and security (15% of the grade). The drafts are in #265 and his first QA run, on
`4eea6c0`, is in #270.

The draft documents are indexed in [qa-preparation.md](qa-preparation.md). They retain their
preparation revisions and do not mark final-candidate checks as executed or close #246. The
evaluation checklist labels the retired individual assignments as history; only the team
product and the agreed AUBMC review belong to current preparation.

| What | Notes |
|---|---|
| Fix #271 (#246, the note screen) | ordinary team notes saved, private remarks refused, tested through the app and MCP (the review on #271) |
| Bring the drafts up to the final version | checkin-v2 and its consent pause, the team metric explorer, the real-data checks |
| Run, on the final version | the 30 security scenarios, 10 fault cases, 5 load stages (targets agreed first), 11 contract groups (10 original plus the explorer), the 20 app QA checks in light and dark mode, and a fresh clone through the README |
| Threat model and Failure Matrix | each row with its measured result |
| The AUBMC doctors' review | his examples and feedback record, adapted with Karim; the doctors' feedback recorded as given |
| His sections of the report, and the demo's failure cases | |
