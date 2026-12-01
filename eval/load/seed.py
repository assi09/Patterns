"""Seeds a disposable database for the load test (eval/load/targets_2026-12-01.md). Made-up people
only; never a real database.

From the repository root, on a fresh database at migration head:

    PYTHONPATH=backend python eval/load/seed.py <database url> <secrets file>

- Team A: supervisor A, HR contact A, 8 made-up members with 120 days of history and calendar
  days, every one sharing levels and agreeing to check-in alerts.
- Team B: supervisor A again, 3 members: under the floor of 5, so its figures are withheld.
- Team C: supervisor C, HR contact C, 6 members: the other supervisor, for isolation probes.

The made-up accounts' password comes from LOAD_PASSWORD and is never written down. The secrets
file (owner-only, kept out of git, in the scratch folder) holds the supervisors' MCP tokens for
this disposable database, the teams' ids and every member's email, so the runner can check
that no response names another team's people. Then make the reports with
`python -m app.teams weekly --no-email` on the same database.

    PYTHONPATH=backend python eval/load/seed.py tokens <database url> <secrets file> <n>

adds n MCP tokens per supervisor (at most 4: a person holds 5), for runs that give each simulated
user its own (LOAD_OWN_TOKENS).
"""

import json
import os
import sys
from datetime import UTC, datetime, timedelta
from pathlib import Path

from app.auth.passwords import hash_password
from app.db.models import TeamMembership, User
from app.harness import tokens
from app.teams import checkin, memberships
from app.teams.demo import add_demo_members
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

DOMAIN = "example.com"


def write_private(out: Path, result: dict) -> None:
    """Owner-only from the start: the file holds this disposable database's MCP tokens."""
    fd = os.open(out, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(result, f, indent=1)


def main(url: str, out: Path) -> None:
    if "load" not in url:
        raise SystemExit("Refusing: the database name must contain 'load' (a disposable one).")
    engine = create_engine(url)
    now = datetime.now(UTC)
    today = now.date()
    hashed = hash_password(os.environ["LOAD_PASSWORD"])
    result: dict = {"teams": {}, "tokens": {}, "members": {}}
    with Session(engine) as db:

        def account(email: str, role: str) -> User:
            user = User(email=email, password_hash=hashed, status="approved", role=role)
            db.add(user)
            db.flush()
            return user

        boss_a = account(f"load-boss-a@{DOMAIN}", "supervisor")
        boss_c = account(f"load-boss-c@{DOMAIN}", "supervisor")
        hr_a = account(f"load-hr-a@{DOMAIN}", "hr")
        hr_c = account(f"load-hr-c@{DOMAIN}", "hr")
        for key, boss, hr, size, prefix in (
            ("A", boss_a, hr_a, 8, "load-a"),
            ("B", boss_a, None, 3, "load-b"),
            ("C", boss_c, hr_c, 6, "load-c"),
        ):
            team = memberships.create_team(
                db, boss, f"Load {key} (synthetic)", None, now - timedelta(days=30)
            )
            if hr is not None:
                team.hr_id = hr.id
            add_demo_members(db, team, size, size, today, now, prefix=prefix)
            members = db.scalars(
                select(TeamMembership).where(TeamMembership.team_id == team.id)
            ).all()
            for membership in members:
                person = db.get(User, membership.user_id)
                person.password_hash = hashed  # members sign in for the check-in bursts
                checkin.set_consent(db, membership, team, True, now - timedelta(days=20))
            result["teams"][key] = str(team.id)
            result["members"][key] = sorted(db.get(User, m.user_id).email for m in members)
            result["members"][f"{key}_ids"] = sorted(str(m.user_id) for m in members)
        for key, boss in (("A", boss_a), ("C", boss_c)):
            result["tokens"][key] = tokens.make(db, boss, "load test", now)[1]
        result["accounts"] = {
            "boss_a": boss_a.email,
            "boss_c": boss_c.email,
            "hr_a": hr_a.email,
            "hr_c": hr_c.email,
        }
        db.commit()
    write_private(out, result)
    print(
        "seeded:",
        {k: len(v) for k, v in result["members"].items() if not k.endswith("_ids")},
        "teams",
        list(result["teams"]),
    )


def more_tokens(url: str, out: Path, each: int) -> None:
    """`each` more MCP tokens per supervisor, one per simulated user: the limit of 60 calls a minute
    is per token, and five users sharing one met it in LOAD-03's first two runs."""
    result = json.loads(out.read_text())
    now = datetime.now(UTC)
    with Session(create_engine(url)) as db:
        for key, account in (("A", "boss_a"), ("C", "boss_c")):
            boss = db.scalar(select(User).where(User.email == result["accounts"][account]))
            result["tokens"][f"{key}_each"] = [
                tokens.make(db, boss, f"load test user {i}", now)[1] for i in range(each)
            ]
        db.commit()
    write_private(out, result)
    print(f"{each} more tokens per supervisor")


if __name__ == "__main__":
    if sys.argv[1] == "tokens":
        more_tokens(sys.argv[2], Path(sys.argv[3]), int(sys.argv[4]))
    else:
        main(sys.argv[1], Path(sys.argv[2]))
