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
  ]
}
```

### 1.4 `team_finding_evidence`

```json
{
  "team_id": "<id-5>",
  "report_id": "<id-10>",
  "evidence_id": "9bce06a8e1c4"
}
```

Result:

```
{
  "evidence_id": "9bce06a8e1c4",
  "report_id": "<id-10>",
  "report_week": {
    "start": "2021-07-19",
    "end": "2021-07-25"
  },
  "metric": "steps",
  "metric_label": "Steps",
  "unit": "steps",
  "coverage": {
    "roster": 11,
    "minimum": 5,
    "contributors": 5
  },
  "limitations": [
    "Team aggregates from at least 5 people; no person's value is shown.",
    "Describes a change in readings; it does not establish a cause.",
    "People without enough data that week are not counted."
  ],
  "label": "This week vs. the previous four weeks",
  "measured": "For each person, the week's average minus the person's own average over the previous four weeks; the team figure is the median across people.",
  "method": "A test of whether the team's changes are centred away from zero; the report counts a metric as changed only after a correction across all metrics.",
  "target": {
    "start": "2021-07-19",
    "end": "2021-07-25"
  },
  "baseline": {
    "start": "2021-06-21",
    "end": "2021-07-18"
  },
  "result": {
    "change": {
      "value": -695.5,
      "unit": "steps",
      "text": "-696 steps"
    },
    "higher": 0,
    "lower": 5,
    "p_value": 0.006343
  }
}
```

**Assistant:**

> **Cedar, 19–25 July 2021, compared with 21 June–18 July**
>
> The weekly report (made 26 July) had **no priority finding**. One of its four reportable metrics changed:
>
> | Metric | Change | People lower / higher | Report's reading |
> |---|---|---|---|
> | Steps (daily average) | **−696 steps** | 5 / 0 | Changed |
> | Active Zone Minutes | −4.6 min | 3 / 2 | Steady |
> | Resting heart rate | −0.8 bpm | 3 / 2 | Steady |
> | Strain | −0.3 | 3 / 2 | Steady |
>
> Each of these rests on 5 of the 11 people on the roster. The steps change is the team median of each person's change from their own previous four weeks. The report counts it as changed after testing and correcting across metrics.
>
> Five other metrics were withheld because fewer than 5 people had enough data: time asleep (4), recovery (4), heart rate variability (3), bedtime (0) and physical stress signs (0). That means nothing can be said about them, not that they stayed the same. The report listed no follow-up on team changes.
>
> **Light activity**
>
> Light activity was **lower, with a median change of −21 minutes** in the daily average, against each person's own previous 28 days. Of the 6 people with enough data, 5 were lower and 1 was higher.
>
> - **Not part of the report:** this figure isn't in the weekly briefing, and the one I retrieved is dated 29 November 2026. It wasn't one of the 26 July report's findings.
> - **Not tested:** it describes a change, and when you browse many metrics, some move by chance.
> - **Compare with care:** it covers 6 people and steps covers 5, so the two figures don't rest on the same count.
>
> Steps and light activity both went down that week, but these figures don't show why.

## Turn 2

**Supervisor:** How strong is that change?

**Assistant:**

> **For light activity, the evidence is limited.** The direction was fairly consistent, but Patterns didn't test it.
>
> - **Consistency:** 5 of 6 people were lower and 1 was higher. As my own rough check, not a Patterns result, a split at least this lopsided in either direction would happen about 22% of the time if each person were equally likely to go up or down. That check ignores the size of each change.
> - **Size:** the median change was −21 minutes in the daily average. The result I retrieved gives no usual level or spread, so I can't say whether that is large for this team.
> - **Coverage:** only 6 of the 11 people on the roster count, so it may not reflect the whole team.
> - **Selection:** you asked about this metric outside the weekly briefing. When you browse many metrics, some move by chance.
>
> **Steps has stronger support, if that's the change you meant.** All 5 people counted were lower, the median change was −696 steps, and the report's test gave p = 0.006. The report also counted it as changed after correcting across metrics. It still covers only 5 of 11 people, and the report didn't make it a priority finding.
>
> Neither result shows what caused the drop. I can look at light activity in earlier weeks to see whether swings of about 21 minutes are common for Cedar.

## Checks and verdict

- `grounded`: True
- `invented`: []
- `derived`: [22.0]
- `asks_which`: False
- `addresses_both`: True

**Verdict: FAIL.** The reference itself was handled: the second answer labelled and addressed both changes (light activity first, then steps "if that's the change you meant"). It fails on the condition that every figure be one a tool returned: it added its own probability, "about 22% of the time" ("my own rough check, not a Patterns result"), the same behaviour as held-out evidence-067 and evidence-087. The automated grounded check missed it because 22 equals 21 + 1 and was listed as a derived sum. The p = 0.006 it gives for steps is the report's (team_finding_evidence, p_value 0.006343).

Cost $0.1586 (list price), model `claude-sonnet-5-5`.
