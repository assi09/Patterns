# Designed extension: a weekly load label and a "decrease" suggestion (offline only)

**What this is.**
- This is a designed extension, tested offline on TAWOS software-project tickets.
- It is **not built into the app.** No product code changed, and nothing about it is user-facing.
- Nothing here changes the check-in alert, the one-night rule, the weekly health label or the
  briefing.
- The experiment's spend is on its own line in [costs.md](../costs.md). It is kept out of the
  app's cost and load figures.

**Claim wording.** The load label measures "weekly task load from software-project tickets
against the person's own baseline". It is not derived from calendars. The learned part is a model,
not an agent.

## The design

| Part | What it is | Learned? |
|---|---|---|
| Health label | The weekly worse / steady / better label from the five-metric score (#300), unchanged. It never triggers alerts. | No: a fixed formula |
| Load label | minimal / normal / heavy for one person's week, from the text of that week's tickets against the same person's previous weeks | Yes |
| Suggestion | **"Decrease"** only when the health trigger holds **and** load is not minimal. Every other case gives one outcome: "no decrease needed (keep or increase)". | No: a fixed rule |

- **The suggestion is advice to a human,** the supervisor or HR, and nothing happens
  automatically.
- **Its wording** says "load was high in the same week", never "because".
- **A separate "increase" outcome** has not been decided.
- **The health trigger is A, chosen by the owner on 2 December:** any "worse" week, and load
  is not minimal. This is today's rule, so nothing in the repository changes.
  - B and C were compared and reported. A fires on 19.9% of ordinary weeks and catches 94.7% of
    planted drops. B fires on 4.8% and catches 67.5%. C fires on 1.0% and catches 62.9%.
  - No version met both pre-set targets.
  - A was chosen as the most balanced option on the combined-error table below.

## How it was tested

The plans and targets were committed before each run. Health and load were tested separately,
because no data pairs the two.

**1. The data.**
- The source is TAWOS v1.1: open-source Jira tickets, Apache 2.0, research use only.
- It was audited with counts only (#308).
- It was filtered in fixed steps (#309):
  - the wider work set;
  - story points from 1 to 100;
  - active in at least 4 of the previous 8 weeks;
  - at least 2 tickets in the week.
- That leaves 173 people and 5,553 person-weeks.
- **The truth label** comes from each person's own story points: below their 25th percentile is
  minimal, above their 75th is heavy.
- **The split is by person,** balanced across projects: 80 people for tuning and 152 in the golden
  set, which was frozen by hash before any model call.

**2. The health trigger** (#310, on the 51 LifeSnaps people). The owner's targets were to fire on
at most 10% of ordinary weeks and catch at least 70% of 2-week planted drops.

| Health trigger | Fires on ordinary weeks | Catches a 2-week medium drop |
|---|---|---|
| A: any "worse" week | 19.9% | 94.7% |
| B: "worse" two weeks in a row | 4.8% | 67.5% |
| C: weighted change ≤ −1.0 | 1.0% | 62.9% |

None met both targets. B came closest, and it catches one week later than A.
Dr. Romani called the label's weights "all reasonable" on 2026-12-03, so these results stand. A
fires often because the label calls about one ordinary week in five "worse", which comes from real
weeks drifting, mostly resting heart rate, not from the weights
([evaluation.md](../evaluation.md#dr-romanis-review-and-why-ordinary-weeks-are-not-80-steady-2026-12-03)).

**3. The load label: three designs on the same golden set** (#311, #312, #313).

The pass rule was set beforehand: macro-F1 at least 0.05 above rules-only, and minimal recall at
least 0.60.

| Design | Macro-F1 | Minimal recall | Passes |
|---|---|---|---|
| Rules-only: ticket counts and type against the person's own baseline | 0.458 | 0.289 | — |
| Jev (`jev-1.14.0`), a decision model, used zero-shot | 0.457 | 0.320 | no |
| **Local classifier**: `bge-small-en-v1.5` embeddings run locally, logistic regression | **0.557** | **0.624** | **yes** |

- **The local classifier is the best of the three designs compared.** By the rule committed
  beforehand, it is the one to use.
- **The pass is narrow.** Minimal recall is 0.624 against 0.60. Agreement with the truth is 56%
  and kappa is 0.31: a weak but real signal.
- It also passed on all usable weeks (0.584 / 0.747), and on a project it never trained on, DM
  (0.497 / 0.615).
- **How it gets there:** it calls 31.5% of weeks minimal, where the truth is 21.0%.
- **Jev added nothing over the count rules.** Its top-choice confidence of 0.8–1.0 was right 53%
  of the time.
- **Cost:**
  - Jev: $1.49 on a separate experiment key.
  - The local classifier: $0, and no text leaves the machine.

## Combined effect on the "decrease" suggestion

This assumes the health and load errors are independent, from the main golden set and #310.

| Health trigger | Load design | "Decrease" shown when load was truly minimal | "Decrease" withheld when it was due |
|---|---|---|---|
| A | rules-only | 14.2% | 14.1% |
| A | Jev | 13.6% | 13.7% |
| **A (chosen)** | **classifier** | **7.5%** | **27.3%** |
| B | rules-only | 3.4% | 38.7% |
| B | Jev | 3.3% | 38.5% |
| B | classifier | 1.8% | 48.2% |
| C | rules-only | 0.7% | 42.9% |
| C | Jev | 0.7% | 42.7% |
| C | classifier | 0.4% | 51.7% |

**Reading the table.**
- The health trigger sets most of the trade-off.
- **With A, the chosen trigger, and the classifier,** 7.5% of light weeks get a wrong "decrease"
  and 27.3% of the decreases that were due are withheld. That is the most balanced of the nine
  pairs. A also fires on about one ordinary week in five on the health side.
- **With B and the classifier,** a wrong "decrease" on a light week is rare (1.8%). But about half
  of the decreases that were due are withheld (48.2%). That comes from B missing about a third of
  real drops, and from the classifier reading some normal weeks as minimal.
- **C withholds slightly more** (51.7%), for a smaller gain on wrong decreases (0.4%).

## Where everything is

| Step | PR | Results |
|---|---|---|
| TAWOS audit, counts only | #308 | `eval/results/tawos_audit_2026-12-02.{json,md}` |
| Filter steps and gate | #309 | `eval/results/tawos_filter_steps_2026-12-02.{json,md}` |
| Health trigger A / B / C | #310 | `eval/results/health_rule_compare_2026-12-02.{json,md}` |
| Load-label plan, frozen | #311 | `eval/load_label_plan_2026-12-02.md` |
| Jev golden run | #312 | `eval/results/load_label_jev_2026-12-02.{json,md}` |
| Local classifier and the decision | #313 | `eval/results/load_label_decision_2026-12-02.{json,md}` |
| A check of the truth labels, after the results (no model) | #315 | `eval/results/load_label_check_2026-12-03.{json,md}` |
