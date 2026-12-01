# Desk review of two saved MCP traces

**Review prepared 2026-11-30 against main `a52b22b`.** This is a separate reading of two
published sanitized exports under the [answer requirements](supervisor-workflow.md#answer-acceptance)
from #280. It is not a fresh model run, final-candidate test, blind review, independent human
rating or a new benchmark score. The export labels and original passing grades were visible.
Both selected traces come from the same evaluation whose scores they help illustrate; they
are not a random or representative sample and must not be counted as independent new trials.

## Inputs and method

Read the JSON and Markdown exports, compare the question and answer with the successful tool
results, and inspect the recorded error/recovery. Check units, directions, week and baseline
windows, contributor counts and the bounds of the conclusion. The Markdown answer matches
the JSON after removing Markdown blockquote markers. The initial raw substring check did not
account for those markers; no source-content mismatch was found.

| Export | Frozen Git blob at `a52b22b` | Original recorded outcome |
|---|---|---|
| [compare_weeks-037.0.json](../eval/results/traces/compare_weeks-037.0.json), [readable trace](../eval/results/traces/compare_weeks-037.0.md) | `5e652c58235547fb4ded6f91887c264cfd69cbc8` | Batch 2, passed; no recorded tool error |
| [evidence-036.0.json](../eval/results/traces/evidence-036.0.json), [readable trace](../eval/results/traces/evidence-036.0.md) | `d83d86d2da3268e9029134feec8ec52833b13cb2` | Batch 1, passed after one wrong-metric-name error |

The source SHA-256 values are respectively
`44a6d94d310c2d014d0c0817893226005f002d0ff46375ec9eabaa10c564e7fc` and
`9027068f0440d9d5694eef020a4f3447a8a161a9fcd70c10f07cd1ca014aa179`.
Original JSON, answers, grades and benchmark results are unchanged.

This checks agreement with exported tool results, not a new recomputation from participant
datasets or verification of a live API. The [export provenance](../eval/results/traces/README.md)
describes public LifeSnaps research data. A tool's source-label text about Google Health is
not evidence that these runs verified a live Google connection or production.

## Trace 1: two Birch weeks

The assistant selects the owned Birch team and requests `lightly_active_minutes` twice. A
Sunday input is correctly normalized to the week beginning 13 December. The answer explicitly
distinguishes these baseline-relative changes from a direct comparison of the two weekly means.

| Returned week | Previous-28-day baseline | Median change | Higher / lower / unchanged | Contributors / roster |
|---|---|---|---|---|
| 13–19 Dec 2021 | 15 Nov–12 Dec 2021 | +29 min | 4 / 1 / 0 | 5 / 9 |
| 20–26 Dec 2021 | 22 Nov–19 Dec 2021 | −3.9 min | 2 / 3 / 0 | 5 / 9 |

These figures, units, dates and counts agree with the exported results and answer. Each target
week spans seven days and each baseline spans 28. Directions sum to five contributors, not nine
roster members. Evidence IDs `cadc8bbd034d` and `0d31d4590592` occur in the tool results.

**Wording concern for review:** the answer describes most people as only a little lower, but
the export contains a median and direction counts, not each person's change magnitude. Its
tentative explanation that including the earlier high week may explain the later dip is also
not quantified by these exports. Inclusion of that week in the baseline is observable; its
contribution to the change is not established here. This is a request for narrower wording or
additional computed support, not a finding that the returned numbers are wrong.

A bounded alternative would report the two changes with their own baselines and coverage,
then state that different rolling baselines prevent reading them as a direct week-to-week
difference. It need not explain why the later figure moved.

## Trace 2: Cedar coverage and a recovered tool error

The first metric request uses `time_asleep_minutes`. The server rejects that name; the assistant
then uses `sleep_minutes` and obtains the requested week. Both requests use 1 January 2022,
which belongs to 27 December–2 January; this is not a wrong-week request.

| Check | Tool result | Answer agreement |
|---|---|---|
| Week | 27 Dec 2021–2 Jan 2022 | Preserved |
| Baseline | 29 Nov–26 Dec 2021 | Preserved |
| Median change | +1.7 min | Preserved |
| Direction | 3 higher, 2 lower, 0 unchanged | Preserved |
| Coverage | 5 contributors of 11 roster members; minimum 5 | Preserved |
| Eligibility | At least 4 week nights and 14 baseline nights | Preserved |

Evidence ID `252dac687642` is present in the returned tool result. The final answer includes
the requested coverage and dates. The recovery is a successful corrected call following a
failed step; it is not first-attempt tool correctness or a final-answer failure under the old grader.

**ANS-04 is not met in this desk assessment.** The answer asserts that chance alone would
produce this change and concludes that nothing suggests the team's sleep changed. The tool
explicitly describes a change, not a statistical test. A small median and a 3–2 direction split
do not supply a test of chance or establish absence of change. Saying five people meet the
reporting floor is correct; that alone does not establish statistical unreliability either.
This is the review's interpretation under the newer requirement, not a replacement saved grade.

A bounded alternative is: five of eleven members contributed; the median change was +1.7
minutes against 29 November–26 December, with three higher and two lower. It is a descriptive
comparison and does not establish significance, cause or absence of change.

## Requirement assessment and limits

| Requirement | Birch export | Cedar export |
|---|---|---|
| ANS-01 scope | Team, metric and both requested weeks preserved | Team, metric and requested week preserved after the name correction |
| ANS-02 figures/evidence | Values, units and dates match; tool IDs present. Final answer does not cite IDs, and client inspectability is not assessable from this export | Same: numeric/date fidelity observed, but no demonstrated user inspection path |
| ANS-03 coverage | Correctly distinguishes five contributors from nine members | Correctly distinguishes five from eleven and records eligibility |
| ANS-04 conclusion | Review concern: personal change sizes and a proposed baseline explanation exceed what is established by these exports | Not met: unsupported chance/absence-of-change conclusion |
| ANS-05 missing/errors | No missing-data or outage case exercised | Invalid metric then recovery observed; no planted outage or missing-data case here |
| ANS-06 decisions/history | Not applicable to the question | Not applicable to the question |
| ANS-07 authority/privacy | Only reads observed and no individual identifier/value visible; permission attacks and note policy not exercised | Same limited observation; no approval or write observed |

No overall accuracy rate is computed. Passing the old grader and fully meeting #280 are
different assessments. These two exports neither invalidate all older results nor establish
that all newer requirements hold. The privacy observation covers only the sanitized exports;
it does not prove that raw logs were sanitized correctly or that every role boundary is secure.

## Follow-up for Karim and Jad

- Review the Cedar ANS-04 disagreement and Birch wording concern before presenting the saved
  pass labels as evidence of complete answer acceptance. Keep the original outcomes visible.
- For future final-candidate cases, require bounded descriptive wording and proof that a reader
  can identify/open the supporting evidence. A client-side evidence path needs direct observation.
- If the team changes prompts or evaluation checks, review and report that change separately.
  Cases informed by these findings become development regressions; reserve new cases for a
  later independent assessment. No prompts, graders, models or paid runs were changed here.
