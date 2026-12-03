# Health side of "decrease": versions A, B and C on the 51 LifeSnaps people (2026-12-02)

- Plan: `eval/health_rule_plan_2026-12-02.md`, committed (`bc21eb1`) before the script
  (`69f7742`) ran.
- The owner's targets: fire on at most 10% of ordinary weeks, and catch at least 70% of 2-week
  medium drops.
- **No version meets both targets.**
- Nothing in the product changed.

| Version | Fires on ordinary weeks (of 291) | Medium 2-week drop caught (of 151) | Caught in week 1 / first in week 2 | Meets both |
|---|---|---|---|---|
| A: any "worse" week (today) | 58 (19.9%), **misses ≤10%** | 94.7% | 135 / 8 | no |
| B: "worse" this week and last week | 14 (4.8%) | 67.5%, **misses ≥70%** | 23 / 79 | no |
| C: weighted change ≤ −1.0 | 3 (1.0%) | 62.9%, **misses ≥70%** | 82 / 13 | no |

**Planted drop sizes:** these are reported only; the targets above apply to the medium size.

| Drop | A | B | C |
|---|---|---|---|
| Small (sleep −30 min, HRV −5 ms, resting HR +3) | 69.5% | 26.5% | 8.6% |
| Large (sleep −120 min, HRV −15 ms, resting HR +10) | 99.3% | 92.7% | 89.4% |

**Notes on how the drops were planted and caught:**
- Each planted drop lasts 2 weeks.
  - Week 2's baseline contains the planted week 1, so the drop partly moves into the person's
    "usual" by week 2.
  - This is why B, which needs week 2, catches fewer drops.
- **B's delay:**
  - 79 of B's 102 medium catches came in week 2, one week later than A.
  - The 23 week-1 catches are pairs whose real week before was already "worse".
- **B's first-week handling:** 58 of the 291 eligible weeks have no class last week, so B cannot
  fire on them.
- **Fires per person on ordinary weeks:**
  - A: median 1, maximum 5.
  - B: median 0, maximum 2.
  - C: median 0, maximum 1.
- **Recomputed by hand:** 200 weeks, all equal.

**Tie-break:** none applies, because no version passes. Any new version or target would be a
separately labelled second run.

**After Dr. Romani's review (2026-12-03).** She called the label's weights "all reasonable"; they
are unchanged, so these results stand. Version A fires on 19.9% of ordinary weeks because the
label itself calls about one ordinary week in five "worse". Shuffling days within each person
shows that this comes from real weeks drifting from the previous 28 days, mostly resting heart
rate, not from the weights ([evaluation.md](../../docs/evaluation.md#dr-romanis-review-and-why-ordinary-weeks-are-not-80-steady-2026-12-03)).
A wider band (0.70 there) would change every version here and would need a separately labelled
second run.
