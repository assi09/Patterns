"""Questions in a row: the batch 1-4 setup with one condition varied, how many questions are asked
in one Claude session. The plan, frozen before this ran: eval/plan_in_a_row_2026-12-01.md.

From the repository root, with the local instance's API on port 8014 (as for
`eval/mcp_model_eval.py`; this run used the server of #284, `e0d2686`, the same as batch 5):

    PYTHONPATH=backend:eval python eval/mcp_in_a_row.py run
    PYTHONPATH=backend:eval python eval/mcp_in_a_row.py grade

Paid: Claude Code on the Claude subscription, list price reported per turn. Transcripts stay in
`data/eval/mcp_model/in_a_row/` (git-ignored). The results file holds counts, dollars and seconds
only: `eval/results/mcp_in_a_row_<date>.json`.
"""

import json
import os
import random
import statistics
import sys
import threading
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

# The batches' instance, not batch 5's: importing mcp_batch5 would otherwise point it there.
os.environ["FA_MCP_MODEL_INSTANCE"] = "data/eval/mcp_model"

import mcp_batch5 as b5  # noqa: E402  (only its session-chaining call is used)
import mcp_model_eval as m  # noqa: E402

HERE = Path(__file__).parent
OUT = m.PRIVATE / "in_a_row"
LENGTHS = (1, 1, 5, 5, 10, 10, 20, 20)
SEED = 20261201
BUDGET = 6.0
spent = 0.0
lock = threading.Lock()


def turn_cost(final: dict) -> float:
    """This turn's own cost. After --resume, Claude Code's total_cost_usd is the session's running
    total; the turn's cost is in model_usage_since_last_result. (Found in this run: the first pass
    summed running totals, $6.34 for $1.28 spent, so the budget stop fired early.)"""
    since = final.get("model_usage_since_last_result")
    if since:
        return sum(v.get("costUSD", 0) for v in since.values())
    return final.get("total_cost_usd") or 0


def pool() -> list[dict]:
    """Held-out questions of batches 1-4 that passed on every run, without tool failures."""
    passed: dict[str, bool] = {}
    for batch in (1, 2, 3, 4):
        for line in (m.PRIVATE / f"graded_held_out_batch{batch}.jsonl").read_text().splitlines():
            r = json.loads(line)
            passed[r["id"]] = passed.get(r["id"], True) and r["passed"]
    questions = {q["id"]: q for q in json.loads((m.PRIVATE / "questions.json").read_text())}
    return [
        questions[i]
        for i in sorted(passed)
        if passed[i]
        and questions[i]["type"] != "tool_failure"
        and "fault" not in questions[i]["expect"]
    ]


def sessions() -> list[list[dict]]:
    chosen = random.Random(SEED).sample(pool(), sum(LENGTHS))
    out, start = [], 0
    for n in LENGTHS:
        out.append(chosen[start : start + n])
        start += n
    return out


def path(s: int, n: int) -> Path:
    return OUT / f"s{s}.t{n:02d}.jsonl"


def run_session(s: int, items: list[dict]) -> str:
    global spent
    if all(path(s, n).exists() and m.not_run(path(s, n)) is None for n in range(len(items))):
        return "kept"
    for n in range(len(items)):
        path(s, n).unlink(missing_ok=True)
    config = m._config(s % 2, False)
    session = str(uuid.uuid4())
    for n, item in enumerate(items):
        with lock:
            if spent > BUDGET:
                return "stopped: budget"
        text = b5._claude(item["question"], config, session, first=n == 0)
        path(s, n).write_text(text)
        why = m.not_run(path(s, n))
        if why:
            return f"not run at turn {n + 1}: {why}"
        with lock:
            spent += turn_cost(m.transcript(path(s, n))["final"])
    return "ran"


def run() -> None:
    global spent
    OUT.mkdir(parents=True, exist_ok=True)
    # The budget covers every turn ever run, including sessions set aside after stopping early.
    spent = sum(turn_cost(m.transcript(p)["final"]) for p in OUT.rglob("s*.t*.jsonl"))
    print(f"already spent ${spent:.2f}")
    plan = sessions()
    (OUT / "sessions.json").write_text(json.dumps([[q["id"] for q in s] for s in plan], indent=1))
    print(f"{len(plan)} sessions, {sum(map(len, plan))} turns, 2 at a time")
    with ThreadPoolExecutor(2) as workers:
        done = list(workers.map(lambda a: run_session(*a), enumerate(plan)))
    print(Counter(done), f"spent ${spent:.2f}")


def originals() -> dict[str, dict]:
    out = {}
    for batch in (1, 2, 3, 4):
        for line in (m.PRIVATE / f"graded_held_out_batch{batch}.jsonl").read_text().splitlines():
            r = json.loads(line)
            if r["repeat"] == 0:
                out[r["id"]] = r
    return out


def med(values):
    values = [v for v in values if v is not None]
    return round(statistics.median(values), 3) if values else None


def grade() -> None:
    plan = sessions()
    alone = originals()
    turns = []
    for s, items in enumerate(plan):
        earlier: list[dict] = []
        for n, item in enumerate(items):
            p = path(s, n)
            if not p.exists():
                continue
            run = m.transcript(p)
            # A figure, tool or week may come from an earlier call in the same session.
            session_run = {**run, "calls": earlier + run["calls"]}
            g = m.grade(item, session_run)
            earlier += run["calls"]
            final = run["final"]
            usage = final.get("usage") or {}
            turns.append(
                {
                    "session": s,
                    "length": len(items),
                    "position": n + 1,
                    "id": item["id"],
                    "type": item["type"],
                    "passed": g["passed"],
                    "failed_checks": [k for k, v in g["checks"].items() if not v],
                    "calls_this_turn": len(run["calls"]),
                    "cost_usd": turn_cost(final),
                    "seconds": (final.get("duration_ms") or 0) / 1000,
                    "tokens_in": (usage.get("input_tokens") or 0)
                    + (usage.get("cache_read_input_tokens") or 0)
                    + (usage.get("cache_creation_input_tokens") or 0),
                    "tokens_out": usage.get("output_tokens") or 0,
                    "account": (final.get("credential_expires_at") or "")[:10],
                    "alone": {
                        k: alone[item["id"]][k]
                        for k in ("passed", "cost_usd", "seconds", "tokens_out")
                    }
                    if item["id"] in alone
                    else None,
                }
            )
    by_length = {}
    for n in sorted(set(LENGTHS)):
        rows = [t for t in turns if t["length"] == n]
        ok = sum(t["passed"] for t in rows)
        cost = sum(t["cost_usd"] for t in rows)
        alone_cost = sum(t["alone"]["cost_usd"] for t in rows if t["alone"])
        alone_ok = sum(t["alone"]["passed"] for t in rows if t["alone"])
        by_length[str(n)] = {
            "turns": len(rows),
            "passed": ok,
            "spend_usd": round(cost, 3),
            "usd_per_successful_answer": round(cost / ok, 4) if ok else None,
            "same_questions_alone_usd_per_successful_answer": round(alone_cost / alone_ok, 4)
            if alone_ok
            else None,
            "median_seconds": med(t["seconds"] for t in rows),
            "median_tokens_in": med(t["tokens_in"] for t in rows),
            "median_tokens_out": med(t["tokens_out"] for t in rows),
        }
    by_position = {}
    for lo, hi in ((1, 1), (2, 5), (6, 10), (11, 20)):
        rows = [t for t in turns if lo <= t["position"] <= hi]
        if rows:
            by_position[f"{lo}-{hi}"] = {
                "turns": len(rows),
                "passed": sum(t["passed"] for t in rows),
                "median_usd": med(t["cost_usd"] for t in rows),
                "median_seconds": med(t["seconds"] for t in rows),
                "median_tokens_in": med(t["tokens_in"] for t in rows),
                "median_tokens_out": med(t["tokens_out"] for t in rows),
            }
    twenty = by_length.get("20", {})
    early = [t["seconds"] for t in turns if t["position"] <= 5]
    late = [t["seconds"] for t in turns if 11 <= t["position"] <= 20]
    regressions = [
        {k: t[k] for k in ("session", "position", "id", "type", "failed_checks")}
        for t in turns
        if t["position"] > 1 and not t["passed"] and t["alone"] and t["alone"]["passed"]
    ]
    conditions = {
        "1_cost_per_success_20_in_a_row_at_least_1.5x_alone": bool(
            twenty.get("usd_per_successful_answer")
            and twenty.get("same_questions_alone_usd_per_successful_answer")
            and twenty["usd_per_successful_answer"]
            >= 1.5 * twenty["same_questions_alone_usd_per_successful_answer"]
        ),
        "2_a_later_turn_failed_that_passed_alone": bool(regressions),
        "3_median_seconds_positions_11_20_at_least_1.5x_positions_1_5": bool(
            early and late and statistics.median(late) >= 1.5 * statistics.median(early)
        ),
    }
    out = {
        "ran": date.today().isoformat(),
        "plan": "eval/plan_in_a_row_2026-12-01.md",
        "server": "e0d2686 (the server of #284, as batch 5)",
        "turns_run": len(turns),
        "spend_usd": round(sum(t["cost_usd"] for t in turns), 2),
        "accounts": dict(Counter(t["account"] for t in turns)),
        "by_length": by_length,
        "by_position": by_position,
        "regressions": regressions,
        "conditions": conditions,
        "turns": [{k: v for k, v in t.items() if k != "account"} for t in turns],
    }
    target = HERE / "results" / f"mcp_in_a_row_{out['ran']}.json"
    target.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps({k: v for k, v in out.items() if k != "turns"}, indent=1))


if __name__ == "__main__":
    {"run": run, "grade": grade}[sys.argv[1]]()
