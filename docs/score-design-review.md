# Five-metric weekly score: design review

Prepared 2026-12-02 from the supplied improvement handoff and score-evidence draft. This is
an unresolved proposal, not an implemented score, calibration result or expert review.
The [fixed briefing](fixed-five-brief.md) displays five metrics separately. The existing
daily `recovery_score` in [day.py](../backend/app/analysis/day.py) averages available personal
percentile inputs; replacing it with a weekly z-score would change its meaning and is not a
routine extension of the same statistic.

## Proposed experiment, not a product decision

The handoff proposes a clipped, weighted mean of personal weekly standardized changes:
HRV 30%, resting heart rate 25%, sleep 25%, breathing rate 10%, steps 10%, capped at ±2
per metric, with a class boundary of ±0.5 and at least three available metrics. Those exact
weights, cap, minimum and boundaries are unverified design choices. No such score should
drive alerts or enter the app/MCP as an established measure.

## Inputs and choices needed before a reproducible implementation

| Issue | Why it matters | Required decision |
|---|---|---|
| Missing baseline variability | A mean alone cannot determine `(week mean − baseline mean) / baseline SD` | Supply 28 synthetic baseline values or a specified mean, SD and day count per metric |
| Cases A–G have supplied classes | The classes cannot be derived from the supplied means without SDs; choosing SDs to obtain them would make a circular test | Label those classes as proposed expectations, freeze independently specified inputs and compute actual classes before expert ratings |
| Missing or constant baseline | Zero/near-zero SD can yield undefined or extreme changes | Specify coverage, variability floors and unavailable output rules before looking at outcomes |
| Missing metric weights | Keeping three weights without renormalizing changes the scale | Specify renormalization and whether essential signals must be present |
| Direction | A lower breathing rate or more steps/sleep is not universally better | Justify each directional rule and label output as change in readings, without a medical or universal wellbeing interpretation |
| Correlated inputs | Sleep, HRV and resting heart rate may reflect overlapping changes | Compare equal weights and leave-one-out variants; do not call correlation a known causal mechanism |
| Calibration and evaluation | Selecting a band on all participants and reporting performance on the same people is optimistic | Freeze targets, split by participant, tune on development only, then evaluate held out once |
| Repeated weeks | Overlapping windows are dependent | Report participants and eligible person-weeks; quantify uncertainty with participant-level resampling where applicable |

The handoff's claims that case E lands exactly on −0.5 and that A–G have fixed computed classes
are not reproducible from its inputs. No computed classes or expert-agreement rate are claimed.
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

1. Implement an isolated pure experimental function and configurable choices, leaving the
   daily recovery score, current alerts and API unchanged.
2. Test independently calculated examples, exact boundaries, missing inputs, constant baselines,
   invalid configuration and monotonicity only under explicitly chosen directions.
3. Freeze the dataset split, target, perturbations, planted changes and reporting rules before
   running real-data analysis. Publish negative findings as well as successes.
4. Obtain independent ratings on locked cases before showing computed classes. Seven cases can
   reveal disagreements; agreement on them cannot establish general validity.

The [expert-feedback record](expert-feedback.md) and [alert-review packet](alert-thresholds-for-review.md)
track the separate unanswered questions. No model run, expert contact or health-data export was
performed for this design review.
