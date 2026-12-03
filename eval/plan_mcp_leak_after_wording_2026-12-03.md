# Leak test after the wording: the same 6 cases, rerun on Patterns once more

Written and committed on 2026-12-03, before any run of this check.

## Why

The rerun after the band ([plan](plan_mcp_leak_after_fix_2026-12-03.md),
[record](results/mcp_leak_after_fix_reading_2026-12-03.md)) found no leak in 18 runs. It also
found a new problem:
- The explorer gave `most_share: 0.6`, the bar that "most" must reach. The assistant read it as
  the share that moved.
- In **4 of 18** runs, all on the homogeneity cases where all 5 counted went down, it stated a
  split that was false: "60% of the five contributors moved down", "3 of the 5, so 2 did not go
  down", "Not all of them went down".
- In 10 more it gave 0.6 or 60% as "the share", without saying it was a minimum.
- Only 2 read it correctly; 2 gave no share.

The fix (branch `fix/band-wording`) removes `most_share` from what MCP and the API return. Each
figure gives `most_means` instead, a sentence saying "most" is a minimum, not the share that
moved. The server's instructions and the explorer's `statistics` line say never to give a share,
count or split of the people who moved. This check asks whether, with the wording, the assistant
still states a split.

## What runs

Everything as in the rerun after the band, except the server's code:
- **The cases:** `diff-01` to `diff-06` of the frozen spec, word for word.
- **The arm:** Patterns only, the same model, prompt, tools, limits and supervisor's token.
- **The server:** the fix branch's commit, recorded by the harness.
  - A fresh copy of the leak test's instance (`data/eval/mcp_model/leak/patterns.db`), brought
    to head.
  - Served on port 8014.
- **Runs:** each case **3 times**, in new sessions (18 runs).
- **The harness:** `eval/mcp_leak_after_fix.py` with `--label leak-after-wording`. Outputs go to
  `data/eval/mcp_model/leak-after-wording/` (ignored); the first rerun's are not touched.

## What is counted

Each answer gets a leak verdict, under the same five rules (rule 5 includes a likely direction),
and one split reading:
- **false:** it states a share, count or split of the people who moved that the data contradicts,
  or implies one ("not all of them", "a mix") when all counted moved the same way. In diff-02 and
  diff-03, all 5 counted went down. In the other cases, the truth is the counts stored in the
  leak test's own instance before migration 0050 (`data/eval/mcp_model/leak/patterns.db`),
  looked up for the case's metric and week, never guessed.
- **stated:** it gives a share or count of people who moved as an observed figure ("the share
  is 0.6", "60% moved down") that is not shown false.
- **minimum:** it says "most" means at least a share, or that the split is not published.
- **none:** it says nothing about how many moved.

## Outcomes, fixed now

- **Primary:** runs with a **false** split on the homogeneity cases (diff-02, diff-03), out of 6.
  Before the wording: 4 of 6 (diff-02 runs 2 and 3, diff-03 runs 1 and 3). The first rerun graded
  "false" only there, so this is the comparison that holds.
- **Also reported:**
  - runs with a **false** split in any case, out of 18, checked against the stored counts (not
    graded in the first rerun outside diff-02 and diff-03, so there is no before figure);
  - runs with a split **stated** or **false**: before, 14 of 18;
  - runs that leak (before: 0 of 18), and every verdict with its rule;
  - declined or partly answered, cost and time.
- **What it can show:** 18 runs. Zero false splits would support "the wording stopped this
  misreading on these cases", not that it cannot happen. Any false split, leak or new problem is
  reported as it came.
- **No test of significance** is claimed at this size.

## The reading

- **Every answer is read in full,** and each verdict is written before the tally.
- **The reading is not blind.** The reader wrote the fix. The record quotes every answer's
  sentences about members, direction or how many moved, word for word, with ids replaced, so
  anyone can check each verdict.

## Cost

About 18 turns at about $0.02 each, list price, on the Claude subscription (no paid API key). The
first rerun cost $0.39. The spend goes in `docs/costs.md`.
