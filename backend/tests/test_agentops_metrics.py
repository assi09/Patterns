# ruff: noqa: F811 (the fixtures imported from test_checkin)
"""The team agent's operations in /metrics (docs/monitoring.md): Monday briefings and their cost
per successful one, MCP calls refused or failed, and what waits for approval. Made-up people."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from prometheus_client import CollectorRegistry, generate_latest
from prometheus_client.registry import Collector
from sqlalchemy import select
from test_checkin import (
    engine,  # noqa: F401
    make_team,  # noqa: F401
)
from test_mcp import build, call, user_id
from test_team_monitoring import make_report, value
from test_team_monitoring import make_team as team_with_data

from app.agent.trace import team_trace
from app.api import prometheus
from app.db.chat import add_trace
from app.db.models import HarnessCall, HarnessSubmission, TeamChatMessage
from app.db.session import session_scope
from app.harness import tools

NOW = datetime(2026, 11, 30, 9, tzinfo=UTC)


def exposition(engine, now=NOW) -> str:
    class Families(Collector):
        def collect(self):
            with session_scope(engine) as db:
                yield from prometheus._agentops(db, now)

    registry = CollectorRegistry()
    registry.register(Families())
    return generate_latest(registry).decode()


def labelled(text: str, name: str, **labels) -> float:
    inner = ",".join(f'{key}="{val}"' for key, val in sorted(labels.items()))  # as exposed
    (line,) = [line for line in text.splitlines() if line.startswith(f"{name}{{{inner}}} ")]
    return float(line.split()[1])


def briefing_trace(engine, team_id: str, stop: str, cost: float, seconds: float, at, steps=()):
    with session_scope(engine) as db:
        message = TeamChatMessage(
            team_id=uuid.UUID(team_id), role="agent", text="made up", evidence=[], created_at=at
        )
        db.add(message)
        db.flush()
        row = add_trace(
            db, team_trace(stop, list(steps), cost, seconds), team_message_id=message.id
        )
        row.created_at = at


def test_briefings_by_result_and_their_cost_per_successful_briefing(engine):
    team = make_team(engine)
    day = NOW - timedelta(days=1)
    briefing_trace(engine, team, "selected", 0.002, 1.0, day)
    briefing_trace(engine, team, "ranked", 0.0, 0.2, day)
    briefing_trace(engine, team, "ranked_fallback", 0.001, 3.0, day, [{"error": "LLMError"}])
    # Made, but an event match failed: not a success, and its cost still counts.
    briefing_trace(engine, team, "selected", 0.002, 1.5, day, [{"error": "LLMError"}])
    briefing_trace(engine, team, "selected", 0.5, 9.0, NOW - timedelta(days=29))  # too old
    briefing_trace(engine, team, "answered", 0.5, 9.0, day)  # not a briefing
    text = exposition(engine)
    assert labelled(text, "patterns_team_briefings", result="model_chose") == 2
    assert labelled(text, "patterns_team_briefings", result="code_only") == 1
    assert labelled(text, "patterns_team_briefings", result="fell_back") == 1
    assert value(text, "patterns_team_briefings_successful") == 2
    assert value(text, "patterns_team_briefing_cost_usd") == pytest.approx(0.005)
    assert value(text, "patterns_team_briefing_cost_per_success_usd") == pytest.approx(0.0025)
    assert value(text, "patterns_team_briefing_seconds_p95") == pytest.approx(3.0)


def test_with_no_successful_briefing_there_is_no_cost_per_success(engine):
    team = make_team(engine)
    assert "patterns_team_briefing_seconds_p95" not in exposition(engine)
    briefing_trace(engine, team, "ranked_fallback", 0.001, 3.0, NOW - timedelta(days=1))
    text = exposition(engine)
    assert value(text, "patterns_team_briefings_successful") == 0
    assert "patterns_team_briefing_cost_per_success_usd" not in text  # not a misleading zero


def test_a_real_briefing_is_counted(tmp_path):
    """The Monday job's own path (`brief`), not rows made to look like it."""
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    url = f"sqlite:///{tmp_path / 'real.db'}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    db_engine = create_engine(url)
    team_with_data(db_engine, "Eight", 8)
    assert make_report(db_engine, team_with_data(db_engine, "Nine", 9), briefed=True) == "ready"
    text = exposition(db_engine, datetime.now(UTC))
    made = sum(
        labelled(text, "patterns_team_briefings", result=result)
        for result in ("model_chose", "code_only", "fell_back")
    )
    assert made == 1


def test_mcp_calls_are_counted_by_tool_and_whether_refused_or_failed(engine, monkeypatch):
    make_team(engine)
    server = build(engine)
    boss = user_id(engine, "boss@example.com")
    assert not call(server, boss, "who_am_i")[0]
    failed, said = call(server, boss, "team_overview", team_id=str(uuid.uuid4()))
    assert failed  # another team's (or no team's) id: refused, with its reason

    def broken(db, user):
        raise RuntimeError("made-up crash")

    monkeypatch.setattr(tools, "who_am_i", broken)
    assert call(server, boss, "who_am_i")[0]
    with session_scope(engine) as db:  # recorded before refusals were told apart
        db.add(HarnessCall(user_id=boss, tool="team_overview", ok=False, at=NOW))
    text = exposition(engine)
    assert labelled(text, "patterns_mcp_calls_total", tool="who_am_i", result="ok") == 1
    assert labelled(text, "patterns_mcp_calls_total", tool="who_am_i", result="failed") == 1
    assert labelled(text, "patterns_mcp_calls_total", tool="team_overview", result="refused") == 1
    assert labelled(text, "patterns_mcp_calls_total", tool="team_overview", result="unknown") == 1
    with session_scope(engine) as db:
        assert db.scalar(select(HarnessCall).where(HarnessCall.refused.is_(True))).ok is False


def test_held_submissions_by_status_and_how_long_the_oldest_waited(engine):
    team = make_team(engine)
    boss = user_id(engine, "boss@example.com")
    assert value(exposition(engine), "patterns_held_submission_oldest_seconds") == 0
    with session_scope(engine) as db:
        for status, age in [
            ("pending", timedelta(hours=2)),
            ("pending", timedelta(days=8)),
            ("approved", timedelta(days=9)),
            ("declined", timedelta(days=1)),
        ]:
            db.add(
                HarnessSubmission(
                    user_id=boss,
                    team_id=uuid.UUID(team),
                    kind="team_event",
                    payload={"title": "Release day", "starts_on": "2026-12-01"},
                    status=status,
                    created_at=NOW - age,
                )
            )
    text = exposition(engine)
    assert labelled(text, "patterns_held_submissions", kind="team_event", status="pending") == 2
    assert labelled(text, "patterns_held_submissions", kind="team_event", status="approved") == 1
    assert labelled(text, "patterns_held_submissions", kind="team_event", status="declined") == 1
    assert labelled(text, "patterns_held_submissions", kind="calendar_days", status="pending") == 0
    assert value(text, "patterns_held_submissions_stale") == 1
    assert value(text, "patterns_held_submission_oldest_seconds") == 8 * 86400


def test_the_new_numbers_reach_the_metrics_endpoint(engine, monkeypatch):
    from fastapi.testclient import TestClient
    from pydantic import SecretStr

    from app.api.main import create_app
    from app.config import settings

    team = make_team(engine)
    briefing_trace(engine, team, "selected", 0.002, 1.0, datetime.now(UTC))
    monkeypatch.setattr(settings, "metrics_token", SecretStr("made-up-token"))
    app = create_app()
    prometheus._collector.sessions = lambda: session_scope(engine)
    prometheus._collector._last = None
    text = TestClient(app).get("/metrics", headers={"Authorization": "Bearer made-up-token"}).text
    for name in (
        "patterns_team_briefings",
        "patterns_team_briefings_successful",
        "patterns_team_briefing_cost_usd",
        "patterns_team_briefing_cost_per_success_usd",
        "patterns_team_briefing_seconds_p95",
        "patterns_held_submissions",
        "patterns_held_submissions_stale",
        "patterns_held_submission_oldest_seconds",
    ):
        assert f"# TYPE {name} gauge" in text
    assert "# TYPE patterns_mcp_calls_total counter" in text
