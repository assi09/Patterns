"""Which way most moved, in place of how many people went each way.

At the 5-person floor a figure that said "5 lower, 0 higher" told anyone who knew a member was
counted which way that member moved: the leak test of 2026-12-03 found an assistant saying so
(docs/evaluation.md). Suppressing the counts only when everyone moved together would itself say
so. Every figure now publishes a band, `most_moved`, decided by a fixed share, so the same band
comes from a team where everyone moved one way and from one where some moved the other way.
"""

import importlib.util
import math
import uuid
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, select, text

from app.analysis.team import BREADTH, MIN_MEMBERS, majority, most_means, most_moved
from app.analysis.team_calendar import LOAD_BREADTH
from app.db.models import Notification, TeamAlert, TeamMetricWeek, TeamReport, User
from app.db.session import session_scope

NOW = datetime(2026, 11, 30, 9, tzinfo=UTC)
MIGRATION = Path(__file__).parents[1] / "migrations" / "versions" / "0050_direction_band.py"


@pytest.mark.parametrize("share", [BREADTH, LOAD_BREADTH])
def test_no_band_tells_that_everyone_moved_the_same_way(share):
    """For every team size from the floor up, the band of a unanimous team is also the band of a
    team where someone moved the other way, so no one member's direction follows from it."""
    for n in range(MIN_MEMBERS, 61):
        fewest = math.ceil(share * n)
        if fewest * 2 <= n:  # "most" also needs more one way than the other
            fewest = n // 2 + 1
        assert fewest < n, n
        for way, (up, down) in (("up", (n, 0)), ("down", (0, n))):
            assert most_moved(up, down, n, share) == way
        assert most_moved(fewest, n - fewest, n, share) == "up"
        assert most_moved(n - fewest, fewest, n, share) == "down"


def test_the_band_needs_the_share_and_more_one_way_than_the_other():
    assert most_moved(3, 0, 5) == "up"  # 3 of 5 is 60%
    assert most_moved(2, 0, 5) is None  # 40% is not most, even with no one the other way
    assert most_moved(3, 3, 6, LOAD_BREADTH) is None  # half each way is no majority
    assert most_moved(0, 0, 0) is None
    assert majority({"members": 5, "most_moved": "down"}, "steps") == "most of the 5 people lower"
    assert majority({"members": 6, "most_moved": "up"}, "bedtime_hour") == (
        "most of the 6 people later"
    )
    assert majority({"members": 7, "most_moved": None}) == "7 people, no clear majority either way"


def test_most_is_said_as_a_minimum_never_as_the_share_that_moved():
    """Given a bare 0.6, an assistant said "60% of the five moved down" when all five had."""
    for share, percent in ((BREADTH, "60%"), (LOAD_BREADTH, "50%")):
        text = most_means(share)
        assert f"at least {percent}" in text and "not the share that moved" in text
        assert "may have been all of them" in text


def _migration():
    spec = importlib.util.spec_from_file_location("band_migration", MIGRATION)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_migration_uses_the_rule_the_code_uses():
    band = _migration()
    assert (band.BREADTH, band.LOAD_BREADTH) == (BREADTH, LOAD_BREADTH)
    for n in range(1, 30):
        for up in range(n + 1):
            for down in range(n - up + 1):
                for share in (BREADTH, LOAD_BREADTH):
                    assert band.most_moved(up, down, n, share) == most_moved(up, down, n, share)


def _stats(up: int, down: int, members: int) -> dict:
    return {
        "members": members,
        "median_change": -30.0,
        "members_up": up,
        "members_down": down,
        "members_unchanged": members - up - down,
    }


def test_stored_counts_become_the_band(tmp_path):
    """Weeks already stored are read back as they were, so the migration rewrites their counts:
    evidence, a scan's weekly rows, the calendar's load, the explorer's results, alert evidence,
    and every sentence that quoted a count."""
    url = f"sqlite:///{tmp_path / 'm.db'}"
    config = Config("alembic.ini")
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "0049")  # 0050 changes data only
    engine = create_engine(url)
    team_id = uuid.uuid4()
    sections = [
        {
            "metric": "sleep_minutes",
            "status": "changed",
            "text": "Time asleep fell across the team: median change -30 min (0 of 5 higher, "
            "5 lower).",
            "evidence_id": "a",
        },
        {
            "metric": "bedtime_hour",
            "status": "steady",
            "text": "Bedtime: no clear change for the team (median +5 min; 2 of 5 higher, "
            "2 lower).",
            "evidence_id": "b",
        },
    ]
    with session_scope(engine) as db:
        boss = User(email="boss@example.com", status="approved", role="supervisor")
        db.add(boss)
        db.flush()
        # The team as it stood at 0049: later migrations add columns today's model writes.
        db.execute(
            text(
                "INSERT INTO teams (id, supervisor_id, name, invite_code, created_at)"
                " VALUES (:id, :boss, 'Design', 'DESIGN01', :now)"
            ),
            {
                "id": team_id.hex,
                "boss": boss.id.hex,
                "now": NOW.replace(tzinfo=None).isoformat(" "),
            },
        )
        db.add(
            TeamReport(
                team_id=team_id,
                week_start=date(2026, 11, 23),
                status="ready",
                members_total=5,
                members_included=5,
                headline="Time asleep fell this week (5 of 5 people).",
                body={
                    "sections": sections,
                    "priorities": [{"text": "Time asleep fell: -30 min (5 of 5 people)."}],
                },
                evidence={
                    "a": {
                        "tool": "team_change",
                        "metrics": ["sleep_minutes"],
                        "stats": _stats(0, 5, 5),
                    },
                    "b": {
                        "tool": "team_change",
                        "metrics": ["bedtime_hour"],
                        "stats": _stats(2, 2, 5),
                    },
                    "s": {
                        "tool": "team_scan",
                        "metrics": ["steps"],
                        "stats": {"weeks_running": 2, "weeks": [_stats(4, 1, 5), _stats(5, 0, 5)]},
                    },
                    "c": {
                        "tool": "team_calendar_load",
                        "metrics": ["meeting_minutes"],
                        "stats": _stats(3, 2, 6) | {"median_change": 60.0},
                    },
                    "w": {"tool": "team_weekday", "metrics": ["steps"], "stats": {"members": 5}},
                },
            )
        )
        db.add(
            TeamMetricWeek(
                team_id=team_id,
                week_start=date(2026, 11, 23),
                members_total=5,
                members_with_data=5,
                results={
                    "rem_sleep_minutes": {"tool": "team_metric_change", "stats": _stats(5, 0, 5)}
                },
            )
        )
        db.add(
            TeamAlert(
                team_id=team_id,
                metric="sleep_minutes",
                direction="down",
                text="Time asleep fell across the team over the past week: median change -30 min "
                "(5 of 5 people).",
                evidence={"tool": "team_alert", "stats": _stats(0, 5, 5)},
                raised_at=NOW,
            )
        )
        db.add(
            Notification(
                user_id=boss.id,
                kind="team_alert",
                title="Design: a change",
                body="Time asleep fell across the team over the past week: median change -30 min "
                "(5 of 5 people).",
                link="/team",
                created_at=NOW,
            )
        )
    command.upgrade(config, "head")
    with session_scope(engine) as db:
        report = db.scalar(select(TeamReport))
        explorer = db.scalar(select(TeamMetricWeek))
        alert = db.scalar(select(TeamAlert))
        stored = [report.headline, report.body, report.evidence, explorer.results, alert.evidence]
        note = db.scalar(select(Notification)).body
        stored_text = repr(stored) + alert.text + note
        assert note.endswith("median change -30 min (5 people).")
        evidence = report.evidence
        assert evidence["a"]["stats"]["most_moved"] == "down"
        assert evidence["a"]["stats"]["most_share"] == BREADTH
        assert evidence["b"]["stats"]["most_moved"] is None
        assert [w["most_moved"] for w in evidence["s"]["stats"]["weeks"]] == ["up", "up"]
        # The calendar's load has its own share: 3 of 6 is half, and more one way than the other.
        assert evidence["c"]["stats"]["most_moved"] == "up"
        assert evidence["c"]["stats"]["most_share"] == LOAD_BREADTH
        assert evidence["w"]["stats"] == {"members": 5}  # a record without counts is unchanged
        assert explorer.results["rem_sleep_minutes"]["stats"]["most_moved"] == "up"
        assert alert.evidence["stats"]["most_moved"] == "down"
        texts = [s["text"] for s in report.body["sections"]]
        assert texts[0].endswith("median change -30 min (most of the 5 people lower).")
        assert texts[1].endswith("(median +5 min; 5 people, no clear majority either way).")
        assert report.headline == "Time asleep fell this week (5 people)."
        assert report.body["priorities"][0]["text"].endswith("(5 people).")
        # An alert is raised only when most moved its way, so it keeps the direction.
        assert alert.text.endswith("median change -30 min (most of the 5 people lower).")
    for key in ("members_up", "members_down", "members_unchanged", " of 5 higher", "5 of 5"):
        assert key not in stored_text, key
