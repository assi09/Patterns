# Frozen plan: questions in a row (one varied condition), 2026-12-01

Agreed with Karim on 2026-12-01, a paid run of about $3–4 at list price on the Claude
subscription. This plan is committed before the script runs.

## The question

The MCP evaluation asked every question in a fresh session. A supervisor in Claude Desktop asks
several questions in one conversation. **Does asking questions in a row change the cost per
successful answer, the time per answer or the pass rate?** Only this condition is varied.
Everything else is the batch 1–4 setup: the same model, flags, one-line system prompt, local
instance and grader (`eval/mcp_model_eval.py`).

## Design

- **The pool:** held-out questions from batches 1–4 that passed on every run they had. `tool_failure`
  questions are excluded, because they need the broken server.
- **The draw:** 72 distinct questions, drawn with `random.Random(20261201)` and dealt in order to
  8 sessions of lengths **1, 1, 5, 5, 10, 10, 20 and 20**.
- **The session:** each session is one Claude Code session. The first question starts it
  (`--session-id`), and each later one continues it (`--resume`). Sessions run two at a time, each
  with its own token.
- **Grading:** each turn is graded with `mcp_model_eval.grade` against its frozen expectations.
  The one change: a figure, tool or week may come from a call made earlier in the same session,
  so "grounded", "tool choice" and "team and week" see every call in the session up to that turn.
  A turn passes when every applicable check passes.

## Measures

The measures are per turn position and per session length:
- the cost of the turn, and the session's cost divided by its passed turns (cost per successful
  answer);
- seconds per turn;
- input tokens per turn, including cache reads;
- output tokens;
- pass rate.

The baseline is each question's own original single-question run (paired) and the two
length-1 sessions of this run (same time window, same account).

## What counts as changing the picture (fixed now)

1. Cost per successful answer in the 20-in-a-row sessions is at least 1.5 times that of the same
   questions asked alone (their original runs).
2. Any turn after the first fails when the same question passed alone. Each such turn is listed
   and read.
3. The median seconds per turn at positions 11–20 is at least 1.5 times that at positions 1–5.

Each condition is reported as met or not met, with the numbers. If none is met, the result is
that up to 20 questions in a row did not change the picture.

## Limits stated in advance

- **Two sessions per length**, so the result is indicative.
- **One model.**
- **The account:** answer length differed by account on 2026-11-30, so the run records each run's
  credential fingerprint and compares within the run as well as against the originals.
- **Budget:** the script stops if the spend passes $6.
