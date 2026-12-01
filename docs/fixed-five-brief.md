# Fixed weekly briefing (2026-12-01)

Implements D1 and D3 of [the decisions](decisions-2026-12-01.md). Every ready report's
briefing starts with HRV, time asleep, resting heart rate, steps, and Recovery, in that order.
Recovery is the temporary fifth metric specified by D1: when `respiratory_rate` joins
`TEAM_METRICS`, breathing rate takes that slot. Adding it to the explorer alone does not
change the weekly report's metric set.

Within each slot, the briefing retains that metric's existing priority finding when available
and the weekly section has enough contributors. Otherwise it reuses the weekly section's fixed
text and evidence, including steady readings and "not enough data" sections. This keeps a
sustained change visible even when recent weeks already reflect the changed level. It adds no statistical test and does not lower the
five-person minimum. An older report missing a metric gets a missing-data slot with no invented
figure or evidence. A section referring to missing evidence is rejected.

No model chooses highlights or matches events in the production briefing. Calendar context
remains deterministic. `weekly --agent` still requests a briefing for compatibility, but no
longer constructs a model client or requires model credentials for it. `--narrate` remains a
separate, optional model-written report mode. AgentOps counts `fixed_metrics` briefings in
the existing `code_only` result and successful-briefing totals.

`brief(..., legacy=True)` retains the old highlight selection and event matching for the
frozen comparison and historical tests; production callers do not pass it. Existing stored
briefings are not rewritten, and repeated calls do not create duplicates. No survey or decision
memory behavior is changed here.

The [frozen comparison plan](../eval/plan_brief_compare_2026-12-01.md) remains pending:
implementation tests do not establish comparative coverage, relevance, stability or cost on
real teams. No paid comparison has been run for this change.
