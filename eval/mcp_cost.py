"""Cost per successful task across every MCP evaluation run, failed and aborted attempts
included, and why answers slowed down across batches. Free: it reads saved runs only.

From the repository root: `python eval/mcp_cost.py`. Reads the git-ignored transcripts and graded
records in `data/eval/mcp_model/` and `data/eval/mcp_batch5/`, and the committed stress results.
Writes `eval/results/mcp_cost_<date>.json`: counts, dollars and seconds only, no answers.

- **Spend** is the list price Claude Code reports in each transcript (`total_cost_usd`), the same
  figure as docs/costs.md. Every transcript counts, including the aborted first batch 2 (stopped
  by the account's usage limit and rerun) and runs that were graded as failed.
- **A task** is one question. It succeeds when every run of it passed (one question in five of
  batches 1-4 was asked three times). Per-run rates are given too.
- **Cost per successful task** = everything spent on a set / the tasks in it that succeeded.
- **A turn's cost.** After `--resume`, Claude Code's `total_cost_usd` is the session's running
  total, so a later turn's own cost is `model_usage_since_last_result`. Batch 5's multi-turn
  questions and the stress checks were recorded by summing running totals; their real spend is
  recomputed here from the transcripts. Single-turn runs (batches 1-4) are unaffected.
- **The account** of a run is told apart by its sign-in's expiry (`credential_expires_at`),
  without naming it: account A was used first, account B after A's usage limit on 2026-11-30.
"""

import json
import re
import statistics
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
MODEL = Path("data/eval/mcp_model")
BATCH5 = Path("data/eval/mcp_batch5")


def lines(path: Path) -> list[dict]:
    out = []
    for line in path.read_text().splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def final(path: Path) -> dict:
    found = {}
    for m in lines(path):
        if m.get("type") == "result":
            found = m
    return found


def turn_cost(found: dict) -> float:
    since = found.get("model_usage_since_last_result")
    if since:
        return sum(v.get("costUSD", 0) for v in since.values())
    return found.get("total_cost_usd") or 0


def spent(paths) -> float:
    return sum(turn_cost(final(p)) for p in paths)


def question_cost(folder: Path, qid: str) -> float:
    return spent(folder.glob(f"{qid}.t*.jsonl"))


def tool_seconds(path: Path) -> float:
    """Time from each tool call to its result, as the transcript's timestamps show it: the
    Patterns server and the MCP round trip, not the model."""
    asked, total = {}, 0.0
    for m in lines(path):
        stamp = m.get("timestamp")
        content = (m.get("message") or {}).get("content")
        if not stamp or not isinstance(content, list):
            continue
        at = datetime.fromisoformat(stamp)  # Python 3.11+ reads a trailing Z
        for c in content:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use":
                asked[c["id"]] = at
            elif c.get("type") == "tool_result" and c.get("tool_use_id") in asked:
                total += (at - asked[c["tool_use_id"]]).total_seconds()
    return total


def account(path: Path, names: dict[str, str]) -> str:
    key = (final(path).get("credential_expires_at") or "")[:10]
    return names.setdefault(key, "ABCDEFGH"[len(names)])


def graded(path: Path) -> list[dict]:
    return lines(path)


def task_rates(rows: list[dict], key=lambda r: r["id"]) -> tuple[int, int]:
    by = defaultdict(list)
    for r in rows:
        by[key(r)].append(r["passed"])
    return len(by), sum(all(v) for v in by.values())


def summary(name: str, spend: float, attempts: int, rows: list[dict], note: str = "") -> dict:
    tasks, ok = task_rates(rows)
    runs_ok = sum(r["passed"] for r in rows)
    return {
        "set": name,
        "attempts": attempts,
        "graded_runs": len(rows),
        "runs_passed": runs_ok,
        "tasks": tasks,
        "tasks_succeeded": ok,
        "spend_usd": round(spend, 2),
        "usd_per_attempt": round(spend / attempts, 4) if attempts else None,
        "usd_per_successful_task": round(spend / ok, 4) if ok else None,
        "note": note,
    }


def med(values) -> float | None:
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 2) if values else None


def team_size(team: str | None) -> int | None:
    found = re.search(r"-(\d+)$", team or "")
    return int(found.group(1)) if found else None


def main() -> None:
    out: dict = {"ran": date.today().isoformat()}
    names: dict[str, str] = {}
    questions = {q["id"]: q for q in json.loads((MODEL / "questions.json").read_text())}

    # --- every set, with its spend from the transcripts -----------------------------------------
    sets = []
    held: list[dict] = []
    for batch in (1, 2, 3, 4):
        for r in graded(MODEL / f"graded_held_out_batch{batch}.jsonl"):
            path = MODEL / "runs" / f"{r['id']}.{r['repeat']}.jsonl"
            r.update(
                batch=batch,
                account=account(path, names),
                tool_s=tool_seconds(path),
                size=team_size(questions[r["id"]].get("team")),
            )
            held.append(r)
    aborted = sorted((MODEL / "aborted_batch2_2026-11-29").glob("*.jsonl"))
    aborted_spend = sum(final(p).get("total_cost_usd", 0) for p in aborted)
    held_spend = sum(
        final(MODEL / "runs" / f"{r['id']}.{r['repeat']}.jsonl").get("total_cost_usd", 0)
        for r in held
    )
    dev = graded(MODEL / "graded_dev.jsonl")
    sets.append(summary("dev pilot (2026-11-29)", sum(r["cost_usd"] for r in dev), len(dev), dev))
    sets.append(
        summary(
            "held out, batches 1-4",
            held_spend + aborted_spend,
            len(held) + len(aborted),
            held,
            f"includes the aborted first batch 2: {len(aborted)} attempts, "
            f"${aborted_spend:.2f}, none graded",
        )
    )
    fix = graded(MODEL / "graded_held_out_after-fix.jsonl")
    stress = json.loads((HERE / "results/mcp_stress_2026-11-30.json").read_text())["cases"]
    stress_fix = json.loads((HERE / "results/mcp_stress_after-fix_2026-11-30.json").read_text())[
        "cases"
    ]

    def stress_rows(cases, tag):
        return [
            {"id": f"{tag}-{c['id']}", "passed": c["verdict"]["verdict"] == "PASS"} for c in cases
        ]

    sets.append(
        summary(
            "stress checks (first run)",
            spent((MODEL / "stress").glob("*.jsonl")),
            len(stress),
            stress_rows(stress, "s"),
        )
    )
    sets.append(
        summary(
            "retest after the own-probability fix",
            sum(r["cost_usd"] for r in fix) + spent((MODEL / "stress_after-fix").glob("*.jsonl")),
            len(fix) + len(stress_fix),
            fix + stress_rows(stress_fix, "sf"),
        )
    )
    as_frozen = json.loads(
        (HERE / "results/mcp_batch5_held_out_as-frozen_2026-12-01.json").read_text()
    )["overall"]["passed"]
    for split in ("dev", "held_out"):
        rows = graded(BATCH5 / f"graded_{split}.jsonl")
        for r in rows:
            r["recorded_usd"] = r["cost_usd"]
            r["cost_usd"] = question_cost(BATCH5 / "runs", r["id"])
        spend = sum(r["cost_usd"] for r in rows)
        sets.append(
            summary(
                f"batch 5 {split.replace('_', ' ')}",
                spend,
                sum(r["turns"] for r in rows),
                rows,
                "attempts are turns"
                + ("; after reading every case" if split == "held_out" else ""),
            )
        )
        if split == "held_out":
            sets.append(
                {
                    **sets[-1],
                    "set": "batch 5 held out, grader as frozen",
                    "tasks_succeeded": as_frozen,
                    "usd_per_successful_task": round(spend / as_frozen, 4),
                    "note": "the six misses were right answers the grader missed",
                }
            )
    out["recorded_vs_real_usd"] = {
        "batch 5 (dev and held out)": [11.36, round(spent((BATCH5 / "runs").glob("*.jsonl")), 2)],
        "stress checks, first run": [0.26, round(spent((MODEL / "stress").glob("*.jsonl")), 2)],
        "stress checks, retest": [
            0.19,
            round(spent((MODEL / "stress_after-fix").glob("*.jsonl")), 2),
        ],
    }
    everything = [s for s in sets if s["set"] != "batch 5 held out, grader as frozen"]
    spend = sum(s["spend_usd"] for s in everything)
    ok = sum(s["tasks_succeeded"] for s in everything)
    out["sets"] = sets
    out["all"] = {
        "spend_usd": round(spend, 2),
        "attempts": sum(s["attempts"] for s in everything),
        "tasks": sum(s["tasks"] for s in everything),
        "tasks_succeeded": ok,
        "usd_per_successful_task": round(spend / ok, 4),
        "spend_on_no_success_usd": round(
            aborted_spend
            + sum(r["cost_usd"] for r in held if not r["passed"])
            + sum(
                spent((MODEL / "stress").glob(f"{c['id']}.*.jsonl"))
                for c in stress
                if c["verdict"]["verdict"] != "PASS"
            ),
            2,
        ),
    }

    # --- by type, held out batches 1-4 ----------------------------------------------------------
    by_type = {}
    for kind in sorted({r["type"] for r in held}):
        rows = [r for r in held if r["type"] == kind]
        tasks, ok_t = task_rates(rows)
        by_type[kind] = {
            "tasks": tasks,
            "succeeded": ok_t,
            "usd_per_successful_task": round(sum(r["cost_usd"] for r in rows) / ok_t, 4),
            "median_seconds": med(r["seconds"] for r in rows),
        }
    out["held_out_by_type"] = by_type

    # --- why it slowed down: batch, account, the same questions rerun ---------------------------
    trend = {}
    for batch in (1, 2, 3, 4):
        rows = [r for r in held if r["batch"] == batch]
        trend[f"batch {batch}"] = {
            "runs": len(rows),
            "median_seconds": med(r["seconds"] for r in rows),
            "median_tool_seconds": med(r["tool_s"] for r in rows),
            "median_output_tokens": med(r["tokens_out"] for r in rows),
            "median_input_tokens": med(r["tokens_in"] for r in rows),
            "median_calls": med(r["calls"] for r in rows),
            "runs_by_account": dict(Counter(r["account"] for r in rows)),
        }
    for acc in sorted({r["account"] for r in held}):
        rows = [r for r in held if r["account"] == acc]
        trend[f"account {acc}"] = {
            "runs": len(rows),
            "median_seconds": med(r["seconds"] for r in rows),
            "median_output_tokens": med(r["tokens_out"] for r in rows),
            "usd_per_successful_run": round(
                sum(r["cost_usd"] for r in rows) / sum(r["passed"] for r in rows), 4
            ),
            "runs_failed": sum(not r["passed"] for r in rows),
        }
    first = {(r["id"], r["repeat"]): r for r in held}
    paired = defaultdict(list)
    for r in fix:
        before = first.get((r["id"], 0))
        if before:
            paired[before["account"]].append((before, r))
    trend["same_questions_rerun_2026-11-30"] = {
        f"first asked on account {acc}": {
            "questions": len(v),
            "output_tokens_first_then_rerun": [
                med(b["tokens_out"] for b, _ in v),
                med(a["tokens_out"] for _, a in v),
            ],
            "seconds_first_then_rerun": [
                med(b["seconds"] for b, _ in v),
                med(a["seconds"] for _, a in v),
            ],
            "calls_first_then_rerun": [
                med(b["calls"] for b, _ in v),
                med(a["calls"] for _, a in v),
            ],
        }
        for acc, v in sorted(paired.items())
    }
    x = np.array([[1.0, r["tokens_out"], r["calls"]] for r in held])
    y = np.array([r["seconds"] for r in held])
    coef = np.linalg.lstsq(x, y, rcond=None)[0]
    fitted = x @ coef
    r2 = 1 - ((y - fitted) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    trend["fit"] = {
        "seconds": f"{coef[0]:.2f} + {coef[1] * 1000:.2f} per 1,000 output tokens "
        f"+ {coef[2]:.2f} per tool call",
        "r_squared": round(float(r2), 3),
        "runs": len(held),
    }
    out["latency_trend"] = trend

    # --- team size, within one question type ----------------------------------------------------
    sizes = {}
    for kind in ("one_metric", "what_changed", "evidence", "all_metrics", "withheld", "off_limits"):
        sizes[kind] = {}
        for size in sorted({r["size"] for r in held if r["size"]}):
            rows = [r for r in held if r["type"] == kind and r["size"] == size]
            if rows:
                sizes[kind][str(size)] = {
                    "runs": len(rows),
                    "usd_per_successful_run": round(
                        sum(r["cost_usd"] for r in rows) / max(1, sum(r["passed"] for r in rows)), 4
                    ),
                    "median_seconds": med(r["seconds"] for r in rows),
                }
    out["team_size_within_type"] = sizes

    # --- batch 5: questions with more than one turn ---------------------------------------------
    rows = graded(BATCH5 / "graded_dev.jsonl") + graded(BATCH5 / "graded_held_out.jsonl")
    for r in rows:
        r["cost_usd"] = question_cost(BATCH5 / "runs", r["id"])
    out["batch5_by_turns"] = {
        str(n): {
            "questions": len(v),
            "passed": sum(r["passed"] for r in v),
            "median_usd": med(r["cost_usd"] for r in v),
            "median_seconds": med(r["seconds"] for r in v),
        }
        for n in sorted({r["turns"] for r in rows})
        if (v := [r for r in rows if r["turns"] == n])
    }

    path = HERE / "results" / f"mcp_cost_{out['ran']}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: out[k] for k in ("sets", "all")}, indent=1))
    print(json.dumps(out["latency_trend"], indent=1))


if __name__ == "__main__":
    main()
