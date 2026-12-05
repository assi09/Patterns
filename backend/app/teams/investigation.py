"""The Monday investigation agent: after code has made a team's weekly report, an agent looks into
it on its own and writes what it found beside the fixed briefing (docs/investigation-agent.md).

Nobody asks it anything. It reads the week, decides what to look at next with read-only tools
(the weeks around it, the team calendar, changes the team ran and what followed them, the
supervisor's dated notes, the team's own answers to the nightly question, the playbook), and
hands in one to three findings. Code computes every figure; the agent chooses where to look and
says what lined up, citing evidence ids. Every finding is checked against the evidence it cites,
as the team agent's claims are (app.teams.agent.check_answer): sent back once, then dropped. It
may name a playbook change worth considering, in words only: nothing is created, and a change is
still started by the supervisor ("No automatic scheduling proposals", docs/supervisor-workflow.md).

It cannot write: saving notes, proposing actions and the alert list are not offered. It never sees
a member, a check-in or anyone's value, only team figures from at least five people. A model
error, the budget or a finding that fails twice leaves the code-only briefing as it was.
"""

import re
import time
from datetime import date, datetime

from sqlalchemy.orm import Session

from app.agent.llm import LLM, Budget
from app.agent.trace import team_trace
from app.analysis.evidence import Evidence
from app.analysis.team import TEAM_METRICS, team_info, team_scan, team_statistics
from app.analysis.team_calendar import LOAD
from app.db.chat import add_trace
from app.db.models import Team, TeamChatMessage, TeamReport
from app.teams import coach, load_sources, playbook, rule_findings
from app.teams.agent import TeamClaim, TeamReply, TeamTools, _team_change_moved, _tool, run_agent
from app.teams.memberships import overlap_problem

KEY = "investigation"  # where the result is kept in the report's body
ROUNDS = 10  # model turns: enough to look in several places and hand in, with one repair
MAX_TOOL_CALLS = 12
MAX_FINDINGS = 3
# Writes and the alert list are not offered: the investigation reads, and alerts stay with their
# own rules (an alert about one member is HR's, never a supervisor's or a model's).
LEFT_OUT = ("save_team_note", "propose_team_action", "team_alerts")
SHOWN = ("answered", "answered_in_part")
# How a summary names each metric, to keep it to what the checked claims say (`backed_summary`).
MENTIONS = {
    "sleep_minutes": r"\b(?:sleep|slept|asleep)\b",
    "bedtime_hour": r"\bbedtimes?\b",
    "steps": r"\bsteps?\b",
    "active_zone_minutes": r"\bactive (?:zone )?minutes\b",
    "resting_hr": r"\bresting heart",
    "hrv_ms": r"\bhrv\b|\bheart rate variability\b",
    "respiratory_rate": r"\bbreathing\b",
    "recovery_score": r"\brecovery\b",
    "strain": r"\bstrain\b",
    "stress_score": r"\bstress\b",
}
# A finding that only says some data was missing tells the supervisor nothing: it is dropped.
EMPTY = re.compile(
    r"\b(?:no|not enough|too (?:little|few|thin)|unavailable|not available|were not usable|"
    r"could not be)\b[^.]*\b(?:calendar|pulse|answers?|responses?|respondents?|notes?|data|"
    r"actions?|demand)\b",
    re.IGNORECASE,
)
MOVED = re.compile(
    r"\b(?:fell|fall(?:en|ing|s)?|drop\w*|rose|ris(?:e|en|es|ing)|jump\w*|climb\w*|declin\w*|"
    r"increas\w*|decreas\w*|lower|higher|up|down|improv\w*|wors\w*|lasting|sustained|held|"
    r"running|straight|lift\w*|gain\w*|soften\w*|uptick|dip\w*|slipp\w*|moved?)\b",
    re.IGNORECASE,
)

SYSTEM = """You are the team's Monday investigator. Code has just made the weekly report of a \
team's Fitbit data. Nobody has asked you anything: look into the week on your own and tell the \
supervisor what is worth knowing that the five fixed figures do not already say: what lined up \
with a change, whether a change the team ran was followed by a better week, what is coming up \
that moved the team before, and which playbook change fits a lasting change.

You see only team figures: each member compared with their own usual, pooled, from at least five \
people. Never mention, guess at or rank any individual, and never say anything medical. "Physical \
stress signs" is a score from heart rate and sleep, never how anyone feels.

How to work, in this order, stopping when you have enough:
1. team_week (no argument) for the report's week, and team_overview for what held over four weeks.
2. Where something moved, look for what lined up with it: team_calendar for the same week's \
meetings; team_actions and action_result for a change the team ran and what followed it; \
note_aftermath for the supervisor's dated notes (a deadline, a release) and what followed similar \
ones before; team_pulse for how demanding the team said its days were; load_sources when strain, \
physical stress signs, HRV, resting heart rate, recovery or sleep moved, for whether that lined up \
with the team's own activity (workouts, steps), its work calendar, both or neither. Code puts its \
sentence at the start of the summary itself: do not cite it or restate it, or the calendar and \
activity figures behind it, in a finding. Give each load or recovery figure that changed its own \
"change" finding with its figures, citing the team_change or team_scan record for it.
3. Only if a change held for two or more weeks, change_options for that metric: the playbook's \
changes for it. You may name one as worth considering, by its title only; nothing is started.
Call the tools you need together in one turn where you can. Then call answer_team once: a \
summary of two or three plain sentences that leads with what the supervisor could watch or do, \
and one to three claims, each citing the evidence ids it rests on.

Make every finding useful. Do not report what is missing or unavailable (no calendars, no \
answers, no notes) as a finding: such findings are dropped. If the data is thin, say so once, \
briefly, in the summary. If the week was steady and nothing lined up, one finding saying so is \
enough. Cite evidence ids exactly as the tools returned them in "evidence_id".

Claims: kind "change" (with metric and direction "up" or "down") only for a team_change or \
team_scan record marked counts_as_a_change or lasting/new; "no_change" for one that is not; \
"value" for a calendar or pulse figure (metric may be empty); "note" for a dated note; "action" \
for a change the team ran (cite the team_action record) or a playbook change worth considering \
(cite its team_play record). Say "lined up with"; never write "because", "due to", "caused" \
or "led to", even about the data. Quote only numbers from the evidence you cite, rounded as a \
person would say them (whole steps, whole minutes), with no times of day."""


def extra_tools() -> tuple[dict, ...]:
    metric = {"type": "string", "enum": list(TEAM_METRICS)}
    return (
        _tool(
            "team_calendar",
            "The team's calendar in the report's week against its 28 days before: time in "
            "meetings, meetings after hours, back-to-back meetings, meetings and focus time, from "
            "at least five calendars, and which of them clearly moved.",
        ),
        _tool(
            "load_sources",
            "Whether the week's moves in strain, physical stress signs, HRV, resting heart rate, "
            "recovery or sleep lined up with the team's own activity (its workouts, active zone "
            "minutes, steps), "
            "a busier work calendar, both or neither, decided by code, with its sentence.",
        ),
        _tool(
            "change_options",
            "The playbook's team changes for one metric: title, what it asks, the calendar "
            "signal that points to it, and whether the team has one running now.",
            {"metric": metric},
            ("metric",),
        ),
    )


class InvestigationTools(TeamTools):
    """The team agent's read-only tools for the report's week, plus the calendar and playbook."""

    def __init__(self, db: Session, team: Team, report: TeamReport, today: date, now: datetime):
        super().__init__(db, team, today, now)
        self.report = report
        self._lasting: set[str] | None = None
        self._results: dict[str, dict] | None = None
        self._sources = None

    def sources(self):
        """What lined up with the week's load and recovery moves, by code (app.teams.load_sources);
        computed once, so the tool and the summary's guard read the same record."""
        if self._sources is None:
            week = coach.report_week(self.report)
            changes = team_statistics(self.frames, week).changes
            load = coach.week_load(self.db, self.team, week)
            workouts = load_sources.workout_changes(self.frames, week)
            self._sources = load_sources.breakdown(changes, load, week, workouts)
        return self._sources

    def lasting(self) -> set[str]:
        """Metrics whose change held over the four-week scan, by code: the only ones the playbook
        may be asked about, so a change is never suggested for a week that only wobbled."""
        if self._lasting is None:
            scan = team_scan(self.frames, self.week)
            self._lasting = {e.metrics[0] for e in scan.metrics if _team_change_moved(e)}
        return self._lasting

    def run(self, name: str, arguments: dict) -> dict:
        if name in LEFT_OUT:
            return {"error": f"{name} is not available to the investigation."}
        if name == "team_calendar":
            load = coach.week_load(self.db, self.team, coach.report_week(self.report))
            if not any(e.sufficient for e in load):
                return {"error": "Fewer than five members have a connected calendar that week."}
            rows = self._keep(load)
            for row, record in zip(rows, load, strict=True):
                row["metric"] = LOAD[record.metrics[0]][0]  # as the calendar names it
            return {"calendar": rows, "clearly_moved": [LOAD[m][0] for m in coach.moved(load)]}
        if name == "change_options":
            return self._options(str(arguments.get("metric", "")))
        if name == "load_sources":
            return {"load_sources": self._keep([self.sources()])}
        if name == "action_result":
            return self._result_with_verdict(str(arguments.get("action_id", "")))
        return super().run(name, arguments)

    def _result_with_verdict(self, action_id: str) -> dict:
        """An ended change's result with code's own reading of it, the one `change_options` uses:
        read from the raw record alone, the model took a change followed by a better week for one
        that did not count (found tuning on the golden set)."""
        if self._results is None:
            self._results = playbook.results_of(self.db, self.team, self.today)
        found = self._results.get(action_id)
        if found is None:
            return super().run("action_result", {"action_id": action_id})
        action = next(
            a for a in playbook.ended(self.db, self.team, self.today) if str(a.id) == action_id
        )
        worked = found["verdict"] == WORKED
        return {
            "change": action.title,
            "result": self._keep([found["evidence"]]),
            "followed_by": FOLLOWED[found["verdict"]],
            "said": found["text"],
            "suggest_again": worked,
            "note": (
                f'Name "{action.title}" by its title. '
                + (
                    "It may be named as worth considering again, citing this result."
                    if worked
                    else "Do not suggest it again."
                )
            ),
        }

    def _options(self, metric: str) -> dict:
        if metric not in TEAM_METRICS:
            return {"error": f"Unknown metric {metric!r}."}
        if metric not in self.lasting():
            return {
                "error": f"{team_info(metric).label} has no lasting or new team change over the "
                "last four weeks, so no change is suggested for it."
            }
        running = {
            a.play
            for a in playbook._history(self.db, self.team)
            if a.status in playbook.LIVE and a.ends_on and a.ends_on >= self.today
        }
        tried = self._tried(metric)
        last = {}  # each playbook change's latest result here, newest first in `tried`
        for action, result in tried:
            if action.play in playbook.PLAY:
                last.setdefault(action.play, result)
        records = [
            _option(
                metric,
                {
                    "play_id": play.id,
                    "title": play.title,
                    "asks": play.body,
                    "from": "the playbook",
                    "calendar_signals": [LOAD[m][0] for m, _ in play.triggers],
                    "running_now": play.id in running,
                    **_tried_here(last.get(play.id)),
                },
            )
            for play in playbook.plays_for(metric)
        ]
        # The team's own changes (not from the playbook) on this metric, each once, newest first:
        # one that was followed by a better week may be suggested again; any other may not.
        seen: set[str] = set()
        for action, result in tried:
            name = action.title.strip().lower()
            if action.play in playbook.PLAY or name in seen:
                continue
            seen.add(name)
            records.append(
                _option(
                    metric,
                    {
                        "play_id": playbook.CUSTOM,
                        "title": action.title,
                        "asks": action.body,
                        "from": "the team's own past change",
                        "running_now": False,
                        **_tried_here(result, own=True),
                    },
                )
            )
        if not records:
            return {"error": f"The playbook has no change for {team_info(metric).label}."}
        results = [result["evidence"] for _, result in tried]
        return {
            "options": self._keep(records),
            "past_results": self._keep(results),
            "note": SUGGEST_NOTE,
        }

    def _tried(self, metric: str) -> list[tuple]:
        """The team's ended changes on this metric and what was measured during each, newest
        first, by the playbook's own measure (the change's days against the 28 days before)."""
        if self._results is None:
            self._results = playbook.results_of(self.db, self.team, self.today)
        ended = {str(a.id): a for a in playbook.ended(self.db, self.team, self.today)}
        found = [(ended[i], r) for i, r in self._results.items() if i in ended]
        found = [(a, r) for a, r in found if a.metric == metric]
        return sorted(found, key=lambda pair: pair[0].ends_on, reverse=True)


# What the model is told with the options; code enforces it (`_not_suggestable`).
SUGGEST_NOTE = (
    "Only an option with suggest_again true may be named as worth considering. One from the "
    "team's own past change was followed by a better week here: say it is the team's own change "
    "and cite its option and its past_results record. Never suggest one marked false."
)
WORKED = "better"
FOLLOWED = {  # app.teams.playbook.verdict, in words the model reads
    "better": "a better week for this metric: it counts as worked",
    "worse": "a worse week for this metric",
    "changed": "a change in this metric",
    "no_change": "no clear change in this metric",
    "unclear": "too few people with data to tell",
}  # app.teams.playbook.verdict: the metric moved its good way during the change


def _tried_here(result: dict | None, own: bool = False) -> dict:
    """What came of the change the last time this team ran it. A playbook change stays
    suggestable unless it was followed by no change or a worse week here; the team's own change,
    with no published source behind it, only when it was followed by a better week."""
    if result is None:
        return {"tried_here": None, "suggest_again": not own}
    return {
        "tried_here": {
            "result": result["verdict"],
            "said": result["text"],
            "result_evidence_id": result["evidence"].id,
        },
        "suggest_again": result["verdict"] == WORKED
        if own
        else result["verdict"] not in ("worse", "no_change"),
    }


def _option(metric: str, stats: dict) -> Evidence:
    return Evidence(
        tool="team_play", metrics=(metric,), windows=(), n=0, sufficient=True, stats=stats
    )


def _not_suggestable(claim: TeamClaim, evidence: dict[str, Evidence]) -> bool:
    """An action claim citing an option marked not to suggest again: dropped, whatever it says."""
    return claim.kind == "action" and any(
        evidence[k].tool == "team_play" and evidence[k].stats.get("suggest_again") is False
        for k in claim.evidence_ids
        if k in evidence
    )


def investigate(
    llm: LLM | None,
    db: Session,
    team: Team,
    report: TeamReport,
    today: date,
    now: datetime,
    cap: float,
) -> TeamReply | None:
    """Look into a ready report once and keep the result in `report.body["investigation"]`.

    The findings are code's (`rule_findings`): measured against the agent on the same frozen
    cases, fixed rules passed every one and the agent did not (docs/investigation-agent.md). The
    agent, when there is one, only words the summary over them, and only the sentences those
    findings back are kept; without it, or when its answer fails its checks, code's summary
    stands. `today` is the day after the report's week, as for the briefing. Returns None when
    there is nothing to do: a withheld report, two teams too alike, or an investigation already
    kept."""
    if report.status != "ready" or KEY in (report.body or {}) or overlap_problem(db, team):
        return None
    started = time.monotonic()
    rules = InvestigationTools(db, team, report, today, now)
    found = rule_findings.findings(rules)
    if llm is None:
        _keep_result(db, team, report, now, rules, found, None, None, started, {})
        return None
    box = InvestigationTools(db, team, report, today, now)
    task = (
        f"Today is {today:%A %d %b %Y}. The team is {team.name!r}; its report covers "
        f"{report.week_start:%d %b} to {coach.report_week(report).end:%d %b %Y}. Investigate it."
    )
    budget = Budget(max_calls=ROUNDS + 1, max_tool_calls=MAX_TOOL_CALLS, max_cost_usd=cap)
    reply = run_agent(
        llm,
        box,
        task,
        heard="",
        budget=budget,
        system=SYSTEM,
        rounds=ROUNDS,
        leave_out=LEFT_OUT,
        extra_tools=extra_tools(),
    )
    reply.claims = [
        c
        for c in reply.claims
        if not EMPTY.search(c.text) and not _not_suggestable(c, box.evidence)
    ][:MAX_FINDINGS]
    if reply.stop in SHOWN and reply.claims:
        reply.claims = place_sources(reply.claims, box)
    for claim in reply.claims:  # a suggestion is about the metric of the change it cites
        if claim.kind == "action" and not claim.metric:
            claim.metric = next(
                (
                    box.evidence[k].metrics[0]
                    for k in claim.evidence_ids
                    if k in box.evidence
                    and box.evidence[k].tool == "team_play"
                    and box.evidence[k].metrics
                ),
                None,
            )
    worded = reply.stop in SHOWN and bool(reply.claims)
    if worded:
        reply.text = backed_summary(reply.text, reply.claims)
        reply.text = sourced_summary(reply.text, box.sources(), reply.claims)
    _keep_result(
        db, team, report, now, rules, found, reply if worded else None, reply, started, box.evidence
    )
    return reply


def _keep_result(
    db: Session,
    team: Team,
    report: TeamReport,
    now: datetime,
    rules: "InvestigationTools",
    found: list[TeamClaim],
    worded: TeamReply | None,
    reply: TeamReply | None,
    started: float,
    agent_evidence: dict[str, Evidence],
) -> None:
    """Keep code's findings, with the agent's summary when it checked out, else code's own."""
    shown = bool(found)
    summary = None
    if shown:
        summary = rule_findings.summary(rules, found)
        if worded is not None and not any(c.kind == "change" for c in found):
            # A week with no team change has nothing to explain: the agent's wording of one read
            # vaguely or hinted at a change ("that shift", "a bit less sleep") on the reviewer
            # team (2026-12-05), so code's plain summary stands.
            worded = None
        if worded is not None:
            # Only what code's findings back, on the right side of the load, code's load
            # sentence first: the agent may word them, never add to them.
            text = backed_summary(worded.text, found)
            text = sourced_summary(text, rules.sources(), found)
            text = without_load_sides(text, found)
            if text != found[0].text:  # something of the agent's own wording survived
                summary = lead_with_sources(text, rules, found)
            else:
                worded = None
    cited = {key for c in found for key in c.evidence_ids} if shown else set()
    if (
        shown
        and rules.sources().id in rules.evidence
        and summary
        and (rules.sources().stats["sentence"] in summary)
    ):
        cited.add(rules.sources().id)
    evidence = {key: rules.evidence[key].model_dump(mode="json") for key in cited}
    if worded is not None:  # the evidence the agent's own wording was checked against
        for key in {key for c in worded.claims for key in c.evidence_ids}:
            if key in agent_evidence:
                evidence[key] = agent_evidence[key].model_dump(mode="json")
    cost = reply.cost_usd if reply is not None else 0.0
    trace = reply.trace if reply is not None else []
    report.evidence = {**report.evidence, **evidence}
    report.cost_usd = round((report.cost_usd or 0) + cost, 6)
    report.body = {
        **report.body,
        KEY: {
            "shown": shown,
            "summary": summary,
            "worded_by": "agent" if worded is not None else "code",
            "load_sources": rules.sources().id if rules.sources().id in cited else None,
            "findings": [
                {
                    "text": c.text,
                    "kind": c.kind,
                    "metric": c.metric,
                    "direction": c.direction,
                    "evidence_ids": list(c.evidence_ids),
                }
                for c in found
            ]
            if shown
            else [],
            "stop": reply.stop if reply is not None else "no_model",
            "looked_at": sorted({s["tool"] for s in trace if s.get("tool")}),
            "tool_calls": sum(1 for s in trace if s.get("tool")),
            "model": next((s["model"] for s in trace if s.get("model")), None),
            "cost_usd": round(cost, 6),
            "made_at": now.isoformat(),
        },
    }
    if reply is None:
        return
    # The trace goes where the team agent's go, so AgentOps counts it (docs/monitoring.md).
    message = TeamChatMessage(
        team_id=team.id,
        role="agent",
        text=(summary or "No checked finding this week.")[:2000],
        evidence=list(evidence.values()),
        cost_usd=round(cost, 6),
        created_at=now,
    )
    db.add(message)
    db.flush()
    add_trace(
        db,
        team_trace(reply.stop, reply.trace, reply.cost_usd, time.monotonic() - started),
        team_message_id=message.id,
    )


def without_load_sides(summary: str, claims: list[TeamClaim]) -> str:
    """The summary without any sentence about the team's own activity or its work calendar: what
    lined up with the load is code's sentence alone (`lead_with_sources`), so the agent's wording
    never restates it (found on two held-out load cases: "thin on calendar and pulse signals, so
    there is less to connect on the work side", "a setback than a response to the calendar or
    activity shift"). With nothing left, the first claim."""
    kept = [
        sentence
        for sentence in re.split(r"(?<=[.!?])\s+", summary.strip())
        if not (OWN_ACTIVITY.search(sentence) or WORK_CALENDAR.search(sentence))
    ]
    return " ".join(kept) or claims[0].text


def backed_summary(summary: str, claims: list[TeamClaim]) -> str:
    """The summary without any sentence that says a metric moved when no checked change or action
    claim is about that metric: the claims are checked against evidence, the summary's wording
    only for numbers, so this keeps it to what they say. With nothing left, the first claim."""
    backed = {c.metric for c in claims if c.kind in ("change", "action") and c.metric}
    kept = [
        sentence
        for sentence in re.split(r"(?<=[.!?])\s+", summary.strip())
        if not (
            MOVED.search(sentence)
            and any(
                re.search(pattern, sentence, re.IGNORECASE) and metric not in backed
                for metric, pattern in MENTIONS.items()
            )
        )
    ]
    return " ".join(kept) or claims[0].text


# What a summary sentence says about the two sides `load_sources` weighs.
OWN_ACTIVITY = re.compile(
    # Not "run": "if the run lasts" is a run of weeks; not "running": "running short on sleep".
    r"\b(?:workouts?|exercis\w*|training|own activity|activity|active zone|steps|jog\w*|"
    r"walks?|walking|sport\w*)\b",
    re.IGNORECASE,
)
WORK_CALENDAR = re.compile(
    r"\b(?:meetings?|calendars?|after[- ]hours|back[- ]to[- ]back|focus time|work ?load|busier)\b",
    re.IGNORECASE,
)
STEADY = re.compile(
    r"\b(?:steady|unchanged|flat|not|no|nothing|neither|nor|too few|same|held|similar|usual|"
    r"could not|without|rather than|more than an?)\b",
    re.IGNORECASE,
)
# Which side a sentence may say moved, by what code found.
MAY_MOVE = {
    "activity": {"activity"},
    "activity_work_unknown": {"activity"},
    "work": {"work"},
    "steady_work_unknown": set(),
    "both": {"activity", "work"},
    "neither": set(),
}


def _wrong_side(sentence: str, allowed: set[str]) -> bool:
    """Whether a sentence says the team's own activity or its work calendar moved when code found
    it did not; a sentence saying that side was steady is not."""
    says = {
        side
        for side, pattern in (("activity", OWN_ACTIVITY), ("work", WORK_CALENDAR))
        if pattern.search(sentence)
    }
    return bool(says - allowed) and bool(MOVED.search(sentence)) and not STEADY.search(sentence)


def place_sources(claims: list[TeamClaim], box: "InvestigationTools") -> list[TeamClaim]:
    """What lined up with the week's load and recovery, by code (load_sources), in the findings:

    - a finding citing it shows code's sentence as written, once;
    - a finding of the model's own (not a suggestion) that says a side moved when code found it
      did not is dropped;
    Code's sentence itself leads the summary (`lead_with_sources`), so it takes no finding's
    place: a finding that only shows it is left to the summary, unless it is the only one."""
    record = box.sources()
    allowed = MAY_MOVE.get(record.stats["lined_up_with"])
    kept, seen = [], set()
    for claim in claims:
        if any(
            k in box.evidence and box.evidence[k].tool == load_sources.TOOL
            for k in claim.evidence_ids
        ):
            claim.text, claim.kind, claim.metric, claim.direction = (
                record.stats["sentence"],
                "value",
                None,
                None,
            )
            claim.evidence_ids = [record.id]
        elif (
            allowed is not None
            and claim.kind != "action"
            and any(_wrong_side(s, allowed) for s in re.split(r"(?<=[.!?])\s+", claim.text))
        ):
            continue
        if claim.text not in seen:
            seen.add(claim.text)
            kept.append(claim)
    shows = [c for c in kept if c.text == record.stats["sentence"]]
    rest = [c for c in kept if c.text != record.stats["sentence"]]
    return rest if shows and rest else kept


def lead_with_sources(summary: str, box: "InvestigationTools", claims: list[TeamClaim]) -> str:
    """Code's sentence on what lined up with the week's load first, unless nothing moved or a
    finding already shows it; the summary may hold it whatever slots the findings took."""
    record = box.sources()
    if record.stats["lined_up_with"] == load_sources.NOTHING or any(
        record.stats["sentence"] == c.text for c in claims
    ):
        return summary
    box._keep([record])
    return f"{record.stats['sentence']} {summary}".strip()


def sourced_summary(summary: str, record, claims: list[TeamClaim]) -> str:
    """The summary without a sentence that says a side moved when code found it did not: the
    team's own activity when only the work calendar moved, or the other way round. A sentence
    saying the side was steady stays. With nothing left, the first claim."""
    allowed = MAY_MOVE.get(record.stats["lined_up_with"])
    if allowed is None:  # no load or recovery figure moved: nothing to keep apart
        return summary
    kept = []
    for sentence in re.split(r"(?<=[.!?])\s+", summary.strip()):
        if not _wrong_side(sentence, allowed):
            kept.append(sentence)
    return " ".join(kept) or claims[0].text


def shown(report: TeamReport | None, made_by: date | None = None) -> dict | None:
    """What the app and MCP show: the checked findings, labelled as the agent's, or None.

    Kept apart from the fixed briefing, which is code's alone. `made_by` hides an investigation
    made after that day, for answers as of a past date."""
    if report is None or report.status != "ready":
        return None
    kept = (report.body or {}).get(KEY) or {}
    if not kept.get("shown"):
        return None
    if made_by is not None and datetime.fromisoformat(kept["made_at"]).date() > made_by:
        return None
    by = kept.get("worded_by")
    return {
        "written_by": {
            "code": "fixed rules over the report's evidence",
            "agent": "fixed rules over the report's evidence; the summary worded by the "
            "investigation agent and checked against them",
        }.get(by, "the investigation agent; every finding checked against its evidence"),
        "summary": kept["summary"],
        "findings": kept["findings"],
        "looked_at": kept.get("looked_at", []),
        "made_at": kept["made_at"],
    }
