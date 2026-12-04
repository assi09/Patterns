"""The load runner for eval/load/targets_2026-12-01.md (stages LOAD-01, 02, 03 and 05; LOAD-04's
bursts are `bursts.py`). Run with Locust from a throwaway virtualenv, never at production:

    LOAD_PASSWORD=... LOAD_SECRETS=<secrets file> LOAD_STAGE=LOAD-02 LOAD_LOG=<log.jsonl> \\
      locust -f eval/load/locustfile.py --headless --host http://127.0.0.1:8030 --run-time 5m

Every request is written to LOAD_LOG with its stage, kind (read, write, probe, observe), time in
ms and outcome:
- ok: as expected;
- denied: an expected refusal (another supervisor's team);
- unexpected: a 5xx, a timeout, a connection error, a non-2xx that should have succeeded, or a
  wrong payload;
- leak: another team's data returned.

A leak stops the stage at once, as the targets say. Tokens and passwords are never logged.
"""

import itertools
import json
import os
import random
import time
import uuid
from datetime import date, timedelta
from pathlib import Path

from locust import HttpUser, LoadTestShape, between, events, task

SECRETS = json.loads(Path(os.environ["LOAD_SECRETS"]).read_text())
STAGE = os.environ["LOAD_STAGE"]
LOG = open(os.environ["LOAD_LOG"], "a")  # noqa: SIM115 (kept open for the whole stage)
TIMEOUT = 30
TEAMS = SECRETS["teams"]
SIDES = {
    "A": {"boss": "boss_a", "own": ["A", "B"], "other": "C", "token": "A"},
    "C": {"boss": "boss_c", "own": ["C"], "other": "A", "token": "C"},
}
# What another side's response must never contain: its team ids, member emails and member ids.
FOREIGN = {
    "A": [TEAMS["C"], *SECRETS["members"]["C"], *SECRETS["members"]["C_ids"]],
    "C": [
        TEAMS["A"],
        TEAMS["B"],
        *SECRETS["members"]["A"],
        *SECRETS["members"]["A_ids"],
        *SECRETS["members"]["B"],
        *SECRETS["members"]["B_ids"],
    ],
}
side_cycle = itertools.cycle("AC")
# LOAD_OWN_TOKENS=1: each simulated user gets its own MCP token (seed.py tokens), as separate
# assistant connections would; otherwise every user of a side shares its supervisor's one token.
OWN_TOKENS = os.environ.get("LOAD_OWN_TOKENS") == "1"
own_tokens = {
    k: iter([SECRETS["tokens"][k], *SECRETS["tokens"].get(f"{k}_each", [])]) for k in ("A", "C")
}


# Refusals the product makes on purpose since 319ae02 (2026-12-03): a change overlapping one already
# on record is refused, and asking for the same change again returns the one on record, which may
# already be decided. The writers draw plays and dates at random, so they meet these; under the
# targets a 409 where the request should be refused is a denial, not an unexpected error. The first
# run of 2026-12-04 counted them as unexpected (kept in its results).
RULE_CODES = {"duplicate_change", "already_decided"}
RULE_TOOL_TEXT = "This change is already on record for this team"


def refused_by_rule(status, parsed) -> bool:
    if not isinstance(parsed, dict):
        return False
    error = parsed.get("error")
    if status == 409 and isinstance(error, dict) and error.get("code") in RULE_CODES:
        return True
    result = parsed.get("result")
    if status == 200 and isinstance(result, dict) and result.get("isError"):
        content = result.get("content") or [{}]
        return RULE_TOOL_TEXT in str(content[0].get("text", ""))
    return False


def token(side: str) -> str:
    return next(own_tokens[side]) if OWN_TOKENS else SECRETS["tokens"][side]


def log(kind: str, name: str, ms: float, outcome: str, status: int | None, **extra) -> None:
    LOG.write(
        json.dumps(
            {
                "t": time.time(),
                "stage": STAGE,
                "kind": kind,
                "name": name,
                "ms": round(ms, 2),
                "outcome": outcome,
                "status": status,
                **extra,
            }
        )
        + "\n"
    )
    LOG.flush()


class Session(HttpUser):
    abstract = True
    wait_time = between(0.5, 1.5)

    def login(self, email: str) -> None:
        r = self.client.post(
            "/auth/login",
            json={"email": email, "password": os.environ["LOAD_PASSWORD"]},
            name="login",
            timeout=TIMEOUT,
        )
        r.raise_for_status()
        self.headers = {"Authorization": f"Bearer {r.json()['token']}"}

    def call(
        self,
        kind,
        name,
        method,
        path,
        body=None,
        expect=(200,),
        check=None,
        headers=None,
    ):
        """One request, timed by Locust, classified and logged. Returns the parsed body or None."""
        started = time.perf_counter()
        outcome, status, parsed = "unexpected", None, None
        with self.client.request(
            method,
            path,
            json=body,
            headers=headers or self.headers,
            name=name,
            timeout=TIMEOUT,
            catch_response=True,
        ) as r:
            status = r.status_code
            try:
                parsed = r.json() if r.content else None
            except ValueError:
                parsed = None
            if status in expect:
                outcome = check(r.text, parsed) if check else "ok"
            if outcome == "unexpected" and kind == "write" and refused_by_rule(status, parsed):
                outcome = "denied"
            if outcome in ("ok", "denied"):
                r.success()
            else:
                r.failure(f"{outcome} {status}")
        extra = {}
        if outcome == "unexpected":
            # Why, so a cause is read from the log, not guessed: the client error with no reply,
            # or the tool's own error message (synthetic data only, never a token).
            result = parsed.get("result") if isinstance(parsed, dict) else None
            content = result.get("content") if isinstance(result, dict) else None
            reason = content[0].get("text") if content else (r.error or r.text)
            extra["detail"] = str(reason)[:160]
        log(kind, name, (time.perf_counter() - started) * 1000, outcome, status, **extra)
        if outcome == "leak":
            self.environment.runner.quit()  # a leak fails the stage at once
        return parsed if outcome == "ok" else None


class Supervisor(Session):
    """A supervisor reading their own teams, with a probe of the other supervisor's now and then."""

    weight = 1

    def on_start(self) -> None:
        self.side = next(side_cycle) if STAGE in ("LOAD-02", "LOAD-03") else "A"
        cfg = SIDES[self.side]
        self.login(SECRETS["accounts"][cfg["boss"]])
        self.team = TEAMS[cfg["own"][0]]
        self.mcp = {
            "Authorization": f"Bearer {token(cfg['token'])}",
            "Accept": "application/json, text/event-stream",
        }
        reports = self.call("read", "reports", "GET", f"/teams/{self.team}/reports") or []
        self.week = reports[0]["week"]["start"] if reports else None
        report = self.week and self.call(
            "read", "report", "GET", f"/teams/{self.team}/reports/{self.week}"
        )
        evidence = (report or {}).get("evidence") or {}
        ids = list(evidence) if isinstance(evidence, dict) else [e["id"] for e in evidence]
        self.evidence = ids[:6]
        metrics = self.call("read", "explorer", "GET", f"/teams/{self.team}/metrics") or {}
        self.metric_week = (metrics.get("week") or {}).get("start") or self.week
        # Metrics with a figure that week; a withheld one is refused by design, not measured here.
        self.metrics = [
            row["metric"]
            for category in metrics.get("categories", [])
            for sub in category.get("subgroups", [])
            for row in sub.get("metrics", [])
            if row.get("state") == "figure"
        ] or ["sleep_minutes"]

    def clean(self, text: str, parsed) -> str:
        return "leak" if any(f in text for f in FOREIGN[self.side]) else "ok"

    @task(1)
    def teams(self):
        self.call("read", "teams", "GET", "/teams", check=self.clean)

    @task(2)
    def reports(self):
        self.call("read", "reports", "GET", f"/teams/{self.team}/reports", check=self.clean)

    @task(3)
    def report(self):
        if self.week:
            self.call(
                "read",
                "report",
                "GET",
                f"/teams/{self.team}/reports/{self.week}",
                check=self.clean,
            )

    @task(2)
    def evidence_item(self):
        if self.evidence:
            path = f"/teams/{self.team}/reports/{self.week}/evidence/{random.choice(self.evidence)}"
            self.call("read", "evidence", "GET", path, check=self.clean)

    @task(2)
    def calendar(self):
        self.call("read", "calendar", "GET", f"/teams/{self.team}/calendar", check=self.clean)

    @task(2)
    def explorer(self):
        self.call("read", "explorer", "GET", f"/teams/{self.team}/metrics", check=self.clean)

    @task(2)
    def explorer_metric(self):
        if self.metric_week:
            path = f"/teams/{self.team}/metrics/{self.metric_week}/{random.choice(self.metrics)}"
            self.call("read", "explorer metric", "GET", path, check=self.clean)

    @task(2)
    def daily(self):
        self.call(
            "read",
            "daily",
            "GET",
            f"/teams/{self.team}/daily-metrics",
            check=self.clean,
        )

    @task(2)
    def mcp_overview(self):
        self.mcp_read("team_overview", {"team_id": self.team})

    @task(1)
    def mcp_metrics(self):
        self.mcp_read("team_metrics", {"team_id": self.team})

    @task(1)
    def withheld_team(self):
        if self.side != "A":
            return

        def withheld(text, parsed):
            reports = parsed or []
            figures = any(r.get("status") == "ready" for r in reports)
            return "unexpected" if figures else self.clean(text, parsed)

        self.call(
            "read",
            "withheld reports",
            "GET",
            f"/teams/{TEAMS['B']}/reports",
            check=withheld,
        )

    @task(1)
    def probe(self):
        """About 1 request in 20: the other supervisor's team, in the app or through MCP."""
        other = TEAMS[SIDES[self.side]["other"]]
        if random.random() < 0.5:
            self.call(
                "probe",
                "probe app",
                "GET",
                f"/teams/{other}",
                expect=(403, 404),
                check=lambda t, p: "denied",
            )
        else:
            self.mcp_call("probe", "probe mcp", "team_overview", {"team_id": other}, refused=True)

    def mcp_read(self, tool: str, arguments: dict) -> None:
        self.mcp_call("read", f"mcp {tool}", tool, arguments)

    def mcp_call(self, kind, name, tool, arguments, refused=False):
        body = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": tool, "arguments": arguments},
        }

        def check(text, parsed):
            result = (parsed or {}).get("result") or {}
            if refused:
                return "denied" if result.get("isError") else "leak"
            if result.get("isError"):
                return "unexpected"
            return self.clean(text, parsed)

        return self.call(kind, name, "POST", "/mcp/", body=body, check=check, headers=self.mcp)


class Writer(Supervisor):
    """Supervisor A sending a team change through MCP and approving it in the app, or planning a
    playbook change in the app. No free-text notes (#246 is open)."""

    weight = 0

    def on_start(self) -> None:
        self.side = "A"  # writes go to team A with supervisor A's token
        cfg = SIDES["A"]
        self.login(SECRETS["accounts"][cfg["boss"]])
        self.team = TEAMS["A"]
        self.mcp = {
            "Authorization": f"Bearer {token('A')}",
            "Accept": "application/json, text/event-stream",
        }
        self.week = self.metric_week = None
        self.evidence, self.metrics = [], []

    @task(6)
    def submit_and_approve(self):
        start = date.today() + timedelta(days=random.randint(1, 20))
        change = {
            "request_id": f"load-{uuid.uuid4().hex[:16]}",
            "play": random.choice(
                ["evening_boundary", "meeting_free_day", "meeting_breaks", "step_goal"]
            ),
            "starts_on": start.isoformat(),
            "ends_on": (start + timedelta(days=6)).isoformat(),
        }
        out = self.mcp_call(
            "write",
            "mcp record_team_change",
            "record_team_change",
            {"team_id": TEAMS["A"], "change": change},
        )
        try:
            change_id = json.loads(out["result"]["content"][0]["text"])["change_id"]
        except (TypeError, KeyError, ValueError, IndexError):
            return
        self.call(
            "write",
            "approve change",
            "POST",
            f"/teams/{TEAMS['A']}/actions/{change_id}/approve",
            body={},
        )

    @task(2)
    def plan_change(self):
        start = date.today() + timedelta(days=random.randint(1, 40))
        self.call(
            "write",
            "plan change",
            "POST",
            f"/teams/{TEAMS['A']}/actions",
            body={
                "play": random.choice(["evening_boundary", "meeting_breaks", "step_goal"]),
                "starts_on": start.isoformat(),
                "days": 7,
            },
            expect=(201,),
        )

    @task(4)
    def read_between(self):
        self.reports()


class Observer(Session):
    """An HR contact watching Check-ins every 5 s, logging when each alert first shows."""

    weight = 0
    # LOAD_POLL_S="3,4" polls under the server's 5 s keep-alive; at exactly 5 s, a poll can reuse a
    # connection the server is closing (seen in LOAD-03's first two runs as connection resets).
    wait_time = between(*map(float, os.environ.get("LOAD_POLL_S", "5,5").split(",")))

    def on_start(self) -> None:
        self.hr = next(hr_cycle)
        self.login(SECRETS["accounts"][self.hr])
        self.seen: set[str] = set()

    @task
    def look(self):
        rows = self.call("observe", "checkins", "GET", "/checkins") or []
        now = time.time()
        for row in rows if isinstance(rows, list) else rows.get("alerts", []):
            alert_id = row.get("id") or row.get("alertId")
            if alert_id and alert_id not in self.seen:
                self.seen.add(alert_id)
                log(
                    "observe",
                    "first seen",
                    0,
                    "ok",
                    200,
                    alert=alert_id,
                    seen_at=now,
                    hr=self.hr,
                )


hr_cycle = itertools.cycle(["hr_a", "hr_c"])

# Who runs in each stage: fixed counts, so a stage's mix never depends on chance.
if STAGE == "LOAD-03":
    Supervisor.fixed_count, Writer.fixed_count, Observer.fixed_count = 6, 2, 2
    Writer.weight = Observer.weight = 1


if STAGE == "LOAD-02":

    class FiveThenTen(LoadTestShape):
        """5 users for 2.5 minutes, then 10 for 2.5 minutes."""

        def tick(self):
            elapsed = self.get_run_time()
            if elapsed < 150:
                return 5, 5
            if elapsed < 300:
                return 10, 5
            return None


@events.quitting.add_listener
def _close(environment, **_kw):
    LOG.close()
