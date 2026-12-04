"""LOAD-04 of eval/load/targets_2026-12-01.md: the same write sent 10 times at once, 5 times over,
for three writes. Each burst must leave one valid state, with no 5xx and no duplicate.

From the repository root, with the load API running and nothing else writing to its database, and
LOAD_PASSWORD set as for seed.py:

    PYTHONPATH=backend python eval/load/bursts.py <api> <db url> <secrets> <alerts.json> <out.json>

with <alerts.json> from `checkins.py waiting ... 5` (one waiting alert per repeat).

- approve: one change submitted through MCP, then approved 10 times at once by its supervisor.
  Valid: one 200, the rest 409; the change approved; each member told once.
- invite code: 10 rotations of team A's code at once. Valid: every reply a 200 or 409, the code
  stored at the end one of those returned, every older one gone.
- send now: one waiting check-in alert, sent 10 times at once by its member. Valid: one 200, the
  rest 409; one "sent" in its log; one mark and one inbox message per recipient.

Only the standard library and the backend's own models: no extra dependency.
"""

import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
import uuid
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from app.db.models import (
    CheckinAlert,
    CheckinEvent,
    CheckinMark,
    Notification,
    Team,
    TeamAction,
)
from app.teams import checkin
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

BURST = 10
REPEATS = 5
RECIPIENTS = 1  # the team's HR contact (checkin-v4); the seed gives team A one


def request(api: str, method: str, path: str, token: str, body=None, accept=None):
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    if accept:
        headers["Accept"] = accept
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(api + path, data=data, headers=headers, method=method)
    started = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    except OSError as e:  # a connection error or timeout: counted as a failure, never hidden
        status, text = None, str(e)
    ms = (time.perf_counter() - started) * 1000
    try:
        parsed = json.loads(text) if text else None
    except ValueError:
        parsed = None
    return status, parsed, ms


def login(api: str, email: str, password: str) -> str:
    req = urllib.request.Request(
        api + "/auth/login",
        data=json.dumps({"email": email, "password": password}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())["token"]


def burst(fn) -> list:
    """BURST calls released together by a barrier, so they reach the server at the same moment."""
    gate = threading.Barrier(BURST)

    def one(_):
        gate.wait()
        return fn()

    with ThreadPoolExecutor(BURST) as pool:
        return list(pool.map(one, range(BURST)))


def summary(results) -> dict:
    statuses = Counter(str(s) for s, _, _ in results)
    return {
        "statuses": dict(statuses),
        "five_xx": sum(1 for s, _, _ in results if s is None or s >= 500),
        "max_ms": round(max(ms for _, _, ms in results), 1),
    }


def free_slot(db, team_id: str) -> tuple[str, date]:
    """A play and week with no change on record for the team, by the product's own rule
    (`playbook.same_change`), within the 60 days a change may start in. Since 319ae02 the same
    change asked for again returns the one on record, so the first runner's fixed slot made
    repeats 2-5 approve an already approved change."""
    from app.teams import playbook  # noqa: PLC0415 (only this check needs it)

    team = db.get(Team, uuid.UUID(team_id))
    for offset in range(53, 0, -1):
        start = date.today() + timedelta(days=offset)
        for play in playbook.PLAY:
            if play == playbook.CUSTOM:
                continue
            if playbook.same_change(db, team, play, None, start, start + timedelta(days=6)) is None:
                return play, start
    raise SystemExit("no free slot for a burst change")


def approve_burst(api, db, secrets, boss_token) -> dict:
    team = secrets["teams"]["A"]
    play, start = free_slot(db, team)
    change = {
        "request_id": f"burst-{uuid.uuid4().hex[:16]}",
        "play": play,
        "starts_on": start.isoformat(),
        "ends_on": (start + timedelta(days=6)).isoformat(),
    }
    body = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {
            "name": "record_team_change",
            "arguments": {"team_id": team, "change": change},
        },
    }
    _, parsed, _ = request(
        api,
        "POST",
        "/mcp/",
        secrets["tokens"]["A"],
        body,
        "application/json, text/event-stream",
    )
    change_id = json.loads(parsed["result"]["content"][0]["text"])["change_id"]
    told_before = db.scalar(
        select(func.count()).select_from(Notification).where(Notification.kind == "team_challenge")
    )
    results = burst(
        lambda: request(api, "POST", f"/teams/{team}/actions/{change_id}/approve", boss_token, {})
    )
    db.expire_all()
    action = db.get(TeamAction, uuid.UUID(change_id))
    told_after = db.scalar(
        select(func.count()).select_from(Notification).where(Notification.kind == "team_challenge")
    )
    members = len(secrets["members"]["A"])
    s = summary(results)
    ok = Counter(st for st, _, _ in results)
    s["valid"] = (
        s["five_xx"] == 0
        and ok[200] == 1
        and ok[409] == BURST - 1
        and action.status == "approved"
        and told_after - told_before == members
    )
    s["state"] = {"status": action.status, "members_told": told_after - told_before}
    return s


def invite_burst(api, db, secrets, boss_token) -> dict:
    team_id = secrets["teams"]["A"]
    results = burst(lambda: request(api, "POST", f"/teams/{team_id}/invite-code", boss_token, {}))
    db.expire_all()
    stored = db.get(Team, uuid.UUID(team_id)).invite_code
    returned = [
        p.get("inviteCode") or p.get("invite_code") for s, p, _ in results if s == 200 and p
    ]
    teams_with_returned = db.scalar(
        select(func.count()).select_from(Team).where(Team.invite_code.in_(returned))
    )
    s = summary(results)
    s["valid"] = (
        s["five_xx"] == 0
        and all(st in (200, 409) for st, _, _ in results)
        and stored in returned
        and teams_with_returned == 1  # only the stored one still opens a team
    )
    s["state"] = {
        "distinct_codes_returned": len(set(returned)),
        "stored_is_one": stored in returned,
    }
    return s


def send_now_burst(api, db, secrets, alert_row, member_token) -> dict:
    alert_id = uuid.UUID(alert_row["alert"])
    results = burst(lambda: request(api, "POST", f"/me/checkins/{alert_id}/send", member_token, {}))
    db.expire_all()
    alert = db.get(CheckinAlert, alert_id)
    sent = db.scalar(
        select(func.count())
        .select_from(CheckinEvent)
        .where(CheckinEvent.alert_id == alert_id, CheckinEvent.event == "sent")
    )
    marks = db.scalars(select(CheckinMark).where(CheckinMark.alert_id == alert_id)).all()
    per_person = Counter(m.user_id for m in marks)
    inbox = (
        db.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.title == checkin.RECIPIENT_TITLE,
                Notification.user_id.in_(list(per_person)),
                Notification.created_at >= alert.sent_at,
            )
        )
        if alert.sent_at
        else 0
    )
    s = summary(results)
    ok = Counter(st for st, _, _ in results)
    s["valid"] = (
        s["five_xx"] == 0
        and ok[200] == 1
        and ok[409] == BURST - 1
        and alert.status == "sent"
        and sent == 1
        # Since checkin-v4 (#329) the alert goes to the team's HR contact only; it went to the
        # supervisor and HR when this runner was written (2026-12-01).
        and len(marks) == RECIPIENTS
        and all(v == 1 for v in per_person.values())
        and inbox == len(marks)
    )
    s["state"] = {
        "status": alert.status,
        "sent_events": sent,
        "marks": len(marks),
        "inbox": inbox,
    }
    return s


def main(api: str, url: str, secrets_file: Path, alerts_file: Path, out: Path) -> None:
    if "127.0.0.1" not in api and "localhost" not in api:
        raise SystemExit("Refusing: bursts run against a local API only.")
    secrets = json.loads(secrets_file.read_text())
    alerts = json.loads(alerts_file.read_text())
    boss = login(api, secrets["accounts"]["boss_a"], os.environ["LOAD_PASSWORD"])
    rows = {"approve": [], "invite_code": [], "send_now": []}
    with Session(create_engine(url)) as db:
        for i in range(REPEATS):
            rows["approve"].append(approve_burst(api, db, secrets, boss))
            rows["invite_code"].append(invite_burst(api, db, secrets, boss))
            member = login(api, alerts[i]["member"], os.environ["LOAD_PASSWORD"])
            rows["send_now"].append(send_now_burst(api, db, secrets, alerts[i], member))
            time.sleep(1)
    result = {
        "ran": datetime.now(UTC).isoformat(timespec="seconds"),
        "burst": BURST,
        "repeats": REPEATS,
        "writes": {
            name: {
                "valid": sum(r["valid"] for r in runs),
                "of": len(runs),
                "runs": runs,
            }
            for name, runs in rows.items()
        },
    }
    result["passed"] = all(w["valid"] == w["of"] for w in result["writes"].values())
    out.write_text(json.dumps(result, indent=1))
    print(
        json.dumps({k: (v["valid"], v["of"]) for k, v in result["writes"].items()}),
        "passed" if result["passed"] else "FAILED",
    )


if __name__ == "__main__":
    main(
        sys.argv[1],
        sys.argv[2],
        Path(sys.argv[3]),
        Path(sys.argv[4]),
        Path(sys.argv[5]),
    )
