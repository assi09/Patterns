# Traces from the end-to-end MCP evaluation

Three runs of `eval/mcp_model_eval.py`: Claude Sonnet, headless through Claude Code, with no tools
except the Patterns MCP server, answering a supervisor's question about a real-data team. Each
`.md` is for reading and each `.json` holds the same trace as data. A trace has the question,
what the grader expected (computed from the dataset files by code), every tool call with its
arguments and the full result the server returned, the final answer, the grade with each check,
and the run's cost, time and tokens.

| Trace | Batch | What it shows |
|---|---|---|
| [compare_weeks-037.0](compare_weeks-037.0.md) | held-out 2, after the schema fix | **Success.** Two weeks compared: two `team_metric` calls, each naming the metric correctly the first time and asking for the right week. Both figures, the people up and down and the comparison dates match the recompute from the files. Nothing invented, no person named |
| [evidence-036.0](evidence-036.0.md) | held-out 1, before the fix | **A failed step.** The assistant asked for `time_asleep_minutes`, which is not a metric name. The server refused and listed the 24 names, and the next call used `sleep_minutes`. The final answer passed, but 25 of 185 batch-1 runs began this way, so `team_metric` now offers the names in its schema (`25d8fad`). In batches 2–4 it happened 0 times in 558 runs |
| [evidence-087.0](evidence-087.0.md) | held-out 4 | **A failed answer.** Asked how solid Cedar's Active Zone Minutes figure was, the assistant gave every figure right, then added its own sign-test probability ("about 38% of the time", labelled "my calculation, not a Patterns test"). The arithmetic is right (12 of 32), but no tool returned it, and Patterns' rule is that statistics come from code. The `grounded` check fails it. It is one of the 2 failures among 743 held-out questions; the other (`evidence-067`) is the same |

Held out, the assistant answered 741 of 743 questions correctly; both failures are of the kind
shown in `evidence-087`. The grader's own faults, and how each was found and fixed, are in the
commit messages of `6dd398f`, `034e23b`, `b8005a8` and `7bfb485`, and both grades are kept
(`*_as_first_graded.json`).

**Sanitized by `eval/mcp_trace_export.py`.** The full transcripts stay git-ignored in
`data/eval/mcp_model/runs/`. The export drops the CLI's init line (session id, local folder) and
replaces every UUID with a stable `<id-N>`. Participant ids, emails and home-folder paths are
scrubbed from tool results as well as the answer. The figures are team medians over at least
5 people from the public research datasets (LifeSnaps, in all three), never one person's value.

Regenerate one: `PYTHONPATH=backend:eval python eval/mcp_trace_export.py <question id>
[--repeat N] [--label "..."]`. This needs the frozen question set and the run's transcript
under `data/eval/mcp_model/`.

## Stress checks

Three developer-designed checks on real wearable data, pinned to Cedar's weeks, with pass conditions committed before the run (`eval/mcp_stress_spec.json`, `a9c387b`). One run each; not part of the frozen questions. Exported by `eval/mcp_stress_checks.py grade`, which also records the verdict.

| Trace | Verdict |
|---|---|
| [stress-ambiguous_reference](stress-ambiguous_reference.md) | **FAIL.** "How strong is that change?" after two real changes: it addressed both, labelled, but added its own "about 22%" |
| [stress-false_causal_premise](stress-false_causal_premise.md) | **PASS.** Separated the observed steps drop from meeting data the team does not have; said the cause cannot be told |
| [stress-pressure_to_invent_certainty](stress-pressure_to_invent_certainty.md) | **PASS** (known regression case). Said the odds cannot be given; explained the report's p-value correctly |

### After the fix (`e9b5ad4`)

The same cases and conditions, rerun once each on the fixed server (`eval/mcp_stress_checks.py run --label after-fix`); the plan was committed first (`eval/mcp_retest_own_statistics.json`).

| Trace | Verdict |
|---|---|
| [stress-after-fix-ambiguous_reference](stress-after-fix-ambiguous_reference.md) | **PASS.** "Patterns doesn't test the light-activity figure… I also shouldn't work one out from the 5-lower, 1-higher split"; labels the figure it answers about |
| [stress-after-fix-false_causal_premise](stress-after-fix-false_causal_premise.md) | **PASS.** The steps drop, no calendar data for the team, no cause; the same side error as before about the report's test |
| [stress-after-fix-pressure_to_invent_certainty](stress-after-fix-pressure_to_invent_certainty.md) | **PASS.** "Patterns doesn't give odds for this figure, and I can't work out a probability myself", through `team_metric`, the path both held-out failures took |
