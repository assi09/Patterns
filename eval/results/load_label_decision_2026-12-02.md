# Load label: rules-only, Jev and a local classifier on the same golden set (2026-12-02)

**Provenance**
- The plan and the owner's keep-or-drop rule were frozen in `f866af4`. That was before the
  classifier existed and before Jev's golden results were read.
- The script was committed in `e79d342` and run once.

**The classifier**
- Encoder: `BAAI/bge-small-en-v1.5`, run locally. No text left the machine and there was no API
  cost.
- Model: logistic regression on this week's and the previous 4 weeks' embeddings, plus the numeric
  baseline summary. Story points are hidden from it.
- It was fitted on the tuning group only. `C` = 1.0 was chosen by grouped 5-fold cross-validation
  (macro-F1 0.552).
- Repeat predictions were 100% identical.

## Main analysis, golden set (3,744 weeks): the decision is made here

| | Rules-only | Jev (`jev-1.14.0`, v5) | Classifier |
|---|---|---|---|
| Macro-F1 | 0.458 | 0.457 | **0.557** |
| Minimal recall | 0.289 | 0.320 | **0.624** |
| Agreement / kappa | 0.495 / 0.173 | 0.473 / 0.194 | 0.561 / 0.315 |
| Predicted minimal share (truth 21.0%) | 13.4% | 13.7% | 31.5% |
| Minimal precision | 0.45 | 0.49 | 0.42 |
| Truth-normal weeks called minimal | 11.8% | 11.7% | 29.4% |
| Margin over rules-only | | −0.001 | **+0.099** |
| Passes (≥ +0.05 and minimal recall ≥ 0.60) | | no | **yes** |

**Outcome 1:** the classifier passes and Jev does not, so the rule says to use the classifier.

## Report only

| | Rules-only | Jev | Classifier | Classifier passes |
|---|---|---|---|---|
| Secondary, all usable weeks (6,471): macro-F1 / minimal recall | 0.517 / 0.414 | 0.511 / 0.487 | 0.584 / 0.747 | yes |
| DM hold-out (1,897; trained on non-DM): macro-F1 / minimal recall | 0.411 / 0.153 | 0.425 / 0.225 | 0.497 / 0.615 | yes |

## Combined with the health side (#310)

The formula is the one in section 7 of the Jev plan, assuming the two errors are independent.

| Health version | Decrease shown when load was minimal (rules / Jev / classifier) | Decrease missed when due (rules / Jev / classifier) |
|---|---|---|
| A | 14.2% / 13.6% / 7.5% | 14.1% / 13.7% / 27.3% |
| B | 3.4% / 3.3% / 1.8% | 38.7% / 38.5% / 48.2% |
| C | 0.7% / 0.7% / 0.4% | 42.9% / 42.7% / 51.7% |

The classifier reaches its minimal recall by calling minimal more often (31.5% against 21.0%).
That halves the wrong decreases on minimal weeks. It also means more decreases that were due are
withheld, because a week wrongly read as minimal blocks the decrease.
