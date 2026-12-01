# Frozen plan: the alert tests of the 2026-12-01 decisions (D4a, D4b)

Committed before any rule below was written or run, as
[docs/decisions-2026-12-01.md](../docs/decisions-2026-12-01.md) (D8) asks. Free: no model call.
Every number named here as a cutoff is a **design choice**; the tests measure it on our own data
and do not validate it.

## Data

- **PMData** (16 people) and **LifeSnaps** (51 with enough sleep and steps), from the git-ignored
  `data/eval/` through `eval/real_data.py`.
- **Tuning set:** PMData and the 30 LifeSnaps people of `real_data.choose_lifesnaps`.
  **Held out:** the other 21 LifeSnaps people, looked at once, after a choice is made on the
  tuning set. This is the split used for `checkin-v2` (`eval/checkin_variants.py`).
- Checked before freezing (aggregate counts only):
  - No one in either dataset has a stress score: 0 of 67. The score needs the daytime heart rate
    while still, which neither dataset records.
  - PMData has none of the four night signals except resting heart rate. LifeSnaps has
    resting heart rate (54 of 71 ids on at least 42 nights), HRV (33), breathing rate
    (`full_sleep_breathing_rate`, 33) and a temperature column (`daily_temperature_variation`, 45).
    31 have all four on at least 42 nights.
  - LifeSnaps' temperature column is not centred on zero (median about -1.4), so its definition
    is not the same as the Google API's `skin_temp_variation_c`. The rule compares each person with
    their own previous nights, so a constant offset does not matter, but its scale is unverified.

## A. `checkin-v3` (D4a): the check-in rule without the stress score

**Change.** `SIGNALS` loses `stress_score`. Everything else in `checkin-v2` stays: 2 signals,
each past the worse edge of the person's usual range by half its width (or its floor) on 4 of
7 worn days. New `RULE` and `CONSENT_VERSION` = `checkin-v3`, so everyone who agreed to v2 is paused
until they agree again. The consent wording names only the signals that remain.

**Expectation, fixed now.** On the research data the stress score never exists, so v3 must give
**exactly** the counts v2 gave on 2026-11-28 and 2026-11-26. Any difference is a bug, not a
result.
- `eval/checkin_real.py` against `eval/results/checkin_real_2026-11-28.json`.
- `eval/checkin_why.py` against `eval/results/checkin_why_2026-11-28.json`.
- The held-out confirmation of `eval/checkin_variants.py` against the v2 candidate's row in
  `eval/results/checkin_variants_2026-11-26.json`.

**What it can show.** That removing the signal changes nothing measured. **What it cannot
show:** how often v2 or v3 fires in production, where the stress score exists. Removing a signal
can only lower firing there; by how much is unknown.

**Unit tests.**
- `detect` never reads `stress_score`; a stress change alone or with one other signal never fires.
- The rule is named `checkin-v3`, and a v2 consent is paused.
- The recipient's notice carries no metric, value or reason.

## B. The one-night rule (D4b), to the person only

**Rule, fixed now (name `unusual-night-v1`).** For the night just ended, each signal is compared
with the person's own previous 28 nights, needing at least 14 of them. The usual range is the
middle half of those nights. A signal is *far* when that night sits past the worse edge of the
range by `FAR` widths of it, or by its floor when the range is narrow.

| Signal | Worse direction | Floor (design choice) |
|---|---|---|
| Resting heart rate | up | 3 bpm |
| HRV | down | 8 ms |
| Breathing rate | up | 1.0 breaths/min |
| Skin temperature variation | up | 0.5 °C |

It fires when at least 2 signals are far on that one night. A night is **eligible** when at
least 2 signals have a reading that night and a usual range.

**Candidates.** `FAR` in {0.5, 1.0, 1.5, 2.0}. The floors and the 2 signals stay fixed.

**Measures, per candidate, on eligible nights.**
1. **Firing on ordinary nights.** The nights are unlabelled, so a firing is counted, not called
   false. Some are real illness. Also reported: alerts per person per 30 eligible nights.
2. **Planted change.** On eligible nights that did not fire, a change is added to every signal the
   night has, and the rule is run again. Three sizes:

   | Size | Resting HR | HRV | Breathing | Temperature |
   |---|---|---|---|---|
   | small | +3 bpm | -5 ms | +0.5 | +0.3 °C |
   | medium | +5 bpm | -10 ms | +1.0 | +0.5 °C |
   | large | +8 bpm | -15 ms | +2.0 | +1.0 °C |

3. **One signal alone.** Resting heart rate +8 bpm only. One signal must not be enough: at most
   1 in 100 of those nights may fire.

**Budget and choice, fixed now.**
- A candidate is admissible when it fires on at most **1 in 30** eligible ordinary nights of the
  tuning set. That is about one message a month for someone who wears the device every night.
- Among admissible candidates, the one finding the most **medium** planted changes on the tuning
  set is chosen; ties go to the fewer firings.
- The held-out 21 are then run once and reported as they come.
- **If no candidate is admissible, no rule ships.** The result is reported.

**Delivery (design choices; tested by unit tests, not by data).**
- To the person only, never the supervisor or HR, in any code path.
- Off until the person turns it on.
- At most one message per 3 days.
- Checked after a sync, about the night just ended, so the earliest message is the next morning.
- Wording: "your readings last night look unusual for you", with the signals that moved. Never an
  illness, a diagnosis, distress or advice to seek care.

**What it can show.**
- How often each candidate fires on ordinary nights of real people's data.
- How often it finds a planted change of a given size.

**What it cannot show.**
- That it detects illness: no night is labelled ill.
- Its accuracy on Fitbit through the Google API: the studies used Oura and Apple Watch, and
  LifeSnaps used Fitbit devices from 2021.
- Any benefit to the person.
- Production skin temperature is missing until Fitbit has the person's own baseline, so new users
  have fewer signals.

## Results go to

`eval/results/checkin_v3_2026-12-01.json` and `eval/results/unusual_night_2026-12-01.json`, with
counts only, no person's values. A section in `docs/evaluation.md`, rows in `docs/current.md`.
