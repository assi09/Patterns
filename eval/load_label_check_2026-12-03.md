# Frozen questions: how sound are the load-label truth labels? (2026-12-03)

**A labelled diagnostic, asked after the results of #312 and #313 were seen.** The owner asked
whether bad labels explain the low scores. The diagnostic:
- uses no model and calls no API;
- changes no label, target, split or result;
- reports counts and rates only, with no ids or text.

The questions below are committed before `eval/load_label_check.py` is written or run.

**The labels under test** are those of `eval/load_label_plan_2026-12-02.md`. A week's label
compares the sum of the story points of that week's resolved tickets with the person's 25th and
75th percentiles over all of their kept weeks: minimal if below the 25th, heavy if above the 75th,
normal otherwise. The labels are computed by `load_label_data.person_weeks`.

**Scope:** the main analysis (5,553 weeks), and its golden set (3,744 weeks) where stated.

## Questions

1. **Rule adherence:** recompute every label from the raw ticket points with an independent
   implementation. Report how many differ, with 0 expected.
2. **Ties:** report the label shares, and the share of weeks lying exactly on the person's 25th or
   75th percentile, which the strict rule makes normal.
3. **Duplicates:** count tickets counted twice (the same issue id) and weeks affected.
4. **Batch closures:**
   - Report the share of weeks in which at least 2 tickets have the same resolution timestamp, to
     the second.
   - Report the share in which all of the week's tickets do.
   - Report the label shares of those weeks.
   - A batch closure records when tickets were closed, not when the work was done.
5. **Re-estimated points:** report the share of kept tickets with
   `Story_Point_Changed_After_Estimation = 1`, and of weeks containing at least one.
6. **Reference stability:** relabel each week against only the person's earlier kept weeks (at
   least 4 of them, up to 8), with the same 25/75 rule. Report agreement and Cohen's kappa with
   the all-weeks labels. Low agreement means the truth depends strongly on the reference chosen.
7. **An independent effort measure:**
   - Label each week from the sum of `Total_Effort_Minutes`, with the same rule over the same
     person's kept weeks.
   - Use only weeks in which every ticket has effort above 0, and only persons with at least 8
     such weeks.
   - Report agreement and kappa with the points labels.
   - This shows whether the points label measures effort as TAWOS's own time field does.
8. **How much the label is ticket count:**
   - Label each week from the person's ticket count with the same rule.
   - Report agreement and kappa with the points labels.
   - Report the per-person Spearman correlation between weekly points and weekly count, as a
     median and an interquartile range.
9. **Trivial baselines on the golden set:**
   - "always normal": accuracy and macro-F1;
   - a random guess in the truth's proportions: expected accuracy and macro-F1.
   - Report them beside the three designs' accuracy and macro-F1 from #313.

Results: `eval/results/load_label_check_2026-12-03.{json,md}`. Command, from the repository root,
with the container up: `PYTHONPATH=backend:eval python eval/load_label_check.py`.
