# Architecture

This document covers the parts of the design that are settled. Since 2026-11-25 the product is
the team ([pivot.md](pivot.md)): its parts are in [The team product](#the-team-product) below.
The individual side (the chat, its experts and verifier, memory, confirmed logging) is kept in the
code behind `FA_PERSONAL_FEATURES` (off); its sections are marked as such and describe how it
worked when it was on.

## Principle

The agent decides **what to investigate**; deterministic code does **all the computing and checking**.
Every statement in a report or chat answer must cite an `Evidence` record produced by a tool, and a
verifier rejects statements it cannot match to one. In the team product the rule is stricter:
every team figure, change call, check-in alert and coach check is computed by code. Code computes
the figures and writes the briefing. The model can select highlights when there are several
priority findings and judge whether two team events are similar (an upcoming note and a past one
that was followed by a measured change). An outside assistant (through MCP) reads computed
results and can only propose records a person then confirms in the app.

## Components

```
 Mobile app (Expo, web) ─── HTTPS + bearer session ───┐
 Claude, Codex (MCP) ────── OAuth or personal token ──┤
                                                      ▼
                                               API (FastAPI) + background thread
     ┌─────────────────────┬─────────────────────┬────┴───────────────┬──────────────────────┐
     ▼                     ▼                     ▼                    ▼                      ▼
 Google Health API    Google Calendar       Team statistics      Check-in rule          Postgres
 (each member,        (daily meeting        (k = 5, BH across     (after each sync,      users, teams,
  every 3 h)           counts, 30 min)       metrics)               code only)             daily metrics,
     │                     │                     │                    │                 reports, figures,
     ▼                     ▼                     ▼                    ▼                 alerts, decisions
 daily table, one source per history ──► weekly report, briefing, explorer, coach ──► Team tab, MCP,
                                                                                      Monday email (Resend)
```

| Component | Location | Status |
|---|---|---|
| Takeout ingestion | `backend/app/ingest/takeout.py` | done (legacy layout; newer exports lack `Global Export Data`) |
| Google Health sign-in | `backend/app/sync/google_auth.py`, `connections.py` | the owner's CLI (loopback OAuth, token file `0600`), and each person's web sign-in from the app (PKCE, token encrypted in `google_connections`) |
| Google Health API client | `backend/app/sync/client.py` | done: paging, roll-up windows, retries |
| API data → daily table | `backend/app/sync/daily.py` | done, verified against Takeout ([metrics.md](metrics.md#from-the-google-health-api)) |
| Database | `backend/app/db/`, `backend/migrations/` | users and roles, Google Health and Calendar connections, daily metrics, sync runs, teams and memberships, team reports and stored team figures, notes, team changes and decisions, check-in alerts and their log, the one-night message setting, weekly WHO-5 answers, action observation dates and helpfulness ratings, event revisions, MCP tokens and held submissions; the individual side's chat, evidence, findings and memory tables stay |
| Live data → database | `backend/app/sync/pull.py`, `connections.py` | `python -m app.sync pull`, and background syncs started from the app (whole history first, then the last 3 days) |
| Analysis tools and `Evidence` | `backend/app/analysis/` | describe, coverage, compare_windows, trend, correlate |
| Screen and templated report (the no-LLM baseline) | `backend/app/analysis/screen.py`, `report.py` | done |
| Synthetic data with planted effects | `backend/app/synthetic.py` | done |
| General agent, verifier, readable findings | `backend/app/agent/` | done |
| Experts and consult | `backend/app/agent/experts.py` | sleep, recovery, activity and nutrition; nutrition can propose food logs and use food lookup |
| Recovery score | `backend/app/analysis/` | implemented in `day.py` (`recovery_score`, `with_scores`); validation against user check-ins remains open |
| Router and the ask flow | `backend/app/agent/router.py`, `ask.py` | Jev with keyword fallback; LLM router for the evaluation |
| Context builder | `backend/app/agent/context.py` | conversation history, attachments, cited evidence and selected memory |
| Accounts | `backend/app/auth/`, `backend/app/api/auth.py` | email and password (scrypt), sessions as hashed tokens, owner approval or a configured pilot invitation, `python -m app.auth` |
| API | `backend/app/api/` | auth, `/teams/*` (reports, metrics, evidence, notes, changes, HR invitation, WHO-5 answers and survey averages, action follow-ups), `/checkins/*`, `/me/unusual-night`, `/google/*`, calendar, MCP tokens; a person's own data only to that person, a team's only as aggregates from at least 5 people ([api.md](api.md)) |
| Mobile app | `mobile/` | landing, sign-up and sign-in, waiting for approval, Access requests (owner); Today (members), Team, its metric explorer and evidence (supervisors), Check-ins (supervisors and HR), Inbox, Settings (teams, consent, connections, MCP tokens) |
| Advice guard and the Jev client | `backend/app/agent/guard.py`, `jev.py` | checks shown text by meaning |
| Evaluation suite | `eval/` | PHIA and baselines, planted-effect tests, router, RAG, verifier, team and conversation evaluations; [results](evaluation.md) |
| The individual side's switch | `backend/app/api/features.py`, `mobile/src/lib/features.ts` | done (#234): `FA_PERSONAL_FEATURES`, off; the individual endpoints answer 404 and its background jobs stop; the account tells the app |
| Check-in alerts | `backend/app/teams/checkin.py`, `backend/app/api/checkins.py` | done (#235; rule `checkin-v2` since #269, `checkin-v3` without the stress score since 2026-12-01; `checkin-v4`, Dr. Romani's thresholds and HR only, on its branch 2026-12-03, not deployed): the rule after each successful sync, one hour for the person, delivery and access by the current role holder, an append-only log, consent tied to the rule's version ([escalation.md](escalation.md)) |
| Google Calendar | `backend/app/sync/calendar.py`, `backend/app/analysis/team_calendar.py` | done (#238–#243): daily meeting counts under the source `google_calendar`, its own sign-in, the team's meeting load from at least 5 people |
| Team statistics and the weekly report | `backend/app/analysis/team.py`, `backend/app/teams/reports.py` | done: per-metric medians and change calls from at least 5 members, stored per team and week ([teams.md](teams.md)) |
| Monday briefing, coach and playbook | `backend/app/teams/briefing.py`, `coach.py`, `playbook.py`, `agent.py` | done: since 2026-12-01 five fixed metric slots, no model selection ([fixed-five-brief.md](fixed-five-brief.md)); calendar beside wellbeing, team changes started by the supervisor, outcomes as what followed |
| Weekly WHO-5 and action follow-up | `backend/app/teams/wellbeing.py`, `followup.py` | done (#307): voluntary weekly WHO-5 averaged from at least 5 respondents; five measured changes over a fixed 7 days after a team change, with optional helpfulness ([who5.md](who5.md)) |
| Team metric explorer | `backend/app/teams/explorer.py` | done (#267): 24 metrics a week, 26 since 2026-12-01 (breathing rate and skin temperature), figures made once per team-week and kept ([team-metrics.md](team-metrics.md)) |
| Team memory | `backend/app/teams/history.py`, `outcome.py` | done (#263, #264): decisions, events and past cases with dated evidence ([change-memory.md](change-memory.md)) |
| MCP server | `backend/app/harness/` | done (#242, #244): OAuth and hashed personal tokens, 19 role-scoped tools, held submissions; event changes held until confirmed (`teams/event_changes.py`) and sent check-in alerts only with separate consent (`teams/assistant_alerts.py`), #307 ([mcp.md](mcp.md)) |

## The team product

**Roles.** A *member* connects Google Health (and optionally Google Calendar), joins a team with
its code and agrees, or not, to share named weekly levels and to check-in alerts. A *supervisor*
creates teams and sees only aggregates. The team's *HR contact*, invited by the supervisor, sees
only check-in alerts. The owner approves accounts.

**Data in.** Every 15 minutes the background thread syncs each connected member whose last
Google Health sync is over 3 hours old, and calendars every 30 minutes; the app also syncs when
opened. Each sync writes the daily table under its own source. After a successful sync, the
check-in rule runs for that member if they agreed to the current rule's wording.

**Weekly.** A Railway cron job (`python -m app.teams weekly --agent --scheduled`, Mondays 06:00 UTC) makes
each team's report for the last full week: per metric, the members with enough data in the week
and its 28-day baseline; a figure only from at least 5; "changed" from a one-sample t-test on
standardized changes with Benjamini-Hochberg across the report's 9 metrics. The briefing picks
priorities in code and adds the calendar and the coach's checks. With `--agent`, the model can
select highlights when there are several priority findings and judge whether two team events are
similar; without `--agent` no briefing is made. The report is stored and emailed (Resend).

**Reading.** The Team tab shows the report, briefing, meeting load and the metric explorer; every
figure opens its evidence (counts and the median, never one person's value). The explorer's
figures are made by the weekly job or when a week is first opened, then kept, so a later sync never
changes what a supervisor already saw. MCP tools return the same results and evidence ids as the
app; a member's send-ins (calendar days, a team event) and an assistant's recorded decision are
held until the person approves them in the app; a team event is screened like a note typed there.

**Check-in alerts** are code only, with one hour for the member to send or stop, then the current role
holders are asked to check in with the member by name: the inbox message and email carry no name, and
the name is shown on the Check-ins screen only, never a metric, value or reason
([escalation.md](escalation.md)).

**Team boundaries**

| Agentic | Deterministic | Human-controlled |
|---|---|---|
| selecting the briefing's highlights when there are several priority findings; judging whether two team events are similar; an outside assistant choosing what to ask through MCP | sync, team statistics and the k = 5 floor, change calls, the explorer's figures, the check-in rule, the coach's checks, note screening, authorization | a member's consents and sending or stopping a check-in; the supervisor starting a team change and confirming a recorded decision; approving send-ins |

### Ingestion

Reads a Google Takeout ("Google Health") export into one row per local calendar day and one column
per metric (see [metrics.md](metrics.md) for every column and its Fitbit source). Intraday data is
bucketed by the user's timezone; profile and account files are never opened. Malformed exports
raise `IngestError` instead of producing partial data silently.

### Live sync (Google Health API)

The Fitbit data comes live from the Google Health API (v4). Sign-in is Google's loopback OAuth
flow for desktop apps, with four read-only scopes (activity and fitness, health metrics, sleep,
nutrition); the refresh token is stored in `data/google_token.json`, readable only by its owner.
The Google Cloud project's OAuth app stays in **Testing** mode, because health scopes are
restricted: only listed test users can sign in, and Google expires the sign-in after 7 days, which
surfaces as `ReconnectNeeded`. Each person connects from the app instead: the browser signs in to
Google and returns to the API's `/google/callback`, which stores the token encrypted with
`FA_TOKEN_KEY` and syncs in the background. Locally the callback is a loopback address; from a
phone it needs the deployed backend on a public HTTPS address.

The client lists data points across pages and fetches daily roll-ups in the windows the API
accepts; rate limits, server errors and network failures are retried with backoff. The mapping
fills the same columns as Takeout, so everything downstream is source-independent, with one rule:
**a history comes from one source**. The API's sleep is Google's current algorithm, the legacy
export's is the old one (about 38 minutes a night apart), so mixing them would fake a change.

### Storage

Postgres (Docker locally, managed when deployed), schema changes as Alembic migrations, SQLite in
tests. Daily metrics are stored one row per user, source, day and metric, so new metrics (such as
nutrition) need no migration. Every table holding a person's data has a `user_id`, and every query
filters on it. Tables for later features are added by migration when the feature is built.

A person can have multiple conversations. Each chat message belongs to its user, and messages in a thread carry its conversation ID. The thread stores each question with its attachment,
and each answer with its verified claims, who answered, whether the router chose them, whom they
consulted, whether it was refused, and the run id that links it to its trace. **Only evidence a
verified claim cites is stored** (`evidence`, once per id), so the app can show it and a follow-up
can cite it without recomputing; everything else a run computed can be recomputed from the data.
Both are deleted with the person. Each answer also stores its cost. The spend ledger preserves charges when someone deletes a conversation.

Accounts are `users` (email, scrypt password hash, `pending`/`approved`/`rejected`) and
`auth_sessions` (only a SHA-256 hash of each session token). A person's Google token is in
`google_connections`, encrypted, never in plain text.

### Analysis tools

Pure functions over the daily table. Each validates its arguments (`ToolError` on bad input),
computes on non-missing days only, and returns an `Evidence` record with:

- a unique `id` that claims cite,
- the tool name, metrics and date windows used,
- the sample size `n` and a `sufficient` flag (false below a per-tool minimum number of days),
- the computed statistics.

Methods are chosen for short, noisy personal data: Mann-Whitney U with Cliff's delta for window
comparisons, Theil-Sen slopes with Kendall's tau for trends, and Spearman correlation across lags
with a Bonferroni adjustment for the lags tried.

The individual side's design (the per-person screen and report, the agent, the verifier, confirmed actions, memory and context, and its boundaries) is in [legacy/architecture-individual.md](legacy/architecture-individual.md).

## Data and privacy

The repository is public. Personal exports live under `data/` or `Takeout/`, both git-ignored, and
are never committed; so are `.env` (the OAuth client ID and secret, the token encryption key) and
the owner's Google sign-in token in `data/`. Passwords are stored as scrypt hashes, session tokens
as hashes, Google tokens encrypted, MCP tokens as hashes; no request returns another person's
data. A supervisor sees a team's figures only from at least 5 people and never a member's value;
HR sees only that a check-in was asked for, and by whom, on the Check-ins screen. The analysis
LLM receives aggregated statistics, never raw sensor rows or account data. The logging
flow also needs user-supplied entry details; optional photo estimation has the separate consent
and retention requirements above. Tests and evaluation use the synthetic generator, whose
baselines are generic values, not taken from any real export.
