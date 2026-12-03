# How sound are the load-label truth labels? (2026-12-03)

**A labelled diagnostic, run after the results of #312 and #313 were seen.**
- Questions committed in `d1cefb9`; script in `5a92f96`.
- No model was called, and no label, split or result changed.
- Scope: the main analysis, 5,553 weeks.

## The labels are computed correctly

| Check | Result |
|---|---|
| Labels recomputed independently (pandas quantiles) | 0 of 5,553 differ |
| Tickets counted twice | 0 of 19,836 |
| Weeks where 2 or more tickets closed in the same second (batch closures) | 20 (0.4%); all tickets in the same second: 3 |

## How well the labels measure load: only moderately

| Check | Result |
|---|---|
| Weeks lying exactly on the person's 25th or 75th percentile, which the strict rule makes "normal" | **801 (14.4%)**, so normal is 55.5% rather than about 50% |
| Tickets whose points were changed after the first estimate | 12.3% of tickets; 30.9% of weeks contain one |
| Same rule against only the person's previous 4 to 8 kept weeks, instead of all weeks | agreement 74.4%, **kappa 0.60** (4,861 weeks) |
| Same rule on TAWOS's own `Total_Effort_Minutes`, against the points label | agreement 52.9%, **kappa 0.23** (3,468 weeks, 141 persons with effort on every ticket) |
| Same rule on ticket count, against the points label | agreement 61.7%, kappa 0.26 |
| Per-person Spearman correlation between weekly points and weekly ticket count | median 0.65 (p25 0.48, p75 0.77) |

## Trivial baselines on the golden set (3,744 weeks)

| | Accuracy | Macro-F1 |
|---|---|---|
| Always "normal" | 0.556 | 0.238 |
| Random guess in the truth's proportions (expected) | 0.408 | 0.333 |
| Rules-only (#313) | 0.495 | 0.458 |
| Jev (#313) | 0.473 | 0.457 |
| Local classifier (#313) | 0.561 | 0.557 |
