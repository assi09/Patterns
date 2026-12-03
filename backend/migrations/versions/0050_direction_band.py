"""Replace stored counts of people higher and lower with which way most of them moved.

Every team figure now publishes `most_moved` ("up", "down" or none) in place of the counts
(app.analysis.team.most_moved): "5 lower, 0 higher" told anyone who knew a member was counted
which way that member moved. Figures already stored keep those counts, in reports, explorer weeks,
alerts, the inbox and the retired team chat, and they are read back as they were (a week is never
recomputed). This rewrites them with the same rule, frozen here: the evidence's counts become the
band, and text that quotes counts says the band, or only how many people where the direction is
not known.

Revision ID: 0050
Revises: 0049
"""

import re

import sqlalchemy as sa
from alembic import op

revision = "0050"
down_revision = "0049"
branch_labels = None
depends_on = None

BREADTH = 0.6  # app.analysis.team.BREADTH, as of this revision
LOAD_BREADTH = 0.5  # app.analysis.team_calendar.LOAD_BREADTH
COUNTS = ("members_up", "members_down", "members_unchanged")
SECTION = re.compile(r"(\d+) of (\d+) higher, (\d+) lower")
OF_PEOPLE = re.compile(r"\((\d+) of (\d+)( people)?\)")


def most_moved(up: int, down: int, members: int, share: float) -> str | None:
    if members <= 0:
        return None
    if up >= share * members and up > down:
        return "up"
    if down >= share * members and down > up:
        return "down"
    return None


def majority(way: str | None, members: int, metric: str | None) -> str:
    if way is None:
        return f"{members} people, no clear majority either way"
    up, down = ("later", "earlier") if metric == "bedtime_hour" else ("higher", "lower")
    return f"most of the {members} people {up if way == 'up' else down}"


def _stats(stats: dict, share: float) -> dict:
    if not any(key in stats for key in COUNTS):
        return stats
    out = {k: v for k, v in stats.items() if k not in COUNTS}
    members = stats.get("members") or 0
    out["most_moved"] = most_moved(
        int(stats.get("members_up") or 0), int(stats.get("members_down") or 0), members, share
    )
    out["most_share"] = share
    return out


def _text(text: str, metric: str | None = None) -> str:
    def section(match: re.Match) -> str:
        up, members, down = (int(g) for g in match.groups())
        return majority(most_moved(up, down, members, BREADTH), members, metric)

    text = SECTION.sub(section, text)
    # "(4 of 5 people)": the direction is the sentence's, but not always a majority (a briefing
    # quoted the count that way whatever it was), so only how many people stays.
    return OF_PEOPLE.sub(lambda m: f"({m.group(2)} people)", text)


def scrub(value, metric: str | None = None):
    """Every evidence record's counts and every string's quoted counts, anywhere in the JSON."""
    if isinstance(value, str):
        return _text(value, metric)
    if isinstance(value, list):
        return [scrub(v, metric) for v in value]
    if not isinstance(value, dict):
        return value
    metric = value.get("metric", metric) if isinstance(value.get("metric"), str) else metric
    out = {k: scrub(v, metric) for k, v in value.items()}
    if isinstance(out.get("stats"), dict):
        share = LOAD_BREADTH if out.get("tool") == "team_calendar_load" else BREADTH
        stats = _stats(out["stats"], share)
        if isinstance(stats.get("weeks"), list):  # a team_scan's weekly rows
            stats["weeks"] = [
                _stats(w, BREADTH) if isinstance(w, dict) else w for w in stats["weeks"]
            ]
        out["stats"] = stats
    return out


def _rewrite(table: str, columns: tuple[str, ...]) -> None:
    bind = op.get_bind()
    t = sa.table(table, sa.column("id", sa.Uuid()), *(sa.column(c, sa.JSON()) for c in columns))
    for row in bind.execute(sa.select(t)).mappings().all():
        changed = {c: scrub(row[c]) for c in columns if row[c] is not None}
        changed = {c: v for c, v in changed.items() if v != row[c]}
        if changed:
            bind.execute(t.update().where(t.c.id == row["id"]).values(**changed))


def upgrade() -> None:
    _rewrite("team_reports", ("body", "evidence"))
    _rewrite("team_metric_weeks", ("results",))
    _rewrite("team_chat_messages", ("evidence",))
    bind = op.get_bind()
    # Plain text columns: a report's headline and an alert's sentence.
    reports = sa.table("team_reports", sa.column("id", sa.Uuid()), sa.column("headline", sa.Text()))
    for row in bind.execute(sa.select(reports)).mappings().all():
        if (new := _text(row["headline"])) != row["headline"]:
            bind.execute(reports.update().where(reports.c.id == row["id"]).values(headline=new))
    alerts = sa.table(
        "team_alerts",
        sa.column("id", sa.Uuid()),
        sa.column("metric", sa.String()),
        sa.column("direction", sa.String()),
        sa.column("text", sa.String()),
        sa.column("evidence", sa.JSON()),
    )
    for row in bind.execute(sa.select(alerts)).mappings().all():
        # An alert is raised only when most moved its way, so its sentence keeps the direction.
        text = OF_PEOPLE.sub(
            lambda m, r=row: f"({majority(r['direction'], int(m.group(2)), r['metric'])})",
            row["text"],
        )
        evidence = scrub(row["evidence"], row["metric"])
        if text != row["text"] or evidence != row["evidence"]:
            bind.execute(
                alerts.update().where(alerts.c.id == row["id"]).values(text=text, evidence=evidence)
            )

    # The inbox copy of an alert quotes the same sentences.
    notes = sa.table(
        "notifications",
        sa.column("id", sa.Uuid()),
        sa.column("kind", sa.String()),
        sa.column("body", sa.String()),
    )
    for row in bind.execute(sa.select(notes).where(notes.c.kind == "team_alert")).mappings().all():
        if (new := _text(row["body"])) != row["body"]:
            bind.execute(notes.update().where(notes.c.id == row["id"]).values(body=new))


def downgrade() -> None:
    """The counts are not kept anywhere, so they cannot be restored; the band stays."""
