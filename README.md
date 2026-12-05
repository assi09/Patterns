# Agentic Fitbit Data Analysis

EECE 503P/798S course project (Fall 2026) — Karim Assi, Jad Harakeh.

**The problem.** A supervisor controls how their team works (its meetings, its evenings, its
deadlines), and those conditions shape how the team sleeps and recovers. Yet a supervisor learns
that a team is being worn down late, indirectly, or never. Changing working conditions does more
than programs aimed at individuals. The evidence, and how often the problem showed up in our
real-data runs, are in [docs/problem.md](docs/problem.md).

**Patterns** gives a supervisor a weekly picture of how their team is doing, from the team's
Fitbit data. Members connect Google Health (and, if they want, Google Calendar) and join a team.
The supervisor sees:

- **the weekly report and Monday briefing:** what changed for the team, each claim backed by a
  computed statistic the supervisor can open, the team's meeting load beside it, and a playbook of
  team-level changes to try;
- **the team metric explorer:** daily figures and up to 26 metrics for a finished week, with
  their evidence. Older stored weeks contain the metrics available when the report was made;
- **weekly well-being and follow-up:** the team's average on the voluntary weekly WHO-5, and,
  after a team change, what followed over the next 7 days, each from at least 5 people.

Team figures come only from at least 5 people and never show one person's values. Two things
name a person, each under its own rule: **named weekly levels**, only for members who turn that
on themselves, and **check-in alerts**: when a member who opted in shows a sustained, extreme
change in their own data, the team's HR contact is asked to check in. The member is told first and
can stop it; HR sees the member's email address, never a value. **The supervisor never receives an
individual alert**, only team-level figures: Dr. Maya Romani (AUB Health and Wellness Center)
reviewed the rule on 2026-12-03 and recommended that biometric alerts go to the employee and HR
only, and her thresholds are in rule `checkin-v4` ([docs/escalation.md](docs/escalation.md),
[docs/expert-feedback.md](docs/expert-feedback.md)).

An **MCP server** lets Claude, Codex and other assistants read the same team figures, surveys
and follow-ups, and record team decisions and event changes, each confirmed in the app
([docs/mcp.md](docs/mcp.md)). A member can also turn on a one-night message that goes to them
only ([docs/escalation.md](docs/escalation.md#8-the-one-night-message-is-a-different-thing)). Code computes the figures and writes the briefing.
The briefing uses five fixed metric slots without model selection. The old highlight/event
selection path is retained for historical tests and a planned comparison, not production.

**The Monday investigation agent** ([docs/investigation-agent.md](docs/investigation-agent.md)):
after code makes each team's report, an agent investigates the week on its own with read-only
tools (the weeks around it, the team calendar, changes the team ran and what followed them, dated
notes, the team's own answers, the playbook) and writes "What the agent found" under the briefing,
in the app and through MCP (`agent_investigation`). Every finding is checked against the evidence
it cites before it is shown; the agent cannot write anything, suggests a team's own past change
again only when it was followed by a better week, and leaves every decision to the supervisor.
Evaluated on a golden set tuned apart from held-out cases: held out 27/34 with no wrong, private or
unsupported finding in any case; team-history cases 12/12 on fresh seeds. When load or recovery
moved, code says whether that lined up with the team's own activity (workouts, steps) or a busier
work calendar, so training is not read as overwork ([docs/load-sources.md](docs/load-sources.md)).
The sync reads each member's workouts from Fitbit's exercise log, so the team's own workouts are
named when they moved.

**Demo video** (4 min 42 s, silent, captioned): [docs/demo/patterns-demo.mp4](docs/demo/patterns-demo.mp4).
It shows the app, then Claude Code and Codex reading the same figures over MCP, then the monitoring
and deployment, all on production on 2026-12-04. The teams are real people from two public research
datasets (LifeSnaps and PMData, CC BY 4.0), grouped for the demo; the Fir team is made-up data.

The product became team-first on 2026-11-25 ([docs/pivot.md](docs/pivot.md)). The earlier
individual app (a chat about one's own data) is kept behind `FA_PERSONAL_FEATURES` (off) and
tagged `v0.9-personal`. What is true now, with every result: [docs/current.md](docs/current.md).

## Quickstart

The mock web app needs Node 22. The local whole-stack setup uses Python 3.12+, Node 22
and Docker. The container option below needs only Docker with Compose. Start each command
block at the repository root unless it says otherwise.

**1. The app alone, on made-up data** (no backend, no keys):

```bash
cd mobile && npm ci && npm run web     # http://localhost:8081
```

Sign in as `demo@patterns.app` / `demo-password`. Every screen works on the in-memory mock.

**2. The whole stack locally:**

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e "backend[dev]"
cp .env.example .env
# In .env: set FA_TOKEN_KEY (the generation command is in the file) and
# uncomment and set FA_ADMIN_EMAILS=["you@example.com"]. The fixed briefing needs no model key.
# Optional model-written report prose (--narrate) requires FA_OPENAI_API_KEY.
docker compose up -d db                       # Postgres on localhost:5433
alembic -c backend/alembic.ini upgrade head
uvicorn app.api.main:app --app-dir backend --reload   # API on :8000, its docs on /docs
```

In a second terminal, the app against that API:

```bash
cd mobile && npm ci && EXPO_PUBLIC_API_URL=http://127.0.0.1:8000 npm run web
```

Sign up in the browser with the email from `FA_ADMIN_EMAILS`, then approve it:
`python -m app.auth approve you@example.com`. Data comes from Google Health (Settings → Connect,
after the [Google sign-in setup](#google-health-sign-in-live-data)) or a Takeout export in
`FA_EXPORT_DIR`. For a local test, use the synthetic team below. It needs no provider account.

**A team to look at**, locally, with made-up members:

```bash
python -m app.auth set-role you@example.com supervisor
python -m app.teams demo-team --supervisor you@example.com --name "Demo team (synthetic data)" --lasting
python -m app.teams weekly --agent --no-email  # last full week's report, metric figures and briefing
python -m app.teams investigate                 # the investigation agent on each latest report (needs the model key)
```

Sign in again and open the Team tab to see the weekly report, briefing and metric explorer.
The fixed weekly briefing runs without an OpenAI key; the investigation agent ("What the agent
found") needs `FA_OPENAI_API_KEY` and `FA_TEAM_INVESTIGATION=true`, and without them the briefing
stands alone. The separate `--narrate` option requests
paid model-written report prose. To verify the same week through MCP, run the
[local synthetic team check](docs/mcp.md#try-a-local-read-with-the-synthetic-team).

**Or the whole stack in containers**, with nothing installed but Docker:

```bash
cp .env.example .env        # as above; optional, the stack starts without it
docker compose --profile app up --build
```

Postgres, the API on `http://localhost:8000` (the image Railway runs: migrations, then Uvicorn)
and the web app on `http://localhost:8081` (the export Vercel serves). Approve the first sign-up
with `docker compose exec api python -m app.auth approve you@example.com`. To make the
synthetic team and report, prefix each of the three `python -m` commands above with
`docker compose exec api`. To check persistence, stop the stack with
`docker compose --profile app down`, start it with `docker compose --profile app up -d`,
then sign in and open the same report again. Compose keeps its database in a named volume.

**3. Reproduce one normal report and one failure case.** After installing `backend[dev]`
in the virtual environment above, run these two synthetic fixtures from the repository root:

```bash
(cd backend && ../.venv/bin/python -m pytest -q \
  tests/test_team_reports.py::test_a_report_holds_aggregates_with_every_figure_from_its_evidence \
  tests/test_team_reports.py::test_too_few_people_with_data_withhold_the_report)
```

Expect `2 passed`. The first case checks the seven-person report against its stored evidence.
The second checks that the app withholds figures and evidence when only four people contribute.

With Docker alone, build the API image as in the container quickstart (or run
`docker compose build api` for this checkout). Then run the two cases from the repository root:

```sh
docker compose run --rm report-check
```

The disposable container uses the API image's dependencies, installs pytest and reads the
current checkout. Each case gets a temporary SQLite database and a separate result.

**The full CI checks:**

```bash
(source .venv/bin/activate && cd backend && ruff check . && ruff format --check . && pytest -q -n auto)
(cd mobile && npm run lint && npm run typecheck && npm test && npx expo export --platform web)
```

`-n auto` runs the backend tests in parallel on every core. The 3,530 tests take about 33 minutes
one at a time and about 15 minutes on 4 cores. CI runs every one on every pull request, split
across four runners (about 7 minutes); each run is listed under the repository's Actions tab.

For a quicker local check (about 9.5 minutes on 4 cores, less with more cores), run the team
product's tests without the 29 statistical tests that repeat a check over many random seeds:

```bash
(source .venv/bin/activate && cd backend && pytest -q -n auto -m "not slow and not personal")
```

An agent whose commands are stopped after a few minutes can run the suite in four parts, one
after another: `FA_TEST_SHARD=1/4 pytest -q -n auto`, then `2/4`, `3/4` and `4/4`. How the sets
were chosen and how long each takes are in [docs/testing.md](docs/testing.md).

**4. The evaluation.** The current results, each with the revision it was measured on, are in
[docs/current.md](docs/current.md). Methods and the command behind each result are in
[docs/evaluation.md](docs/evaluation.md) and [docs/test-results.md](docs/test-results.md).
The local checks above run without a model subscription. Some team MCP evaluations and
older chat scripts in `eval/` use paid models. Read [docs/costs.md](docs/costs.md) before running them.
The deployed setup (Railway and Vercel) is in [docs/deployment.md](docs/deployment.md), the API
in [docs/api.md](docs/api.md).

[Expert feedback](docs/expert-feedback.md) separates team-reported meetings from measured
results. The [alert review packet](docs/alert-thresholds-for-review.md) records the rule and
questions sent for review; Dr. Romani's written answers of 2026-12-03 are quoted in
[expert-feedback.md](docs/expert-feedback.md). She called the experimental weekly score's
weights ([PR #300](https://github.com/assi09/Patterns/pull/300)) "all reasonable".

## Repository layout

| Path | Contents |
|---|---|
| `backend/` | FastAPI service: data ingestion, analysis tools, agent, API |
| `mobile/` | Expo (React Native) app for iOS, Android and web |
| `eval/` | Evaluation scripts for check-in alerts, weekly reports, the explorer, MCP and the individual chat. Model costs are documented in [docs/costs.md](docs/costs.md). |
| `docs/` | [Current state](docs/current.md) (start here), [what is left](docs/plan.md), [status log](docs/status.md), [teams](docs/teams.md), [check-in alerts](docs/escalation.md), [MCP](docs/mcp.md), [API reference](docs/api.md), [architecture](docs/architecture.md), [evaluation](docs/evaluation.md), [deployment](docs/deployment.md), [expert feedback](docs/expert-feedback.md), [alert review](docs/alert-thresholds-for-review.md), [load-label extension, offline only](docs/extensions/load-label.md) |

## Contributing

Work goes through short-lived branches and pull requests into a protected `main`. See
[AGENTS.md](AGENTS.md) for the workflow, the verification checklist and the project's rules; AI
coding agents read it automatically (`CLAUDE.md` points to it).

## Data and privacy

Personal Fitbit exports (Google Takeout) are **never committed**. Unzip an export into `Takeout/`
(git-ignored) and point `FA_EXPORT_DIR` at it to run the pipeline locally.

## Setup

### Backend

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e "backend[dev]"
(cd backend && pytest -q -n auto)
```

Run the API on a local export. Run it **from the repository root** with the virtual environment
active; the export path is relative to where you run it. Settings can also go in `.env` (see
`.env.example`).

```bash
source .venv/bin/activate
FA_EXPORT_DIR=Takeout FA_TIMEZONE=Asia/Beirut uvicorn app.api.main:app --app-dir backend --reload
```

It listens on `http://127.0.0.1:8000`. Interactive API docs are at `/docs`. Team, data and
Google endpoints need a signed-in, approved account (see *Accounts* below).

### Accounts

People sign up with an email and password. Addresses on the configured pilot invite list are approved at sign-up. Other sign-ups wait for the owner.
Put the owner's email in `.env` as `FA_ADMIN_EMAILS=["you@example.com"]`, then:

```bash
python -m app.auth pending                    # sign-ups waiting
python -m app.auth approve you@example.com    # also how the owner approves their own account
python -m app.auth set-password you@example.com   # sets a password (asked without echo)
python -m app.auth set-role you@example.com supervisor   # may create teams (or: member)
python -m app.teams demo-members <team code>   # made-up members to try a team report locally
```

`set-password` is how the owner claims the account `python -m app.sync pull` created, and how a
forgotten password is replaced until there is a reset by email. Approving someone does not add
them as a Google test user: do that in the Google Cloud console too.

### Database

Postgres runs in Docker for local development (port 5433, so it does not clash with a Postgres
already on 5432). Schema changes are Alembic migrations in `backend/migrations/`.

```bash
docker compose up -d db                       # start Postgres
alembic -c backend/alembic.ini upgrade head   # create or update the tables
```

Tests do not need Postgres: they build a SQLite database by running the same migrations.

### Google Health sign-in (live data)

Live data comes from the Google Health API. It needs a Google Cloud project of your own:

1. Create a project and enable the **Google Health API**.
2. Under **Google Auth Platform**, create the consent screen (audience **External**, status
   **Testing**) and add the Google account your Fitbit uses as a **test user**.
3. Under **Data access**, add the read-only scopes `googlehealth.activity_and_fitness`,
   `googlehealth.health_metrics_and_measurements`, `googlehealth.sleep` and
   `googlehealth.nutrition` (each `https://www.googleapis.com/auth/<scope>.readonly`).
4. Under **Clients**, create an OAuth client of type **Desktop app** and put its ID and secret in
   `.env` as `FA_GOOGLE_CLIENT_ID` and `FA_GOOGLE_CLIENT_SECRET`.

Then, from the repository root:

```bash
source .venv/bin/activate
python -m app.sync connect      # signs in through the browser
python -m app.sync check        # confirms each kind of data can be read
python -m app.sync compare --export Takeout   # how closely the API matches a Takeout export
python -m app.sync pull --email you@example.com  # store the last 120 days in the database
```

The sign-in is stored in `data/google_token.json` (git-ignored, readable only by you). These
scopes are restricted, so the app stays in Testing mode: only test users can sign in, and Google
expires the sign-in after 7 days, after which `connect` has to be run again.

**From the app** (any approved person): Settings → *Google Health* → **Connect**. This needs
`FA_TOKEN_KEY` in `.env` (see `.env.example`), and the browser and the API on the same machine:
Google sends the browser back to `FA_PUBLIC_URL/google/callback` (`http://127.0.0.1:8000` by
default), which phones can only reach once the backend is deployed.

**Logging food and workouts** (individual side only, off unless `FA_PERSONAL_FEATURES=true`; from the Ask screen): the agent prepares a draft, and nothing is
written to Google until the person confirms it in the app. Writes also need
`FA_GOOGLE_WRITES_ENABLED=true` in `.env` (off by default) and the write-only scope
(`googlehealth.nutrition.writeonly` or `googlehealth.activity_and_fitness.writeonly`), which the
app asks for the first time someone logs. Add both scopes to the consent screen's data access.
Any of Google's workout types can be logged; the server adds what the tracker recorded during it
(calories, heart rate and zones, and steps, distance or swim lengths where Fitbit records them).
See [docs/legacy/workouts.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/workouts.md).

### Mobile app

Requires Node 22. The app runs on mock data by default (sign in as `demo@patterns.app` /
`demo-password`, a made-up owner). Set `EXPO_PUBLIC_API_URL` (e.g. `http://127.0.0.1:8000`) to use
a running backend: accounts, teams, data and Google come from it.

```bash
cd mobile
npm install
npm start             # then scan the QR code with the Expo Go app (iOS/Android)
npm run web           # web version in the browser
npm run lint && npm run typecheck && npm test
```

To try it on a phone that is not on the same Wi-Fi (for example a friend's), run
`npx expo start --tunnel` and have them scan the QR code with Expo Go.
