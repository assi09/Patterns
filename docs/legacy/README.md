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

The audit reports, review notes and repair plans of PR #195 (the chat's structured requests) were
removed from the tree on 2026-12-03; they are kept unchanged in tag
[`v0.9-personal`](https://github.com/assi09/Patterns/tree/v0.9-personal/docs). Their spend is in
[costs-individual.md](costs-individual.md), and the chat's last record and open issues in
[status-individual.md](status-individual.md).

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
| [progress-2026-11-17.md](progress-2026-11-17.md) | The record of 2026-11-16 and 17 |
