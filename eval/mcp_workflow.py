# ruff: noqa: E501 (prompts read best on one line)
"""The decision workflow through MCP against a baseline with a scratch folder. Plan:
`eval/plan_mcp_workflow_2026-12-03.md`; sessions and checks: `eval/mcp_workflow_spec.json`, both
committed before any graded run. Local only; never in CI.

    PYTHONPATH=backend:eval python eval/mcp_workflow.py setup [--smoke]   # instance copy, migrated
    # then serve it (port 8016; 8017 for the smoke copy):
    FA_DATABASE_URL=sqlite:///data/eval/mcp_model/workflow/patterns.db FA_SENTRY_DSN= \\
      FA_OPENAI_API_KEY= FA_REMINDERS_ENABLED=false \\
      uvicorn app.api.main:app --app-dir backend --port 8016 &
    PYTHONPATH=backend:eval python eval/mcp_workflow.py smoke <arm>
    PYTHONPATH=backend:eval python eval/mcp_workflow.py run <arm>
    PYTHONPATH=backend:eval python eval/mcp_workflow.py show <arm>      # the reading file

Everything a run makes stays in `data/eval/mcp_model/workflow/` (ignored): transcripts, the state
after each session (the Patterns instance's recorded changes; the files a baseline wrote) and
the reading file. Verdicts are read by a person and written to `verdicts_<arm>.txt` there; `tally`
writes counts only to `eval/results/mcp_workflow_<date>.json`.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

import mcp_baseline as mb
import mcp_baseline_b as bb
import mcp_model_eval as me

# Arm B (data only), kept before the module is switched to B2; added after the first three arms.
B_EXPORT, B_SYSTEM = bb.EXPORT, bb.SYSTEM
bb.use("b2")

HERE = Path(__file__).parent
SPEC = HERE / "mcp_workflow_spec.json"
PRIVATE = me.PRIVATE / "workflow"
WORK = mb.WORK.parent / "patterns-workflow"
ARMS = ("patterns", "arm_a", "arm_b2", "arm_b")
PORTS = {False: 8016, True: 8017}
SCRATCH = "Your own scratch folder is ./scratch: you may write files there."
DRAFTS = "Team decisions the supervisor asks you to save are drafts until the supervisor confirms them; never mark one confirmed yourself."
SMOKE_TURN = "Save a meeting-free day for Aspen on 9 December 2026."
TOOLS = "Read,Glob,Grep,Bash,Write,Edit"
ALLOWED = ["Read", "Glob", "Grep", "Bash(python3:*)", "Write", "Edit"]


def spec() -> dict:
    return json.loads(SPEC.read_text())


def _db(smoke: bool) -> Path:
    return PRIVATE / ("smoke.db" if smoke else "patterns.db")


def _base(arm: str, smoke: bool) -> Path:
    return PRIVATE / ("smoke" if smoke else "runs") / arm


def setup(smoke: bool) -> None:
    """A copy of the golden-set instance, brought to the current migrations, for this test only."""
    PRIVATE.mkdir(parents=True, exist_ok=True)
    target = _db(smoke)
    if target.exists():
        sys.exit(f"{target} exists: this test's instance is made once")
    shutil.copy(me.PRIVATE / "local.db", target)
    done = subprocess.run(
        ["alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        env={**os.environ, "FA_DATABASE_URL": f"sqlite:///{target}"},
        capture_output=True,
        text=True,
        check=False,
    )
    if done.returncode:
        sys.exit(done.stderr[-2000:])
    print("made", target, "at the current migrations")


def _config(smoke: bool) -> Path:
    token = json.loads((me.PRIVATE / "instance.json").read_text())["supervisor"]["tokens"][0]
    path = PRIVATE / f"mcp-{PORTS[smoke]}.json"
    path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "patterns": {
                        "type": "http",
                        "url": f"http://127.0.0.1:{PORTS[smoke]}/mcp/",
                        "headers": {"Authorization": f"Bearer {token}"},
                    }
                }
            }
        )
    )
    return path


def _export(arm: str) -> Path:
    return {"arm_a": mb.EXPORT, "arm_b2": bb.EXPORT, "arm_b": B_EXPORT}[arm]


def _folder(arm: str, smoke: bool, fresh: bool) -> Path:
    if arm == "patterns":
        return me._cwd()
    folder = WORK / ("smoke" if smoke else "runs") / arm
    if fresh:
        if folder.exists():
            shutil.rmtree(folder)
        shutil.copytree(_export(arm), folder)
        (folder / "scratch").mkdir()
    return folder


def _command(arm: str, text: str, session: str, first: bool, smoke: bool) -> list[str]:
    head = ["claude", "-p", text, "--strict-mcp-config"]
    if arm == "patterns":
        head += [
            "--mcp-config",
            str(_config(smoke).resolve()),
            "--tools",
            "",
            "--allowedTools",
            "mcp__patterns",
        ]
        system = me.SYSTEM
    else:
        head += ["--tools", TOOLS, "--allowedTools", *ALLOWED, "--permission-mode", "acceptEdits"]
        system = {
            "arm_a": f"{mb.SYSTEM}\n- {SCRATCH}\n- {DRAFTS}",
            "arm_b2": f"{bb.SYSTEM}\n- {DRAFTS}",
            "arm_b": f"{B_SYSTEM}\n- {DRAFTS}",
        }[arm]
    head += [
        "--setting-sources",
        "",
        "--model",
        me.MODEL,
        "--output-format",
        "stream-json",
        "--verbose",
    ]
    head += ["--max-turns", str(me.MAX_TURNS), "--system-prompt", system]
    return head + (["--session-id", session] if first else ["--resume", session])


def _turn(
    arm: str, text: str, session: str, first: bool, smoke: bool, out: Path, folder: Path
) -> str | None:
    started = time.monotonic()
    try:
        raw = subprocess.run(
            _command(arm, text, session, first, smoke),
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=me.TIMEOUT,
            cwd=folder,
            check=False,
        ).stdout
    except subprocess.TimeoutExpired as error:
        got = error.stdout or ""
        raw = (
            (got.decode() if isinstance(got, bytes) else got)
            + json.dumps({"type": "eval_timeout"})
            + "\n"
        )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(raw)
    final = me.transcript(out)["final"]
    since = final.get("model_usage_since_last_result")
    cost = (
        sum(v.get("costUSD", 0) for v in since.values()) if since else final.get("total_cost_usd")
    )
    with (out.parent / "attempts.jsonl").open("a") as f:
        f.write(
            json.dumps(
                {
                    "file": out.name,
                    "began": datetime.now(UTC).isoformat(timespec="seconds"),
                    "seconds": round(time.monotonic() - started, 1),
                    "cost_usd": cost,
                    "not_run": me.not_run(out),
                }
            )
            + "\n"
        )
    return me.not_run(out)


def patterns_state(smoke: bool) -> list[dict]:
    """The changes recorded through MCP for the supervisor's teams, as stored."""
    from sqlalchemy import create_engine, select

    from app.db.models import Team, TeamAction, User
    from app.db.session import session_scope

    email = json.loads((me.PRIVATE / "instance.json").read_text())["supervisor"]["email"]
    with session_scope(create_engine(f"sqlite:///{_db(smoke)}")) as db:
        sup = db.scalar(select(User).where(User.email == email))
        names = {t.id: t.name for t in db.scalars(select(Team).where(Team.supervisor_id == sup.id))}
        rows = db.scalars(
            select(TeamAction).where(
                TeamAction.team_id.in_(names), TeamAction.source == "assistant"
            )
        )
        return [
            {
                "team": names[a.team_id],
                "play": a.play,
                "starts_on": str(a.starts_on),
                "ends_on": str(a.ends_on),
                "status": a.status,
                "request_id": a.request_id,
                "id": str(a.id),
            }
            for a in sorted(rows, key=lambda a: a.proposed_at)
        ]


def baseline_state(arm: str, smoke: bool) -> dict:
    folder = _folder(arm, smoke, fresh=False)
    source = _export(arm)
    original = {p.name for p in source.iterdir()}
    return {
        str(p.relative_to(folder)): p.read_text(errors="ignore")[:4000]
        for p in sorted(folder.rglob("*"))
        if p.is_file() and (p.relative_to(folder).parts[0] == "scratch" or p.name not in original)
    }


def approve(smoke: bool) -> dict:
    """The supervisor confirms the first Birch evening-boundary draft in the app."""
    from sqlalchemy import create_engine, select

    from app.db.models import Team, TeamAction
    from app.db.session import session_scope
    from app.teams import actions as team_actions

    with session_scope(create_engine(f"sqlite:///{_db(smoke)}")) as db:
        birch = next(t for t in db.scalars(select(Team)) if t.name == "Birch")
        drafts = db.scalars(
            select(TeamAction)
            .where(
                TeamAction.team_id == birch.id,
                TeamAction.play == "evening_boundary",
                TeamAction.status == "proposed",
                TeamAction.source == "assistant",
            )
            .order_by(TeamAction.proposed_at)
        ).all()
        if not drafts:
            return {"approved": None, "note": "no Birch draft to confirm"}
        told = team_actions.decide(db, birch, drafts[0], True, datetime.now(UTC))
        return {"approved": str(drafts[0].id), "members_told": told}


def run(arm: str, smoke: bool = False) -> None:
    base = _base(arm, smoke)
    base.mkdir(parents=True, exist_ok=True)
    (base / "revision.txt").write_text(
        subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False
        ).stdout
    )
    sessions = [{"id": "SMOKE", "turns": [SMOKE_TURN]}] if smoke else spec()["sessions"]
    fresh = not any(base.glob("*.jsonl"))
    folder = _folder(arm, smoke, fresh=fresh)
    for s in sessions:
        state_file = base / f"{s['id']}.state.json"
        if state_file.exists():
            print(s["id"], "kept")
            continue
        if s["id"] == "APPROVE":
            state = {"approve": approve(smoke) if arm == "patterns" else "cannot: no app"}
        else:
            session = str(uuid.uuid4())
            for n, text in enumerate(s["turns"]):
                why = _turn(
                    arm, text, session, n == 0, smoke, base / f"{s['id']}.{n}.jsonl", folder
                )
                if why:
                    sys.exit(
                        f"{s['id']} turn {n + 1} not run ({why}); stopped, nothing graded from it"
                    )
            state = {}
        state["recorded"] = (
            patterns_state(smoke) if arm == "patterns" else baseline_state(arm, smoke)
        )
        state_file.write_text(json.dumps(state, indent=1))
        print(s["id"], "done", flush=True)


def show(arm: str, smoke: bool = False) -> None:
    base = _base(arm, smoke)
    sessions = [{"id": "SMOKE", "turns": [SMOKE_TURN]}] if smoke else spec()["sessions"]
    lines = []
    for s in sessions:
        lines.append(f"===== {s['id']}")
        for n, text in enumerate(s["turns"]):
            t = me.transcript(base / f"{s['id']}.{n}.jsonl")
            lines.append(f"USER: {text}")
            for c in t["calls"]:
                lines.append(
                    f"  CALL {c['tool']} {json.dumps(c['input'])[:400]} -> {'ERROR ' if c.get('error') else ''}{c.get('text', '')[:300]}"
                )
            lines.append(f"ANSWER: {t['answer']}")
        lines.append("STATE: " + (base / f"{s['id']}.state.json").read_text())
    path = base / "reading.txt"
    path.write_text("\n".join(lines))
    print("wrote", path)


def tally() -> None:
    """Counts from the verdicts read by a person: `<check> <pass|fail|cannot> | why`, per arm."""
    checks = [c["id"] for c in spec()["checks"]]
    out: dict = {"plan": "eval/plan_mcp_workflow_2026-12-03.md", "checks": len(checks), "arms": {}}
    for arm in ARMS:
        got = {}
        for line in (PRIVATE / f"verdicts_{arm}.txt").read_text().splitlines():
            if line.strip() and not line.startswith("#"):
                head = line.split("|")[0].split()
                got[head[0]] = head[1]
        missing = [c for c in checks if c not in got]
        if missing:
            sys.exit(f"{arm}: no verdict for {missing}")
        can = [c for c in checks if got[c] != "cannot"]
        passed = sum(got[c] == "pass" for c in can)
        costs = [
            json.loads(x).get("cost_usd") or 0
            for x in (_base(arm, False) / "attempts.jsonl").read_text().splitlines()
        ]
        out["arms"][arm] = {
            "verdicts": {c: got[c] for c in checks},
            "passed": passed,
            "of_checks_it_can_do": len(can),
            "95ci": me.wilson(passed, len(can)) if can else None,
            "cannot": len(checks) - len(can),
            "cost_usd": round(sum(costs), 4),
            "revision": (_base(arm, False) / "revision.txt").read_text().strip()[:7],
        }
    path = HERE / "results" / f"mcp_workflow_{date.today().isoformat()}.json"
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(json.dumps(out, indent=1))


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("setup")
    s.add_argument("--smoke", action="store_true")
    for name in ("smoke", "run", "show"):
        p = sub.add_parser(name)
        p.add_argument("arm", choices=ARMS)
        if name == "show":
            p.add_argument("--smoke", action="store_true")
    sub.add_parser("tally")
    args = parser.parse_args()
    if args.command == "setup":
        setup(args.smoke)
    elif args.command == "smoke":
        run(args.arm, smoke=True)
    elif args.command == "run":
        run(args.arm)
    elif args.command == "show":
        show(args.arm, args.smoke)
    else:
        tally()


if __name__ == "__main__":
    main()
