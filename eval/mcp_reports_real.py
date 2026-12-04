"""The weekly report through MCP on real people: every team, every week, every finding, checked
against figures recomputed from the dataset files. Free, no model.

Run from the repository root (Sentry off), after `eval/varied_teams.py run`:
    FA_SENTRY_DSN= PYTHONPATH=backend:eval python eval/mcp_reports_real.py

`eval/explorer_real.py` already reads every explorer metric of every week through MCP
(`team_metrics`, `team_metric`). This covers the rest of what a supervisor's assistant reads about
a week: the report itself (`team_overview` with a week) and the evidence behind each figure
(`team_finding_evidence`), and who may read them.

Fixed before the first run (2026-11-29), on the teams frozen by `eval/varied_teams.py` (its spec
and assignment hashes are checked first): its run database, copied and brought to the current
migrations, with the reports the weekly job's code made for all 11 teams and 320 team-weeks. Every
call goes through the MCP server's own tool layer (`app.harness.server`, the same wrapper, schema
and refusals as over HTTP), as each team's own research supervisor unless said otherwise.

- **Per team-week, pass or fail.**
  - The report's state, week, comparison dates, roster and people with enough data are those of
    the stored report.
  - A withheld report carries no figure at all.
  - Every reportable metric appears once: changed, steady or withheld.
  - Every figure shown (changed and steady) matches the stored evidence, and, for metrics read
    straight from the files, a figure recomputed from the dataset files with the Python standard
    library (no pandas, no app code): each member's mean over the week minus their mean over the
    28 days before, with at least 4 and 14 days and a non-zero spread before (sample standard
    deviation), the median over members, and the counts higher and lower. The three scores are
    computed by the app from several inputs; they are checked against the stored evidence only,
    and counted apart.
  - Every figure is from at least 5 people; a withheld metric's count is under 5 and, for the
    recomputed metrics, equals the recompute's.
  - The direction word matches the sign.
  - Every evidence id the overview gives opens through `team_finding_evidence` with the same
    metric, figure and contributors.
  - A priority finding's weeks each match a recompute against the scan's fixed baseline.
  - Privacy: no member email or participant id anywhere in what MCP returns; no per-person values
    or quartiles in any evidence.
- **Who may read it, pass or fail.** Each of the other 10 research supervisors asking for this
  team's week is refused; an evidence id from another team's report is refused through this team.
  A week with no report (the week before a team's first, and after its last) says so, with no
  figure.

**Record of the first run (2026-11-29).** It compared figures to one decimal and failed 52 cases,
all of them rounding: the stored median has 2 decimals (bedtime: of an hour) and MCP shows it
rounded again (to 1 decimal; bedtime to the minute), so −1.154 is stored as −1.15 and shown as
−1.1. Each comparison now allows exactly the rounding of what it compares, and a stricter check
was added: the stored figure equals the recompute to its own 2 decimals. Errors then planted on
purpose, one run each (recomputed figures shifted by 0.2, a member's email added to every
overview, every supervisor let into every team), each failed their checks.

Writes aggregates only to `eval/results/mcp_reports_real_<date>.json`, and the failures (team,
week, check; never a value) to the git-ignored `data/eval/mcp_real/`. Prints pass or fail per
check and exits 1 on any failure. The datasets: see `eval/varied_teams.py`.
"""

import asyncio
import json
import logging
import os
import re
import shutil
import statistics
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, timedelta
from pathlib import Path

import explorer_real as er
import varied_teams as vt

HERE = Path(__file__).parent
PRIVATE = Path("data/eval/mcp_real")
BASELINE_DAYS = 28
REPORTABLE = (
    "sleep_minutes",
    "bedtime_hour",
    "steps",
    "active_zone_minutes",
    "resting_hr",
    "hrv_ms",
    "respiratory_rate",
    "recovery_score",
    "strain",
    "stress_score",
)
SCORES = ("recovery_score", "strain", "stress_score")
SCALE = {"bedtime_hour": 60.0}  # stored in hours, shown in minutes
ID = re.compile(r"\bls_[0-9a-f]{6}\b|\bp\d{2}\b|@research\.example\.org")
PER_PERSON = {"change_q1", "change_q3", "values", "per_member", "member_values", "changes"}
# Rounding, so a figure is compared at the precision it has: the stored median has 2 decimals
# (bedtime: of an hour), and what MCP shows is that rounded again, to 1 decimal (bedtime: to the
# minute).
SHOWN = {"bedtime_hour": 0.5}
STORED = {"bedtime_hour": 0.3}
EPS = 1e-9


class Mcp:
    """The MCP server's tools, called as one account at a time."""

    def __init__(self, engine) -> None:
        from app.db.session import session_scope
        from app.harness import server as mcp_server

        self.server = mcp_server.build(lambda: session_scope(engine), "https://api.example")
        # The 60-a-minute limit guards production against a harness in a loop; this run reads
        # every week on purpose, so it lifts the limit for itself only.
        mcp_server.limits.per_minute = 10**9

    def call(self, user_id, tool: str, **arguments) -> tuple[bool, object]:
        """(refused or failed, what came back)."""
        from mcp.server.auth.middleware.auth_context import auth_context_var
        from mcp.server.auth.middleware.bearer_auth import AuthenticatedUser
        from mcp.server.auth.provider import AccessToken
        from mcp.server.mcpserver.exceptions import ToolError

        async def run():
            handle = auth_context_var.set(
                AuthenticatedUser(
                    AccessToken(
                        token="", client_id="eval", scopes=[], subject=str(user_id), claims={}
                    )
                )
            )
            try:
                return await self.server.call_tool(tool, arguments)
            finally:
                auth_context_var.reset(handle)

        try:
            result = asyncio.run(run())
        except ToolError as error:  # how the server refuses when called directly
            return True, str(error)
        text = " ".join(getattr(c, "text", "") for c in result.content)
        if result.is_error:
            return True, text
        out = result.structured_content
        if out is None:
            out = json.loads(text)
        if isinstance(out, dict) and set(out) == {"result"}:
            out = out["result"]
        return False, out


def expected(days_of, members, metric, week: date, baseline: date | None = None) -> dict:
    """The report's figure for `metric`, worked out again from the source days."""
    scale = SCALE.get(metric, 1.0)
    changes = []
    start = baseline or week - timedelta(days=BASELINE_DAYS)
    for pid in members:
        days = days_of.get(pid, {})

        def values(begin: date, n: int, days=days) -> list[float]:
            got = (days.get(begin + timedelta(days=i), {}).get(metric) for i in range(n))
            return [v for v in got if v is not None]

        recent, before = values(week, 7), values(start, BASELINE_DAYS)
        if len(recent) < 4 or len(before) < 14 or statistics.stdev(before) == 0:
            continue
        changes.append((statistics.fmean(recent) - statistics.fmean(before)) * scale)
    out = {"n": len(changes)}
    if len(changes) >= 5:
        out |= {
            "median": statistics.median(changes),
            "up": sum(c > 0 for c in changes),
            "down": sum(c < 0 for c in changes),
        }
    return out


def _band(truth: dict) -> str | None:
    """Which way most moved, from the recomputed counts: since 2026-12-03 the figures publish this
    band (app.analysis.team.most_moved), never the counts."""
    from app.analysis.team import most_moved

    return most_moved(truth.get("up") or 0, truth.get("down") or 0, truth["n"])


def _walk(value, path=""):
    if isinstance(value, dict):
        for key, item in value.items():
            yield f"{path}.{key}", key, item
            yield from _walk(item, f"{path}.{key}")
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from _walk(item, f"{path}[{i}]")


def _close(a, b, within: float = 0.05) -> bool:
    return a is not None and b is not None and abs(float(a) - float(b)) <= within + EPS


def shown_tol(metric: str) -> float:
    return SHOWN.get(metric, 0.05)


def stored_tol(metric: str) -> float:
    return STORED.get(metric, 0.005)


class Tally:
    def __init__(self) -> None:
        self.passed: Counter = Counter()
        self.total: Counter = Counter()
        self.failures: list[dict] = []
        self.counts: Counter = Counter()

    def check(self, name: str, ok: bool, where: dict) -> bool:
        self.total[name] += 1
        if ok:
            self.passed[name] += 1
        else:
            self.failures.append({"check": name, **where})
        return ok


def check_week(t: Tally, mcp: Mcp, team: dict, report, source, others: list[dict]) -> None:
    week = report.week_start
    where = {"team": team["name"], "week": str(week)}
    failed, out = mcp.call(team["boss"], "team_overview", team_id=team["id"], week=str(week))
    if not t.check("overview answered", not failed, where):
        return
    text = json.dumps(out, default=str)
    t.check("no participant id or email", not ID.search(text), where)
    info = out["report"]
    t.check("report id", info.get("report_id") == str(report.id), where)
    t.check(
        "week dates",
        info.get("week") == {"start": str(week), "end": str(week + timedelta(days=6))},
        where,
    )
    t.check("status", info.get("status") == report.status, where)
    t.check("roster", info.get("roster") == report.members_total, where)
    t.check(
        "people with enough data", info.get("with_enough_data") == report.members_included, where
    )
    # Who may read it: every other research supervisor is refused, whatever the week's state.
    for other in others:
        failed, said = mcp.call(other["boss"], "team_overview", team_id=team["id"], week=str(week))
        t.check("another supervisor is refused", failed and str(report.id) not in str(said), where)
    if report.status == "withheld":
        t.counts["withheld weeks"] += 1
        shown = ("change", "median_change", "value", "most_moved")
        numbers = [p for p, key, v in _walk(out) if key in shown]
        t.check("a withheld report carries no figure", not numbers, where)
        t.check(
            "a withheld report: small teams only or too few with data",
            report.members_total < 5 or (report.members_included or 0) < 5,
            where,
        )
        return
    t.counts["ready weeks"] += 1
    weekly = out.get("this_week_vs_previous_four") or {}
    base = {"start": str(week - timedelta(days=28)), "end": str(week - timedelta(days=1))}
    t.check("comparison dates", weekly.get("baseline") == base, where)
    shown = weekly.get("changed", []) + weekly.get("steady", [])
    held = weekly.get("withheld_metrics", [])
    listed = Counter(i["metric"] for i in shown + held)
    t.check(
        "every reportable metric once",
        set(listed) == set(REPORTABLE) and all(v == 1 for v in listed.values()),
        where,
    )
    days_of = source[team["dataset"]]
    for item in shown:
        metric, w = item["metric"], {**where, "metric": item["metric"]}
        evidence = report.evidence.get(item["evidence_id"], {})
        stats = evidence.get("stats", {})
        stored = stats.get("median_change")
        stored = None if stored is None else stored * SCALE.get(metric, 1.0)
        t.counts["figures shown"] += 1
        t.check("figure from 5 or more", item["contributors"] >= 5, w)
        t.check(
            "figure = stored evidence",
            _close(item["change"]["value"], stored, shown_tol(metric)),
            w,
        )
        t.check(
            "contributors and band = stored evidence",
            (item["contributors"], item["most_moved"])
            == (stats.get("members"), stats.get("most_moved")),
            w,
        )
        value = item["change"]["value"]
        if "direction" in item:
            t.check(
                "direction word matches the sign",
                (item["direction"] in ("higher", "later")) == (value > 0),
                w,
            )
        if metric in SCORES:
            t.counts["score figures (stored evidence only)"] += 1
        else:
            truth = expected(days_of, team["members"], metric, week)
            t.check(
                "figure = recompute from the files",
                _close(value, truth.get("median"), shown_tol(metric) + stored_tol(metric)),
                w,
            )
            t.check(
                "stored figure = recompute, to its 2 decimals",
                _close(stored, truth.get("median"), stored_tol(metric)),
                w,
            )
            t.check(
                "contributors and band = recompute",
                (item["contributors"], item["most_moved"]) == (truth["n"], _band(truth)),
                w,
            )
        check_evidence(t, mcp, team, report, item, w)
    for item in held:
        metric, w = item["metric"], {**where, "metric": item["metric"]}
        t.counts["metrics withheld"] += 1
        t.check("withheld metric under 5", item["contributors"] < 5, w)
        t.check("withheld metric shows no figure", "change" not in item, w)
        if metric not in SCORES:
            truth = expected(days_of, team["members"], metric, week)
            t.check("withheld count = recompute", item["contributors"] == truth["n"], w)
    for item in out.get("priorities", []):
        w = {**where, "metric": item["metric"], "priority": True}
        t.counts["priority findings"] += 1
        failed, ev = mcp.call(
            team["boss"],
            "team_finding_evidence",
            team_id=team["id"],
            report_id=str(report.id),
            evidence_id=item["evidence_id"],
        )
        if not t.check("priority evidence opens", not failed, w):
            continue
        t.check(
            "priority figure = its evidence's target week",
            _close(item["change"]["value"], ev["weeks"][-1]["change"]["value"]),
            w,
        )
        fixed = date.fromisoformat(ev["baseline"]["start"])
        if item["metric"] in SCORES:
            continue
        for scanned in ev["weeks"]:
            start = date.fromisoformat(scanned["week"]["start"])
            truth = expected(days_of, team["members"], item["metric"], start, fixed)
            t.check(
                "priority week = recompute against the fixed baseline",
                _close(
                    scanned["change"]["value"],
                    truth.get("median"),
                    shown_tol(item["metric"]) + stored_tol(item["metric"]),
                )
                and (scanned["contributors"], scanned["most_moved"]) == (truth["n"], _band(truth)),
                {**w, "scanned": str(start)},
            )


def check_evidence(t: Tally, mcp: Mcp, team: dict, report, item: dict, where: dict) -> None:
    failed, ev = mcp.call(
        team["boss"],
        "team_finding_evidence",
        team_id=team["id"],
        report_id=str(report.id),
        evidence_id=item["evidence_id"],
    )
    if not t.check("evidence opens", not failed, where):
        return
    text = json.dumps(ev, default=str)
    t.check("evidence: no participant id or email", not ID.search(text), where)
    t.check(
        "evidence: no per-person values or quartiles",
        not any(key in PER_PERSON for _, key, _ in _walk(ev)),
        where,
    )
    figures = [v for _, key, v in _walk(ev) if key == "change" and isinstance(v, dict)]
    contributors = (ev.get("coverage") or {}).get("contributors")
    t.check(
        "evidence = the overview's figure",
        ev.get("metric") == item["metric"]
        and contributors == item["contributors"]
        and any(_close(f.get("value"), item["change"]["value"]) for f in figures),
        where,
    )


def main() -> None:
    logging.getLogger("httpx").setLevel(logging.WARNING)
    data = vt.people()
    spec, assignment = vt._check_frozen(data)
    PRIVATE.mkdir(parents=True, exist_ok=True)
    db_path = PRIVATE / "reports.db"
    shutil.copy(vt.PRIVATE / "run.db", db_path)
    url = f"sqlite:///{db_path}"
    subprocess.run(
        ["alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        check=True,
        capture_output=True,
        env={**os.environ, "FA_DATABASE_URL": url},
    )
    from sqlalchemy import create_engine, select

    from app.db.models import Team, TeamMembership, TeamReport, User
    from app.db.session import session_scope

    engine = create_engine(url)
    source = {"lifesnaps": er.ls_source(), "pmdata": er.pm_source()}
    teams, reports = [], defaultdict(list)
    with session_scope(engine) as db:
        for name in assignment:
            team = db.scalar(select(Team).where(Team.name == f"Research {name} (real data)"))
            members = [
                u.email.split("@")[0]
                for u in db.scalars(
                    select(User)
                    .join(TeamMembership, TeamMembership.user_id == User.id)
                    .where(TeamMembership.team_id == team.id)
                )
            ]
            teams.append(
                {
                    "name": name,
                    "id": str(team.id),
                    "boss": team.supervisor_id,
                    "dataset": name.split("-")[0],
                    "members": members,
                }
            )
            reports[name] = list(
                db.scalars(
                    select(TeamReport)
                    .where(TeamReport.team_id == team.id)
                    .order_by(TeamReport.week_start)
                )
            )
            db.expunge_all()
    mcp = Mcp(engine)
    t = Tally()
    for team in teams:
        t.check(
            "roster = the frozen assignment",
            sorted(team["members"]) == sorted(assignment[team["name"]]),
            {"team": team["name"]},
        )
        others = [o for o in teams if o is not team]
        for report in reports[team["name"]]:
            check_week(t, mcp, team, report, source, others)
        weeks = [r.week_start for r in reports[team["name"]]]
        for missing in (weeks[0] - timedelta(days=7), weeks[-1] + timedelta(days=7)):
            where = {"team": team["name"], "week": str(missing)}
            failed, out = mcp.call(
                team["boss"], "team_overview", team_id=team["id"], week=str(missing)
            )
            t.check(
                "a week without a report says so, with no figure",
                not failed
                and out["report"].get("state") == "no_report"
                and not any(k == "change" for _, k, _ in _walk(out)),
                where,
            )
        # Another team's evidence id does not open through this team.
        other = others[0]
        theirs = next((r for r in reports[other["name"]] if r.evidence), None)
        if theirs is not None:
            failed, _ = mcp.call(
                team["boss"],
                "team_finding_evidence",
                team_id=team["id"],
                report_id=str(theirs.id),
                evidence_id=next(iter(theirs.evidence)),
            )
            t.check("another team's evidence is refused", failed, {"team": team["name"]})
    checks = {name: f"{t.passed[name]}/{t.total[name]}" for name in sorted(t.total)}
    out = {
        "spec_sha256": vt._hash(spec),
        "teams": {team["name"]: len(team["members"]) for team in teams},
        "team_weeks": sum(len(v) for v in reports.values()),
        "checks": checks,
        "failed": len(t.failures),
        "counts": dict(t.counts),
        "commit": subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], check=False, capture_output=True, text=True
        ).stdout.strip(),
    }
    for name, result in checks.items():
        got, total = result.split("/")
        print(("PASS " if got == total else "FAIL ") + f"{name} {result}")
    (PRIVATE / "failures.json").write_text(json.dumps(t.failures[:500], indent=1, default=str))
    path = HERE / "results" / f"mcp_reports_real_{date.today().isoformat()}.json"
    path.write_text(json.dumps(out, indent=1, default=str) + "\n")
    print("written", path, "| failures:", len(t.failures))
    sys.exit(1 if t.failures else 0)


if __name__ == "__main__":
    main()
