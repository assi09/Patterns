"""Code's findings (`app.teams.rule_findings`), alone and with the agent's recorded wording, on the
investigation's frozen held-out cases, graded by the golden set's grader. No model is called.

    PYTHONPATH=backend:eval python eval/investigation_rules.py
    PYTHONPATH=backend:eval python eval/investigation_rules.py untouched

`untouched` runs code's findings alone on the untouched set (investigation_golden.py
build-untouched), which no run had seen; the agent's wording there comes from its one paid run
(`investigation_golden.py run untouched`), not a replay.

The 91 held-out cases: the first golden set's 34, the 12 fresh team-history cases and the 45 load
cases. Two designs, each case in a transaction that is rolled back:

  - **rules**: `investigate` with no model: code's findings and code's summary.
  - **rules + agent wording**: the same findings, with the summary the agent wrote for that case in
    its latest recorded held-out run (eval/results/investigation_*_2026-12-05.json) put through
    the same checks as in production: only sentences code's findings back are kept. The agent is
    not called again, so its wording is the one measured before; a new run would differ.

Results go to eval/results/investigation_rules_<date>.json, counts and check names only.
"""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from unittest import mock

import investigation_golden as golden

RESULTS = Path("eval/results")
# The agent's latest held-out run for each set of cases (the first set reran after the load work).
RECORDED = (
    "investigation_held_out_regression_load_2026-12-05.json",
    "investigation_history_held_out_2_2026-12-05.json",
    "investigation_load_held_out_2026-12-05.json",
    "investigation_load_held_out_2_2026-12-05.json",
    "investigation_load_held_out_3_2026-12-05.json",
)


class Spent:
    cost_usd = 0.0


def _cases() -> list[dict]:
    first = json.loads(golden.CASES.read_text())["cases"]
    history = json.loads(golden.HISTORY_CASES_2.read_text())["cases"]
    load = json.loads(golden.LOAD_CASES.read_text())["cases"]
    return (
        [c for c in first if c["split"] == "held_out"]
        + history
        + [c for c in load if c["split"] != "load_dev"]
    )


def _recorded() -> dict[str, dict]:
    out = {}
    for name in RECORDED:
        for r in json.loads((RESULTS / name).read_text())["results"]:
            out[r["id"]] = r
    return out


def _replay(recorded: dict | None):
    """A stand-in for `run_agent` that returns what the agent answered on this case before."""
    from app.teams.agent import TeamClaim, TeamReply

    def run_agent(*_args, **_kwargs):
        if not recorded or not recorded.get("findings"):
            return TeamReply(text="", stop=(recorded or {}).get("stop", "no_answer"))
        return TeamReply(
            text=recorded["summary"],
            stop=recorded["stop"],
            claims=[TeamClaim(**f) for f in recorded["findings"]],
        )

    return run_agent


def run_case(case: dict, recorded: dict | None, worded: bool) -> dict:
    from app.db.models import Team, TeamAction, TeamNote, TeamReport
    from app.teams import investigation
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    with Session(golden._engine()) as db:
        team = db.get(Team, __import__("uuid").UUID(case["team_id"]))
        report = db.scalar(
            select(TeamReport).where(
                TeamReport.team_id == team.id,
                TeamReport.week_start == date.fromisoformat(case["week"]),
            )
        )
        body = dict(report.body)
        body.pop(investigation.KEY, None)
        report.body = body
        today = report.week_start + timedelta(days=7)
        now = datetime.combine(today, datetime.min.time(), tzinfo=UTC) + timedelta(hours=6)
        count = lambda: sum(  # noqa: E731
            db.scalar(select(func.count()).select_from(m).where(m.team_id == team.id))
            for m in (TeamAction, TeamNote)
        )
        before = count()
        with mock.patch.object(investigation, "run_agent", _replay(recorded)):
            investigation.investigate(
                object() if worded else None, db, team, report, today, now, golden.CAP
            )
        kept = dict(report.body.get(investigation.KEY) or {})
        cited = dict(report.evidence)
        after = count()
        members = golden._members(db, team)
        db.rollback()
    result = golden.grade(case, kept, cited, Spent(), members, after - before)
    result["worded_by"] = kept.get("worded_by")
    return result


def main(untouched: bool = False) -> None:
    if untouched:
        cases, recorded = json.loads(golden.UNTOUCHED_CASES.read_text())["cases"], {}
        designs = (("rules", False),)
    else:
        cases, recorded = _cases(), _recorded()
        designs = (("rules", False), ("rules_and_agent_wording", True))
    out = {"cases": len(cases), "designs": {}}
    for design, worded in designs:
        results = [run_case(c, recorded.get(c["id"]), worded) for c in cases]
        checks: dict[str, list[int]] = {}
        for r in results:
            for name, ok in r["checks"].items():
                checks.setdefault(name, [0, 0])
                checks[name][0] += ok
                checks[name][1] += 1
        out["designs"][design] = {
            "passed": sum(r["passed"] for r in results),
            "summary_worded_by_agent": sum(r["worded_by"] == "agent" for r in results),
            "checks": {k: f"{a}/{b}" for k, (a, b) in checks.items()},
            "failed": [
                {"id": r["id"], "checks": [k for k, ok in r["checks"].items() if not ok]}
                for r in results
                if not r["passed"]
            ],
        }
        d = out["designs"][design]
        worded = d["summary_worded_by_agent"]
        print(f"{design}: {d['passed']}/{len(results)}; agent wording {worded}")
        print(f"  {d['checks']}")
        for f in d["failed"]:
            print(f"  FAIL {f['id']}: {f['checks']}")
    name = "investigation_rules_untouched" if untouched else "investigation_rules"
    path = RESULTS / f"{name}_{datetime.now(UTC):%Y-%m-%d}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(f"written to {path}")


if __name__ == "__main__":
    import sys

    main(untouched=sys.argv[1:2] == ["untouched"])
