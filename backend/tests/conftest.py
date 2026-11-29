"""Shared test setup.

The individual side is off by default since the move to teams (app/api/features.py), but its
code is kept and must keep working, so its tests run with it on. Tests of the switch itself turn
it off again. No test reports to a real Sentry project, even with `FA_SENTRY_DSN` in a local
`.env`: tests of Sentry build their own settings and keep events in memory.
"""

import pytest

from app.config import settings


@pytest.fixture(autouse=True)
def personal_features_on(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "personal_features", True)


@pytest.fixture(autouse=True)
def no_real_sentry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "sentry_dsn", None)
