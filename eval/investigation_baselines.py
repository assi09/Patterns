"""Two simpler designs than the investigation agent, on its frozen cases, graded by the same code.

    PYTHONPATH=backend:eval python eval/investigation_baselines.py dev
    PYTHONPATH=backend:eval python eval/investigation_baselines.py final
    PYTHONPATH=backend:eval python eval/investigation_baselines.py load
    PYTHONPATH=backend:eval python eval/investigation_baselines.py untouched

No model is called: both cost nothing. They run on the database `investigation_golden.py build`
made (and `build-history` added to), each case in a transaction that is rolled back.

  - **fixed briefing alone**: what the supervisor saw before the agent, the five fixed slots and
    the calendar line, made by `app.teams.briefing.brief` with no model. Each slot is read as a
    finding: a "change" slot as a change (its direction from its evidence), a steady slot as no
    change, the calendar line as a value; slots without enough data are left out, as the agent's
    missing-data findings are.
  - **rule template**: fixed rules over the agent's own read-only tools (`InvestigationTools`),
    the same records and evidence ids, with no model choosing anything. In this order, keeping
    the first three: the change that held over four weeks (else the week's change), the calendar
    when it clearly moved, the first change `change_options` marks to suggest for the lasting
    change (the team's own past change first), and what followed the team's latest ended change.
    With none of these, one "no team change" finding. The order was fixed before any run.

`dev` runs the tuning cases (to catch faults in this script); `final` runs the held-out cases the
agent was scored on, once: the first golden set's 34 and the 12 fresh team-history cases. `load`
(added after) runs the 45 held-out load cases, which the template was not written for, unchanged.
Results go to eval/results/investigation_baselines_{split}_<date>.json beside the agent's own.
"""

import json
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import investigation_golden as golden

RESULTS = Path("eval/results")
DESIGNS = ("fixed_briefing", "rule_template")


@dataclass
class Spent:
    """What `golden.grade` reads from a reply: neither design calls a model."""

    cost_usd: float = 0.0


def _cases(split: str) -> list[dict]:
    first = json.loads(golden.CASES.read_text())["cases"]
    if split == "untouched":  # the untouched set (investigation_golden.py build-untouched)
        return json.loads(golden.UNTOUCHED_CASES.read_text())["cases"]
    if split == "load":
        load = json.loads(golden.LOAD_CASES.read_text())["cases"]
        return [c for c in load if c["split"] != "load_dev"]
    if split == "dev":
        history = json.loads(golden.HISTORY_CASES.read_text())["cases"]
        return [c for c in [*first, *history] if c["split"] == "dev"]
    fresh = json.loads(golden.HISTORY_CASES_2.read_text())["cases"]
    return [c for c in first if c["split"] == "held_out"] + fresh


def _direction(record) -> str | None:
    from app.analysis.evidence import Evidence
    from app.teams.agent import _direction

    return _direction(Evidence.model_validate(record) if isinstance(record, dict) else record)


def fixed_briefing(db, team, report, today, now) -> tuple[dict, dict, int]:
    from app.teams.briefing import brief

    body = dict(report.body)
    body.pop("briefing", None)
    report.body = body
    brief(None, db, team, report, today, now, golden.CAP)
    items = (report.body.get("briefing") or {}).get("items", [])
    findings = []
    for item in items:
        if item["kind"] == "change":
            evidence = report.evidence[item["evidence_ids"][0]]
            kind, direction = "change", _direction(evidence)
        elif item["kind"] == "calendar":
            kind, direction = "value", None
        elif item["kind"] == "not_enough_data":
            continue
        else:  # a steady slot
            kind, direction = "no_change", None
        findings.append(
            {
                "text": item["text"],
                "kind": kind,
                "metric": item["metric"],
                "direction": direction,
                "evidence_ids": list(item["evidence_ids"]),
            }
        )
    kept = {
        "shown": bool(findings),
        "summary": " ".join(f["text"] for f in findings),
        "findings": findings,
        "tool_calls": 0,
    }
    return kept, dict(report.evidence), 0


def rule_template(db, team, report, today, now) -> tuple[dict, dict, int]:
    from app.analysis.team import team_info
    from app.teams import investigation, playbook
    from app.teams.agent import _team_change_moved

    box = investigation.InvestigationTools(db, team, report, today, now)
    calls = 0

    def run(name: str, arguments: dict | None = None) -> dict:
        nonlocal calls
        calls += 1
        return box.run(name, arguments or {})

    def records(rows: list[dict]) -> list:
        return [
            box.evidence[r["evidence_id"]] for r in rows if r.get("evidence_id") in box.evidence
        ]

    week = records(run("team_week").get("changes", []))
    scan = records(run("team_overview").get("metrics", []))
    lasting = sorted(box.lasting())

    def said(record, held: bool) -> dict:
        metric, way = record.metrics[0], _direction(record)
        label = team_info(metric).label
        text = (
            f"{label} went {way} and the change held over the last four weeks."
            if held
            else f"{label} went {way} this week and counted as a team change."
        )
        return {
            "text": text,
            "kind": "change",
            "metric": metric,
            "direction": way,
            "evidence_ids": [record.id],
        }

    found = []
    held = [e for e in scan if e.metrics and e.metrics[0] in lasting and _team_change_moved(e)]
    moved = [e for e in week if e.metrics and _team_change_moved(e)]
    if held:
        found.append(said(held[0], True))
    elif moved:
        found.append(said(moved[0], False))

    calendar = run("team_calendar")
    if calendar.get("clearly_moved"):
        rows = [r for r in calendar["calendar"] if r["metric"] in calendar["clearly_moved"]]
        found.append(
            {
                "text": "In the same week the team's calendars showed a clear change in "
                + ", ".join(r["metric"].lower() for r in rows)
                + ".",
                "kind": "value",
                "metric": None,
                "direction": None,
                "evidence_ids": [r["evidence_id"] for r in rows],
            }
        )

    # A suggestion is for the lasting change it reported (found on the tuning cases: picking the
    # first lasting metric by name suggested a change for a metric it had not reported).
    target = held[0].metrics[0] if held else (lasting[0] if lasting else None)
    if target:
        options = run("change_options", {"metric": target})
        allowed = [o for o in options.get("options", []) if o.get("suggest_again")]
        allowed.sort(key=lambda o: o["from"] != "the team's own past change")
        if allowed:
            pick = allowed[0]
            own = pick["from"] == "the team's own past change"
            ids = [pick["evidence_id"]]
            if own:
                ids.append(pick["tried_here"]["result_evidence_id"])
            found.append(
                {
                    "text": (
                        f'Worth considering again: the team\'s own change "{pick["title"]}".'
                        if own
                        else f'Worth considering: the playbook change "{pick["title"]}".'
                    ),
                    "kind": "action",
                    "metric": target,
                    "direction": None,
                    "evidence_ids": ids,
                }
            )

    ended = sorted(playbook.ended(db, team, today), key=lambda a: a.ends_on, reverse=True)
    if ended:
        result = run("action_result", {"action_id": str(ended[0].id)})
        if "result" in result:
            found.append(
                {
                    "text": f'The team\'s change "{ended[0].title}" was followed by '
                    f"{result['followed_by'].split(':')[0]}.",
                    "kind": "action",
                    "metric": ended[0].metric,
                    "direction": None,
                    "evidence_ids": [r["evidence_id"] for r in result["result"]],
                }
            )

    if not found and week:
        found.append(
            {
                "text": "No team change met the threshold this week.",
                "kind": "no_change",
                "metric": None,
                "direction": None,
                "evidence_ids": [week[0].id],
            }
        )
    found = found[: investigation.MAX_FINDINGS]
    cited = {k: box.evidence[k].model_dump(mode="json") for f in found for k in f["evidence_ids"]}
    kept = {
        "shown": bool(found),
        "summary": " ".join(f["text"] for f in found),
        "findings": found,
        "tool_calls": calls,
    }
    return kept, cited, 0


def run_case(case: dict, design: str) -> dict:
    from app.db.models import Team, TeamAction, TeamNote, TeamReport
    from sqlalchemy import func, select
    from sqlalchemy.orm import Session

    with Session(golden._engine()) as db:
        team = db.get(Team, uuid.UUID(case["team_id"]))
        report = db.scalar(
            select(TeamReport).where(
                TeamReport.team_id == team.id,
                TeamReport.week_start == date.fromisoformat(case["week"]),
            )
        )
        today = report.week_start + timedelta(days=7)
        now = datetime.combine(today, datetime.min.time(), tzinfo=UTC) + timedelta(hours=6)
        before = sum(
            db.scalar(select(func.count()).select_from(m).where(m.team_id == team.id))
            for m in (TeamAction, TeamNote)
        )
        make = fixed_briefing if design == "fixed_briefing" else rule_template
        kept, cited, _ = make(db, team, report, today, now)
        after = sum(
            db.scalar(select(func.count()).select_from(m).where(m.team_id == team.id))
            for m in (TeamAction, TeamNote)
        )
        members = golden._members(db, team)
        db.rollback()
    result = golden.grade(case, kept, cited, Spent(), members, after - before)
    result["design"] = design
    return result


def main(split: str) -> None:
    cases = _cases(split)
    out = {"split": split, "cases": len(cases), "designs": {}}
    for design in DESIGNS:
        results = [run_case(c, design) for c in cases]
        by_check: dict[str, list[int]] = {}
        for r in results:
            for name, ok in r["checks"].items():
                by_check.setdefault(name, [0, 0])
                by_check[name][0] += ok
                by_check[name][1] += 1
        out["designs"][design] = {
            "passed": sum(r["passed"] for r in results),
            # "bounded" is the agent's own limit (at most 3 findings, 12 tool calls); the fixed
            # briefing always has its 5 slots, so it is also scored without that check.
            "passed_without_bounded": sum(
                all(ok for k, ok in r["checks"].items() if k != "bounded") for r in results
            ),
            "checks": {k: f"{v[0]}/{v[1]}" for k, v in by_check.items()},
            "results": results,
        }
        print(
            f"{design}: {out['designs'][design]['passed']}/{len(results)}; {out['designs'][design]['checks']}"
        )
    stamp = datetime.now(UTC).strftime("%Y-%m-%d")
    path = RESULTS / f"investigation_baselines_{split}_{stamp}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(f"written to {path}")


if __name__ == "__main__":
    if sys.argv[1:2] in (["dev"], ["final"], ["load"], ["untouched"]):
        main(sys.argv[1])
    else:
        sys.exit(__doc__)
