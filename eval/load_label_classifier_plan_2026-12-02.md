# Frozen plan: a local trained classifier for the load label, and the decision rule (2026-12-02)

**Committed before the classifier exists and before any result of Jev's golden runs has been
read.** The owner's decision rule below was set on 2026-12-02. It does not change after any number
is seen. Every contender's result is reported side by side, whatever the outcome.

It extends `eval/load_label_plan_2026-12-02.md` (#311). That plan's data, filters, labels, person
split (`eval/results/load_label_split_2026-12-02.json`) and golden set are reused unchanged.

## The classifier (contender 3)

- **Encoder:** `BAAI/bge-small-en-v1.5`, run locally. There is no API key, and no text leaves the
  machine. Python packages for it (`sentence-transformers`, `scikit-learn`) are installed in a
  separate, git-ignored evaluation environment. They are not added to the product's dependencies.
- **Text:** exactly what Jev receives.
  - The tickets are redacted, with each description cut to 300 characters.
  - At most 20 tickets per week, the latest resolved first.
  - Each ticket is written as `type | priority | title | description`, and the tickets are joined
    with newlines.
- **Features per person-week, by plain code. Story points are hidden.**
  1. The embedding of this week's text: 384 values, normalised.
  2. The embedding of the previous 4 calendar weeks' text, written the same way. A zero vector if
     those weeks had no tickets.
  3. The difference between the two.
  4. The numeric baseline summary Jev receives:
     - this week's ticket count;
     - tickets per week in each of the previous 4 weeks, with their mean;
     - weeks with no tickets;
     - the share of Bug tickets this week and in the baseline;
     - the average title and description length this week and in the baseline.

  The numeric features are standardised on the tuning group.
- **Model:** multinomial logistic regression with `class_weight="balanced"`, `max_iter=2000`, and
  seed 20261202.
  - `C` is chosen from {0.01, 0.1, 1, 10} by 5-fold cross-validation grouped by person, on the
    tuning group only. The choice is by macro-F1.
  - The model is then refitted on the whole tuning group.
- **Training data:** the tuning group only (80 persons). Each analysis is fitted on its own tuning
  weeks.
  - The DM check trains on all non-DM persons and tests on DM.
  - The golden set is used once, for the final prediction.
- **Repeat-run consistency:** the classifier is deterministic given the seed. The golden
  prediction is made twice and the share of identical answers is reported. It is expected to be 1.

## Contenders and metrics

- **The contenders,** on the same golden set of the main analysis:
  1. rules-only (`eval/results/load_label_rules_2026-12-02.json`);
  2. Jev (`jev-1.14.0`, wording v5, run 1 of 3);
  3. the classifier.
- **Metrics:** macro-F1 and minimal recall. Agreement, kappa and the confusion matrix are reported
  as well, but plain accuracy decides nothing.
- **Pass:** a model passes if its macro-F1 is **at least 0.05 above rules-only** and its
  **minimal recall is at least 0.60**.

## Outcomes (the owner's rule, fixed now)

1. **One or both models pass:** use the simpler of those that pass. The classifier counts as
   simpler than Jev, because Jev is an outside API. The other model's result is reported too.
2. **No model passes, but rules-only has minimal recall ≥ 0.60:** keep the load label as a
   rules-only feature, with no AI.
3. **Nothing has minimal recall ≥ 0.60** (rules-only included): drop the load part from the
   build. It stays as a documented design that was tested and dropped. The deterministic health
   label and the briefing are kept.

All three contenders are reported side by side for the main analysis. The secondary analysis and
the DM check are report-only. No result is chosen after the fact. No product code changes, and
nothing is merged.

Results: `eval/results/load_label_decision_2026-12-02.json`. Command, from the repository root,
with the container up: `PYTHONPATH=backend:eval <eval-env>/bin/python
eval/load_label_classifier.py`.
