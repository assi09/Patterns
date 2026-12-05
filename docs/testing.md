# Running the backend tests

The backend has 3,530 tests (`main` at `0568776`, 2026-12-05: all passed in CI run 47506683836). One at a time they take about 33 minutes, mostly in
the team product's statistical tests, which repeat over many random seeds on purpose (AGENTS.md).
So the tests run in parallel, and CI also splits them across four runners.

## Commands

From `backend/`, with the virtual environment active:

| What | Command | Tests |
|---|---|---|
| Everything, as CI runs it | `pytest -q -n auto` | 3,530 |
| The team product only | `pytest -q -n auto -m "not personal"` | 1,868 |
| **Quick check**: the team product without its many-seed statistical tests | `pytest -q -n auto -m "not slow and not personal"` | 1,834 |
| The retired individual app only | `pytest -q -n auto -m personal` | 1,662 |
| The many-seed statistical tests only | `pytest -q -n auto -m slow` | 34 |
| One CI shard (1 to 4) | `FA_TEST_SHARD=1/4 pytest -q -n auto` | about a quarter of the time |

The marks combine with a shard: `FA_TEST_SHARD=1/4 pytest -q -n auto -m "not slow"`. An agent
whose commands are stopped after a few minutes can run the four shards one after another; each
is about a quarter of the run.

`-n auto` (pytest-xdist, in `backend[dev]`) starts one worker per core. Tests can run side by
side because each builds its own SQLite database, and each Postgres test creates and drops its
own database. The Postgres tests run only when `FA_TEST_POSTGRES_URL` is set, as in CI.

## Measured times

| Run | Where | Time |
|---|---|---|
| Everything, one test at a time (before) | CI, 1 core | 33 min 30 s (run 47363251129) |
| Everything, in parallel | CI, 4 cores | 20 min 10 s (run 47381041325) |
| Everything, 4 shards in parallel (now) | CI, 4 runners × 4 cores | 7 min 1 s from start to the `backend` check (run 47390539013): shards 3 min 16 s to 5 min 41 s, 3,499 passed, coverage 95% |

Without coverage or Postgres, as on a reader's own machine (run 47425932361, one 4-core runner
per row, main at `13cbfa9`; installing `backend[dev]` took 25 to 28 s):

| Set | Passed | Skipped (Postgres) | Time |
|---|---|---|---|
| Everything | 3,483 | 16 | 15 min 10 s |
| The team product only | 1,821 | 16 | 17 min 19 s |
| Quick check (`not slow and not personal`) | 1,787 | 16 | 9 min 34 s |

Each row is one run on a different runner, and runners vary: the team set took longer than
everything here, though it is a subset. A machine with more cores is faster in proportion; the
tests use one worker per core.

The two slowest tests are team tests that must stay: a team where nothing changed rarely shows a
lasting change (`test_team_scan.py`, about 4 minutes on CI), and calm people almost never raise
a check-in alert (`test_checkin.py`, about 3.5 minutes). A shard cannot finish faster than its
slowest test.

## Which tests are the individual app's

The individual app (the chat, its experts, memory, logging, reminders from the chat and smart
alarms) was retired on 2026-11-25 ([pivot.md](pivot.md)). Its code stays, off behind
`FA_PERSONAL_FEATURES`, and so do its tests: CI runs every one, and the required `backend` check
fails if any fails. The `personal` mark only lets a reader test the team product on its own.

The 934 test functions (1,662 cases) in `backend/tests/legacy_tests.txt` were chosen on
2026-12-04 from a CI run that recorded which lines of app code each test executes (CI run
47381041325, main at `4d0d53a`):

1. **Individual-only code**: the modules that only the individual app runs: `app/actions`,
   `app/knowledge`, `app/outside.py`, `app/oracle.py`, `app/pilot_report`, the smart-alarm
   detectors and their explanations, the chat, actions, memory and alarms API routes, and the
   parts of `app/agent` that team code does not use. The model client, the claim checker, the text
   sanitizer, traces, facts, context and presentation in `app/agent` are shared and count as
   team code.
2. **Team tests**: 1,651 tests execute no individual-only code (76 of them no app code at all).
   They are never listed.
3. **Candidates**: the 1,848 tests that execute individual-only code. A candidate stays in the
   team run when it is the only test covering some line of team or shared code (98 tests), or
   when it is about security, privacy, isolation, injection, sign-in, tokens, migrations,
   Postgres, concurrency, or the switch that turns the individual side off (40 tests).
4. **By function**: a parametrized case's id can depend on how its values print, so the list
   names test functions. A function is listed only when every one of its cases was legacy; 15
   functions with a mix stay in the team run.

So the team run covers every line of team and shared code that the full suite covers. A test
that is not listed counts as the team product's, so a new test is never left out. When every test
file is collected and the list names a test that no longer exists, pytest stops with an error, so
the list cannot go stale silently.

## Which tests are slow

`backend/tests/slow_tests.txt` lists 29 team test functions (34 cases) that repeat a check over
20 to 600 random seeds or made-up teams, to show a rate: false alarms stay rare when nothing
changed, and planted changes are usually found. They were chosen on 2026-12-04 from CI run
47381041325: team test functions (not in `legacy_tests.txt`) that loop over at least 20 seeds
and took at least 3 s. Together they took 866 s of the suite's 3,862 s. No test about security,
privacy, sign-in or isolation is listed. They run in CI like every other test; the mark only
lets a quick local check skip them. A stale entry stops pytest with an error, as for the legacy
list.

## CI

`.github/workflows/backend.yml` runs:

- `lint`: `ruff check` and `ruff format --check`;
- `tests 1/4` to `tests 4/4`: each runs its share of the test files (`FA_TEST_SHARD`), in
  parallel, with coverage. Files go to the least-loaded shard, longest first, using the times in
  `backend/tests/file_seconds.json` (measured in run 47381041325; a new file counts as 5 s);
- `backend`, the required check: it fails unless the lint and all four shards passed, then
  combines the shards' coverage and applies the floor in `pyproject.toml`. It runs even when a
  shard fails, because a skipped required check would let a merge through.
