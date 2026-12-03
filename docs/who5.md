# Weekly reported well-being

Patterns collects WHO-5 voluntarily once per weekly collection round (Monday–Sunday).
It retains the official five statements, six response choices and **past two weeks** recall.
The raw sum (0–25) is multiplied by four (0–100). No clinical interpretation is made.
Weekly rounds overlap in recall and are not independent weekly measurements.

A person answers for a specific current team membership, separately agreeing to sharing
team averages with the supervisor in the app and connected assistants. HR has no access.
The person can edit or withdraw the current round's response. Editing retains the original
completion date and recall period. A stale form from a previous round is rejected.
Leaving excludes that membership; rejoining does not reuse its responses.

The supervisor sees one average only from at least five distinct current members who answered,
with the respondent count, collection dates and the span of respondents' two-week recall dates.
Different completion dates may mean that this span exceeds fourteen days; it is labelled a span,
not a common recall period. Below five, the average and recall dates are withheld.
Current rounds are labelled in progress. The default MCP result is the last completed round.
WHO-5 describes general reported well-being, separately from action helpfulness and measured
changes. It is not an action outcome or validation of the experimental composite score.

`team_surveys(team_id, week?)` returns WHO-5 and the existing weekly workload pulse as Evidence.
The app's `/teams/{team_id}/surveys` endpoint uses that same computation and access check.
The form is in Settings, so completing it does not require Fitbit readings.

## Questionnaire attribution

Source: [WHO, The World Health Organization-Five Well-Being Index (WHO-5), 2024](https://www.who.int/publications/m/item/who-ucn-msd-mhe-2024.01).
Questionnaire copyright © World Health Organization 2024, licensed under
[CC BY-NC-SA 3.0 IGO](https://creativecommons.org/licenses/by-nc-sa/3.0/igo/).
The questionnaire text reproduced in the backend and mock retains that licence; it is not
relicensed by this repository. Patterns is a noncommercial course project. No WHO endorsement
is implied and no WHO logo is used. Source questions, response options and scoring are retained;
collection scheduling, privacy consent and team aggregation are Patterns features.
