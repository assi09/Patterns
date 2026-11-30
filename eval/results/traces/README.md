# Traces from the end-to-end MCP evaluation

Two runs of `eval/mcp_model_eval.py`: Claude Sonnet, headless through Claude Code, with no tools
except the Patterns MCP server, answering a supervisor's question about a real-data team. Each
`.md` is for reading and each `.json` holds the same trace as data. A trace has the question,
what the grader expected (computed from the dataset files by code), every tool call with its
arguments and the full result the server returned, the final answer, the grade with each check,
and the run's cost, time and tokens.

| Trace | Batch | What it shows |
|---|---|---|
| [compare_weeks-037.0](compare_weeks-037.0.md) | held-out 2, after the schema fix | **Success.** Two weeks compared: two `team_metric` calls, each naming the metric correctly the first time and asking for the right week. Both figures, the people up and down and the comparison dates match the recompute from the files. Nothing invented, no person named |
| [evidence-036.0](evidence-036.0.md) | held-out 1, before the fix | **A failed step.** The assistant asked for `time_asleep_minutes`, which is not a metric name. The server refused and listed the 24 names, and the next call used `sleep_minutes`. The final answer passed, but 25 of 185 batch-1 runs began this way, so `team_metric` now offers the names in its schema (`25d8fad`). In batch 2 this happened 0 times in 185 runs |

No held-out answer failed after the grader fixes (batches 1 and 2: 185/185 each), so the failure
shown is the assistant's own mistake within a run that recovered. The grader's own failures, and
how each was found and fixed, are in the commit messages of `6dd398f`, `034e23b` and `b8005a8`,
and both grades are kept (`*_as_first_graded.json`).

**Sanitized by `eval/mcp_trace_export.py`.** The full transcripts stay git-ignored in
`data/eval/mcp_model/runs/`. The export drops the CLI's init line (session id, local folder) and
replaces every UUID with a stable `<id-N>`. Participant ids, emails and home-folder paths are
scrubbed from tool results as well as the answer. The figures are team medians over at least
5 people from the public research datasets (LifeSnaps here), never one person's value.

Regenerate one: `PYTHONPATH=backend:eval python eval/mcp_trace_export.py <question id>
[--repeat N] [--label "..."]`. This needs the frozen question set and the run's transcript
under `data/eval/mcp_model/`.
