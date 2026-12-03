# Frozen plan: Dr. Romani's version of the sick-style alert (2026-12-03)

**An experiment.** Committed before `eval/sick_alert_romani.py` is written or run; nothing here
changes after the results are seen. A missed target is reported as missed. Nothing is built from
this run: if the chosen rule passes, building it (consent, delivery to the employee and HR, the
person's hour to stop it) is a separate pull request.

## Her answer (2026-12-03, [expert-feedback.md](../docs/expert-feedback.md))

On the proposal tested in #302 (`eval/sick_alert_plan_2026-12-02.md`): "2 nights in a row
(Prodromal shifts typically spike 24–48 hours before symptoms); RHR ok; HRV: Personalize it (about
2 SD or about 25% below); Temp too high for a skin sensor, use +0.7 °C; breathing is ok 3". The
team decided the alert goes to the employee and HR, with consent.

## The rule family

- Signals and directions as in #302: resting heart rate up, HRV down, breathing rate up, skin
  temperature variation up. Baseline: the previous 28 nights, at least 14 readings per signal.
- A night is **abnormal** when at least **3 of 4** signals are far that night (the 3 of 4 she did
  not change). Eligible: at least 3 signals readable with a baseline.
- The alert **fires on night t when nights t−1 and t are both eligible and both abnormal**, each
  against its own previous 28 nights. A value exactly on the line counts.
- Her floors: resting heart rate **+8 bpm**, breathing **+3 /min**, skin temperature **+0.7 °C**.

**Six formulations**, compared under identical conditions:

| Form | Line | HRV options |
|---|---|---|
| **Median** (her numbers read as from baseline, as for checkin-v4) | median ± the floor | 25% below the median; 2 SD below; max(25%, 2 SD) |
| **Edge** (the form of the #302 proposal) | past the 25th/75th percentile by max(1.0 × range width, floor) | floor 25% of the median; 2 SD; max(25%, 2 SD) |

The one-night forms of the same six are reported for reference only; she asked for two nights.

## Data and split

- Everyone `real_data.load_lifesnaps()` returns (51), temperature joined on the loader's key as
  in #302's second run (`temperature_by_key`).
- **Tuning:** the 30 of `real_data.choose_lifesnaps`. **Reported apart:** the other 21. They are
  not untouched: #302 ran on all 51.

## Targets and the choice, fixed now

- **a) Ordinary nights (target unchanged from #302):** fewer than 1 fire per 1,000 eligible
  two-night pairs, *met as observed*. The exact one-sided 95% upper bound is reported; showing the
  target at 95% needs at least 2,995 pairs with no fire, which these data do not have, so it is
  reported, not required.
- **Choice:** among the formulations meeting (a) on the tuning set, the one finding the most
  planted **large** changes (the #302 size at the proposed floors: resting heart rate +8, HRV −15,
  breathing +3, temperature +1.0) over two nights on the tuning set. Ties: fewer ordinary fires,
  then the median form, then 25% over SD (the simpler).
- **Pass, for building:** the chosen formulation also meets (a) as observed on the 21.

## Also reported

- Planted changes of every #302 size (medium, test-large, large, double), one night and two
  nights, on calm eligible nights or pairs, as #302 plants them (night t's baseline holds the
  planted night t−1).
- Coverage: eligible nights and pairs, people with one, and which signal is missing.
- Comparison with the live one-night message (`unusual-night-v2`) on the same nights.

## Integrity checks in the script

- The general code with the live rule's numbers must agree with `app.teams.unusual_night.detect`
  and `eligible` on every night (as in #302).
- The median-form lines of 300 random eligible nights are recomputed directly from the raw
  28-night windows, and must match.
- The results hold counts, shares and bounds only, no ids or values; they record this plan's
  commit, the script's commit and the command.

## What it cannot show

No night is labelled ill, so firing on ordinary nights is a firing rate, not a clinical false-alarm
rate. Planted changes move every readable signal at once. 2021 Fitbit Sense data with an
unverified temperature scale, not the live API. Clinical validity is not measured.
