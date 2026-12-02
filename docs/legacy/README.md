# The individual app: legacy documents

The individual app (a chat about one's own Fitbit data, with experts, PHIA, memory and logging)
was retired on 2026-11-25, when the product became the team product ([pivot.md](../pivot.md)).
Its code stays behind `FA_PERSONAL_FEATURES` (off) with its tests, tag `v0.9-personal` holds it
whole, and none of its work is planned ([plan.md](../plan.md)).

Its documents were moved here on 2026-12-03, word for word: only the link targets were updated.
For what is true now, see [current.md](../current.md).

## Sections moved out of the living documents

| File | Moved from |
|---|---|
| [current-individual.md](current-individual.md) | current.md: what the individual side was, its results and its limitations, as last measured |
| [evaluation-individual.md](evaluation-individual.md) | evaluation.md: PHIA, experts against none, the hybrid, memory, the retired supervisor chat, whole conversations, the verifier, the router and RAG |
| [architecture-individual.md](architecture-individual.md) | architecture.md: the per-person screen and report, the agent, the verifier, confirmed actions, memory and context, its boundaries |
| [product-individual.md](product-individual.md) | product.md: the screens, logging, personal experiments, the morning check-in, which data is trusted, experts, routing, asking, what the agent may do, open and never-built parts |
| [test-results-individual.md](test-results-individual.md) | test-results.md: every test of the chat, until 2026-11-25 |

## Feature pages, plans and test plans

| File | What it is |
|---|---|
| [typed-requests.md](typed-requests.md) | The chat's structured request format and its validation (PR #195) |
| [agent-actions.md](agent-actions.md) | Food and workout logging through the chat, confirmed by a tap |
| [workouts.md](workouts.md) | Workout types, the metrics each gets and their Google fields |
| [ui-plan.md](ui-plan.md) | The individual app's UI plan (Today, Journal, Ask, Reminders) |
| [plan-individual-history.md](plan-individual-history.md) | The individual app's plan, until 2026-11-25 |
| [evaluation-plan.md](evaluation-plan.md) | How each part of the agent was to be defended, before the pilot |
| [testing-plan.md](testing-plan.md) | The testing plan to the demo, for the chat |
| [fitbit-scenario-bank.md](fitbit-scenario-bank.md) | Dated scenarios and answer keys from PMData and LifeSnaps, for the chat |

## Audits and reviews of PR #195 (2026-11-19 to 22)

| File | What it is |
|---|---|
| [independent-audit-v3-handoff.md](independent-audit-v3-handoff.md) | Agent audit after the PHIA repair |
| [independent-audit-v4-handoff.md](independent-audit-v4-handoff.md) | Independent audit, 2026-11-19 |
| [independent-audit-v5-handoff.md](independent-audit-v5-handoff.md) | Independent audit, 2026-11-20 |
| [independent-audit-v6-handoff.md](independent-audit-v6-handoff.md) | Fresh live audit, 2026-11-20 |
| [independent-audit-v7-request.md](independent-audit-v7-request.md) | Audit request after the redesign |
| [independent-audit-689fa7c-handoff.md](independent-audit-689fa7c-handoff.md) | Audit of `689fa7c`, 2026-11-21 |
| [independent-audit-b3d64ca-handoff.md](independent-audit-b3d64ca-handoff.md) | Audit of `b3d64ca`, 2026-11-21 |
| [independent-audit-9228fe6-handoff.md](independent-audit-9228fe6-handoff.md) | Live audit of `9228fe6` |
| [independent-audit-a196c6d-handoff.md](independent-audit-a196c6d-handoff.md) | Live audit at `a196c6d` |
| [independent-audit-b730fda-handoff.md](independent-audit-b730fda-handoff.md) | Live audit at `b730fda` |
| [independent-audit-bcdb0ff-handoff.md](independent-audit-bcdb0ff-handoff.md) | Review of `bcdb0ff`, 2026-11-22 |
| [independent-audit-e1c1eec-handoff.md](independent-audit-e1c1eec-handoff.md) | Review and matched-reader comparison of `e1c1eec`, 2026-11-22 |
| [independent-audit-910da27-preflight.md](independent-audit-910da27-preflight.md) | Preflight of the final audit |
| [independent-audit-910da27-final.md](independent-audit-910da27-final.md) | Final audit of PR #195, 2026-11-22 |
| [audit-v3-live-review.md](audit-v3-live-review.md) | Live implementation review, 2026-11-19 |
| [audit-v3-fix-review.md](audit-v3-fix-review.md) | Review of the audit fixes, 2026-11-19 |
| [pr-195-40baaee-offline-review.md](pr-195-40baaee-offline-review.md) | Offline review at `40baaee` |
| [pr-195-462f700-offline-review.md](pr-195-462f700-offline-review.md) | Offline review at `462f700` |
| [pr-195-general-repair-plan.md](pr-195-general-repair-plan.md) | General repairs before the next audit |
| [pr-195-v5-reliability-plan.md](pr-195-v5-reliability-plan.md) | Reliability plan after audit v5 |
| [pr-195-followup-issues.md](pr-195-followup-issues.md) | Deferred issues after the final audit, each marked fixed, partly fixed or open |
| [a196c6d-root-causes-and-fix-plan.md](a196c6d-root-causes-and-fix-plan.md) | Why the same failures recurred |
| [acceptance-structured-requests.md](acceptance-structured-requests.md) | Acceptance criteria for the redesign |

## Reader and replay runs

| File | What it is |
|---|---|
| [reader-replay-2026-11-19.md](reader-replay-2026-11-19.md) | What the request reader read on the v4 audit's misses |
| [reader-smoke-2026-11-19.md](reader-smoke-2026-11-19.md) | Smoke run of the clause reader |
| [fitbit-replay-results.md](fitbit-replay-results.md) | The core workflow replay on public Fitbit histories, 2026-11-22 |
| [evaluation-practice-scenarios.md](evaluation-practice-scenarios.md) | Six practice scenarios for that replay |

## Dated plans and logs

| File | What it is |
|---|---|
| [roadmap.md](roadmap.md) | The October roadmap |
| [next-session.md](next-session.md) | An archived handoff from 2026-11-11 |
| [progress-2026-11-17.md](progress-2026-11-17.md) | The record of 2026-11-16 and 17 |
