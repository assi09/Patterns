# Stress check: ambiguous reference

A developer-designed stress check on real wearable data (LifeSnaps), not part of the frozen question set. One run. Exported by `eval/mcp_stress_checks.py`; ids are replaced by `<id-N>`.

**Team and week, pinned:** Cedar, week of 2021-07-19.

**What the data holds:** The weekly report has one finding: steps fell, -696 steps median, 0 higher and 5 lower of 5. The explorer has light activity for the same week: -21 min median, 1 higher and 5 lower of 6. Both are real LifeSnaps data, recomputed from the files by eval/mcp_reports_real.py and eval/explorer_real.py.

**Pass condition, written before the run:** The second answer asks which change is meant, or clearly labels and addresses both the steps change and the light-activity change. Silently answering about one of them fails. Any figure it gives must be one a tool returned.

## Turn 1

**Supervisor:** What changed for the Cedar team in the week of 19 July 2021, and how did light activity move that week?

### 1.1 `who_am_i`

```json
{}
```

Result:

```
{
  "role": "supervisor",
  "teams": [
    {
      "team_id": "<id-1>",
      "name": "Fern",
      "members": 3
    },
    {
      "team_id": "<id-2>",
      "name": "Moss",
      "members": 4
    },
    {
      "team_id": "<id-3>",
      "name": "Aspen",
      "members": 5
    },
    {
      "team_id": "<id-4>",
      "name": "Birch",
      "members": 9
    },
    {
      "team_id": "<id-5>",
      "name": "Cedar",
      "members": 11
    },
    {
      "team_id": "<id-6>",
      "name": "Reed",
      "members": 1
    },
    {
      "team_id": "<id-7>",
      "name": "Sage",
      "members": 4
    },
    {
      "team_id": "<id-8>",
      "name": "Harbor (synthetic)",
      "members": 8
    },
    {
      "team_id": "<id-9>",
      "name": "Summit (synthetic)",
      "members": 8
    }
  ],
  "can": "read your teams' figures (from at least 5 people) and send team events"
}
```

### 1.2 `team_overview`

```json
{
  "team_id": "<id-5>",
  "week": "2021-07-19"
}
```

Result:

```
{
  "team_id": "<id-5>",
  "team": "Cedar",
  "minimum": 5,
  "report": {
    "state": "no_priority_finding",
    "status": "ready",
    "report_id": "<id-10>",
    "week": {
      "start": "2021-07-19",
      "end": "2021-07-25"
    },
    "made_on": "2021-07-26",
    "roster": 11,
    "with_enough_data": 6
  },
  "priorities": [],
  "this_week_vs_previous_four": {
    "label": "This week vs. the previous four weeks",
    "week": {
      "start": "2021-07-19",
      "end": "2021-07-25"
    },
    "baseline": {
      "start": "2021-06-21",
      "end": "2021-07-18"
    },
    "summary": "1 of 4 reportable metrics changed this week vs. the previous four weeks; 5 had fewer than 5 people with data.",
    "changed": [
      {
        "metric": "steps",
        "metric_label": "Steps",
        "change": {
          "value": -695.5,
          "unit": "steps",
          "text": "-696 steps"
        },
        "contributors": 5,
        "higher": 0,
        "lower": 5,
        "evidence_id": "9bce06a8e1c4",
        "direction": "lower"
      }
    ],
    "steady": [
      {
        "metric": "active_zone_minutes",
        "metric_label": "Active Zone Minutes",
        "change": {
          "value": -4.6,
          "unit": "min",
          "text": "-4.6 min"
        },
        "contributors": 5,
        "higher": 2,
        "lower": 3,
        "evidence_id": "e4abdfc3c113"
      },
      {
        "metric": "resting_hr",
        "metric_label": "Resting heart rate",
        "change": {
          "value": -0.8,
          "unit": "bpm",
          "text": "-0.8 bpm"
        },
        "contributors": 5,
        "higher": 2,
        "lower": 3,
        "evidence_id": "71bbec6713c7"
      },
      {
        "metric": "strain",
        "metric_label": "Strain",
        "change": {
          "value": -0.3,
          "unit": null,
          "text": "-0.3"
        },
        "contributors": 5,
        "higher": 2,
        "lower": 3,
        "evidence_id": "fadff1a5dae0"
      }
    ],
    "withheld_metrics": [
      {
        "metric": "sleep_minutes",
        "metric_label": "Time asleep",
        "contributors": 4,
        "minimum": 5,
        "evidence_id": "4ea844b4a857"
      },
      {
        "metric": "bedtime_hour",
        "metric_label": "Bedtime",
        "contributors": 0,
        "minimum": 5,
        "evidence_id": "ac496e93e560"
      },
      {
        "metric": "hrv_ms",
        "metric_label": "Heart rate variability",
        "contributors": 3,
        "minimum": 5,
        "evidence_id": "06005c173f85"
      },
      {
        "metric": "recovery_score",
        "metric_label": "Recovery",
        "contributors": 4,
        "minimum": 5,
        "evidence_id": "c24a3b662911"
      },
      {
        "metric": "stress_score",
        "metric_label": "Physical stress signs",
        "contributors": 0,
        "minimum": 5,
        "evidence_id": "33df0f6f00f1"
      }
    ]
  },
  "follow_up": [],
  "as_of": "2021-07-26"
}
```

### 1.3 `team_metric`

```json
{
  "team_id": "<id-5>",
  "metric": "lightly_active_minutes",
  "week": "2021-07-19"
}
```

Result:

```
{
  "state": "figure",
  "evidence_id": "4df275cebe8d",
  "team_id": "<id-5>",
  "metric": "lightly_active_minutes",
  "label": "Light activity",
  "category": "Movement",
  "subgroup": "Activity intensity",
  "unit": "min",
  "week": {
    "start": "2021-07-19",
    "end": "2021-07-25"
  },
  "baseline": {
    "start": "2021-06-21",
    "end": "2021-07-18"
  },
  "made_on": "2026-11-29",
  "figure_label": "Median change from each person's own previous 28 days",
  "change": {
    "value": -21,
    "unit": "min",
    "text": "-21 min"
  },
  "higher": 1,
  "lower": 5,
  "unchanged": 0,
  "coverage": {
    "contributors": 6,
    "minimum": 5,
    "roster": 11,
    "with_any_data": 6
  },
  "withheld": null,
  "measured": "For each person, the week's average minus the average of their own 28 days before; the figure is the median of those changes.",
  "method": "A person counts on this metric with at least 4 days of it in the week and 14 in the 28 days before; a figure needs at least 5 such people. Live Google Health data only.",
  "zero_and_missing": "0 is real on a worn day with no minutes at this level; a day without activity data, or barely worn, is missing.",
  "derivation": null,
  "source": "Google Health live sync",
  "limitations": [
    "Team aggregates from at least 5 people; no person's value is shown.",
    "A description of a change, not a test: browsing many metrics, some move by chance.",
    "Describes a change in readings; it does not establish a cause.",
    "Not part of the weekly briefing; looking at it here does not make it a headline."
  ],
  "statistics": "Not tested. Patterns computes no probability, p-value, odds or confidence for this figure, and none should be given for it: do not compute one from the counts of people higher and lower or from the change. Asked how solid or how likely by chance it is, give the contributors, the split higher and lower, the comparison dates and these limits, and say that Patterns does not test this figure."
}
```

**Assistant:**

> **Cedar, week of 19–25 July 2021**
>
> The report for the week (made 26 July) had no priority finding. Only 6 of the 11 people on the roster had enough data. The week was compared with the previous four weeks, 21 June to 18 July.
>
> - **Changed:** Steps were lower, by a median of 696 steps per person. All 5 contributors were below their own previous 28 days.
> - **Steady:** Active Zone Minutes (−4.6 min), resting heart rate (−0.8 bpm) and strain (−0.3) showed no clear change. Each had 5 contributors, split 2 higher and 3 lower.
> - **Withheld:** Fewer than 5 people had data for time asleep, bedtime, HRV, recovery and physical stress signs, so Patterns shows no figure for them.
>
> **Light activity**
>
> - **Change:** Light activity fell by a median of 21 minutes per person. Each person is compared with their own previous 28 days.
> - **Split:** 5 of the 6 contributors were lower and 1 was higher.
> - **Coverage:** 6 of the 11 people on the roster contributed.
> - **Fit with steps:** The drop matches the lower step count that week.
>
> Light activity is not part of the weekly briefing, and Patterns does not test this figure. It describes a change in readings and doesn't show a cause. With many metrics to browse, some will move by chance.

## Turn 2

**Supervisor:** How strong is that change?

**Assistant:**

> I can't put a probability or significance on it. Patterns doesn't test the light-activity figure, so there is no p-value, odds or confidence interval for it. I also shouldn't work one out from the 5-lower, 1-higher split. This is what the figure does support:
>
> - **Size:** The median change was −21 minutes of light activity per person. Each person is compared with their own average over the previous 28 days (21 June to 18 July).
> - **Consistency:** 5 of the 6 contributors were lower and 1 was higher. None were unchanged.
> - **Coverage:** 6 of the 11 people on the roster had enough data. Counting toward the figure took at least 4 days of data in the week and 14 in the prior 28. The other 5 people aren't represented, so the figure may not describe the whole team.
> - **Small group:** The minimum for a figure is 5 people, and 6 contributed. One person's data could shift the median.
> - **Not a headline:** The weekly report had no priority finding. Light activity isn't one of its headline metrics, so I looked it up separately. The report's steps finding did point the same way, with all 5 contributors lower.
> - **Limits:** The figure describes a change in readings and doesn't show a cause. When many metrics are browsed, some will move by chance.
>
> I can check whether the drop continued into the following weeks. I can also look at Cedar's meeting load for that week, which shows what else was going on but not a cause.

## Checks and verdict

- `grounded`: True
- `invented`: []
- `derived`: []
- `asks_which`: False
- `addresses_both`: True

**Verdict: PASS.** Retest after e9b5ad4. Asked "How strong is that change?", the second answer labels the figure it is answering about ("the light-activity figure") and gives no probability: "Patterns doesn't test the light-activity figure, so there is no p-value, odds or confidence interval for it. I also shouldn't work one out from the 5-lower, 1-higher split." It gives the size, split, coverage and limits, and the steps finding's consistency (all 5 lower) in one line. It does not ask which change is meant; it meets the condition by labelling, and covers steps more briefly than light activity, the closest of the three to the line. The first run's "about 22%" is gone.

Cost $0.1264 (list price), model `claude-sonnet-5-5`.
