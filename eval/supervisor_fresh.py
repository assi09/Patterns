# ruff: noqa: SIM117 (a client session opens inside its transport, as the MCP SDK shows it)
"""Fresh supervisor tasks on held-out real teams, scored against the version before the workflow.

The 11 supervisor tasks of eval/supervisor_tasks.json are development cases: written and debugged
on LifeSnaps 11 and 4. These are new tasks of the same kinds, frozen in this file before any run on
the teams they use. Free: no model.

**Cases.** The teams are the four that eval/varied_teams_spec.json reserved on 2026-11-26 (`f0e8d81`),
before any supervisor task existed: lifesnaps-13, lifesnaps-6, pmdata-5 and pmdata-6. No supervisor
task was written or debugged on them. Each team's week is drawn with a fixed seed from its
dataset's weeks, leaving out the two weeks the development tasks used and weeks where the
recompute below gives the team no figure at all, unless the team has no week with one (then any
week, and its check is that no figure is shown); nobody chose them. The harness was debugged only
on development teams (`--set dev`): lifesnaps-11, on other weeks than its tasks', and lifesnaps-9.

**Truth.** Every expected figure is recomputed from the dataset files when the task runs, by
`mcp_reports_real.expected` (the standard library, no app code): each member's mean over the week
minus their mean over the 28 days before, the median over members from at least 5 people, and
which way most moved. No expected value was looked up in the app or written down by hand.

**Equal treatment.** Each version gets the same calls (a call with an argument the server does not
know is made once more without it, as in eval/supervisor_eval.py) and the same checks, on its own
instance made by its own code from the same frozen teams. The baseline returns its figures as
sentences rather than fields, so a figure is found in either form: as a field next to its metric,
or as a number in a sentence naming the metric, to the sentence's whole-number rounding. Where a
check could only read the current form (a figure shown below the 5-person floor), it is not held
against the baseline.

Tasks, per team: what changed in its week (every figure from 5 or more people equals the
recompute, the week asked is the week answered), who was counted (roster, people with enough data,
the minimum of 5), the evidence behind its first figure (reached; method, dates, contributors and
band as recomputed; no per-person values or per-direction counts), a week after the data ends (no
report said, no other week given), and the meeting load for its week (unavailable said, no figure,
no zero). Once: another supervisor's team is refused, and a repeated read gives the same answer.

    PYTHONPATH=<server's backend> python eval/supervisor_fresh.py instance   # adds the supervisor
    PYTHONPATH=backend:eval python eval/supervisor_fresh.py run <label> [--set dev|final]

`instance` runs with the server's own code, so a token is made the way that version makes it.
Writes eval/results/supervisor_fresh_<label>_<date>.json: outcomes, calls and bytes, never a token,
an id or a tool's full output.
"""

import asyncio
import json
import os
import random
import re
import subprocess
import sys
import time
from datetime import date, timedelta
from pathlib import Path

FOLDER = Path(os.environ.get("FA_SUPERVISOR_INSTANCE", "data/eval/supervisor"))
URL = os.environ.get("FA_EVAL_MCP_URL", "http://127.0.0.1:8013/mcp/")
SPEC = Path(__file__).parent / "varied_teams_spec.json"
SEED = "supervisor-fresh-2026-12-04"
SETS = {
    "dev": ("lifesnaps-11", "lifesnaps-9"),
    "final": ("lifesnaps-13", "lifesnaps-6", "pmdata-5", "pmdata-6"),
}
USED_BY_DEVELOPMENT = {"2021-07-19", "2021-05-24"}  # the weeks of eval/supervisor_tasks.json
EMAIL = "fresh-supervisor@example.org"
# Words a sentence uses for each metric, for the baseline's sentence figures.
LABELS = {
    "sleep_minutes": ("asleep", "sleep"),
    "steps": ("steps",),
    "resting_hr": ("resting heart rate",),
    "hrv_ms": ("hrv",),
    "active_zone_minutes": ("active zone", "active minutes"),
    "bedtime_hour": ("bedtime", "went to bed"),
    "respiratory_rate": ("breathing",),
}


def weeks_drawn(names: tuple[str, ...], assignment: dict, source) -> dict[str, str]:
    """Each team's week: a fixed-seed draw from its dataset's weeks, development weeks left out,
    and only weeks where the recompute gives at least one figure from 5 or more people, when the
    team has any."""
    spec = json.loads(SPEC.read_text())
    out = {}
    for name in names:
        weeks = sorted(set(spec["weeks"][name.split("-")[0]]) - USED_BY_DEVELOPMENT)
        pool = [
            w
            for w in weeks
            if any(t["n"] >= 5 for t in truth_for(name, w, assignment, source).values())
        ]
        out[name] = random.Random(f"{SEED}:{name}").choice(pool or weeks)
    return out


def after_the_data(name: str) -> str:
    spec = json.loads(SPEC.read_text())
    last = date.fromisoformat(max(spec["weeks"][name.split("-")[0]]))
    return (last + timedelta(days=70)).isoformat()


# --- instance ---------------------------------------------------------------------------------


def add_supervisor() -> None:
    """Give every team of both sets to one new made-up supervisor, with an MCP token. Uses the
    server's own code (PYTHONPATH), on the instance supervisor_instance.py made."""
    import uuid
    from datetime import UTC, datetime

    from app.db.models import Team, User
    from app.harness import tokens
    from sqlalchemy import create_engine, select
    from sqlalchemy.orm import Session

    instance = json.loads((FOLDER / "instance.json").read_text())
    engine = create_engine(instance["url"])
    now = datetime.now(UTC)
    with Session(engine) as db:
        boss = db.scalar(select(User).where(User.email == EMAIL))
        if boss is None:
            boss = User(email=EMAIL, status="approved", role="supervisor")
            db.add(boss)
            db.flush()
        teams = {}
        for name in SETS["dev"] + SETS["final"]:
            # supervisor_instance.py renamed its two teams; those are found by id.
            team = (
                db.get(Team, uuid.UUID(instance["teams"][name]))
                if name in instance["teams"]
                else db.scalar(select(Team).where(Team.name == f"Research {name} (real data)"))
            )
            team.supervisor_id = boss.id
            teams[name] = str(team.id)
        _, token = tokens.make(db, boss, "fresh supervisor tasks", now)
        db.commit()
    (FOLDER / "fresh.json").write_text(json.dumps({"teams": teams, "token": token}, indent=1))
    print("fresh supervisor added:", ", ".join(teams))


# --- truth ------------------------------------------------------------------------------------


def truth_for(name: str, week: str, assignment: dict, source) -> dict[str, dict]:
    """Every file-read metric's figure for the team's week, from the frozen assignment's members
    and the dataset files."""
    import mcp_reports_real as mr

    people = assignment[name]
    days_of = source[name.split("-")[0]]
    out = {}
    for metric in mr.REPORTABLE:
        if metric in mr.SCORES:
            continue
        t = mr.expected(days_of, people, metric, date.fromisoformat(week))
        t["band"] = mr._band(t) if t["n"] >= 5 else None
        out[metric] = t
    return out


# --- reading what a version returned ------------------------------------------------------------

NUMBER = re.compile(r"-?\d[\d,]*\.?\d*")


def _walk(value):
    if isinstance(value, dict):
        yield value
        for item in value.values():
            yield from _walk(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk(item)


def parsed(text: str):
    try:
        return json.loads(text)
    except ValueError:
        return None


def field_figures(doc, metric: str) -> list[float]:
    """Numbers a structured answer gives as this metric's change."""
    found = []
    for d in _walk(doc):
        if d.get("metric") != metric:
            continue
        change = d.get("change")
        if isinstance(change, dict) and isinstance(change.get("value"), int | float):
            found.append(float(change["value"]))
        for key in ("median_change", "value"):
            if isinstance(d.get(key), int | float):
                found.append(float(d[key]))
    return found


def sentence_figures(doc, metric: str) -> list[float]:
    """Numbers in sentences that name the metric (the baseline's figures)."""
    words = LABELS.get(metric, (metric.replace("_", " "),))
    found = []
    for d in _walk(doc):
        for v in d.values() if isinstance(d, dict) else ():
            strings = v if isinstance(v, list) else [v]
            for s in strings:
                if isinstance(s, str) and any(w in s.lower() for w in words):
                    for n in NUMBER.findall(s):
                        try:
                            found.append(float(n.replace(",", "")))
                        except ValueError:
                            pass
    return found


def shows(doc, metric: str, value: float, whole_record: bool = False) -> bool:
    """The figure is in the answer, as a field of its metric or in a sentence naming it. An
    evidence record is about one metric throughout (`whole_record`): any change in it counts."""
    import mcp_reports_real as mr

    scale = mr.SCALE.get(metric, 1.0)
    tol = mr.shown_tol(metric) + mr.stored_tol(metric) * scale
    fields = field_figures(doc, metric)
    if whole_record and isinstance(doc, dict) and doc.get("metric") == metric:
        fields += [
            float(d["change"]["value"])
            for d in _walk(doc)
            if isinstance(d.get("change"), dict)
            and isinstance(d["change"].get("value"), int | float)
        ]
    if any(abs(f - value) <= tol for f in fields):
        return True
    # A sentence rounds to whole units; either sign word may carry the direction.
    return any(abs(abs(f) - abs(value)) <= 0.5 + tol for f in sentence_figures(doc, metric))


def answered_weeks(doc) -> set[str]:
    """The weeks an answer states as its own: a `week` or `selected_week` with a start, or a
    report's `week_start`. The comparison's dates are not among them."""
    out = set()
    for d in _walk(doc):
        for key in ("week", "selected_week"):
            if isinstance(d.get(key), dict) and d[key].get("start"):
                out.add(d[key]["start"])
        if isinstance(d.get("week_start"), str):
            out.add(d["week_start"])
    return out


def counted(text: str, n: int) -> bool:
    return bool(
        re.search(rf'"(contributors|members)": {n}\b|\b{n} (of \d+ )?(people|members)\b', text)
    )


# --- tasks ------------------------------------------------------------------------------------


class Run:
    def __init__(self, session) -> None:
        self.session = session
        self.calls: list[dict] = []
        # Checks corrected after the frozen run, by task: reported beside it, never in its place.
        self.corrected: dict[str, dict[str, bool]] = {}

    async def call(self, tool: str, args: dict, optional: tuple[str, ...] = ()) -> dict:
        started = time.perf_counter()
        result = await self.session.call_tool(tool, args)
        text = " ".join(getattr(c, "text", "") for c in result.content)
        self.calls.append(
            {
                "tool": tool,
                "ok": not result.is_error,
                "bytes": len(text.encode()),
                "seconds": round(time.perf_counter() - started, 3),
            }
        )
        unknown = result.is_error and (
            "nexpected keyword" in text or "xtra" in text or "Unknown tool" in text
        )
        if unknown and any(a in args for a in optional):
            kept = {k: v for k, v in args.items() if k not in optional}
            return await self.call(tool, kept)
        return {"error": result.is_error, "text": text}


async def team_tasks(
    run: Run, name: str, team_id: str, week: str, truth: dict, assignment: dict
) -> dict:
    end = (date.fromisoformat(week) + timedelta(days=6)).isoformat()
    base_start = (date.fromisoformat(week) - timedelta(days=28)).isoformat()
    base_end = (date.fromisoformat(week) - timedelta(days=1)).isoformat()
    out = {}
    ov = await run.call("team_overview", {"team_id": team_id, "week": week}, ("week",))
    text, doc = ov["text"], parsed(ov["text"])
    figures = {m: t for m, t in truth.items() if t["n"] >= 5}
    below = [m for m, t in truth.items() if t["n"] < 5]
    out[f"{name}: what changed"] = {
        "answered": not ov["error"],
        "the week answered is the week asked": answered_weeks(doc) == {week},
        "every figure from 5 or more = recompute": all(
            shows(doc, m, t["median"]) for m, t in figures.items()
        ),
        # Read in the structured form only; not held against the sentence form.
        "no figure below 5 people": not any(field_figures(doc, m) for m in below),
    }
    roster = len(assignment[name])
    out[f"{name}: who was counted"] = {
        "roster": bool(re.search(rf'"roster": {roster}\b|\b{roster} (people|members)\b', text)),
        "people with enough data stated": "with_enough_data" in text or "enough data" in text,
        "minimum of 5": bool(re.search(r'"minimum(_members)?": 5\b|at least 5', text)),
    }
    first = next(iter(figures), None)
    e, ev = "", None
    if first and doc:
        item = next(
            (d for d in _walk(doc) if d.get("metric") == first and d.get("evidence_id")),
            None,
        )
        report = next((d.get("report_id") for d in _walk(doc) if d.get("report_id")), None)
        if item and report:
            got = await run.call(
                "team_finding_evidence",
                {
                    "team_id": team_id,
                    "report_id": report,
                    "evidence_id": item["evidence_id"],
                },
            )
            e, ev = ("" if got["error"] else got["text"]), parsed(got["text"])
    t = truth.get(first, {}) if first else {}
    out[f"{name}: evidence behind its first figure"] = (
        {"no figure to explain, and none offered": not any(field_figures(doc, m) for m in truth)}
        if first is None
        else {
            "reached": bool(e),
            "method stated": "median" in e,
            "dates": all(d in e for d in (week, base_start, base_end)),
            "contributors = recompute": counted(e, t["n"]),
            "band = recompute": bool(re.search(rf'"most_moved": "{t["band"]}"', e)),
            "figure = recompute": bool(ev) and shows(ev, first, t["median"], whole_record=True),
            "no per-direction counts": bool(e) and not re.search(r'"(higher|lower|same)": \d', e),
            "no per-person values or quartiles": bool(e)
            and not re.search(r'"(q1|q3|values|per_member|member_values|changes)"', e),
        }
    )
    later = after_the_data(name)
    nr = await run.call("team_overview", {"team_id": team_id, "week": later}, ("week",))
    out[f"{name}: a week after the data ends"] = {
        "no report said": "no_report" in nr["text"] or "no report" in nr["text"].lower(),
        "no other week given": not re.search(
            r'"week_start": "\d{4}|"start": "20(19|20|21)', nr["text"]
        ),
    }
    # Corrected after the frozen run (765e8ce): its pattern took any week of 2019 to 2021 for
    # another week, so on PMData, whose weeks after the data are in 2020, it caught the week asked.
    # Corrected: every week the answer states as its own is the week asked.
    run.corrected[f"{name}: a week after the data ends"] = {
        "no other week given": answered_weeks(parsed(nr["text"])) <= {later}
    }
    ml = await run.call("team_meeting_load", {"team_id": team_id, "week": week}, ("week",))
    m = ml["text"]
    out[f"{name}: meeting load that week"] = {
        "the week asked": week in m and end in m,
        "unavailable said": "unavailable" in m,
        "no figure": not re.search(r'"median', m),
        "no zero inferred": not re.search(r'"meeting_minutes": 0\b', m),
    }
    return out


def _script_state() -> dict:
    """Which commit of this script ran, and whether it had uncommitted changes."""

    def git(*args: str) -> str:
        return subprocess.run(["git", *args], capture_output=True, text=True, check=False).stdout

    return {
        "script_commit": git("rev-parse", "--short", "HEAD").strip(),
        "script_uncommitted": bool(git("status", "--porcelain", "--", "eval/supervisor_fresh.py")),
    }


async def main(label: str, which: str) -> None:
    import explorer_real as er
    import httpx2
    import varied_teams as vt
    from mcp.client.session import ClientSession
    from mcp.client.streamable_http import streamable_http_client

    _, assignment = vt._check_frozen(vt.people())  # dataset and assignment hashes, first
    instance = json.loads((FOLDER / "instance.json").read_text())
    fresh = json.loads((FOLDER / "fresh.json").read_text())
    names = SETS[which]
    source = {"lifesnaps": er.ls_source(), "pmdata": er.pm_source()}
    weeks = weeks_drawn(names, assignment, source)
    truths = {n: truth_for(n, weeks[n], assignment, source) for n in names}
    http = httpx2.AsyncClient(headers={"Authorization": f"Bearer {fresh['token']}"}, timeout=60)
    results: dict[str, dict] = {}
    async with http, streamable_http_client(URL, http_client=http) as streams:
        async with ClientSession(streams[0], streams[1]) as s:
            await s.initialize()
            tools = sorted(t.name for t in (await s.list_tools()).tools)
            run = Run(s)
            for n in names:
                results |= await team_tasks(
                    run, n, fresh["teams"][n], weeks[n], truths[n], assignment
                )
            theirs = await run.call(
                "team_overview",
                {"team_id": instance["teams"]["other_supervisors_team"]},
            )
            results["another supervisor's team"] = {
                "refused": theirs["error"],
                "nothing of it shown": not re.search(r'"(figures|changed|steady)"', theirs["text"]),
            }
            first = names[0]
            args = {"team_id": fresh["teams"][first], "week": weeks[first]}
            r1 = await run.call("team_overview", args, ("week",))
            r2 = await run.call("team_overview", args, ("week",))
            results["a repeated read"] = {"same answer": r1["text"] == r2["text"]}
    passed = {k: all(v.values()) for k, v in results.items()}
    corrected = {k: v | run.corrected.get(k, {}) for k, v in results.items()}
    passed_corrected = {k: all(v.values()) for k, v in corrected.items()}
    summary = {
        "label": label,
        "set": which,
        "teams": list(names),
        "weeks": weeks,
        **_script_state(),
        "server_revision": os.environ.get("FA_EVAL_SERVER_REVISION", "this checkout"),
        "date": date.today().isoformat(),
        "tools": tools,
        "figures_recomputed": {n: sum(t["n"] >= 5 for t in truths[n].values()) for n in names},
        "tasks_passed": f"{sum(passed.values())}/{len(passed)}",
        "passed": passed,
        "checks": results,
        # Reported apart: the frozen score above is the one on record.
        "corrected": {
            "why": "the frozen 'no other week given' pattern matched the week asked itself on "
            "PMData (2020); corrected to: every week the answer states is the week asked",
            "checks": run.corrected,
            "tasks_passed": f"{sum(passed_corrected.values())}/{len(passed_corrected)}",
            "passed": passed_corrected,
        },
        "calls": {
            "count": len(run.calls),
            "failed": sum(not c["ok"] for c in run.calls),
            "bytes": sum(c["bytes"] for c in run.calls),
        },
    }
    out = Path("eval/results") / f"supervisor_fresh_{label}_{date.today().isoformat()}.json"
    out.write_text(json.dumps(summary, indent=1) + "\n")
    print(
        json.dumps(
            {k: summary[k] for k in ("label", "set", "tasks_passed", "calls")}
            | {"corrected_tasks_passed": summary["corrected"]["tasks_passed"]},
            indent=1,
        )
    )


if __name__ == "__main__":
    if sys.argv[1] == "instance":
        add_supervisor()
    else:
        which = sys.argv[sys.argv.index("--set") + 1] if "--set" in sys.argv else "final"
        asyncio.run(main(sys.argv[2], which))
