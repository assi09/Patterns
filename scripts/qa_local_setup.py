# ruff: noqa: SIM117 (the client session opens inside its transport)
"""Create synthetic fixtures through the isolated README installation.

Run from the repo root with its fresh .venv. Refuses any target except the named local Docker
project and loopback API/database. Session tokens and captured payloads stay in git-ignored data.
"""

import argparse
import asyncio
import json
import shutil
import subprocess
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx2
from app.auth import accounts
from app.db.daily import save_daily
from app.db.models import Team, User
from app.db.session import session_scope
from app.synthetic import Step, generate
from app.teams import checkin
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client
from sqlalchemy import create_engine, select

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data" / "qa-2026-11-28"
URL = "http://localhost:8000"
PROJECT = "patterns-qa-20261128"
CANDIDATE = "4eea6c0d2952806ac6815be98b60784476953c07"
# Public synthetic fixture password, valid only in this disposable loopback installation.
PASSWORD = "QA-local-fixture-2026-only!"
DOCKER = shutil.which("docker") or str(Path.home() / ".docker/bin/docker")
COMPOSE = [DOCKER, "compose", "-p", PROJECT, "--profile", "app"]
DB = "postgresql+psycopg://fitbit_agent:local-dev-only@127.0.0.1:5433/fitbit_agent"


def private_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.parent.chmod(0o700)
    path.write_text(json.dumps(value, indent=2) + "\n")
    path.chmod(0o600)


def preflight():
    """Verify isolation before any account, team or health fixture is written."""
    changed = subprocess.check_output(
        [
            "git",
            "diff",
            "--name-only",
            CANDIDATE,
            "--",
            "backend/app",
            "backend/migrations",
            "mobile/src/api/types.ts",
        ],
        cwd=ROOT,
        text=True,
    ).strip()
    if changed:
        raise SystemExit(
            "Application differs from the recorded baseline; select a new candidate"
        )
    inspected = {}
    for service, port, container_port in (
        ("api", "8000", "8000/tcp"),
        ("db", "5433", "5432/tcp"),
    ):
        container = subprocess.check_output(
            [*COMPOSE, "ps", "-q", service], cwd=ROOT, text=True
        ).strip()
        if not container or "\n" in container:
            raise SystemExit(
                "Start exactly one API and database in the isolated QA project"
            )
        info = json.loads(
            subprocess.check_output([DOCKER, "inspect", container], text=True)
        )[0]
        if info["Config"]["Labels"].get("com.docker.compose.project") != PROJECT:
            raise SystemExit("Unexpected Docker project")
        binding = info["NetworkSettings"]["Ports"].get(container_port)
        if binding != [{"HostIp": "127.0.0.1", "HostPort": port}]:
            raise SystemExit("QA services must use their dedicated loopback ports")
        inspected[service] = info
    env = dict(
        item.split("=", 1) for item in inspected["api"]["Config"]["Env"] if "=" in item
    )
    expected_db = (
        "postgresql+psycopg://fitbit_agent:local-dev-only@db:5432/fitbit_agent"
    )
    if env.get("FA_DATABASE_URL") != expected_db:
        raise SystemExit("The QA API must use the disposable Compose database")
    if any(
        env.get(key)
        for key in (
            "FA_OPENAI_API_KEY",
            "FA_TYPESAFE_API_KEY",
            "FA_EMAIL_API_KEY",
            "FA_GOOGLE_CLIENT_SECRET",
            "FA_SENTRY_DSN",
            "FA_FDC_API_KEY",
        )
    ):
        raise SystemExit("Remove external-provider credentials from the QA container")
    if env.get("FA_EMAIL_BACKEND", "outbox") != "outbox" or env.get(
        "FA_GOOGLE_WRITES_ENABLED", "false"
    ).lower() not in ("false", "0"):
        raise SystemExit("Use an email outbox and disable Google writes")
    engine = create_engine(DB)
    try:
        with session_scope(engine) as db:
            if any(
                not synthetic_email(email) for email in db.scalars(select(User.email))
            ):
                raise SystemExit(
                    "The database contains accounts outside this synthetic fixture"
                )
    finally:
        engine.dispose()


def synthetic_email(email: str) -> bool:
    return email.endswith("@example.com") and email.startswith(("qa-", "demo-qa-"))


def cli(*args: str) -> None:
    subprocess.run(
        [*COMPOSE, "exec", "-T", "api", "python", "-m", *args],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )


async def send_event(token: str, team_id: str) -> None:
    async with (
        httpx2.AsyncClient(
            headers={"Authorization": f"Bearer {token}"}, timeout=30
        ) as http,
        streamable_http_client(f"{URL}/mcp/", http_client=http) as streams,
    ):
        async with ClientSession(streams[0], streams[1]) as session:
            await session.initialize()
            result = await session.call_tool(
                "send_team_event",
                {
                    "team_id": team_id,
                    "event": {
                        "title": "Release day",
                        "starts_on": datetime.now(UTC).date().isoformat(),
                    },
                },
            )
            if result.is_error:
                raise RuntimeError(
                    "Synthetic MCP event was refused; inspect private captures"
                )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="check isolation without seeding"
    )
    args = parser.parse_args()
    preflight()
    if args.check:
        print("Synthetic QA isolation checks passed; no fixtures written.")
        return
    if (FOLDER / "instance.json").exists():
        raise SystemExit("QA instance already exists; reuse it rather than reseeding")
    state = {
        "candidate": CANDIDATE,
        "accounts": {},
        "teams": {},
    }
    captures = []
    http = httpx2.Client(base_url=URL, timeout=60)

    def request(label, group, kind, method, path, actor=None, body=None, expected=200):
        headers = (
            {"Authorization": f"Bearer {state['accounts'][actor]['token']}"}
            if actor
            else {}
        )
        response = http.request(method, path, json=body, headers=headers)
        if response.status_code != expected:
            raise RuntimeError(
                f"{label}: expected {expected}, got {response.status_code}"
            )
        value = response.json() if response.content else None
        if kind:
            captures.append(
                {
                    "label": label,
                    "group": group,
                    "type": kind,
                    "status": expected,
                    "data": value,
                }
            )
            private_json(FOLDER / "contracts-input.json", captures)
        return value

    for actor, role in (
        ("supervisor", "supervisor"),
        ("other", "supervisor"),
        ("hr", "hr"),
        ("pending", None),
    ):
        email = (
            "qa-supervisor@example.com"
            if actor == "supervisor"
            else f"qa-{actor}@example.com"
        )
        signup = http.post("/auth/signup", json={"email": email, "password": PASSWORD})
        if signup.status_code not in (201, 409):
            raise RuntimeError(f"Synthetic signup failed: {signup.status_code}")
        login = http.post("/auth/login", json={"email": email, "password": PASSWORD})
        login.raise_for_status()
        state["accounts"][actor] = {"email": email, "token": login.json()["token"]}
        request(f"{actor}_pending", "CONTRACT-01", "Account", "GET", "/auth/me", actor)
        request(
            f"{actor}_pending_denied",
            "CONTRACT-10",
            "ApiErrorBody",
            "GET",
            "/teams",
            actor,
            expected=403,
        )
        if role:
            cli("app.auth", "approve", email)
            cli("app.auth", "set-role", email, role)
            request(
                f"{actor}_approved", "CONTRACT-01", "Account", "GET", "/auth/me", actor
            )

    specs = (
        ("ready", "supervisor", 8),
        ("withheld", "supervisor", 3),
        ("other", "other", 8),
    )
    for name, owner, count in specs:
        title = f"QA {name} (synthetic)"
        teams = request(
            f"teams_before_{name}",
            "CONTRACT-02",
            "SupervisedTeam[]",
            "GET",
            "/teams",
            owner,
        )
        if not any(team["name"] == title for team in teams):
            cli(
                "app.teams",
                "demo-team",
                "--supervisor",
                state["accounts"][owner]["email"],
                "--name",
                title,
                "--count",
                str(count),
                "--prefix",
                f"demo-qa-{name}",
                "--lasting",
            )
        teams = request(
            f"teams_after_{name}",
            "CONTRACT-02",
            "SupervisedTeam[]",
            "GET",
            "/teams",
            owner,
        )
        state["teams"][name] = next(
            team["id"] for team in teams if team["name"] == title
        )
    request(
        "empty_team",
        "CONTRACT-02",
        "SupervisedTeam",
        "POST",
        "/teams",
        "supervisor",
        {"name": "QA empty (synthetic)"},
        201,
    )
    ready = state["teams"]["ready"]
    request(
        "link_hr",
        "CONTRACT-08",
        "TeamHrResponse",
        "PUT",
        f"/teams/{ready}/hr",
        "supervisor",
        {"email": state["accounts"]["hr"]["email"]},
    )
    cli("app.teams", "weekly", "--no-email")
    for name in ("ready", "withheld"):
        team_id = state["teams"][name]
        reports = request(
            f"{name}_reports",
            "CONTRACT-02",
            "TeamReportSummary[]",
            "GET",
            f"/teams/{team_id}/reports",
            "supervisor",
        )
        week = reports[0]["week"]["start"]
        state["week"] = week
        report = request(
            f"{name}_report",
            "CONTRACT-02",
            "TeamReport",
            "GET",
            f"/teams/{team_id}/reports/{week}",
            "supervisor",
        )
        request(
            f"{name}_calendar",
            "CONTRACT-05",
            "TeamCalendar",
            "GET",
            f"/teams/{team_id}/calendar",
            "supervisor",
        )
        metrics = request(
            f"{name}_metrics",
            "CONTRACT-11",
            "TeamMetrics",
            "GET",
            f"/teams/{team_id}/metrics",
            "supervisor",
        )
        if name == "ready":
            state["report_week"] = week
            evidence_id = next(iter(report["evidence"]))
            state["evidence_id"] = evidence_id
            request(
                "report_evidence",
                "CONTRACT-03",
                "TeamFindingEvidence",
                "GET",
                f"/teams/{team_id}/reports/{week}/evidence/{evidence_id}",
                "supervisor",
            )
            metric = next(
                row["metric"]
                for category in metrics["categories"]
                for subgroup in category["subgroups"]
                for row in subgroup["metrics"]
                if row["state"] == "figure"
            )
            request(
                "metric_evidence",
                "CONTRACT-11",
                "TeamMetricEvidence",
                "GET",
                f"/teams/{team_id}/metrics/{week}/{metric}",
                "supervisor",
            )
    request(
        "calendar_unconnected",
        "CONTRACT-04",
        "CalendarStatus",
        "GET",
        "/calendar/status",
        "supervisor",
    )
    request(
        "calendar_empty",
        "CONTRACT-04",
        "CalendarDay[]",
        "GET",
        "/me/calendar",
        "supervisor",
    )
    request(
        "hr_denied_report",
        "CONTRACT-10",
        "ApiErrorBody",
        "GET",
        f"/teams/{ready}/reports",
        "hr",
        expected=403,
    )
    request(
        "other_denied_report",
        "CONTRACT-10",
        "ApiErrorBody",
        "GET",
        f"/teams/{ready}/reports",
        "other",
        expected=404,
    )
    request("signed_out", "CONTRACT-10", "ApiErrorBody", "GET", "/teams", expected=401)

    engine = create_engine(DB)
    now = datetime.now(UTC)
    member_email = "demo-qa-ready-1@example.com"
    with session_scope(engine) as db:
        unexpected = [
            u.email for u in db.scalars(select(User)) if not synthetic_email(u.email)
        ]
        if unexpected:
            raise RuntimeError("The QA database contains accounts outside this fixture")
        person = db.scalar(select(User).where(User.email == member_email))
        accounts.set_password(db, person, PASSWORD)
        start = now.date() - timedelta(days=89)
        effects = (
            Step("sleep_minutes", now.date() - timedelta(days=6), -180),
            Step("hrv_ms", now.date() - timedelta(days=6), -30),
        )
        save_daily(
            db, person.id, "google_health", generate(start, 90, effects, seed=7).frame
        )
    login = http.post("/auth/login", json={"email": member_email, "password": PASSWORD})
    login.raise_for_status()
    state["accounts"]["member"] = {
        "email": member_email,
        "token": login.json()["token"],
    }
    request(
        "calendar_member_nonempty",
        "CONTRACT-04",
        "CalendarDay[]",
        "GET",
        "/me/calendar",
        "member",
    )
    membership = request(
        "memberships", "CONTRACT-06", "Membership[]", "GET", "/me/teams", "member"
    )[0]
    request(
        "consent",
        "CONTRACT-06",
        "Membership",
        "POST",
        f"/me/teams/{ready}/checkin",
        "member",
        {"share": True, "consentVersion": membership["checkinConsentVersion"]},
    )
    with session_scope(engine) as db:
        assert checkin.raise_for_team(db, db.get(Team, uuid.UUID(ready)), now) == 1
    waiting = request(
        "own_waiting", "CONTRACT-06", "OwnCheckin[]", "GET", "/me/checkins", "member"
    )
    alert_id = waiting[0]["id"]
    request(
        "send_now",
        "CONTRACT-06",
        "OwnCheckin",
        "POST",
        f"/me/checkins/{alert_id}/send",
        "member",
    )
    request(
        "recipient_supervisor",
        "CONTRACT-07",
        "ReceivedCheckin[]",
        "GET",
        "/checkins",
        "supervisor",
    )
    request(
        "recipient_hr", "CONTRACT-07", "ReceivedCheckin[]", "GET", "/checkins", "hr"
    )
    token = request(
        "made_token",
        "CONTRACT-09",
        "MadeAccessToken",
        "POST",
        "/me/tokens",
        "supervisor",
        {"name": "Synthetic QA client"},
        201,
    )
    state["mcp_token"] = token["token"]
    asyncio.run(send_event(state["mcp_token"], ready))
    held = request(
        "held", "CONTRACT-09", "HarnessSubmission[]", "GET", "/me/harness", "supervisor"
    )
    assert held and held[0]["status"] == "pending"
    request(
        "approve_held",
        "CONTRACT-09",
        "HarnessSubmission",
        "POST",
        f"/me/harness/{held[0]['id']}/approve",
        "supervisor",
    )
    private_json(FOLDER / "instance.json", state)
    http.close()
    engine.dispose()
    print(
        f"Synthetic instance created; {len(captures)} real HTTP responses captured; credentials withheld."
    )


if __name__ == "__main__":
    main()
