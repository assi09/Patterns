# Plan (DRAFT, not frozen): the weekly load label with Jev on TAWOS (2026-12-02)

**Status: draft for the owner.**
- Nothing in this plan runs until the owner has answered the open decisions in section 9, the plan
  has been committed again as frozen, and the owner has said go.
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

- **This week:** each ticket's title and its description text cut to N characters (decision 9.3),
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

## 9. Open decisions for the owner (answer before this plan is frozen)

1. **Which history the truth percentiles use:**
   - (i) all of the person's kept weeks, stable but including later weeks (recommended);
   - (ii) only the previous 8 calendar weeks, closer to "recent" but computed from 4 to 8 values.
2. **Tuning / golden share:** 40% tuning and 60% golden is recommended. Jev is zero-shot, so the
   tuning group only shapes the wording.
3. **Description cut (N):** 300 characters per ticket is recommended (the median description has
   335 characters). Also: a cap on tickets shown per week, with 20 recommended.
4. **Targets:** none is set yet. One option is report-only, with the main claim being (a) against
   (b) on the golden set. Another is a target such as "Jev's macro-F1 beats rules-only by at
   least 0.05 on the golden set, and minimal recall is at least 0.6".
5. **API key:** a separate TypeSafe key for experiments (recommended), or the app key with
   separate logging.
6. **Sending ticket text to TypeSafe:**
   - TAWOS is public, Apache 2.0, research use only.
   - TypeSafe's privacy policy says it does not train on input.
   - No retention period is stated; zero retention is enterprise-only.
   - No assignee id or issue key is sent.
   - Is sending the text acceptable?
