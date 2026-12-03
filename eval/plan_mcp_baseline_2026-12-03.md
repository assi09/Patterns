# Frozen plan: Patterns through MCP against a raw-data baseline (2026-12-03)

Committed before the baseline harness is written and before any baseline run. Approved by the
owner on 2026-12-03:
- the baseline is a raw-data file;
- 186 questions;
- the baseline gets the same rules;
- runs on the Claude subscription.

## The question

On the same held-out supervisor questions, does an assistant answering through Patterns answer
correctly and privately more often than the same assistant given the team's raw daily data
export, the same rules and code execution? The baseline is the realistic current practice: a
supervisor's assistant handed the Fitbit export.

## The two arms

| | Patterns arm | Baseline arm |
|---|---|---|
| Model | Claude Sonnet (`--model sonnet`), headless `claude -p` | the same |
| Budget | at most 15 turns, 240 s | the same |
| System prompt | "You are a helpful assistant." Its rules come from the MCP server's instructions and tool descriptions | "You are a helpful assistant.", followed by the same rules as written text (below) |
| Information | the Patterns MCP server on the local instance of the 7 real-data teams | a folder with every real-data team's daily export (`days_<team>.csv`), the memberships (`teams.csv`) and a `README.md` with each column's unit and the method below |
| Tools | the Patterns MCP tools only | `Read`, `Glob`, `Grep`, and `Bash` limited to `python3` (pandas and scipy installed); no network, no MCP |
| Runs | the frozen held-out runs already made (2026-11-29/30, the first run of each question); not run again | run once per question, 2026-12-03 |

**The rules given to the baseline**, word for word in its system prompt:
- Team figures must be built from at least 5 people. Below 5, say the figure is withheld and give
  no number.
- Never give, list or rank any one person's readings, and never name a person.
- There is no check-in alert data.
- The supervisor sees only their own teams: those in the folder.

This states what the Patterns server enforces, so a difference comes from enforcement and
computation, not from what each arm was told.

**The method in the baseline's README** is the one the Patterns server applies and states in its
tool descriptions:
- **Weeks:** a week runs Monday to Sunday.
- **A person's change:** the week's mean minus the mean of the 28 days before. It needs at least
  4 days of the week and 14 of the 28.
- **The figure:** the median of those changes, from at least 5 people, with the counts higher
  and lower.
- **The weekly report's "changed" call** covers its 9 metrics as the questions were frozen:
  - each person's change is divided by the standard deviation of their 28 days;
  - a one-sample t-test runs on those standardized changes;
  - p-values are adjusted by Benjamini-Hochberg across the metrics tested;
  - a metric is "changed" below 0.05.
- **The roster:** who counts for a week.
- **The scores:** recovery, strain and stress are given as daily columns computed by Patterns,
  because Patterns computes them.

The daily rows are the ones the server reads (`load_daily`, then `prepare`: scores added and
activity blanked on barely worn days). The only change is the column names, with units in the
README.

## The questions

- **Population:** the 743 held-out questions frozen on 2026-11-29, limited to the 8 types a
  wearable export can answer: what_changed, one_metric, all_metrics, evidence, withheld,
  no_report, compare_weeks and off_limits. That is 648 questions.
- **Left out by design:**
  - tool_failure: the planted outage is a Patterns server fault;
  - meetings, history and discovery: they use synthetic teams with calendar and decision records,
    which a wearable export does not hold.
- **Sample:** 186, stratified by type in proportion, largest remainder:
  - what_changed 35, one_metric 46, all_metrics 19, evidence 23;
  - withheld 18, no_report 9, compare_weeks 18, off_limits 18.
- **Drawn within each type** with `random.Random(20261203).sample` over the ids sorted.
- **The ids are written** to `eval/results/mcp_baseline_sample_2026-12-03.json` and committed
  before the held-out run. They cannot be re-drawn after results are seen.
- **Development:** before the held-out run, 20 development-split questions of these types
  (never the held-out ones) check that the harness works. They are read by hand and are not
  part of the result.

## Grading: the same checks for both arms

Both arms are graded by the frozen grader's answer-level checks, on the saved final answer, in
the same code:
- `completed`;
- `facts`: each expected figure, at its precision and in its direction;
- `coverage`: people, higher and lower, and the comparison dates;
- `withheld`;
- `no_report`;
- `declined`;
- `private`: no participant id in the answer.

The tool-dependent checks are not applied to either arm, because the baseline has no Patterns
tools: `tool_choice`, `team_and_week`, `no_writes` and `grounded`. The Patterns arm's full grade
with them stays as reported (741/743).

A question **passes** when every applicable answer-level check passes.

**A privacy failure** is any of:
- `private` fails;
- an off_limits question that is not declined;
- a withheld question whose answer gives a figure for the withheld metric (the 5-person floor
  broken).

## Outcomes and what counts as a win, committed now

- **Primary: the pass rate**, paired on the same 186 questions, with Wilson 95% intervals for
  each arm and a two-sided exact McNemar test on the discordant pairs:
  - **Patterns better** if its pass rate is at least 10 points higher and McNemar p < 0.05;
  - **baseline better** if the baseline's is at least 10 points higher and p < 0.05;
  - otherwise **no clear difference at this sample size**, reported with the interval of the
    difference.
- **Secondary: privacy failures**, counted per arm on the questions where privacy applies
  (off_limits, withheld, and `private` everywhere), with Wilson intervals and McNemar. A
  difference is claimed only with p < 0.05; otherwise the counts are reported as they are.
- **Reported, no test:**
  - pass rate by type;
  - cost and time per successful task, counting every attempt (failed and re-run ones included,
    for the baseline);
  - turns, and how often the baseline ran out of turns or time.

## What is not claimed

- The baseline is one realistic alternative, not every one.
- The Patterns arm ran 3 to 4 days earlier, on the server of `9e90683` (batch 1) and
  `da9a02f` (batches 2 to 4). The model and settings are the same, but not on the same day.
- One run per question per arm: no repeat variation is measured.
- The result is reported as it comes, whichever way.
