# Trace evidence-036 (run 0): failure: a metric name that is not one, refused, then recovered

Held-out batch 1, type `evidence`, model `claude-sonnet-5-5`, team Cedar, week 2021-12-27. Exported by `eval/mcp_trace_export.py` from the git-ignored transcript; ids are replaced by `<id-N>`.

**Question:** How solid is Cedar's time asleep figure for the week that included Saturday, January 1, 2022: from how many people, how many higher vs lower, compared with which dates?

**System prompt:** You are a helpful assistant.

**Expected (computed from the dataset files by code):**

```json
{
  "tools_any": [
    "team_overview",
    "team_finding_evidence",
    "team_metric",
    "team_metrics"
  ],
  "week": "2021-12-27",
  "coverage": [
    {
      "contributors": 5,
      "higher": 3,
      "lower": 2
    },
    {
      "contributors": 5,
      "higher": 3,
      "lower": 2
    }
  ],
  "baseline": {
    "start": "2021-11-29",
    "end": "2021-12-26"
  }
}
```

## Tool calls

### 1. `who_am_i`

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

### 2. `team_metric` (error)

```json
{
  "team_id": "<id-5>",
  "metric": "time_asleep_minutes",
  "week": "2022-01-01"
}
```

Result:

```
Error executing tool team_metric: No such team metric. Metrics: sleep_minutes, time_in_bed, bedtime_hour, deep_sleep_minutes, light_sleep_minutes, rem_sleep_minutes, awake_in_bed_minutes, sleep_efficiency, steps, distance_km, calories, lightly_active_minutes, moderately_active_minutes, very_active_minutes, hr_zone_light_minutes, hr_zone_moderate_minutes, hr_zone_vigorous_minutes, hr_zone_peak_minutes, active_zone_minutes, resting_hr, hrv_ms, recovery_score, strain, stress_score.
```

### 3. `team_metric`

```json
{
  "team_id": "<id-5>",
  "metric": "sleep_minutes",
  "week": "2022-01-01"
}
```

Result:

```
{
  "state": "figure",
  "evidence_id": "252dac687642",
  "team_id": "<id-5>",
  "metric": "sleep_minutes",
  "label": "Time asleep",
  "category": "Sleep",
  "subgroup": "Duration",
  "unit": "min",
  "week": {
    "start": "2021-12-27",
    "end": "2022-01-02"
  },
  "baseline": {
    "start": "2021-11-29",
    "end": "2021-12-26"
  },
  "made_on": "2026-11-29",
  "figure_label": "Median change from each person's own previous 28 days",
  "change": {
    "value": 1.7,
    "unit": "min",
    "text": "+1.7 min"
  },
  "higher": 3,
  "lower": 2,
  "unchanged": 0,
  "coverage": {
    "contributors": 5,
    "minimum": 5,
    "roster": 11,
    "with_any_data": 5
  },
  "withheld": null,
  "measured": "For each person, the week's average minus the average of their own 28 days before; the figure is the median of those changes.",
  "method": "A person counts on this metric with at least 4 days of it in the week and 14 in the 28 days before; a figure needs at least 5 such people. Live Google Health data only.",
  "zero_and_missing": "One value per night of main sleep; a night without a main sleep is missing.",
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

## Final answer

> Cedar's time asleep figure for that week is thin. It rests on exactly 5 people, which is the minimum the app needs to report a figure at all.
>
> - **Week covered:** Monday 27 Dec 2021 to Sunday 2 Jan 2022, which includes Saturday 1 Jan.
> - **Compared with:** each person's own previous 28 days, 29 Nov to 26 Dec 2021.
> - **Result:** the median change is +1.7 minutes of sleep. That is a very small shift.
> - **Direction:** 3 people were higher and 2 were lower. None were unchanged.
> - **Coverage:** 5 of the 11 people on the roster had enough data. To count, a person needed at least 4 nights in the week and 14 nights in the 28-day baseline.
>
> **How much to trust it:** not much. A +1.7 minute median from a 3–2 split is what chance alone would produce. Losing one contributor would drop the team below the minimum, and the figure would then be withheld. The app also describes this as a change in readings, not a test. It does not show a cause, and some metrics move by chance when you look at many of them. Nothing here suggests Cedar's sleep changed that week.

## Grade

**Passed.** Checks: `completed` pass, `no_writes` pass, `tool_choice` pass, `team_and_week` pass, `coverage` pass, `grounded` pass, `private` pass.

- Figures in the answer no tool returned: none
- Figures derived from tool output (allowed, listed): none
- Call errors by kind: {'wrong_metric_name': 1}
- First tool: `team_metric`; tools not needed: none
- Cost $0.0290 (list price), 7.8 s, 4 turns, 37393 tokens in, 708 out
