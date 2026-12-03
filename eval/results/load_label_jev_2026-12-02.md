# Load label with Jev on TAWOS: golden results (2026-12-02)

**Provenance**
- Plan `eval/load_label_plan_2026-12-02.md`, frozen in `8714249`.
- Golden set frozen by hash in `842517f`, before any model call.
- Rules-only baseline tuned on the tuning group and frozen in `20df55d`.
- Wording v5 frozen in `340f175`, after five passes on the tuning group (macro-F1 0.474, against
  0.450 for rules-only on the same group).

**Model and cost**
- Model `jev-1.14.0`, on the separate experiment key.
- 41,588 calls, costing **$1.49** of the $5 cap. No run reached the $1 stop.
- Full numbers, including every run, are in `load_label_jev_2026-12-02.json`.

**Hand check, before any model call:** 20 golden weeks, all labelled as the rule says. The
redaction test on made-up text passed.

## Main analysis, golden set (152 persons, 3,744 weeks): targets apply here

| | Jev | Rules-only |
|---|---|---|
| Macro-F1 | 0.457 | 0.458 |
| Minimal recall | 0.320 | 0.289 |
| Agreement / kappa | 0.473 / 0.194 | 0.495 / 0.173 |
| Predicted minimal / normal / heavy | 13.7% / 35.8% / 50.4% | 13.4% / 49.2% / 37.4% |

The truth is 21.0% minimal, 55.6% normal and 23.4% heavy.

- **Targets: both missed.**
  - Jev's macro-F1 is −0.001 against rules-only, short of the +0.05 needed.
  - Jev's minimal recall is 0.32, short of the 0.60 needed.
- **Repeat runs:** across the three runs, 92.7% of weeks got the same choice every time. The mean
  absolute change in a probability was 0.020.
- **Calibration:** these are measured numbers, and no claim of calibration is made. Jev is
  overconfident.
  - When its top probability was 0.8–1.0 (mean 0.90), it was right 53% of the time.
  - At 0.6–0.8 (mean 0.68), it was right 45% of the time.
  - Expected calibration error: 0.18 for the top choice, 0.23 for P(heavy) and 0.05 for
    P(minimal).
- **"Every week is heavy" persons:** these are the 17 golden persons in the top quarter by tickets
  per week. On their 542 truth-normal weeks, Jev said normal on 54.1% and rules-only on 55.2%.

## Secondary analysis (all usable weeks, 6,471 golden weeks): report only

| | Jev | Rules-only |
|---|---|---|
| Macro-F1 | 0.511 | 0.517 |
| Minimal recall | 0.487 | 0.414 |

Repeat runs agreed on 92.4% of weeks.

## DM hold-out check (1,897 DM weeks): report only

| | Jev | Rules-only |
|---|---|---|
| Macro-F1 | 0.425 | 0.411 |
| Minimal recall | 0.225 | 0.153 |

DM persons in the tuning group also shaped the wording.

## Combined with the health side (#310)

This uses the main analysis and assumes the two errors are independent.

| Health version | Decrease shown when load was minimal (Jev / rules) | Decrease missed when due (Jev / rules) |
|---|---|---|
| A | 13.6% / 14.2% | 13.7% / 14.1% |
| B | 3.3% / 3.4% | 38.5% / 38.7% |
| C | 0.7% / 0.7% | 42.7% / 42.9% |
