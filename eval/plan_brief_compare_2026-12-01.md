# Frozen plan: the old brief against the new one (D1, D3, D8 of the 2026-12-01 decisions)

Committed before the new brief is built, as [docs/decisions-2026-12-01.md](../docs/decisions-2026-12-01.md)
(D8) asks. The brief is Codex's part of the work; this plan fixes what will be measured so the
result cannot be chosen after seeing it.

## The two briefs

- **Old:** the current Monday brief (`backend/app/teams/briefing.py`). Code ranks the weekly
  report's findings, and one model call (`SELECT`) keeps the first and up to two more.
- **New:** the same five metrics every week, in a fixed order, with no model choosing. The five
  are HRV, time asleep, resting heart rate, steps, and breathing rate once it is a team metric;
  until then Recovery. A metric with fewer than 5 people shows "not enough data" and is not
  dropped. Weekly is the headline.

## Weeks

1. **Real:** the 320 team-weeks of the 11 real-data teams (`eval/varied_teams.py`). On these, 147
   of the 149 ready weeks have nothing to say, so the briefs will mostly agree. The difference
   shows in the weeks with findings.
2. **Synthetic:** 24 multi-finding team-weeks built with a fixed seed. Before either brief is run,
   each week is labelled with the findings a supervisor should see. The labels are committed with
   the generator, before the run.

## Measures, all computed by code

| Measure | Definition |
|---|---|
| Coverage | Share of the five metrics present in the brief, as a figure or as "not enough data" |
| Misses | On synthetic weeks: labelled findings the brief does not show |
| Noise | On synthetic weeks: items shown that are not labelled |
| Stability | Overlap of the metrics shown in consecutive weeks of one team (Jaccard) |
| Silence | Share of metric-weeks shown as "not enough data" |
| Cost | Model calls per brief, and their cost at the logged price |
| Difference rate | Share of weeks where the two briefs show different metrics |

**The old brief's model calls** go through the app's own model layer, on the paid budget. That
means about 2 real weeks with findings plus 24 synthetic, so about 26 calls. The cost is recorded
in `docs/costs.md`. Tests and CI use a stub.

## Reporting, fixed now

- The result is reported whichever brief does better on each measure.
- **What it can show:** whether the fixed five is more consistent, cheaper, and how much it
  misses or adds on labelled weeks.
- **What it cannot show:** that supervisors decide better with either brief.
- The synthetic labels are ours, so the miss and noise rates measure agreement with our labels,
  not with a supervisor.

Results: `eval/results/brief_compare_<date>.json`, counts only.
