"""Run the ten planned fault scenarios against synthetic test fixtures, with per-case evidence.

From the repo root: .venv/bin/python scripts/qa_failure_scenarios.py
Artifacts stay in git-ignored data/. Application code must match the selected candidate.
"""

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CANDIDATE = "4eea6c0d2952806ac6815be98b60784476953c07"
MANIFEST = Path(__file__).with_name("qa_failure_cases.json")


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=ROOT, text=True).strip()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", help="one CHAOS id; omit to execute every case")
    args = parser.parse_args()
    cases = json.loads(MANIFEST.read_text())
    if args.only:
        cases = [case for case in cases if case["id"] == args.only]
        if not cases:
            parser.error("Unknown case id")
    changed = git(
        "diff", "--name-only", CANDIDATE, "--", "backend/app", "backend/migrations"
    )
    if changed:
        parser.error("Application or migrations differ from the frozen QA candidate")

    run_id = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    folder = ROOT / "data" / "qa-2026-11-28" / "faults" / run_id
    folder.mkdir(parents=True, exist_ok=False)
    folder.chmod(0o700)
    env = os.environ.copy()
    for key in (
        "FA_OPENAI_API_KEY",
        "FA_TYPESAFE_API_KEY",
        "FA_EMAIL_API_KEY",
        "FA_SENTRY_DSN",
        "FA_GOOGLE_CLIENT_SECRET",
    ):
        env.pop(key, None)
    env["FA_EMAIL_BACKEND"] = "outbox"
    env["FA_GOOGLE_WRITES_ENABLED"] = "false"
    result = {
        "candidate": CANDIDATE,
        "harness_head": git("rev-parse", "HEAD"),
        "manifest_sha256": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
        "started_at": datetime.now(UTC).isoformat(),
        "python": platform.python_version(),
        "surface": "pytest fixtures; mocked providers; SQLite except where explicitly stated",
        "cases": [],
    }
    for case in cases:
        xml_path = folder / f"{case['id']}.xml"
        log_path = folder / f"{case['id']}.log"
        xml_path.unlink(missing_ok=True)
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-q",
            *case["tests"],
            f"--junitxml={xml_path}",
        ]
        started = time.perf_counter()
        with log_path.open("w") as log:
            try:
                run = subprocess.run(
                    command,
                    check=False,
                    cwd=ROOT / "backend",
                    env=env,
                    stdout=log,
                    stderr=log,
                    timeout=180,
                )
                exit_code = run.returncode
            except subprocess.TimeoutExpired:
                exit_code = 124
        counts = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
        if xml_path.exists():
            for test in ET.parse(xml_path).getroot().iter("testcase"):
                counts["tests"] += 1
                for field in ("failure", "error", "skipped"):
                    if test.find(field) is not None:
                        counts[
                            {"failure": "failures", "error": "errors"}.get(field, field)
                        ] += 1
        passed = (
            exit_code == 0
            and counts["tests"] > 0
            and not any(counts[field] for field in ("failures", "errors", "skipped"))
        )
        row = {
            **case,
            "status": "pass" if passed else "fail",
            "exit_code": exit_code,
            "seconds": round(time.perf_counter() - started, 3),
            "counts": counts,
            "log": log_path.name,
            "junit": xml_path.name,
        }
        result["cases"].append(row)
        (folder / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
        print(f"{case['id']}: {row['status']} ({counts})", flush=True)
    result["finished_at"] = datetime.now(UTC).isoformat()
    result["pass"] = all(case["status"] == "pass" for case in result["cases"])
    (folder / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
