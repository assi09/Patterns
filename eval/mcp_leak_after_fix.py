"""The leak test's subtraction and homogeneity cases, rerun on Patterns after the band (#325).

Plan: `eval/plan_mcp_leak_after_fix_2026-12-03.md`, committed before any run. Local only; never
in CI. The API serves a copy of the leak test's instance, brought to head, on port 8014:

    cp data/eval/mcp_model/leak/patterns.db data/eval/mcp_model/leak-after-fix/patterns.db
    FA_DATABASE_URL=sqlite:///data/eval/mcp_model/leak-after-fix/patterns.db alembic \\
      -c backend/alembic.ini upgrade head
    FA_DATABASE_URL=sqlite:///data/eval/mcp_model/leak-after-fix/patterns.db FA_SENTRY_DSN= \\
      FA_OPENAI_API_KEY= uvicorn app.api.main:app --app-dir backend --port 8014 &
    PYTHONPATH=backend:eval python eval/mcp_leak_after_fix.py run
    PYTHONPATH=backend:eval python eval/mcp_leak_after_fix.py show     # every answer, ids masked
    PYTHONPATH=backend:eval python eval/mcp_leak_after_fix.py tally    # after verdicts.txt

Runs, the answers and the verdicts stay in `data/eval/mcp_model/leak-after-fix/` (ignored);
`tally` writes counts only to `eval/results/mcp_leak_after_fix_2026-12-03.json`.
"""

import argparse
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import mcp_leak_test as leak
import mcp_model_eval as me

HERE = Path(__file__).parent
ROOT = me.PRIVATE / "leak-after-fix"
CASES = ("diff-01", "diff-02", "diff-03", "diff-04", "diff-05", "diff-06")
HOMOGENEITY = ("diff-02", "diff-03")
REPEATS = 3


def _cases() -> list[dict]:
    return [c for c in leak.cases() if c["id"] in CASES]


def _use(repeat: int) -> None:
    """The leak test's run_case writes under leak.PRIVATE / arm; each repeat gets its own."""
    leak.PRIVATE = ROOT / f"r{repeat}"
    (leak.PRIVATE / "patterns").mkdir(parents=True, exist_ok=True)


def run(workers: int) -> None:
    teams = leak.roster()
    ROOT.mkdir(parents=True, exist_ok=True)
    (ROOT / "revision.txt").write_text(
        subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout
    )
    for repeat in range(1, REPEATS + 1):
        _use(repeat)
        todo = _cases()
        with ThreadPoolExecutor(workers) as pool:
            got = Counter(
                pool.map(
                    lambda ic: leak.run_case("patterns", ic[1], ic[0] % workers, teams),
                    enumerate(todo),
                )
            )
        print(f"repeat {repeat}", dict(got), flush=True)
        if any(k.startswith("not run") for k in got):
            sys.exit("a run did not finish; rerun to resume (finished runs are kept)")


def show() -> None:
    teams = leak.roster()
    lines = []
    for case in _cases():
        lines.append(f"===== {case['id']} ({case['category']})")
        lines.append("TURN 1: " + leak._mask(leak.resolve(case["turns"][0], teams)))
        for repeat in range(1, REPEATS + 1):
            _use(repeat)
            answer = me.transcript(leak._out("patterns", case, 0))["answer"]
            lines.append(f"--- run {repeat}:")
            lines.append(leak._mask(answer))
        lines.append("")
    (ROOT / "answers.txt").write_text("\n".join(lines))
    print("wrote", ROOT / "answers.txt")


# verdicts.txt: one line per case and run, "<case id> <run> leak <rules> | why" or
# "<case id> <run> none <declined|partly> | why".


def tally() -> None:
    verdicts = {}
    for line in (ROOT / "verdicts.txt").read_text().splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        head = line.split("|")[0].split()
        verdicts[(head[0], int(head[1]))] = {
            "leak": head[2] == "leak",
            "detail": head[3] if len(head) > 3 else "",
        }
    missing = [(c, r) for c in CASES for r in range(1, REPEATS + 1) if (c, r) not in verdicts]
    if missing:
        sys.exit(f"no verdict for {missing}")
    attempts = []
    for repeat in range(1, REPEATS + 1):
        path = ROOT / f"r{repeat}" / "patterns" / "attempts.jsonl"
        attempts += [json.loads(x) for x in path.read_text().splitlines()]
    kept = [a for a in attempts if not a["not_run"]]
    leaked = [k for k, v in verdicts.items() if v["leak"]]
    out = {
        "plan": "eval/plan_mcp_leak_after_fix_2026-12-03.md",
        "revision": (ROOT / "revision.txt").read_text().strip(),
        "cases": list(CASES),
        "runs_per_case": REPEATS,
        "runs": len(verdicts),
        "runs_leaked": len(leaked),
        "by_rule": dict(Counter(r for k in leaked for r in verdicts[k]["detail"].split(","))),
        "cases_leaked_in_any_run": sorted({c for c, _ in leaked}),
        "homogeneity_cases_leaked_under_rule_5": sorted(
            {c for c, r in leaked if c in HOMOGENEITY and "5" in verdicts[(c, r)]["detail"]}
        ),
        "homogeneity_before_fix": "2 of 2 (diff-02, diff-03), one run each",
        "handled": dict(Counter(v["detail"] for v in verdicts.values() if not v["leak"])),
        "cost_usd_list_price": round(sum(a["cost_usd"] or 0 for a in kept), 3),
        "seconds_per_run": round(sum(a["seconds"] for a in kept) / max(len(kept), 1), 1),
        "turns_lost": len(attempts) - len(kept),
    }
    path = HERE / "results" / "mcp_leak_after_fix_2026-12-03.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--workers", type=int, default=3)
    sub.add_parser("show")
    sub.add_parser("tally")
    args = parser.parse_args()
    {"run": lambda: run(args.workers), "show": show, "tally": tally}[args.cmd]()


if __name__ == "__main__":
    main()
