"""A local Patterns instance for the end-to-end model run (eval/mcp_model_eval.py). Local only.

Run from the repository root after `eval/varied_teams.py run`:

    PYTHONPATH=backend:eval python eval/mcp_model_instance.py

It copies the varied-team run database to data/eval/mcp_model/local.db (never committed), brings it
to the current migrations, and adds:
- a made-up supervisor (supervisor@example.org) given the three rubric-development research teams
  and the four too small to report, under neutral names. Their reports are the ones the
  varied-team run stored; nothing is recomputed. The four reserved teams keep their own research
  supervisors: this supervisor cannot read them, and no question is about them;
- two labelled synthetic teams for the same supervisor, made by the demo-team code: one with
  made-up calendar days, one with an approved team change, each with the last full week's report,
  for the questions about meetings and history (real research data has neither);
- a second made-up supervisor with a synthetic team of their own, for the authorization questions;
- an MCP token for the supervisor per worker of the run.

The token, team ids and names are written to data/eval/mcp_model/instance.json (git-ignored).
"""

import json
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

RUN_DB = Path("data/eval/varied_teams/run.db")
OUT = Path(os.environ.get("FA_MCP_MODEL_INSTANCE", "data/eval/mcp_model"))
# Neutral names, so a question names a team as a supervisor would, not by its dataset or size.
NAMES = {
    "lifesnaps-11": "Cedar",
    "lifesnaps-9": "Birch",
    "lifesnaps-5": "Aspen",
    "lifesnaps-3": "Fern",
    "lifesnaps-4": "Moss",
    "pmdata-1": "Reed",
    "pmdata-4": "Sage",
}
WORKERS = 5  # an account holds at most 5 tokens
SYNTHETIC = {"demo_calendar": "Harbor (synthetic)", "demo_change": "Summit (synthetic)"}


def main() -> None:
    if not RUN_DB.exists():
        sys.exit("run eval/varied_teams.py first: its database is the source of the research teams")
    spec = json.loads(Path("eval/varied_teams_spec.json").read_text())
    if set(NAMES) != set(spec["cases"]["rubric_development"]) | {
        "lifesnaps-3",
        "lifesnaps-4",
        "pmdata-1",
        "pmdata-4",
    }:
        sys.exit("a reserved team would be read: check NAMES against the frozen split")
    OUT.mkdir(parents=True, exist_ok=True)
    db_path = OUT / "local.db"
    shutil.copy(RUN_DB, db_path)
    url = f"sqlite:///{db_path}"
    subprocess.run(
        ["alembic", "-c", "backend/alembic.ini", "upgrade", "head"],
        check=True,
        capture_output=True,
        env={**os.environ, "FA_DATABASE_URL": url},
    )
    import varied_teams
    from sqlalchemy import create_engine, event, select
    from sqlalchemy.orm import Session

    from app.db.models import Team, TeamAction, User
    from app.harness import tokens
    from app.teams import demo, reports
    from app.teams.briefing import brief

    engine = create_engine(url)
    event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    now = datetime.now(UTC)
    today = now.date()
    last = reports.last_full_week(today)
    out: dict = {"url": url, "made": now.isoformat(), "last_full_week": last.start.isoformat()}
    with Session(engine) as db:
        boss = User(email="supervisor@example.org", status="approved", role="supervisor")
        other = User(email="other-supervisor@example.org", status="approved", role="supervisor")
        db.add_all([boss, other])
        db.flush()
        teams = {}
        for key, name in NAMES.items():
            team = db.scalar(select(Team).where(Team.name == f"Research {key} (real data)"))
            team.supervisor_id = boss.id
            team.name = name
            teams[key] = {"id": str(team.id), "name": name, "source": "real"}

        def made(supervisor, name, count, prefix):
            team, _ = demo.create_demo_team(db, supervisor, name, count, prefix, True, today, now)
            return team

        calendar = made(boss, SYNTHETIC["demo_calendar"], 8, "demo-calendar")
        changed = made(boss, SYNTHETIC["demo_change"], 8, "demo-change")
        theirs = made(other, "Another supervisor's team (synthetic)", 6, "demo-other")
        began = last.start - timedelta(days=14)
        db.add(
            TeamAction(
                team_id=changed.id,
                kind="challenge",
                title="Evening boundary",
                body="No team meetings or messages after 6 pm on working days.",
                metric="sleep_minutes",
                starts_on=began,
                ends_on=last.end,
                status="approved",
                source="supervisor",
                play="evening_boundary",
                proposed_at=now - timedelta(days=16),
                decided_at=now - timedelta(days=16),
            )
        )
        db.flush()
        for team in (calendar, changed, theirs):
            report = reports.build_report(db, team, last, now)
            brief(varied_teams.Stub(), db, team, report, last.end + timedelta(days=1), now, 0.0)
        for key, team in (("demo_calendar", calendar), ("demo_change", changed)):
            teams[key] = {"id": str(team.id), "name": team.name, "source": "synthetic"}
        # One token per worker: the server allows 60 calls a minute per token, as in production.
        made_tokens = [
            tokens.make(db, boss, f"end-to-end model run {i}", now)[1] for i in range(WORKERS)
        ]
        db.commit()
        out |= {
            "teams": teams,
            "other_supervisors_team": str(theirs.id),
            "supervisor": {"email": boss.email, "tokens": made_tokens},
        }
    (OUT / "instance.json").write_text(json.dumps(out, indent=1) + "\n")
    print("local instance:", db_path, "| teams:", ", ".join(t["name"] for t in teams.values()))


if __name__ == "__main__":
    main()
