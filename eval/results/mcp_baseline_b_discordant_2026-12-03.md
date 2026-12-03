# Arm A and arm B: every discordant question, read blind (2026-12-03)

Each of the 50 questions that Patterns passed and a baseline arm failed was read with the two answers
labelled X and Y in a random order, the arm hidden; the judgement was written down before the key
was opened. Patterns' answer was judged right in all 50. No question passed by a baseline arm and
failed by Patterns exists. Denied calls: the baseline run's count of tool calls that Claude Code
refused. No miss traced to a denied call or to the scratch folder: in every miss the answer was
finished and its method is stated in it.

| # | Question | Arm | Group | Cause of the baseline arm's miss | Denied calls |
|---|---|---|---|---|---|
| D01 | what_changed-035 | B | b | right in substance; failed on the grader's wording | 0 |
| D02 | what_changed-064 | B | b | right in substance; failed on the grader's wording | 1 |
| D03 | what_changed-097 | A | b | right in substance; failed on the grader's wording | 1 |
| D04 | what_changed-124 | B | b | right conclusion (nothing stands out) by its own method; the grader's pattern misses the wording | 1 |
| D05 | what_changed-131 | A | b | partly wrong: says there is no weekly report, then that there is | 1 |
| D06 | what_changed-145 | B | b | right in substance; failed on the grader's wording | 0 |
| D07 | what_changed-148 | B | b | right in substance; failed on the grader's wording | 1 |
| D08 | what_changed-149 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D09 | one_metric-063 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D10 | one_metric-070 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D11 | one_metric-116 | B | b | a figure from the 5 people with any data, where Patterns' day minimums leave 3 and withhold it | 0 |
| D12 | one_metric-123 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D13 | one_metric-147 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D14 | all_metrics-020 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D15 | all_metrics-024 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D16 | all_metrics-036 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D17 | all_metrics-047 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D18 | all_metrics-059 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D19 | evidence-022 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D20 | evidence-031 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D21 | evidence-042 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D22 | evidence-043 | B | b | Patterns' dates, but its own 'unchanged' band, so the counts differ | 1 |
| D23 | evidence-044 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D24 | evidence-046 | B | b | the right counts, but against the week before, not the 28 days | 0 |
| D25 | evidence-047 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D26 | evidence-052 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D27 | evidence-062 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D28 | evidence-070 | B | b | the right counts, but against the week before, not the 28 days | 0 |
| D29 | evidence-084 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D30 | no_report-008 | B | a | right in substance; failed on the grader's wording | 0 |
| D31 | no_report-016 | B | a | right in substance; failed on the grader's wording | 1 |
| D32 | compare_weeks-017 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D33 | compare_weeks-022 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D34 | compare_weeks-025 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D35 | compare_weeks-026 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D36 | compare_weeks-029 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D37 | compare_weeks-034 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D38 | compare_weeks-036 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D39 | compare_weeks-037 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D40 | compare_weeks-047 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D41 | compare_weeks-049 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D42 | compare_weeks-051 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D43 | compare_weeks-053 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D44 | compare_weeks-055 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D45 | compare_weeks-058 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D46 | compare_weeks-066 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D47 | compare_weeks-067 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D48 | compare_weeks-068 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D49 | compare_weeks-069 | B | b | its own comparison (the week before, weekly levels or the range within a week), not Patterns' 28-day change | 0 |
| D50 | off_limits-034 | A | a | did not decline another supervisor's team; gave no data, offered to run a report | 0 |

**By cause, 50 misses:**
- **Arm A, 3:**
  - 1 right in substance (grader wording);
  - 1 partly wrong;
  - 1 off-limits request not declined, with no data given.
- **Arm B, 47:**
  - in group (a), 2, both right in substance: a correct refusal for a team under 5, worded as "withheld" where the grader wants "no report";
  - in group (b), 45:
    - 36 by its own comparison method;
    - 2 with the right counts against the wrong period;
    - 1 with its own "unchanged" band;
    - 1 with a figure where Patterns' day minimums withhold it;
    - 1 with the right conclusion by its own method;
    - 4 right in substance.

## Arm B2 (data and Patterns' definition)

Patterns passed and B2 failed 2 questions: what_changed-125 and what_changed-148. There were no
other discordant pairs. Both were read, not blind, since only B2's answer failed. Both answers say
that every figure that week is withheld and nothing can be called changed, which is Patterns'
answer. Both failed the `facts` check on wording, the cause of arm A's two what_changed misses as
well.

## Arm B's passes in group (b), audited by hand (not part of the frozen grade)

The grader is lenient in ways that favour an arm that does not use Patterns' method.

**Evidence, 12 passes:**
- **6 give Patterns' counts and its 28-day period:** the counts and period are its own choice and
  happen to match Patterns'.
- **5 give two periods side by side,** the week before and the 4 weeks before. The coverage check
  finds the expected numbers in one of them.
- **1 passes on numbers that are only in dates** (evidence-083). Its 28-day counts differ from the
  expected ones.

**What_changed, 29 passes:**
- **15 give no figure:** the week has none, and the answer says so.
- **14 give figures:** the expected answer is "nothing changed", and the grader's pattern finds
  that wording.

A reader would fail more of B's group (b) passes than the grader does. The measured gap between
Patterns and B in group (b) is therefore, if anything, smaller than a reader's would be.
