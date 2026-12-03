# Frozen plan: when should the health side of "decrease" fire? (2026-12-02)

**An offline comparison only.** It changes no product code, and the label, the formula and the
decrease rule in the repository stay as they are. This plan is committed before
`eval/health_rule_compare.py` is written or run, and it does not change after the results are
seen. A missed target is reported as missed.

## What is compared

The designed recommendation says DECREASE only when health is worse and load is not minimal. This
plan tests only the health side, as if load were never minimal. Health and load are tested
separately because no paired data exist.

- **Weekly label:** `weekly_score` with `DEFAULT_WEEKLY_SCORE`, exactly as in #300 and #301.
- **Person-weeks:** everything exactly as in `eval/score_real.py` (#301):
  - the same 51 LifeSnaps people;
  - the same weekly checks: the first 35 days after a person's first day, then every 7 days;
  - the same availability rules.
- **"Last week"** is the check 7 days earlier.

| Version | Health side of "decrease" fires on a week when |
|---|---|
| **A** (today's design) | the week's class is "worse" (weighted change ≤ −0.5) |
| **B** | the week is "worse" **and** last week was "worse" |
| **C** | the weighted change is ≤ **−1.0** (the label itself keeps its ±0.5 band) |

- **First-week handling for B:** if last week has no class (it is the person's first check, or it
  had fewer than 3 metrics), B does not fire. The number of eligible weeks this affects is
  reported.

## Targets (the owner's, fixed now)

- **Firing on ordinary weeks: at most 10%.**
  - The rate is fires ÷ eligible person-weeks, on the recorded data with nothing planted.
  - Eligible means classifiable under the main config, as in #301.
- **Catching planted drops: at least 70%.**
- **Tie-break:**
  - If more than one version meets both targets, the simpler one is preferred, in this order: A
    (unchanged), then C (one number changed), then B (needs last week).
  - If none meets both, that is the result.

## Planted drops

- **Size:** the #301 "medium": time asleep −60 min, HRV −10 ms, resting heart rate +5 bpm,
  together. Time asleep and HRV are clipped at 0. Breathing rate and steps are unchanged.
- **Duration:** **2 weeks**, the 14 days of two consecutive checks.
  - The change is made to the recorded daily values.
  - The second week's baseline therefore contains the planted first week, as it would in real
    use.
  - Only days that already have a value change.
- **Where:** on every pair of consecutive checks whose two weeks are both classifiable and neither
  is "worse" before planting. The same pairs are used for all three versions.
- **Caught** means the version fires in the first or the second planted week. For each version, the
  plan reports:
  - caught in week 1;
  - caught first in week 2;
  - not caught.

  This shows B's one-week delay: B can fire at the earliest in week 2.
- **Report only, no target:** the same for the #301 "small" and "large" sizes.

## Also reported

- For each version, the fires on ordinary weeks by person: median and maximum per person. No
  person id is reported.
- A by-hand recomputation of the three versions on 200 eligible weeks (seed 20261202).

## What it cannot show

- The weeks are unlabelled. A fire on an ordinary week is reported as a fire, not as a mistake.
- Planted drops move three metrics together for exactly 2 weeks.

Results: `eval/results/health_rule_compare_2026-12-02.json` (counts and shares only). Command,
from the repository root: `PYTHONPATH=backend:eval python eval/health_rule_compare.py`.
