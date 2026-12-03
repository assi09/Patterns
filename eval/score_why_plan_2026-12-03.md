# Why the weekly label's ordinary weeks are not 80% steady: plan (2026-12-03)

Written and committed **before** `eval/score_why.py`. Free, no model. Data, weeks, eligibility,
coverage rules and the configuration are exactly those of `eval/score_real.py` (#301, plan
`eval/score_plan_2026-12-02.md`); nothing in the product or in #300's configuration changes.

## Why

#301 found 64.6% of 291 ordinary eligible person-weeks "steady" against a frozen target of at
least 80% (worse 19.9%, better 15.5%), and 7 of 10 weight perturbations moving more than 5% of
classes. On 2026-12-03 Dr. Romani called the weights "all reasonable"
([expert-feedback.md](../docs/expert-feedback.md)). Karim's decision: record her approval and find
out why the real-data run deviates, rather than change the target.

## Expectation, stated before running

Each metric's change is (week mean − baseline mean) / baseline daily SD. If days were independent
and the person did not drift, that change would have a standard deviation of about
√(1/7 + 1/28) ≈ 0.42, and the weighted composite (weights 0.30, 0.25, 0.25, 0.10, 0.10) about
0.21 if the metrics were independent: |composite| ≥ 0.5 in roughly 2% of weeks. #301 saw 35.4%.
The hypothesis is that real weeks drift away from the previous 28 days far more than independent
days would (autocorrelation, trends, seasons), so a daily SD understates how much a weekly mean
moves. The weights would then not be the cause.

## Checks (all reported, none with a pass mark except where stated)

1. **Per metric, on ordinary eligible weeks:** the standard deviation of its change and the share
   with |change| ≥ 0.5, against the 0.42 expected for independent days.
2. **Shuffled days:** within each person, the days' values of each metric are shuffled (seeds
   0-19), which keeps every person's distribution and missing days but removes time order. The
   label is recomputed on the same weeks. If steady rises to near the independent-days
   expectation, the 64.6% comes from time structure in real data, not from the formula.
3. **What drives a non-steady week:** for every worse or better week, the metric with the largest
   weighted clipped change, and whether the class holds without it.
4. **By coverage:** steady share by number of metrics (3, 4, 5) and by whether HRV is present.
5. **A band chosen on 30 people, reported on 21 (diagnostic, not adopted).** On the 30 LifeSnaps
   people of `real_data.choose_lifesnaps`, the smallest band in steps of 0.05 that gives at least
   80% steady; then, at that band, the steady share on the other 21 and the planted changes of
   #301 (small, medium, large) found on all 51. The 21 are not untouched: #301 already ran on all
   51 people. Changing the band is a design change for Karim; this check only shows what it would
   cost in detection.

## Outputs

`eval/results/score_why_<date>.json`: counts and shares only, no ids or values.
