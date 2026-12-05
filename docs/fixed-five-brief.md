# Fixed weekly briefing (2026-12-01)

Implements D1 and D3 of [the decisions](decisions-2026-12-01.md). Every ready report's
briefing starts with HRV, time asleep, resting heart rate, steps, and breathing rate, in that
order. Breathing rate is now in `TEAM_METRICS`: new weekly reports compute its comparison with
each member's own preceding 28 days and include it in the same multiple-testing correction.
The report now has ten metrics in its weekly test family; historical nine-metric evaluation
results still describe the revisions where they were measured. The temporary Recovery slot is
removed. With fewer than five eligible breathing-rate contributors, the fifth slot says "not enough data"; it never substitutes Recovery.

Breathing rate is a weekly report metric only: no new group-alert cutoff or direction labelled
good or bad is introduced. Rolling group alerts keep their previous metric family and
correction. Without a chosen floor, breathing rate stays in weekly sections and scan evidence
rather than the alert-qualified priority list. A future alert or priority would need an explicit,
separately evaluated floor. Existing stored reports and briefings are not rewritten.

The app API displays every ready report, including older ones and reports without a saved
briefing, through the current five-slot layout using that report's stored sections, priorities
and evidence. Missing historical metrics say "not recorded in this report"; no current data or
roster is substituted. The original briefing date (or report creation date) is retained.
Evidence-backed stored calendar context is kept; old predictions and proposal sentences are
omitted from the displayed brief. Existing decisions remain on the team board for the supervisor
to decide. This read-only presentation requires deploying the updated backend, with no database
backfill or email resend.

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

**The investigation agent is separate** (since 2026-12-05,
[investigation-agent.md](investigation-agent.md)): after the briefing is made, an agent may add
"What the agent found" (since #366 "What stood out": findings picked by fixed rules, the summary
worded by the agent), kept under its own key in the report and shown under the briefing. It never
changes the five slots, which stay code's alone.

`brief(..., legacy=True)` retains the old highlight selection and event matching for the
frozen comparison and historical tests; production callers do not pass it. Existing stored
briefings are not rewritten, and repeated calls do not create duplicates. No survey or decision
memory behavior is changed here.

The [frozen comparison plan](../eval/plan_brief_compare_2026-12-01.md) remains pending:
implementation tests do not establish comparative coverage, relevance, stability or cost on
real teams. No paid comparison has been run for this change.
