"""Scores the load stages against eval/load/targets_2026-12-01.md and writes
eval/results/load_<date>.json. From the repository root:

    python eval/load/report.py <logs folder> <due alerts.json> <checkins verify.json> \\
        <bursts.json> <api log> <out.json>

The logs folder holds each stage's Locust log, `load_LOAD-0N.jsonl`. Times are the server's
reply times as the client saw them, on one laptop (the client and server share it).
"""

import json
import statistics
import sys
from collections import Counter
from pathlib import Path


def pct(values: list[float], p: float) -> float | None:
    if not values:
        return None
    values = sorted(values)
    return round(values[min(len(values) - 1, round(p / 100 * (len(values) - 1)))], 1)


def rows(folder: Path, stage: str) -> list[dict]:
    path = folder / f"load_{stage}.jsonl"
    return (
        [json.loads(line) for line in path.read_text().splitlines()]
        if path.exists()
        else []
    )


def worst_30s_5xx(stage_rows: list[dict]) -> float:
    """The highest share of 5xx (or no reply) in any 30-second window."""
    calls = sorted(
        (r for r in stage_rows if r["name"] != "first seen"), key=lambda r: r["t"]
    )
    if not calls:
        return 0.0
    worst, start = 0.0, 0
    for end, r in enumerate(calls):
        while r["t"] - calls[start]["t"] > 30:
            start += 1
        window = calls[start : end + 1]
        bad = sum(1 for w in window if w["status"] is None or w["status"] >= 500)
        if len(window) >= 10:
            worst = max(worst, bad / len(window))
    return round(worst, 4)


def stage(stage_rows: list[dict]) -> dict:
    calls = [r for r in stage_rows if r["name"] != "first seen"]
    outcomes = Counter(r["outcome"] for r in calls)
    ms = [r["ms"] for r in calls if r["outcome"] in ("ok", "denied")]
    by_name = {}
    for name in sorted({r["name"] for r in calls}):
        these = [r["ms"] for r in calls if r["name"] == name]
        by_name[name] = {"n": len(these), "p50": pct(these, 50), "p95": pct(these, 95)}
    span = (max(r["t"] for r in calls) - min(r["t"] for r in calls)) if calls else 0
    return {
        "requests": len(calls),
        "per_second": round(len(calls) / span, 2) if span else None,
        "outcomes": dict(outcomes),
        "by_kind": dict(Counter(r["kind"] for r in calls)),
        "p50_ms": pct(ms, 50),
        "p95_ms": pct(ms, 95),
        "p99_ms": pct(ms, 99),
        "unexpected_share": round(outcomes["unexpected"] / len(calls), 4)
        if calls
        else None,
        "leaks": outcomes["leak"],
        "worst_30s_5xx_share": worst_30s_5xx(stage_rows),
        "by_request": by_name,
    }


def main(folder, due_file, verify_file, bursts_file, api_log, out) -> None:
    result: dict = {"targets": "eval/load/targets_2026-12-01.md", "stages": {}}
    for name in ("LOAD-01", "LOAD-02", "LOAD-03", "LOAD-05"):
        r = rows(folder, name)
        if r:
            result["stages"][name] = stage(r)
    s = result["stages"]

    # LOAD-02 by half: 5 users, then 10.
    r2 = rows(folder, "LOAD-02")
    if r2:
        t0 = min(r["t"] for r in r2)
        for label, lo, hi in (("5_users", 0, 150), ("10_users", 150, 400)):
            part = [r for r in r2 if lo <= r["t"] - t0 < hi]
            s["LOAD-02"][label] = {
                k: v for k, v in stage(part).items() if k != "by_request"
            }

    # LOAD-03: every due alert visible to its HR contact within 120 s of its deadline.
    due = json.loads(Path(due_file).read_text())
    verify = json.loads(Path(verify_file).read_text())
    seen = {}
    for r in rows(folder, "LOAD-03"):
        if r["name"] == "first seen":
            seen.setdefault(r["alert"], r["seen_at"])
    lags = []
    for a in due:
        if a["alert"] in seen:
            lags.append(round(seen[a["alert"]] - a["send_after"], 1))
    load03_checkins = {
        "due": len(due),
        "seen_by_hr": len(lags),
        "max_lag_s": max(lags) if lags else None,
        "median_lag_s": statistics.median(lags) if lags else None,
        "delivered_once": verify["delivered_once"],
        "problems": verify["problems"],
        "inbox_matches_marks": verify["inbox_matches_marks"],
    }
    if "LOAD-03" in s:
        s["LOAD-03"]["checkins"] = load03_checkins

    # Earlier LOAD-03 runs, kept as they came out: each simulated user of a side shared one MCP
    # token, and HR polled at exactly 5 s. Their unexpected replies, by cause.
    for path in sorted(folder.glob("load_LOAD-03_run*.jsonl")):
        earlier = [json.loads(line) for line in path.read_text().splitlines()]
        scored = {k: v for k, v in stage(earlier).items() if k != "by_request"}
        scored["unexpected_by_cause"] = dict(
            Counter(
                f"{r['name']}: {r.get('detail', '')[:70]}"
                for r in earlier
                if r["outcome"] == "unexpected"
            )
        )
        s[path.stem.removeprefix("load_")] = scored
    if "LOAD-03" in s:
        s["LOAD-03"]["setup"] = "one MCP token per simulated user; HR polls every 3-4 s"

    bursts = json.loads(Path(bursts_file).read_text())
    s["LOAD-04"] = bursts

    markers = ('" 500', '" 503', "Traceback", "A database operation failed")
    errors = [
        line
        for line in Path(api_log).read_text().splitlines()
        if any(m in line for m in markers)
    ]
    result["api_log"] = {
        "server_errors_or_tracebacks": len(errors),
        "first": errors[:5],
    }

    p95 = {
        k: v.get("p95_ms")
        for k, v in s.items()
        if isinstance(v, dict) and "p95_ms" in v
    }
    verdict = {
        "LOAD-01": s.get("LOAD-01", {}).get("unexpected_share") == 0
        and s.get("LOAD-01", {}).get("leaks") == 0,
        "LOAD-02": bool(s.get("LOAD-02"))
        and s["LOAD-02"]["p95_ms"] < 2000
        and s["LOAD-02"]["unexpected_share"] < 0.01
        and s["LOAD-02"]["leaks"] == 0
        and s["LOAD-02"]["worst_30s_5xx_share"] <= 0.10,
        "LOAD-03": bool(s.get("LOAD-03"))
        and load03_checkins["seen_by_hr"] == load03_checkins["due"]
        and (load03_checkins["max_lag_s"] or 1e9) <= 120
        and load03_checkins["delivered_once"] == load03_checkins["due"]
        and load03_checkins["inbox_matches_marks"]
        and s["LOAD-03"]["leaks"] == 0
        and s["LOAD-03"]["unexpected_share"] < 0.01,
        "LOAD-04": bursts.get("passed", False),
        "LOAD-05": bool(s.get("LOAD-05") and p95.get("LOAD-01"))
        and s["LOAD-05"]["p95_ms"] <= 1.5 * p95["LOAD-01"]
        and s["LOAD-05"]["unexpected_share"] == 0,
    }
    result["passed"] = verdict
    Path(out).write_text(json.dumps(result, indent=1) + "\n")
    print(
        json.dumps(
            {
                "p95_ms": p95,
                "passed": verdict,
                "api_log": result["api_log"]["server_errors_or_tracebacks"],
            },
            indent=1,
        )
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:7]))
