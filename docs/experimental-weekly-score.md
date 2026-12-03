# Experimental weekly score (2026-12-02)

**Proposed and uncalibrated.** Implemented only as an isolated analysis function in
[weekly_score.py](../backend/app/analysis/weekly_score.py). It is not connected to the existing
daily recovery score, reports, alerts, app or MCP. The values below are synthetic design
assumptions supplied by Karim, not data from a participant or a clinician's recommendation.

**Expert review, 2026-12-03.** Dr. Maya Romani reviewed the weights (HRV 30%, resting heart rate
25%, sleep 25%, breathing 10%, steps 10%) and the worked example in writing: "all reasonable"
([expert-feedback.md](expert-feedback.md)). The weights are kept. Her answer reviews the design;
it is not a case rating, a calibration or evidence that the label is correct. The 51-person run is
in [evaluation.md](evaluation.md) (#301, #310).

## Frozen worked-example assumptions

| Metric | Usual mean | Day-to-day SD | Weight | Sign |
|---|---:|---:|---:|---:|
| HRV | 45 ms | 6 ms | 0.30 | +1 |
| Resting heart rate | 58 bpm | 2 bpm | 0.25 | −1 |
| Time asleep | 420 min | 30 min | 0.25 | +1 |
| Breathing rate | 15.0/min | 0.5/min | 0.10 | −1 |
| Steps | 8,000 | 1,500 | 0.10 | +1 |

For each metric, `z = sign × (week_mean − usual_mean) / baseline_daily_SD`, clipped to
[−2, +2]. Sum the weighted clipped changes. Classes are **worse ≤ −0.5**, **better ≥ +0.5**,
otherwise **steady**. Classification uses the unrounded value. Weights, directions, band, cap
and minimum metric count live in one immutable `WeeklyScoreConfig`.

The weekly mean is deliberately divided by the **daily SD**, not a standard error or the SD
of weekly means. Weekly means often vary less than individual days, making this denominator
more conservative under that assumption; the relation depends on temporal dependence and is
not a measured guarantee here. Using the variation of weekly means is a different design to
compare before calibration. None of these calculations is a significance test.

## Worked cases and arithmetic correction

Inputs list HRV / resting heart rate / sleep minutes / breathing rate / steps. The exact
expected values are specified as fractions in [unit tests](../backend/tests/test_weekly_score.py),
independently checked with decimal arithmetic before implementation. The proposal's estimates
for A–D differ from the stated formula; all seven proposed classes agree with the computation.

| Case | Synthetic weekly means | Computed change (6 decimals) | Class |
|---|---|---:|---|
| A | 38 / 61 / 378 / 15.4 / 8,200 | −1.141667 | worse |
| B | 46 / 58 / 426 / 15.0 / 7,800 | +0.086667 | steady |
| C | 52 / 56 / 444 / 14.8 / 8,500 | +0.873333 | better |
| D | 41 / 58 / 438 / 15.0 / 8,000 | −0.050000 | steady |
| E | 45 / 58 / 360 / 15.0 / 8,000 | −0.500000 | worse |
| F | 45 / 58 / 420 / 15.0 / 4,000 | −0.200000 | steady |
| G | 39 / 62 / 420 / 15.0 / 8,000 | −0.800000 | worse |

E is on the inclusive boundary by construction: sleep's clipped change of −2 contributes
exactly −0.5 at weight 0.25, with the other changes zero. Tests also check the upper boundary
and values just inside each boundary. These examples check arithmetic, not empirical validity.

## Missing inputs and evidence

Following the proposed minimum of three metrics, absent/`None` summaries omit the metric;
available weights are renormalized to sum to one. This partial-data rule is an explicit
experimental choice, not an expert recommendation. Fewer than three metrics yields insufficient
evidence, no score and no class. Zero/negative SD, nonfinite values, unknown metrics and invalid
configuration raise `ToolError`. No variability floor is inferred from the data.

The function accepts a 7-day target and the immediately preceding 28-day baseline, and returns
an `Evidence` record with windows, configuration, each used summary/change, missing metrics,
available weight, score and class. `n` counts metrics, not days or people. The caller must verify
coverage before supplying summary statistics; this helper cannot infer it from means and SDs.

## Evaluation still needed

Freeze a participant-level development/held-out split and acceptance targets before any
calibration, sensitivity checks, equal-weight comparison, leave-one-out or planted-change run.
Preserve initial outcomes and retests. Obtain independent expert case ratings before revealing
the computed classes. Agreement on seven designed examples would not validate a general score.

The supplied literature draft has not been adopted as verified evidence for weights or metric
direction. More sleep/steps or lower breathing rate are not universal improvements. Here the
signs and class names implement the proposed convention only; the composite does not measure
health, stress or a condition. It must not be used to compare or rank people.

Reproduce arithmetic tests from the repo root:

```bash
cd backend && ../.venv/bin/python -m pytest tests/test_weekly_score.py -q
```
