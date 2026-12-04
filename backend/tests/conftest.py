"""Shared test setup.

The individual side is off by default since the move to teams (app/api/features.py), but its
code is kept and must keep working, so its tests run with it on. Tests of the switch itself turn
it off again. No test reports to a real Sentry project, even with `FA_SENTRY_DSN` in a local
`.env`: tests of Sentry build their own settings and keep events in memory.

Tests marked `personal` (listed in legacy_tests.txt) cover only the retired individual app; tests
marked `slow` (listed in slow_tests.txt) are the team's many-seed statistical tests. CI runs both.
How the lists were made and how to run without them is in docs/testing.md.
"""

import json
import os
from pathlib import Path

import pytest

from app.config import settings


@pytest.fixture(autouse=True)
def personal_features_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "personal_features", True)


@pytest.fixture(autouse=True)
def no_real_sentry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "sentry_dsn", None)


# --- Marks from the test lists, and CI's shards -----------------------------------------------

HERE = Path(__file__).parent
LISTS = {"personal": HERE / "legacy_tests.txt", "slow": HERE / "slow_tests.txt"}
FILE_SECONDS = HERE / "file_seconds.json"


def _listed(path: Path) -> set[str]:
    lines = path.read_text().splitlines()
    return {line for line in lines if line and not line.startswith("#")}


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Mark the listed tests `personal` or `slow`, then keep this CI shard's files only.

    Runs first, so `-m "not personal"` and `-m "not slow"` see the marks. When every test file
    was collected, a listed test that no longer exists is an error: a list must not go stale
    silently. A test in neither list counts as the team product's and runs in every set.
    """
    # Listed by test function: a parametrized case's id can depend on how its values print.
    collected = {item.nodeid.split("[")[0] for item in items}
    every_file = {f"tests/{p.name}" for p in HERE.glob("test_*.py")}
    all_collected = every_file <= {item.nodeid.split("::")[0] for item in items}
    for mark, path in LISTS.items():
        listed = _listed(path)
        for item in items:
            if item.nodeid.split("[")[0] in listed:
                item.add_marker(getattr(pytest.mark, mark))
        gone = sorted(listed - collected) if all_collected else []
        if gone:
            raise pytest.UsageError(
                f"tests/{path.name} lists {len(gone)} tests that do not exist, e.g. {gone[0]}"
            )
    shard = os.environ.get("FA_TEST_SHARD")
    if shard:
        mine = _shard_files(sorted(every_file), shard)
        keep = [item for item in items if item.nodeid.split("::")[0] in mine]
        config.hook.pytest_deselected(items=[i for i in items if i not in keep])
        items[:] = keep


def _shard_files(files: list[str], shard: str) -> set[str]:
    """Files for shard `i/n` (1-based): longest first, each to the least-loaded shard.

    Times come from a measured run (file_seconds.json); a file it does not know counts as 5 s.
    Every shard sees the same files in the same order, so together they run each file once.
    """
    index, count = (int(x) for x in shard.split("/"))
    if not 1 <= index <= count:
        raise pytest.UsageError(f"FA_TEST_SHARD={shard}: expected i/n with 1 <= i <= n")
    seconds = json.loads(FILE_SECONDS.read_text())
    load = [0.0] * count
    owner: dict[str, int] = {}
    for file in sorted(files, key=lambda f: (-seconds.get(f, 5.0), f)):
        target = load.index(min(load))
        owner[file] = target
        load[target] += seconds.get(file, 5.0)
    return {f for f, o in owner.items() if o == index - 1}
