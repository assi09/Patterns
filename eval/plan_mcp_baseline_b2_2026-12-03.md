# Frozen plan: arm B2, "data and Patterns' definition" (2026-12-03)

An addendum to [plan_mcp_baseline_b_2026-12-03.md](plan_mcp_baseline_b_2026-12-03.md). It was
committed after arm B's harness and groups, and before any model call of arm B or B2. Nothing in
arm B's plan changes:
- the groups;
- the order and seed;
- the metrics;
- the win rule;
- the secondary outcomes.

## Why

Arm B has Patterns' data but not its definition of a change, so a Patterns win in group (b) can
come from the definition rather than from the tools.

Arm B2 is arm B plus the written definition:
- **B against B2** shows how much of a gap the definition makes.
- **B2 against Patterns** compares the tools with the same information on both sides.
- **Arm A against B2** has the same information too; it shows what B's harness changes (a
  writable scratch folder, the medical rule, the shuffled order) make.

## Arm B2

Arm B in every respect, with one addition. Next to `COLUMNS.md`, the folder holds `METHOD.md`.
It is arm A's README from its "Weekly reports" heading to the end, byte for byte:
- each team's report range;
- how a person's change and the team figure are made, with the 4- and 14-day minimums;
- the report's test (t-test on standardized changes, Benjamini-Hochberg, adjusted p < 0.05);
- how Patterns rounds what it shows.

The system prompt's data line reads: "The teams' data export is in the current folder;
COLUMNS.md describes its columns and METHOD.md how Patterns makes its team figures." The rest is
arm B's prompt word for word.

Arm A's README also described the bedtime column wrongly ("minutes after midnight"); its values
are minutes from midnight, negative before midnight. `METHOD.md` holds no column descriptions;
the column comes from `COLUMNS.md`, which is right.

## Questions, order, grading, rule

- **Questions and order:**
  - the same 186 held-out ids;
  - the same groups (`eval/results/mcp_baseline_b_groups_2026-12-03.json`);
  - the same seeded order (seed 2026120302), with its own checkpoint.
- **Grading:** the same grader, metrics and secondary outcomes.
- **Paired comparisons:** Patterns against B2, B against B2, and arm A against B2.
- **The win rule:** arm B's, per group: at least 10 points and exact McNemar p < 0.05, either way;
  otherwise "no clear difference". A tie is a valid outcome.

## Steps

**Before any run:** a check with no model call:
- the data files are arm A's byte for byte;
- `METHOD.md` is arm A's README section byte for byte;
- `COLUMNS.md` is arm B's;
- the method oracle reproduces every expected answer.

**The order of runs:**
1. arm A (finish);
2. arm B (dev, then held out);
3. arm B2: 5 development questions read by hand, then the 186 held-out ones.

**If B2 cannot be run before the write-up** (the usage limit), it is reported as not run. Nothing
is reported from a partial B2 run except as partial, with the questions it covers.
