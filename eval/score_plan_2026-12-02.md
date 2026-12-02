# Frozen plan: the experimental weekly score on the 51 LifeSnaps people (2026-12-02)

Committed before `eval/score_real.py` is written or run. Nothing here may change after the
results are seen. A missed target is reported as missed. A second run with different values is
allowed only as a separately labelled run, never as a replacement for this one.

## What is tested

`app.analysis.weekly_score.weekly_score` with `DEFAULT_WEEKLY_SCORE` exactly as in PR #300
(`d8e4d3a`): HRV 0.30 (+1), resting heart rate 0.25 (−1), time asleep 0.25 (+1), breathing rate
0.10 (−1), steps 0.10 (+1); cap 2.0; band 0.5; at least 3 metrics. The script calls the function.
It does not reimplement the score, and it does not change any product code, weight or band.

## Data

- **People:** everyone `real_data.load_lifesnaps()` returns (LifeSnaps, Fitbit Sense, 2021),
  which has been 51 people since 2026-11-26. All 51 are evaluated once. Nothing is tuned, so there
  is no held-out split.
- **Columns:** `hrv_ms` (rmssd), `resting_hr`, `sleep_minutes` (minutesAsleep),
  `respiratory_rate` (full_sleep_breathing_rate), `steps`, as the loader maps them. Zeros in
  steps, sleep, HRV and resting heart rate are already treated as missing by the loader.
- PMData is not used: it has no HRV or breathing rate, so it cannot have three of the five
  metrics.

## Person-weeks and what counts as available

These caller rules are design choices fixed now. The #300 function leaves coverage to its caller.

- **A person-week** is a check on day `d`. The first check is 35 days after the person's first
  day, and then every 7 days while `d` is on or before their last day, as in
  `eval/checkin_real.py`. The week is the 7 days ending on `d`; the baseline is the 28 days before.
- **A metric is available for a week** when it has a value on at least **4 of the 7** week days,
  **and at least 14 of the 28** baseline days, **and** a baseline daily SD (sample SD, ddof=1)
  above zero.
  - Week mean = the mean of the week days that have a value.
  - Baseline mean and daily SD come from the baseline days that have a value.
- **Classifiable (eligible)** means at least 3 metrics are available, so the main config returns a
  class. Only eligible person-weeks enter checks a–e.

## Checks and targets

**a) Band. Target: at least 80% of eligible ordinary person-weeks are "steady".**
- Report the share of worse, steady and better, with counts.
- Report the number of eligible person-weeks and of people with at least one eligible week.
- Also report the distribution of the weighted change: median, 5th and 95th percentiles, and the
  share at or beyond ±0.5 and ±1.0.

**b) Weight sensitivity. Target: under 5% class changes for each of the 10 perturbations.**
- For each metric, move its weight +0.10 and then −0.10.
- Rescale the other four in proportion so the five weights still sum to 1:
  `w_j' = w_j × (1 − w_i') / (1 − w_i)`.
- Band, cap and minimum stay the same.
- **A weight that reaches 0** (steps −0.10, breathing −0.10) means that metric is removed from
  the config, since a zero weight is invalid there. That makes it the same computation as leaving
  that metric out (check d).
- **Class change:** the share of eligible person-weeks (eligible under the main config) whose
  class differs from the main class. A week that has no class under the variant counts as a
  change, and is also reported separately.
- The target applies to each of the 10 perturbations separately. Every perturbation is reported,
  including those that remove a metric.

**c) Equal weights (0.2 each).** Report only; no target.
- Report the share of eligible person-weeks with the same class, and the 3×3 table of main class
  against equal-weight class.

**d) Leave one metric out.** Report only; no target.
- For each of the five metrics, remove it from the config and rescale the other four to sum to 1.
- Report the share of eligible person-weeks whose class changes, as a 3×3 table, and the number
  that become unclassifiable (minimum stays 3).

**e) Planted change.** Report only; no target.
- Plant on every eligible person-week whose main class is not "worse". Change all 7 week days and
  leave the baseline untouched.
- Three sizes, each moving three metrics in their worse direction at once (sizes as in
  `eval/checkin_real.py` for sleep and resting heart rate, and `eval/unusual_night.py` for HRV):

| Size | Time asleep | HRV | Resting heart rate |
|---|---|---|---|
| small | −30 min | −5 ms | +3 bpm |
| medium | −60 min | −10 ms | +5 bpm |
| large | −120 min | −15 ms | +10 bpm |

- Planted values are clipped at 0 for time asleep and HRV. Only days that already have a value are
  changed, so availability does not change.
- Report the share whose class becomes "worse", by size. Also report the share planted over all
  eligible weeks, counting weeks that were already "worse" as found, so both denominators appear.

**f) Too little data.** Report only; no target.
- Person-weeks checked against eligible person-weeks.
- People with no eligible week.
- For each metric, the share of checked person-weeks in which it is available.
- The number of eligible weeks that rest on exactly 3 or 4 metrics rather than 5.

## Integrity checks in the script

- **Recompute check:** on 200 eligible weeks drawn with a fixed seed (20261202), recompute the
  class by hand (weighted clipped z over available weights) and require it to equal the
  function's class.
- **Privacy:** the results file holds counts, shares and distribution percentiles over all
  person-weeks only. It holds no per-person value and no participant id.
- **Provenance:** the results record this plan's commit hash, the script's commit, the command
  and the date.

## What it cannot show

- The weeks are unlabelled. "Steady" on ordinary weeks shows that the band is quiet on these
  people, not that those weeks were truly unchanged.
- Planted changes move three metrics at once on every day, so they overstate how clearly a real
  change shows.
- These are 2021 Fitbit Sense readings, not the live Google API.
- None of this validates the weights clinically.

Results: `eval/results/score_real_2026-12-02.json`. Command, from the repository root:
`PYTHONPATH=backend:eval python eval/score_real.py`.
