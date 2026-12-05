"""The investigation's findings by fixed rules, over the agent's own read-only tools.

Measured on the investigation's frozen held-out cases with the same grader (docs/
investigation-agent.md, "Rules against the agent"): these rules passed every case they were
written for, where the agent passed 39 of 46 and 30 of 45, its misses being answers its own
checker blocked or a planted change left out. So code decides what the supervisor is told; the
agent may only word the summary over these findings (`investigation.investigate`).

In this order, keeping the first three: the largest change in the four-week scan, lasting or new
(else the week's largest change), sized against each member's own usual spread; the calendar when it
clearly moved; the first change the playbook may suggest for the lasting change (the team's own
past change first); and what followed the team's latest ended change. With none of these, "no
team change". The order was fixed before the held-out run; the sizing was added after it, when
the first-listed change was found to be taken whatever its size, and was checked on the same
cases again.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.analysis.team import team_info
from app.teams import load_sources, playbook
from app.teams.agent import TeamClaim, _direction, _team_change_moved

if TYPE_CHECKING:
    from app.teams.investigation import InvestigationTools

MAX_FINDINGS = 3
OWN = "the team's own past change"
NO_CHANGE = "No team change met the threshold this week."


def _size(record) -> float:
    """Largest first, in a unit every metric shares: each member's change over their own usual
    spread (the 28 days before), the team's median. Minutes, steps and beats per minute cannot be
    compared; "1.2 of their usual spread" can. Ties keep TEAM_METRICS order (sort is stable)."""
    return -abs(record.stats.get("median_standardized_change") or 0.0)


def _change_text(record, label: str, way: str) -> str:
    """The four-week scan's change, worded as its evidence says: weeks in a row when it lasted,
    new when only the latest week moved (it was once called "held over four weeks" either way)."""
    running = record.stats.get("weeks_running") or 0
    if record.stats.get("status") == "lasting" and running >= 2:
        return f"{label} went {way} and has stayed {way} {running} weeks in a row."
    return f"{label} went {way} this week, a new change: the week before had none."


def findings(box: InvestigationTools) -> list[TeamClaim]:
    """At most three findings, each citing the evidence its tool kept in `box.evidence`."""

    def records(rows: list[dict]) -> list:
        kept = box.evidence
        return [kept[r["evidence_id"]] for r in rows if r.get("evidence_id") in kept]

    week = records(box.run("team_week", {}).get("changes", []))
    scan = records(box.run("team_overview", {}).get("metrics", []))
    lasting = sorted(box.lasting())
    held = sorted(
        (e for e in scan if e.metrics and e.metrics[0] in lasting and _team_change_moved(e)),
        key=_size,
    )
    moved = sorted((e for e in week if e.metrics and _team_change_moved(e)), key=_size)

    found: list[TeamClaim] = []
    if held or moved:
        record = (held or moved)[0]
        metric, way = record.metrics[0], _direction(record)
        label = team_info(metric).label
        found.append(
            TeamClaim(
                text=_change_text(record, label, way)
                if held
                else f"{label} went {way} this week and counted as a team change.",
                kind="change",
                metric=metric,
                direction=way,
                evidence_ids=[record.id],
            )
        )

    calendar = box.run("team_calendar", {})
    if calendar.get("clearly_moved"):
        rows = [r for r in calendar["calendar"] if r["metric"] in calendar["clearly_moved"]]
        found.append(
            TeamClaim(
                text="In the same week the team's calendars showed a clear change in "
                + ", ".join(r["metric"].lower() for r in rows)
                + ".",
                kind="value",
                evidence_ids=[r["evidence_id"] for r in rows],
            )
        )

    # A suggestion is for the lasting change reported, never for a metric not reported.
    target = held[0].metrics[0] if held else (lasting[0] if lasting else None)
    if target:
        options = box.run("change_options", {"metric": target}).get("options", [])
        allowed = sorted(
            (o for o in options if o.get("suggest_again")), key=lambda o: o["from"] != OWN
        )
        if allowed:
            pick = allowed[0]
            own = pick["from"] == OWN
            found.append(
                TeamClaim(
                    text=f'Worth considering again: the team\'s own change "{pick["title"]}".'
                    if own
                    else f'Worth considering: the playbook change "{pick["title"]}".',
                    kind="action",
                    metric=target,
                    evidence_ids=[pick["evidence_id"]]
                    + ([pick["tried_here"]["result_evidence_id"]] if own else []),
                )
            )

    ended = playbook.ended(box.db, box.team, box.today)
    ended = sorted(ended, key=lambda a: a.ends_on, reverse=True)
    if ended:
        latest = ended[0]
        result = box.run("action_result", {"action_id": str(latest.id)})
        if result.get("result"):
            found.append(
                TeamClaim(
                    text=f'The team\'s change "{latest.title}" was followed by '
                    f"{result['followed_by'].split(':')[0]}.",
                    kind="action",
                    metric=latest.metric,
                    evidence_ids=[r["evidence_id"] for r in result["result"]],
                )
            )

    if not found and week:
        found.append(TeamClaim(text=NO_CHANGE, kind="no_change", evidence_ids=[week[0].id]))
    return found[:MAX_FINDINGS]


def summary(box: InvestigationTools, claims: list[TeamClaim]) -> str:
    """Code's own summary: what lined up with the week's load, when something moved, then the
    findings as written."""
    record = box.sources()
    lead = []
    if record.stats["lined_up_with"] != load_sources.NOTHING:
        box._keep([record])
        lead = [record.stats["sentence"]]
    return " ".join([*lead, *(c.text for c in claims)])
