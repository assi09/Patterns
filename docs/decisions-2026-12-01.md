# Decisions of 2026-12-01 and the evidence behind them

For Claude Code and Codex. Read this before changing anything. Each decision says what to
build, what backs it, and what is only a design choice. Nothing here is a medical claim.

**Evidence status.** Every study below was read from its abstract or a search excerpt, not
the full paper. Check a study before it goes on a slide or into the report. Where a number has
no source it is marked **design choice**, and the report must say so.

## Principles

1. Code computes every figure and every alert. A model may at most word a sentence or two.
2. The signals and the personal-baseline method are study-backed. The cutoffs are documented
   design choices, tested on our own data.
3. No claim that the app improves well-being. It gives a supervisor an early, accurate,
   privacy-limited picture, and the supervisor decides.
4. Every result says "what followed, not what the change caused".
5. The 5-person minimum applies to every team figure, including survey answers.

## D1. The brief shows the same five metrics every time

**Build.** HRV, time asleep, resting heart rate, steps, and breathing rate (`respiratory_rate`,
once added to `TEAM_METRICS`). Recovery drops out of the brief: it is built from HRV, resting
heart rate and sleep, so it is not independent evidence. Today `TEAM_METRICS` has no breathing
rate, so until it is added the fifth is Recovery.

- Weekly is the headline. Daily figures stay (`team_daily_metrics`, PR #284) for "what happened
  last night", with the existing "not tested" line, and are labelled noisy.
- When a metric has fewer than 5 people, show "not enough data" for it. Do not drop it.

**Evidence.**
- HRV: lower HRV goes with higher occupational stress and burnout in systematic reviews.
  https://pubmed.ncbi.nlm.nih.gov/29910218/ ·
  https://pmc.ncbi.nlm.nih.gov/articles/PMC6193670 ·
  https://pmc.ncbi.nlm.nih.gov/articles/PMC12794872
- Time asleep: under 6 hours was the main risk factor for later clinical burnout in 388 workers.
  https://pubmed.ncbi.nlm.nih.gov/22449013/ . Counter-evidence: one longitudinal study found
  insomnia did not predict burnout. https://link.springer.com/doi/10.1007/s12529-010-9107-8
- Fitbit sleep versus lab sleep: sleep-staging models showed no significant difference in total
  sleep time. https://pmc.ncbi.nlm.nih.gov/articles/PMC6908975 ; stage accuracy is only
  moderate. https://pmc.ncbi.nlm.nih.gov/articles/PMC11004611/
- Resting heart rate: job stress goes with higher heart rate
  (https://pmc.ncbi.nlm.nih.gov/articles/PMC6193670); elevated resting heart rate and sleep
  tracked flu-like illness in 47,249 Fitbit users. https://pmc.ncbi.nlm.nih.gov/articles/PMC8048388
- Steps: 33 studies, 96,173 adults; 7,000+ steps a day went with lower depression risk in
  prospective cohorts. https://pmc.ncbi.nlm.nih.gov/articles/PMC11650418/
- Breathing rate: higher sleep respiratory rate went with higher weekly perceived stress in
  college students (one sample, not workers).
  https://pdodds.w3.uvm.edu/research/papers/years/2023/bloomfield2023a.pdf

**Not backed (do not lead with these):** bedtime clock time (the studied quantity is sleep
*regularity*, which the app lacks: https://elifesciences.org/articles/88359), calories, heart-rate
zones, activity-intensity minutes, Active Zone Minutes, the Strain score, the Stress score
(no link with self-reported stress in our own data, `docs/teams.md`).

**Limit to state.** These studies are about individuals. No study I found validates team
well-being from wearables. Validated well-being is measured by survey. The review of wearables
for burnout screened 505 papers and found 10 eligible: https://www.jmir.org/2024/1/e50253

## D2. Size-of-change floors

Keep the current floors. Only one has a source.

| Metric | Floor | Status |
| --- | --- | --- |
| Steps | 1,000 | Sourced: each extra 1,000 daily steps went with lower depression risk (RR 0.91), same meta-analysis as D1 |
| HRV | 3 ms | **Design choice** |
| Resting heart rate | 2 bpm | **Design choice** |
| Time asleep | 20 min | **Design choice** |

Compare each person with their own previous weeks, never with a population cutoff. A single
fever or HRV threshold across people is not appropriate:
https://link.springer.com/10.1038/s41598-020-78355-6 ; prior data on the same person is critical
for stress recognition: https://microsoft.com/en-us/research/uploads/prod/2022/10/Stress_Sensing_2022.pdf

## D3. No agent in detection, brief or alert

Code selects, compares and fills fixed sentences. The only model use left is wording, and it is
optional. Dropping the model's choice of "up to three highlights" is the simpler design that
criterion 3 asks us to test (see D8). Do not add a learned policy or reinforcement learning:
there is no data volume for it and it breaks "code computes, a person decides".

## D4. Alerts

### D4a. The existing check-in alert (`backend/app/teams/checkin.py`)

- Remove `stress_score` from `SIGNALS`. Nothing backs it.
- Keep the rule: at least 2 signals far outside the person's own range on 4 of the last 7 days
  (**design choice**; on 21 held-out real people it found 79 of 111 planted weeks and fired on
  none of 150 ordinary ones, per the code's notes).
- Any rule change needs a new `RULE` name and a new `CONSENT_VERSION`, because the code pauses
  everyone who agreed to the old wording until they agree again.
- **Correct the wording everywhere.** The notice is not nameless. It tells the supervisor and
  HR "please check in with <person>", with no metric, value or reason. Docs and slides that say
  "nameless" are wrong.

### D4b. A new one-night illness rule, to the person only

- Signals, each against the person's own baseline: resting heart rate up, HRV down, breathing
  rate up, skin temperature up. Fire when at least two are far outside the person's range on
  one night. The cutoff is a **design choice**.
- Goes to the person only, never the supervisor or HR. Reason: the best multimodal model had
  82% sensitivity and 63% specificity, so many healthy nights fire.
  https://pubmed.ncbi.nlm.nih.gov/35236896/
- The earliest possible alert is the next morning: Fitbit gives one value per night for these
  signals. Do not call it instant.
- Word it as "your readings look unusual", never as a diagnosis or as distress.
- **Correction, 2026-12-02.** The rule built from this decision (3 of 4 signals, FAR 0.5) was
  tested on 2026-12-01 with **3 signals, not 4**: skin temperature never reached the research
  data (a join error in `eval/unusual_night.py`). Rerun with temperature, the same frozen plan
  rejects FAR 0.5 and chooses 1.0
  ([evaluation.md](evaluation.md#corrected-rerun-with-skin-temperature-2026-12-02)).

**Evidence.**
- Resting heart rate, steps, sleep: 81% of 32 COVID cases had changes in heart rate, steps or
  sleep; 63% could have been flagged before symptoms by extreme resting heart rate rises, in a
  two-tier system. https://www.nature.com/articles/s41551-020-00640-6
- A real-time alert gave one red or green verdict per day; signals appeared a median of 3 days
  before symptoms. https://www.nature.com/articles/s41591-021-01593-2
- HRV changed up to seven days before a positive swab (Apple Watch, health care workers).
  https://health.mountsinai.org/?p=39357 · https://pubmed.ncbi.nlm.nih.gov/33529156/
- Breathing rate: an increase of 3 to 5 breaths a minute can indicate deterioration;
  https://pmc.ncbi.nlm.nih.gov/articles/PMC8443549 . It rose three days before a positive test in
  athletes, with HRV and resting heart rate the day before.
  https://pmc.ncbi.nlm.nih.gov/articles/PMC10333556 (WHOOP's own paper:
  https://pmc.ncbi.nlm.nih.gov/articles/PMC7728254)
- Skin temperature: TemPredict, 63,153 Oura users (link above); a 50-person study found fever
  onset in 93% of cases about three days before symptoms.
  https://mobihealthnews.com/news/oura-ring-detects-onset-fever-common-covid-19-symptom
- Known false alarms: medication, air travel, menstrual cycle, altitude.
  https://medicalxpress.com/news/2020-12-smartwatch-early-illness.pdf

**Not tested anywhere I found:** minute-by-minute illness alerts, one night alone reaching a
supervisor, or any evidence that an alert improves well-being. Sleep and burnout evidence is a
45-nurse exploratory study. https://par.nsf.gov/biblio/10671885-objective-biobehavioral-measures-reflect-burnout-states-temporal-changes-nursing-population-prospective-observational-assessment

**Caveats.** The skin-temperature and HRV studies used Oura and Apple Watch sensors. Fitbit
reports skin temperature as a nightly change from a personal baseline, missing until a baseline
exists. Do not claim the same accuracy.

**Privacy.** Design principles from a review of 74 workplace wearable studies: informed consent,
anonymisation, transparency, employee autonomy, data minimisation.
https://www.surrey.ac.uk/news/organisations-may-soon-monitor-staff-through-wearable-devices-should-they
Lebanese law has not been checked.

## D5. Explorer

Add `respiratory_rate` and `skin_temp_variation_c` to `CATALOG` in
`backend/app/teams/explorer.py`, with a nightly rule like HRV. Both are already synced
(`backend/app/sync/daily.py`). They rank low for well-being and are shown only so every
collected metric is visible in the all-metrics view. Also decide whether to show
`still_minutes`, `still_hr_above_resting`, `wear_minutes`, and (Takeout only) `readiness`,
`sleep_score`; none has well-being evidence.

| Metric | Well-being / strain evidence | Illness evidence |
| --- | --- | --- |
| Breathing rate | Weak to moderate (one student study) | Good |
| Skin temperature | Weak: higher depressive symptoms went with higher temperature in 20,000+ Oura users, causality unknown. https://today.ucsd.edu/story/researchers-uncover-surprising-link-between-body-temperature-and-depression | Good for fever |
| Still minutes | Weak and conflicting: https://pmc.ncbi.nlm.nih.gov/articles/PMC12367128 versus https://pmc.ncbi.nlm.nih.gov/articles/PMC12449258/ | None |

## D6. Surveys (optional, team averages only, at least 5 answers, never linked to names)

1. **Weekly:** "How demanding was your week?" (the app already has a nightly day version,
   `backend/app/teams/pulse.py`).
2. **Every two weeks:** WHO-5 well-being index, official WHO wording and scoring, cite WHO. The
   standard version covers the past two weeks, so keep that cycle; a shorter adaptation would
   not be the validated instrument. Copy the wording from WHO's own page, do not paraphrase.
3. **After a recorded decision ends:** "Was this change helpful, 0 to 5", once per decision.

Rewards raise participation but can bias answers or feel like pressure. Keep it voluntary. Check
the consent wording says the survey exists and who sees the averages. Test the 5-answer minimum:
a leak there is worse than a missing feature. Data starts the day it ships, so make no claim
from it; present it as built and collecting.

## D7. Decision memory (a past decision, read through the harness)

- Headline: the next full calendar week after the decision, same rule every time.
- Strip underneath: the days after the decision, from `team_daily_metrics`. Start the day
  **after** the decision: sleep is dated by the local day it ended (`docs/metrics.md`), so an
  evening decision on the 5th shows up in the night filed under the 6th.
- Two decisions in one week share the weekly block; say so with both dates. No cutoff, no
  special case. The strip separates the days.
- Five brief metrics only, plus the survey averages from D6. Show nothing below 5 people.
- Two fixed lines on screen: "This is what followed, not what the change caused." and "Daily
  figures are noisy; the week is the headline."
- Same-type matching is by a type tag the supervisor sets, not by guessing.
- The window is a **convenience and consistency choice, not validated**. No study I found gives a
  window for how long Fitbit metrics move after a schedule change. Related timing evidence: a
  night's heart rate and HRV respond to the day's work load
  (https://pmc.ncbi.nlm.nih.gov/articles/PMC8259705/), and sports guidance uses 7-day averages
  (https://www.ais.gov.au/__data/assets/pdf_file/0013/1130260/HRV-BPG_FINAL.pdf).
- Rebound caveat from our own simulation: an ordinary rebound makes a useless change look
  helpful in 39 to 84% of cases (`docs/change-memory.md`).
- A single meeting is a weak unit. Lasting changes (a meeting-free day each week) are the
  plausible ones.

## D8. How to test it (freeze the plan before running)

Old brief (code ranks, model trims to three) against new brief (five fixed metrics) on the same
320 real team-weeks, plus 20 to 30 synthetic multi-finding weeks with the answer labelled
beforehand. On real data 147 of 149 ready weeks have nothing to say, so the two will mostly be
identical; the difference shows in the 2 weeks with findings and in the synthetic weeks.

Measures, all computed by code: coverage of the five metrics, misses and noise, week-to-week
stability, silence ("not enough data"), cost per brief (model calls), and difference rate.
Report it either way. It shows the fixed five is more consistent and cheaper. It does not show
that supervisors decide better.

Alert tests: the one-night rule's false-alarm rate on ordinary real weeks, and its hit rate on
planted illness-like changes, on a frozen split. Put the plan in a file and commit it first.

## D9. What we say, and to whom

- Dr. Sakr (Employee Health): she advised choosing metrics from validated studies, and said a
  fixed set of the most important metrics beats an arbitrary one each time, and that HRV and
  resting heart rate matter more than steps. Quote it as her advice with the date (2026-12-01).
  Do not say she chose the five or approved the design. She also called the alert a privacy risk.
- Dr. Romani (AUB Health and Wellness Center): present these decisions, not the whole app. Say
  we cannot prove the app improves health, only that it gives an accurate, privacy-limited early
  picture; ask what a wellness program would do with it and how to measure whether it helped.
  Name WHO-5 as how we would test it.
- Never say "no harm". Say "designed to limit harm".

## Not doing now (future work, say so)

Validating the memory window and the thresholds with an expert; reinforcement learning or any
recommendation engine; a regular-bedtime (sleep regularity) metric; Lebanese-law review;
checking the studies against full text.

## Order of work

1. Commit this file and the frozen test plans (D8) before building.
2. Separate branches for each agent; do not let two agents edit the same file.
3. D4a/D4b, D5, D1 first; D6 and D7 only if they stay small.
4. Run the old-versus-new comparison, then batch 5 and the report.
