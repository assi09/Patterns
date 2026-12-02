# Frozen plan: the weekly load label with Jev on TAWOS (2026-12-02)

**Status: frozen on 2026-12-02**, after the owner answered the six open decisions (section 9).
- Nothing in this plan, targets included, changes after any result is seen. A missed target is
  reported as missed. Different values would be a separately labelled second run.
- **Nothing runs until the owner says go and supplies the separate TypeSafe key** (9.5).
- This is an offline evaluation of a designed extension. It is not built into the app and changes
  no product code.

**Claim wording:** "weekly task load from software-project tickets against the person's own
baseline". Calendars are not claimed. The learned part is a model, not an agent.

## 1. Decided by the owner (2026-12-02)

- **Data:** TAWOS v1.1, filtered as in `eval/tawos_filter_steps_2026-12-02.md` (#309).
  - Work set: Fixed, Done, Complete, Completed, Implemented, Deployed, Resolved.
  - Story points from 1 to 100, with tickets outside the range dropped.
  - A week is usable when the person was active in at least 4 of the previous 8 calendar weeks.
  - Persons need at least 8 kept weeks.
- **Analyses:**
  - **Main:** weeks with at least 2 tickets (173 persons, 5,553 person-weeks).
  - **Secondary:** all usable weeks (232 persons, 9,712 person-weeks), reported separately.
- **Ground truth:** from the person's own story points.
  - **heavy:** the week's points are above the person's 75th percentile.
  - **minimal:** below the 25th percentile.
  - **normal:** otherwise.
- **Split:** by person, balanced across projects, as the main design. Holding out DM whole is an
  extra check.
- **Model:** Jev, pinned to **`jev-1.14.0`** (not `jev-latest`, which can move between runs).
  - Price per the docs on 2026-12-02: $0.042 per 1M input tokens, output free.
- **Cost:** a cap of **$5 in total**, with each run stopping at **$1**.
  - Experiment calls are logged on their own, so the app's cost-per-success figures stay clean.
- **Calibration:** Jev's docs have no "calibrated" field, only a training claim. The plan does not
  claim that the probabilities are calibrated. It measures calibration on the golden set.
- **Embedding comparison (c):** run only if the owner asks, and then with a separate key.
- **Client:** the existing Jev client in `backend/app/agent/jev.py` is plumbing only.
  - The router and guard have a different purpose, input, output and prompt; do not reuse or
    modify them.
  - The load question, input and output are defined separately under `eval/`.
  - No product code changes. The eval script only imports `JevClient` from `jev.py`, with its own
    HTTP timeout. If importing it ever needs an app change, the few lines are copied instead.

## 2. Person-weeks and labels

- A **person-week** is a kept week from the main or secondary analysis. The model never sees the
  assignee id. Weeks are numbered per person.
- **The truth label** for a week compares its summed points with that person's percentiles, over
  the history fixed in decision 9.1.
  - "Above" and "below" are strict, so a week exactly on a percentile is normal.
  - Points are never shown to Jev or to the rules baseline.
- **Hand check:** before any model run, 20 golden weeks (seed 20261202) are printed locally and
  checked by hand to confirm the label follows the rule. The text is not committed.

## 3. Split (frozen before any run)

- Persons are shuffled with seed 20261202 within each project. A share of persons in every
  project goes to **tuning** and the rest to the **golden set** (decision 9.2).
  - A project with a single person goes wholly to the golden set.
- The golden set is frozen by committing the following, so it can be checked without publishing
  ids:
  - the seed;
  - the rule;
  - the SHA-256 of the sorted list of golden assignee ids.
- The golden set is never read while tuning.
- **DM hold-out check:** DM's persons are the test set and everyone else is tuning. The question
  wording tuned on the main tuning group is reused unchanged, and the check is reported
  separately.

## 4. What Jev receives (one Choice question per person-week)

- **This week:** each ticket's title and its description text cut to 300 characters, redacted (9.3, 9.6),
  plus its type and priority.
- **Baseline summary, built by plain code from the person's previous 4 calendar weeks:**
  - tickets per week;
  - the share of each type and each priority;
  - the average title and description length;
  - the number of empty weeks.
  - Baseline weeks are not labelled and carry no points.
- **Question:** `Choice` with options `minimal`, `normal` and `heavy`, plus wording that compares
  this week's load with this person's recent weeks.
  - The wording is new, and it is tuned only on the tuning group.
  - The final wording is committed before the golden run.
- **Recorded per call:**
  - the answer;
  - `probabilities` and `confidence`;
  - input tokens, cost and latency;
  - the model version.
  - No ticket text is written to the results.

## 5. Comparisons

- **(a) Jev**, zero-shot apart from the wording.
- **(b) Rules only,** from counts and type against the person's own previous 4 weeks:
  - **minimal** if this week's ticket count is below `L` × the baseline mean;
  - **heavy** if it is above `H` × the baseline mean;
  - **normal** otherwise.
  - Counts weight Story, Task and Improvement tickets 1 and Bug tickets `b`.
  - `L`, `H` and `b` are chosen on the tuning group only, from a fixed grid
    (`L` ∈ {0.5, 0.6, 0.7, 0.8}, `H` ∈ {1.2, 1.4, 1.6, 1.8, 2.0}, `b` ∈ {0.5, 1}), by macro-F1.
    They are then frozen.
- **(c) Optional:** a small classifier on `text-embedding-3-small` vectors, trained on the tuning
  group. Not run unless the owner asks.

Whether the text adds anything beyond counts is read from (a) against (b) on the golden set.

## 6. The "every week is heavy" person

- Golden persons in the top quarter by median tickets per week are reported as their own group:
  the share of their truth-normal weeks that each model calls normal.
- A model that judges load against other people, not the person's own baseline, would call these
  weeks heavy.

## 7. What is reported, for every run

- Agreement with truth, macro-F1, and Cohen's kappa.
- The 3×3 confusion matrix.
- Recall of `minimal`, because calling a minimal week "normal" is the error that produces a
  wrong "decrease".
- **Repeat-run consistency:** the golden set is run twice more with the same inputs. Report the
  share of identical answers and the mean absolute change in each probability.
- **Calibration:**
  - a reliability table of Jev's top probability in 5 bins, with predicted against observed;
  - the expected calibration error;
  - the same for P(heavy) and for P(minimal).
- **Cost:** per run and in total, from the returned token usage, with every run listed. That
  includes tuning runs, the DM check and any failed run.
- **Combined error with the health side.** From the health comparison (#310) and this test,
  assuming the two errors are independent:
  - **P(decrease shown when load was truly minimal)**
    = P(health fires) × P(load predicted not minimal | truth minimal).
  - **P(decrease missed when health truly dropped and load was not minimal)**
    = 1 − P(health catches) × P(load predicted not minimal | truth not minimal).
  - Each is reported for health versions A, B and C. The independence assumption is stated with
    the numbers.

## 8. Cost estimate (from the audit's character counts)

- **One call** is about 2,100 characters of input:
  - about 3 tickets × (56 title + 300 description) characters;
  - about 400 characters of baseline summary;
  - about 600 characters of question.
  - That is about 525 tokens.
- **One full pass:**
  - main analysis: 5,553 weeks ≈ 2.9 M tokens ≈ **$0.12**;
  - secondary analysis: 9,712 weeks ≈ 5.1 M tokens ≈ **$0.21**.
- **Expected total:**
  - tuning: about 5 passes over the tuning group, about $0.30;
  - golden main and secondary, each with two repeats: about $1.00;
  - DM check: about $0.10.
  - About **$1.40**, under the $5 cap. Each run is stopped by code at $1.

## 9. The owner's answers to the open decisions (2026-12-02)

1. **History for the truth percentiles:** all of the person's kept weeks. This gives a steadier
   truth, and every kept person has at least 8 weeks. Percentiles are computed separately for the
   main analysis (its own kept weeks) and the secondary analysis.
2. **Split:** 40% of persons go to tuning and 60% to the golden set, within each project, as in
   section 3.
3. **Text sent:** each description is cut to its first **300 characters**, and at most **20
   tickets** are sent per week.
   - If a week has more than 20 tickets, the 20 with the latest resolution time are sent.
   - The baseline summary still counts every ticket.
4. **Targets.** These apply to the golden set of the main analysis:
   - **Jev's macro-F1 must be at least 0.05 higher than the rules-only macro-F1;**
   - **Jev's recall of `minimal` must be at least 0.60.**

   Rules for reading the targets:
   - Both are reported as met or missed.
   - The secondary analysis and the DM hold-out check are reported against the same numbers, as
     report-only.
   - The rules-only baseline's own minimal recall is reported beside Jev's.
5. **Key:** a separate TypeSafe key for experiments. It is read from `FA_TYPESAFE_EVAL_API_KEY` in
   `.env`, which is git-ignored. The script refuses to run without it and never falls back to the
   app's key. The spend is logged in `docs/costs.md` as an evaluation line, apart from the app's
   cost-per-success figures.
6. **Sending ticket text to TypeSafe: yes, with redaction.** Before anything leaves the machine,
   code removes the following from titles and descriptions:
   - `@mentions` (an `@` followed by a name);
   - email addresses;
   - TAWOS's own `<USER>` and `<EMAIL>` placeholders.

   Assignee ids, issue ids, issue keys and URLs are never sent. A test in the eval script checks
   the redaction on made-up text. No attempt is made to re-identify anyone, as the TAWOS terms
   require.
