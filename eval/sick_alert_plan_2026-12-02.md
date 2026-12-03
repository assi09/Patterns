# Frozen plan: the proposed extreme one-night ("sick-style") alert on the 51 LifeSnaps people (2026-12-02)

**An experiment only.** No product code changes, and nothing is built from this. The rule is the
proposal sent to Dr. Romani on 2026-12-02. Its numbers are our starting guesses and are not
sourced. This plan is committed before `eval/sick_alert_real.py` is written or run, and nothing in
it may change after the results are seen. A missed target is reported as missed. A run with
different values is allowed only as a separately labelled second run.

## The rules compared

| | Proposed (tested) | Current one-night rule (`unusual-night-v2`, comparison only) |
|---|---|---|
| Baseline | previous 28 nights, at least 14 readings per signal | same |
| Usual range | 25th–75th percentile of those nights | same |
| Far | past the worse edge by **1.0** range width, or the floor if larger | by **0.5** width, or the floor |
| Floors | resting HR **+8** bpm, HRV **−15** ms, breathing **+3**/min, skin temperature **+1.0** °C | +3 bpm, −8 ms, +1/min, +0.5 °C |
| Fires | at least **3 of 4** signals far on the same night | same |
| Directions | resting HR up, HRV down, breathing up, temperature up | same |

- **Eligible night:** at least 3 signals have a reading that night and at least 14 readings in the
  28 nights before. The same nights are eligible under both rules.
- **Two-nights-in-a-row variant (c):** fires on night `t` when nights `t−1` and `t` each meet the
  3-of-4 condition, each against its own previous 28 nights. Eligible: both nights eligible.
- A value exactly on the line counts, as in `app/teams/unusual_night.py`.

## Data

- **People:** everyone `real_data.load_lifesnaps()` returns, 51 since 2026-11-26.
- **Temperature:** read as in `eval/unusual_night.py` (`daily_temperature_variation`). Its scale is
  unverified. Each night is compared with the person's own nights, so a constant offset does not
  matter, but a +1.0 °C floor assumes the column is in °C.
- **Breathing rate:** `full_sleep_breathing_rate`.
- All 51 are evaluated once. Nothing is tuned, so there is no held-out split.
- PMData is not used: it has none of the four signals except resting heart rate.

## Checks and targets

**a) False alarms. Target: fewer than 1 fire per 1,000 eligible ordinary person-nights.**
- Report fires / eligible nights, and fires per person (max and median per 1,000 nights).
- Report the exact one-sided 95% upper bound (Clopper–Pearson; with zero fires about 3/N).
- **Verdict, fixed now:**
  - *met as observed* if fires/nights < 0.001;
  - *shown at 95%* only if the upper bound is also < 0.001;
  - if N is too small for that (zero fires and N < 2,996), we say the target cannot be
    demonstrated on these data and give the bound.
- The same figures are reported for the two-night variant.

**b) Detection.** Report only; no target.
- Plant on eligible nights that did not fire, adding the change to that one night's readings only,
  with the baseline as recorded.
- Four sizes:

| Size | Resting HR | HRV | Breathing | Temperature | Why |
|---|---|---|---|---|---|
| medium | +5 | −10 | +1.0 | +0.5 | the medium size the current rule was chosen on (`eval/unusual_night.py`) |
| test-large | +8 | −15 | +2.0 | +1.0 | the large change in `backend/tests/test_unusual_night.py` |
| large | +8 | −15 | +3.0 | +1.0 | the proposed floors exactly, as asked |
| double | +16 | −30 | +6.0 | +2.0 | twice the floors, to show where the rule starts to catch changes |

- Only signals that have a reading that night are moved. Report found / planted, by size, for both
  rules.
- For the two-night variant, plant the same size on both nights.
  - Night `t`'s baseline then contains the planted night `t−1`, as it would in production.
  - Plant on eligible pairs where the variant did not fire.

**c) Two nights in a row.** Report (a) and (b) for the proposed rule as a one-night rule and as a
two-night rule.

**d) Coverage of skin temperature and breathing rate.** Report only.
- For each signal: people with at least one reading, people with at least 14 readings, and nights
  with a reading.
- Eligible nights split by which signals were readable: all four, or three with temperature,
  breathing, HRV or resting heart rate missing.
- People with at least one eligible night.
- Where a signal is missing, a night is eligible only if the other three are all readable, and it
  can fire only if all three are far. We report how many eligible nights depend on that.

**e) Comparison with the current rule.** Report only.
- On the same eligible nights: fires under each rule, and nights where both, only one, or neither
  fires.
- Detection of the same planted sizes under both rules.

## Integrity checks in the script

- **Cross-check:** the script's general implementation, set to the current rule's numbers, must
  agree night by night with `app.teams.unusual_night.detect` and `eligible` on every eligible
  night. The proposed rule is the same code with only the parameters changed.
- **Privacy:** the results file holds only counts, shares and bounds over all nights. It holds no
  per-person value and no participant id.
- **Provenance:** the results record this plan's commit hash, the script's commit, the command
  and the date.

## What it cannot show

- No night is labelled ill. A fire on an ordinary night is reported as a fire, and the firing rate
  is not a false-alarm rate in the clinical sense.
- Planted changes move all signals at once on top of the recorded night, so they overstate how
  clearly a real illness shows.
- These are 2021 Fitbit Sense readings with an unverified temperature scale, not the live Google
  API.
- Nothing here supports sending this alert to a supervisor or HR. That remains Dr. Romani's open
  question.

Results: `eval/results/sick_alert_real_2026-12-02.json`. Command, from the repository root:
`PYTHONPATH=backend:eval python eval/sick_alert_real.py`.
