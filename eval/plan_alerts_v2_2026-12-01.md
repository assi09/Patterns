# Second frozen plan for the one-night rule (D4b), made after the first failed

**Read this as a second attempt.** The first plan (`eval/plan_alerts_2026-12-01.md`, section B) was
frozen and run on the tuning set only. It failed there, so this plan was written afterwards, with
that result known. It is committed before anything in it is run. The held-out people have not
been looked at by either plan.

## Why the first plan failed

Tuning set, `eval/results/unusual_night_unusual-night-v1_tuning_2026-12-01.json`. The rule fired
when 2 of 4 signals were far on one night.

| FAR | Ordinary nights fired (budget 1 in 30) | Medium plant found | Resting HR +8 alone (limit 1 in 100) |
|---|---|---|---|
| 0.5 | 29/1,015 (2.9%) | 374/986 | 64/979 (6.5%) |
| 1.0 | 17/1,015 (1.7%) | 322/998 | 46/991 (4.6%) |
| 1.5 | 9/1,015 (0.9%) | 216/1,006 | 32/999 (3.2%) |
| 2.0 | 5/1,015 (0.5%) | 110/1,010 | 20/1,003 (2.0%) |

Every candidate met the firing budget, and every one failed "one signal must not be enough". With
2 of 4, a resting heart rate jump fires whenever any other signal happens to be far that night,
which is 2-6% of nights. So no rule from the first plan ships.

## The one change

**At least 3 of the 4 signals** must be far on the night, and a night is **eligible** when at
least 3 signals have a reading and a usual range.

Everything else is the first plan unchanged:
- the signals, directions and floors;
- the 28 nights before, needing at least 14;
- the candidates `FAR` in {0.5, 1.0, 1.5, 2.0};
- the three planted sizes and resting heart rate +8 alone;
- the budget of at most 1 in 30 ordinary eligible nights, and the alone limit of at most 1 in 100;
- the choice: most medium plants on the tuning set, ties to fewer firings;
- the tuning and held-out split.

## Conditions, all fixed now

1. **Admissible** on the tuning set: fires on at most 1 in 30 eligible ordinary nights, **and**
   resting heart rate +8 alone fires on at most 1 in 100 of those nights.
2. **It can fire at all.** It needs three signals on the same night, so missing nights may leave
   it almost no eligible nights. On the tuning set the chosen candidate must have at least
   10 eligible people, and must find at least 10% of medium planted changes. Eligible nights and
   people are reported next to the first plan's 1,015 nights and 20 people.
3. **Held out, run once** after the choice. If its ordinary firing is above 1 in 30, or resting
   heart rate alone fires above 1 in 100, nothing ships.

**One attempt only.** If any condition fails, no one-night rule ships. Both plans and both
results are reported. There is no third plan.

## What it can and cannot show

The first plan's limits all apply:
- no night is labelled ill;
- the readings come from 2021 Fitbit devices, not today's Google API;
- LifeSnaps' temperature column has an unverified scale;
- nothing here shows a benefit.

Requiring three signals should cut chance firings. It will also miss changes that move only two
signals. The planted changes move all four, so they overstate how often a real change is found.

Results: `eval/results/unusual_night_unusual-night-v2_<date>.json`.
