> Held design notes for draft #300. Not part of #298; retain for the final project report.

# Five-metric weekly score: design review

Prepared 2026-12-02 from the supplied improvement handoff and score-evidence draft. This is
an experimental proposal, not a product score, calibration result or expert review.
The [fixed briefing](fixed-five-brief.md) displays five metrics separately. The existing
daily `recovery_score` in [day.py](../backend/app/analysis/day.py) averages available personal
percentile inputs; replacing it with a weekly z-score would change its meaning and is not a
routine extension of the same statistic.

**Follow-up, 2026-12-02:** Karim supplied synthetic baseline daily SDs (HRV 6 ms, resting heart
rate 2 bpm, sleep 30 min, breathing rate 0.5/min, steps 1,500), alongside the original means.
The isolated implementation and locked worked examples are in
[PR #300](https://github.com/assi09/Patterns/pull/300), commit `2769f43`:
[specification and arithmetic](https://github.com/assi09/Patterns/blob/2769f43/docs/experimental-weekly-score.md).
Its 43 tests pass with 100% module coverage; the combined daily/weekly score selection passes
59/59 (`cd backend && ../.venv/bin/python -m pytest tests/test_scores.py tests/test_weekly_score.py -q`).
This resolves the missing arithmetic inputs, not empirical calibration or expert ratings.
The original audit below retains why the handoff alone was insufficient.

## Proposed experiment, not a product decision

The handoff proposes a clipped, weighted mean of personal weekly standardized changes:
HRV 30%, resting heart rate 25%, sleep 25%, breathing rate 10%, steps 10%, capped at ±2
per metric, with a class boundary of ±0.5 and at least three available metrics. Those exact
weights, cap, minimum and boundaries are unverified design choices. No such score should
drive alerts or enter the app/MCP as an established measure.

## Inputs and choices needed before a reproducible implementation

| Issue | Why it matters | Required decision |
|---|---|---|
| Baseline variability was missing | A mean alone cannot determine `(week mean − baseline mean) / baseline SD` | Resolved for synthetic arithmetic by Karim's supplied SDs; real-data coverage remains a separate requirement |
| Cases A–G have supplied classes | Their classes were not derivable from the original means alone | Formula-derived classes now match all seven proposed classes; A–D numeric estimates differ. These are designed examples, not an independent empirical test |
| Missing or constant baseline | Zero/near-zero SD can yield undefined or extreme changes | Specify coverage, variability floors and unavailable output rules before looking at outcomes |
| Missing metric weights | Keeping three weights without renormalizing changes the scale | Specify renormalization and whether essential signals must be present |
| Direction | A lower breathing rate or more steps/sleep is not universally better | Justify each directional rule and label output as change in readings, without a medical or universal wellbeing interpretation |
| Correlated inputs | Sleep, HRV and resting heart rate may reflect overlapping changes | Compare equal weights and leave-one-out variants; do not call correlation a known causal mechanism |
| Calibration and evaluation | Selecting a band on all participants and reporting performance on the same people is optimistic | Freeze targets, split by participant, tune on development only, then evaluate held out once |
| Repeated weeks | Overlapping windows are dependent | Report participants and eligible person-weeks; quantify uncertainty with participant-level resampling where applicable |

The handoff alone did not establish that E lands exactly on −0.5. The supplied SDs now make it
reproducible, and the inclusive boundary is tested. No expert-agreement rate is claimed.
The proposed work-load recommendation pipeline is also future work, not a working prototype.

## Source audit required

The supplied evidence draft explicitly says it was based on abstracts and excerpts. It then
claims that the weights and band were calibrated and reviewed; no such results or answers were
supplied. Do not carry that sentence into the technical report.

Before adopting its literature claims, inspect full primary sources and record population,
measurement, effect, limits and the exact design choice supported. Usage frequencies across
commercial scores do not establish optimal weights. Evidence about athletes, individual daily
readings or associations does not by itself validate an employee weekly composite or the
proposed ordering of five metrics. Vendor claims should remain attributed to the vendor.

## Work that can proceed after the specification is frozen

1. The isolated function and arithmetic tests are prepared in #300, leaving the daily recovery
   score, current alerts and API unchanged. Available weights are renormalized, no class is
   given below three metrics, and invalid SDs are refused; these are explicit experimental rules.
2. The proposed denominator remains the daily SD. Variation of weekly means is an alternative
   to evaluate, not an interchangeable statistic or a demonstrated conservative guarantee.
3. Freeze the dataset split, target, perturbations, planted changes and reporting rules before
   running real-data analysis. Publish negative findings as well as successes.
4. Obtain independent ratings on locked cases before showing computed classes. Seven cases can
   reveal disagreements; agreement on them cannot establish general validity.

The [meeting/review record in #298](https://github.com/assi09/Patterns/pull/298) and [alert-review packet in #298](https://github.com/assi09/Patterns/pull/298)
tracked the questions then unanswered; Dr. Romani answered on 2026-12-03 ("all reasonable" for the
weights, [expert-feedback.md](expert-feedback.md)). No model run, expert contact or health-data
export was performed for this design review.
