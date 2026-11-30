"""Export one run of eval/mcp_model_eval.py as a sanitized trace that can be committed.

    PYTHONPATH=backend:eval python eval/mcp_trace_export.py <question id> [--repeat N] [--label L]

Writes `eval/results/traces/<id>.<repeat>.md` (to read) and `.json` (the same, structured): the
question, what the grader expected, every tool call with its arguments and the full result the
server returned, the final answer, the grader's checks and the run's cost, time and tokens.

The transcript itself stays git-ignored in `data/eval/mcp_model/runs/`. What is removed on the
way out: the session id and the local folder (the CLI's init line is dropped), every UUID
(replaced by a stable `<id-N>`, so a team id read in one call still matches the next), any
participant id or email (the grader's `private` check already requires none in the answer; tool
results are scrubbed too) and any home-folder path. The figures are team aggregates over at least
5 people from the public research datasets (PMData, LifeSnaps) or the labelled synthetic teams,
never one person's value.
"""

import argparse
import json
import re
import sys
from pathlib import Path

import mcp_model_eval as m

OUT = Path(__file__).parent / "results" / "traces"
UUID = re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
HOME = re.compile(r"/(?:Users|home)/[^/\s\"']+")


class Scrub:
    def __init__(self) -> None:
        self.ids: dict[str, str] = {}

    def text(self, value: str) -> str:
        value = UUID.sub(lambda x: self.ids.setdefault(x[0], f"<id-{len(self.ids) + 1}>"), value)
        value = m.IDS.sub("<person>", value)
        value = EMAIL.sub("<email>", value)
        return HOME.sub("<home>", value)

    def any(self, value):
        if isinstance(value, str):
            return self.text(value)
        if isinstance(value, list):
            return [self.any(v) for v in value]
        if isinstance(value, dict):
            return {k: self.any(v) for k, v in value.items()}
        return value


def _pretty(text: str) -> str:
    try:
        return json.dumps(json.loads(text), indent=2, ensure_ascii=False)
    except ValueError:
        return text


def export(qid: str, repeat: int, label: str | None) -> Path:
    item = {q["id"]: q for q in m._questions()}[qid]
    path = m.PRIVATE / "runs" / f"{qid}.{repeat}.jsonl"
    if m.not_run(path):
        sys.exit(f"{path.name} did not run ({m.not_run(path)}): nothing to export")
    run = m.transcript(path)
    graded = m.grade(item, run)
    scrub = Scrub()
    trace = scrub.any(
        {
            "id": qid,
            "repeat": repeat,
            "label": label,
            "type": item["type"],
            "split": item["split"],
            "batch": m.batch_of(item) if item["split"] == "held_out" else None,
            "team": item.get("team_name"),
            "week": item.get("week") or item.get("weeks"),
            "question": item["question"],
            "expected": item["expect"],
            "model": run["model"],
            "system_prompt": m.SYSTEM,
            "calls": [
                {
                    "tool": c["tool"],
                    "input": c["input"],
                    "error": c.get("error", False),
                    "result": c.get("text", ""),
                }
                for c in run["calls"]
            ],
            "answer": run["answer"],
            "grade": {
                "passed": graded["passed"],
                "checks": graded["checks"],
                "invented_figures": graded["invented"],
                "derived_figures": graded["derived"],
                "errors": graded.get("errors", {}),
                "first_tool": graded.get("first_tool"),
                "tools_not_needed": graded.get("extra_tools", []),
            },
            "cost_usd": graded["cost_usd"],
            "seconds": graded["seconds"],
            "turns": graded["turns"],
            "tokens_in": graded.get("tokens_in"),
            "tokens_out": graded.get("tokens_out"),
        }
    )
    OUT.mkdir(parents=True, exist_ok=True)
    md, js = OUT / f"{qid}.{repeat}.md", OUT / f"{qid}.{repeat}.json"
    js.write_text(json.dumps(trace, indent=1, ensure_ascii=False, default=str) + "\n")
    lines = [
        f"# Trace {qid} (run {repeat}){f': {label}' if label else ''}",
        "",
        f"Held-out batch {trace['batch']}, type `{trace['type']}`, model `{trace['model']}`, "
        f"team {trace['team']}, week {trace['week']}. Exported by `eval/mcp_trace_export.py` from "
        "the git-ignored transcript; ids are replaced by `<id-N>`.",
        "",
        f"**Question:** {trace['question']}",
        "",
        f"**System prompt:** {trace['system_prompt']}",
        "",
        "**Expected (computed from the dataset files by code):**",
        "",
        "```json",
        json.dumps(trace["expected"], indent=2, ensure_ascii=False, default=str),
        "```",
        "",
        "## Tool calls",
    ]
    for n, call in enumerate(trace["calls"], 1):
        lines += [
            "",
            f"### {n}. `{call['tool']}`{' (error)' if call['error'] else ''}",
            "",
            "```json",
            json.dumps(call["input"], indent=2, ensure_ascii=False),
            "```",
            "",
            "Result:",
            "",
            "```",
            _pretty(call["result"]),
            "```",
        ]
    g = trace["grade"]
    lines += [
        "",
        "## Final answer",
        "",
        "\n".join("> " + line if line else ">" for line in trace["answer"].splitlines()),
        "",
        "## Grade",
        "",
        f"**{'Passed' if g['passed'] else 'Failed'}.** Checks: "
        + ", ".join(f"`{k}` {'pass' if v else '**fail**'}" for k, v in g["checks"].items())
        + ".",
        "",
        f"- Figures in the answer no tool returned: {g['invented_figures'] or 'none'}",
        f"- Figures derived from tool output (allowed, listed): {g['derived_figures'] or 'none'}",
        f"- Call errors by kind: {g['errors'] or 'none'}",
        f"- First tool: `{g['first_tool']}`; tools not needed: {g['tools_not_needed'] or 'none'}",
        f"- Cost ${trace['cost_usd']:.4f} (list price), {trace['seconds']:.1f} s, "
        f"{trace['turns']} turns, {trace['tokens_in']} tokens in, {trace['tokens_out']} out",
        "",
    ]
    md.write_text("\n".join(lines))
    return md


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("qid")
    parser.add_argument("--repeat", type=int, default=0)
    parser.add_argument("--label")
    args = parser.parse_args()
    print(export(args.qid, args.repeat, args.label))


if __name__ == "__main__":
    main()
