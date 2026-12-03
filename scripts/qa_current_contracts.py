"""Capture current FastAPI response shapes with disposable, fully generated test fixtures.

No running service, provider, email or model is used. Raw bodies (including local fixture
credentials) stay in ignored data with private permissions. Requires backend dev dependencies.
"""

import json
import subprocess
import sys
import tempfile
import uuid
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "backend/tests")]

from app.analysis.team import week_of
from app.db.models import Team, TeamMembership, User
from app.db.session import session_scope
from app.teams import memberships, reports
from sqlalchemy import select
from test_checkin import (
    NOW,
    TODAY,
    client,
    engine,
    make_team,
    raise_now,
    send,
    signed_in,
)


def main() -> None:
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    output = ROOT / "data/qa-current-contracts" / revision[:12]
    output.mkdir(parents=True, exist_ok=True)
    output.chmod(0o700)
    with tempfile.TemporaryDirectory(prefix="patterns-contracts-") as scratch:
        # These are the same isolated migration/API fixtures as the backend regressions.
        db_engine = engine.__wrapped__(Path(scratch))
        http = client.__wrapped__(db_engine)
        ready = make_team(db_engine)
        with session_scope(db_engine) as db:
            boss = db.scalar(select(User).where(User.role == "supervisor"))
            thin = memberships.create_team(
                db, boss, "Withheld (fully generated)", None, NOW
            )
            thin_id = str(thin.id)
            people = db.scalars(select(User).where(User.role == "member")).all()
            for index in range(3):
                person = User(email=f"thin{index}@example.com", status="approved")
                db.add(person)
                db.flush()
                memberships.join(db, thin, person, NOW - timedelta(days=60))
            db.add_all(
                [
                    User(
                        email="other@example.com", status="approved", role="supervisor"
                    ),
                    User(email="pending@example.com", status="pending"),
                ]
            )
            # Explicitly exercise the former mismatch: an older consent needs renewal.
            member = db.scalar(
                select(TeamMembership).where(
                    TeamMembership.team_id == uuid.UUID(ready),
                    TeamMembership.user_id == people[0].id,
                )
            )
            member.checkin_consent_version = "checkin-v3"
        auth = {
            role: signed_in(http, db_engine, email)
            for role, email in {
                "supervisor": "boss@example.com",
                "member": "member00@example.com",
                "hr": "hr@example.com",
                "other": "other@example.com",
                "pending": "pending@example.com",
            }.items()
        }
        rows = []

        def capture(
            label, group, kind, method, path, actor=None, body=None, status=200
        ):
            response = http.request(
                method, path, headers=auth.get(actor, {}), json=body
            )
            if response.status_code != status:
                raise RuntimeError(
                    f"{label}: expected {status}, got {response.status_code}"
                )
            value = response.json() if response.content else None
            rows.append({"label": label, "group": group, "type": kind, "data": value})
            return value

        for role in auth:
            capture(
                f"account_{role}", "CONTRACT-01", "Account", "GET", "/auth/me", role
            )
        for role in ("supervisor", "other"):
            capture(
                f"teams_{role}",
                "CONTRACT-02",
                "SupervisedTeam[]",
                "GET",
                "/teams",
                role,
            )
        capture(
            "empty_team",
            "CONTRACT-02",
            "SupervisedTeam",
            "POST",
            "/teams",
            "supervisor",
            {"name": "Empty (fully generated)"},
            201,
        )
        week = week_of(TODAY - timedelta(days=7))
        with session_scope(db_engine) as db:
            for team_id in (ready, thin_id):
                reports.build_report(db, db.get(Team, uuid.UUID(team_id)), week, NOW)
        for name, team_id in (("ready", ready), ("withheld", thin_id)):
            base = f"/teams/{team_id}"
            capture(
                f"{name}_reports",
                "CONTRACT-02",
                "TeamReportSummary[]",
                "GET",
                base + "/reports",
                "supervisor",
            )
            report = capture(
                f"{name}_report",
                "CONTRACT-02",
                "TeamReport",
                "GET",
                base + f"/reports/{week.start}",
                "supervisor",
            )
            if name == "ready":
                evidence_id = next(iter(report["evidence"]))
                capture(
                    "report_evidence",
                    "CONTRACT-03",
                    "TeamFindingEvidence",
                    "GET",
                    base + f"/reports/{week.start}/evidence/{evidence_id}",
                    "supervisor",
                )
            capture(
                f"{name}_calendar",
                "CONTRACT-05",
                "TeamCalendar",
                "GET",
                base + f"/calendar?week={week.start}",
                "supervisor",
            )
            metrics = capture(
                f"{name}_metrics",
                "CONTRACT-11",
                "TeamMetrics",
                "GET",
                base + f"/metrics?week={week.start}",
                "supervisor",
            )
            if name == "ready":
                metric = next(
                    row["metric"]
                    for category in metrics["categories"]
                    for subgroup in category["subgroups"]
                    for row in subgroup["metrics"]
                    if row["state"] == "figure"
                )
                capture(
                    "metric_evidence",
                    "CONTRACT-11",
                    "TeamMetricEvidence",
                    "GET",
                    base + f"/metrics/{week.start}/{metric}",
                    "supervisor",
                )
            capture(
                f"{name}_daily",
                "CONTRACT-11",
                "DailyTeamMetrics",
                "GET",
                base + f"/daily-metrics?day={TODAY}",
                "supervisor",
            )
            capture(
                f"{name}_surveys",
                "CONTRACT-11",
                "TeamSurveys",
                "GET",
                base + f"/surveys?week={week.start}",
                "supervisor",
            )
        for role in ("supervisor", "member"):
            capture(
                f"calendar_status_{role}",
                "CONTRACT-04",
                "CalendarStatus",
                "GET",
                "/calendar/status",
                role,
            )
            capture(
                f"calendar_days_{role}",
                "CONTRACT-04",
                "CalendarDay[]",
                "GET",
                "/me/calendar",
                role,
            )
        member_rows = capture(
            "memberships_old_consent",
            "CONTRACT-06",
            "Membership[]",
            "GET",
            "/me/teams",
            "member",
        )
        membership = next(row for row in member_rows if row["teamId"] == ready)
        assert membership["checkinRuleChanged"] is True
        renewed = capture(
            "renewed_consent",
            "CONTRACT-06",
            "Membership",
            "POST",
            f"/me/teams/{ready}/checkin",
            "member",
            {"share": True, "consentVersion": membership["checkinConsentVersion"]},
        )
        assert renewed["checkinRuleChanged"] is False
        raise_now(db_engine, ready)
        waiting = capture(
            "own_waiting",
            "CONTRACT-06",
            "OwnCheckin[]",
            "GET",
            "/me/checkins",
            "member",
        )
        assert waiting
        send(db_engine, NOW + timedelta(hours=2))
        capture(
            "own_sent", "CONTRACT-06", "OwnCheckin[]", "GET", "/me/checkins", "member"
        )
        for role in ("supervisor", "hr"):
            received = capture(
                f"recipient_{role}",
                "CONTRACT-07",
                "ReceivedCheckin[]",
                "GET",
                "/checkins",
                role,
            )
            assert bool(received) == (role == "hr")
        capture(
            "link_existing_hr",
            "CONTRACT-08",
            "TeamHrResponse",
            "PUT",
            f"/teams/{ready}/hr",
            "supervisor",
            {"email": "hr@example.com"},
        )
        capture(
            "made_token",
            "CONTRACT-09",
            "MadeAccessToken",
            "POST",
            "/me/tokens",
            "supervisor",
            {"name": "Synthetic contract check"},
            201,
        )
        capture(
            "token_list",
            "CONTRACT-09",
            "AccessTokenInfo[]",
            "GET",
            "/me/tokens",
            "supervisor",
        )
        capture(
            "held_empty",
            "CONTRACT-09",
            "HarnessSubmission[]",
            "GET",
            "/me/harness",
            "supervisor",
        )
        for role, status in (
            (None, 401),
            ("pending", 403),
            ("hr", 403),
            ("other", 404),
        ):
            capture(
                f"report_denied_{role or 'signed_out'}",
                "CONTRACT-10",
                "ApiErrorBody",
                "GET",
                f"/teams/{ready}/reports",
                role,
                status=status,
            )
        capture(
            "legacy_sharing_disabled",
            "CONTRACT-11",
            "AssistantAlertSharing",
            "GET",
            f"/teams/{ready}/assistant-alert-sharing",
            "member",
        )
        capture(
            "memberships_after_renewal",
            "CONTRACT-06",
            "Membership[]",
            "GET",
            "/me/teams",
            "member",
        )
        capture(
            "who5_form",
            "CONTRACT-11",
            "Who5Form",
            "GET",
            f"/teams/{ready}/who5/mine",
            "member",
        )
        capture(
            "feedback_empty",
            "CONTRACT-11",
            "ActionFeedbackForm[]",
            "GET",
            f"/teams/{ready}/action-feedback",
            "member",
        )
        capture(
            "legacy_sharing_refused",
            "CONTRACT-10",
            "ApiErrorBody",
            "PUT",
            f"/teams/{ready}/assistant-alert-sharing",
            "member",
            {"enabled": True, "consentVersion": "supervisor-assistant-v1"},
            422,
        )
        for name, value in (
            ("contracts-input.json", rows),
            (
                "metadata.json",
                {
                    "candidate": revision,
                    "provenance": "fully_generated",
                    "transport": "FastAPI TestClient; disposable SQLite",
                    "payloads": len(rows),
                },
            ),
        ):
            path = output / name
            path.write_text(json.dumps(value, indent=2) + "\n")
            path.chmod(0o600)
        http.close()
        db_engine.dispose()
    print(
        json.dumps(
            {
                "candidate": revision,
                "payloads": len(rows),
                "groups": len({r["group"] for r in rows}),
                "provenance": "fully_generated",
            }
        )
    )


if __name__ == "__main__":
    main()
