# Monitoring: Prometheus and Grafana

How the deployed API is watched while the pilot runs. Three views, each for what it is good at:

> **For the team product (since 2026-11-25).** Built while the individual chat was on, so much of
> what is below measures the chat. Still meaningful now: the API and database being up, requests,
> 5xx errors, Google syncs and reconnects, accounts waiting for approval, spending (the Monday
> briefing's model calls), Sentry, and the alerts on those. For the chat only, so quiet now:
> answers, verifier rejections, tool errors, thumbs, daily chat caps, morning check-ins and
> evening answers (`patterns_check_ins` counts those, **not** check-in alerts), and the
> Operations page. **For the team product itself** (since 2026-11-29): whether the Monday job's
> scheduled run finished; that week's reports, told apart as ready, withheld, paused or missing;
> emails and briefings; check-in alerts and consents; four alerts on them; and the weekly job's
> failures in Sentry ([below](#the-team-products-numbers)). Team alert passes still report only
> in the API's log ("Team alerts: …"), counts only.

| View | Where | What it shows |
|---|---|---|
| **Grafana** (this page) | Grafana Cloud, or Prometheus and Grafana on a laptop | the live service: whether the API and database are up, requests and their speed by route, answers by outcome, answer time, verifier rejections, tool errors, spending against the caps, Google syncs, accounts, the daily questions, with alerts |
| **Sentry** ([below](#errors-sentry)) | sentry.io, when `FA_SENTRY_DSN` is set | where the API fails: each unhandled exception and each logged error with its type, stack and release, grouped, with an email for a new kind; never a message, value, body or person |
| **Operations page** | the app, Settings → Operations (admins) | the agent's quality for a period: accuracy against the answer key, recall of changes, thumbs, success, latency, cost per answer and per person, response rates ([PR #183](https://github.com/assi09/Patterns/pull/183)) |

Grafana cannot read the database (it has no public port), so the quality checks that need each
person's data stay in the app. Neither view names a person or shows anything they wrote.

## What the API exposes

`GET /metrics` (`backend/app/api/prometheus.py`), in Prometheus' text format, **only when
`FA_METRICS_TOKEN` is set**, and only to `Authorization: Bearer <that token>`.

- **Counted as they happen** (reset on a redeploy, which `rate()` and `increase()` handle):
  `patterns_http_requests_total{method, route, status}` and
  `patterns_http_request_seconds{method, route}`. `route` is the pattern (`/days/{day}`), never a
  real date or id; scrapes of `/metrics` are not counted.
- **Read from the database at each scrape** (so they survive redeploys; one read per 30 s):
  answers by outcome and question type, answers in the last 24 h and their time by quantile,
  verifier rejections, answers with tool errors or repairs, model and tool calls, thumbs, spending
  by kind, today's spending (everyone and the heaviest person) and the caps, people at their daily
  cap, Google syncs by status and their time, accounts and Google connections by status, check-ins
  and evening answers, and `patterns_database_up`.

The dashboard is `monitoring/grafana/dashboards/patterns.json`, team product first (since
2026-11-29): at a glance (the API, the database, the Monday run, missing reports, overdue check-in
alerts, accounts to approve), the team agent, the team's week and check-ins, cost and caps, and
data, people and the API. The individual chat's panels (answers, answer time, verifier rejections,
what people asked) are kept in a last row, collapsed, for that side's history; the chat has been
off since 2026-11-25. `monitoring/patterns-dashboard-import.json` is the same dashboard for
importing into another Grafana. The Monday run's panel says "Not monitored yet" until the first
week a `--scheduled` run recorded is due, as its alert does; a stat panel takes one value
(`max(...) or vector(0)`, since `metric or vector(0)` would add a spare zero beside it).

## The team product's numbers

Added 2026-11-29, read from the database at each scrape like the rest, so a redeploy loses
nothing. No label names a team, a person or anything they wrote.

**The Monday job** (`python -m app.teams weekly --agent --scheduled`, Railway cron, Mondays
06:00 UTC). It is its own process, so the API can be healthy while it fails. Two separate
questions, both about **the week now due**: the latest finished week whose Monday run was over an
hour ago (`due_week`), so a run still going, or one Railway started a few minutes late, is not
yet flagged.

*Did the scheduled run finish?* Each run records itself in `weekly_runs` (`WeeklyRun`), in its
own transaction before any work: its week, whether it is the cron's run (`--scheduled`, which
refuses `--week` and `--team`), and at the end finished or crashed, with its counts, the error's
type (never its message) and the ids of the teams it paused. A run that is killed stays
`running`. Only a scheduled run started at or after 06:00 counts, so reports made by hand, before
or after, never stand in for it.

| Metric | What it says |
|---|---|
| `patterns_weekly_scheduled_run{state}` | 1 for the due week's latest scheduled run's state: `finished`, `crashed`, `running` (never finished: killed or still going) or `none` (it never started) |
| `patterns_weekly_scheduled_run_finished_timestamp_seconds` | when it finished; 0 if it has not |
| `patterns_weekly_scheduled_run_armed` | 1 when the due week is the first week a `--scheduled` run was recorded for, or a later one; 0 before. The first such run, at 06:00, records a week that is not due until 07:00, so the week still due then, run without the flag, never counts as missed |

*Does every team have its report?* Per team, from the stored reports:

| Metric | What it counts |
|---|---|
| `patterns_weekly_reports{status="ready"}` | teams whose report was made with enough people |
| `patterns_weekly_reports{status="withheld"}` | teams whose run succeeded but had too few people: stored and emailed as withheld, **not a failure** |
| `patterns_weekly_reports{status="paused"}` | teams with no report by design, because a finished run of every team **recorded** their figures as paused (two teams too alike, `overlap_problem`); read from that record, so a team whose overlap clears on Tuesday does not turn into missing |
| `patterns_weekly_reports{status="missing"}` | teams that existed at the run time with no report that no finished run excused: the job **failed, never finished or never ran** for them |
| `patterns_weekly_reports_not_emailed` | the due week's stored reports with no email sent yet (the next run tries again) |
| `patterns_weekly_briefings` | the due week's reports with a Monday briefing |
| `patterns_weekly_report_last_made_timestamp_seconds` | when the due week's last report was made; 0 if none |
| `patterns_weekly_week_start_timestamp_seconds` | the Monday that starts the due week |

A scheduled run that withheld every report shows `finished`, `withheld` = the number of teams
and `missing` = 0. A run that crashed shows `crashed`, and `missing` = the number of teams,
because a crash rolls back every report it had made. A team created after the run time is not
counted until the next one. Before the first `--scheduled` run, a paused team counts as missing,
since nothing recorded the pause.

The job also reports to **Sentry** when `FA_SENTRY_DSN` is set on the cron service: a crash, and
each team whose metric figures, briefing or email failed while the run went on ("Weekly job: a
team's briefing failed (RuntimeError)"), by stage and error type. Its own log says the same, and
neither names the team or repeats the error's message.

**Check-in alerts** ([escalation.md](escalation.md)). These are not `patterns_check_ins`, which
counts the individual side's morning questionnaires.

| Metric | What it counts |
|---|---|
| `patterns_checkin_alerts{status}` | alerts `waiting` (in the hour the person can withdraw), `sent` and `withdrawn`, all time |
| `patterns_checkin_alerts_overdue` | alerts still waiting 10 minutes after their hour was up: the minute pass is not sending |
| `patterns_checkin_consents{state}` | active members with check-in alerts on: `current` (their consent matches the rule that runs, so it can raise an alert for them) or `paused` (agreed to an earlier rule and not yet re-agreed) |

**The team agent's work and safety** (added 2026-11-29, after the course's lecture on
monitoring agents, C9: cost per *successful* task, blocked actions, human approval), in the
dashboard's "The team agent" row.

| Metric | What it says |
|---|---|
| `patterns_team_briefings{result}` | Monday briefings made in the last 28 days, by how their highlights were chosen: `model_chose` (the model picked from several priority findings), `code_only` (one finding or none, so no model call) or `fell_back` (the model failed or answered out of bounds, and code's order was used) |
| `patterns_team_briefings_successful` | those made with no fallback and no failed model step (an event match that errored leaves a heads-up out) |
| `patterns_team_briefing_cost_usd` | what those briefings cost in model calls, every one counted |
| `patterns_team_briefing_cost_per_success_usd` | that cost divided by the successful ones; absent, not 0, when none succeeded |
| `patterns_team_briefing_seconds_p95` | how long making one took, the slowest 5% excluded; absent with no briefing |
| `patterns_mcp_calls_total{tool, result}` | MCP tool calls: `ok`, `refused` (a blocked action: another team's id, a screened note, bad input), `failed` (a crash, also in Sentry), or `unknown` for calls recorded before 2026-11-29, when a refusal was not told from a failure |
| `patterns_held_submissions{kind, status}` | what assistants sent for approval in the app: `pending`, `approved` or `declined` |
| `patterns_held_submissions_stale` | those still waiting after 7 days |
| `patterns_held_submission_oldest_seconds` | how long the oldest still waiting has waited; 0 when none waits |

Refusals in the app need no metric of their own: `patterns_http_requests_total` counts them by
route, a 403 for another team's or role's data and a 422 on `POST /teams/{team_id}/notes` for a
note the screen refused (or one that was not valid). The team agent's chat answers it refused are
`patterns_answers{outcome="refused"}`. The Monday investigation agent
([investigation-agent.md](investigation-agent.md)) stores its trace the same way, so its runs are
counted in `patterns_answers` (`answered`, `answered_in_part`, or `failed` when nothing checked out)
and in the agent totals (claims rejected, repair rounds, model and tool calls); they are not
briefings and are left out of `patterns_team_briefings`. Briefings come from each one's stored trace
(`answer_traces`), so a redeploy loses none; the briefings run on Mondays, hence four weeks.

## How it is protected

- **The API's numbers:** `/metrics` exists only when `FA_METRICS_TOKEN` is set, and answers only to
  that bearer token (401 otherwise). The token lives in Railway variables and git-ignored files,
  never in the repository or an image.
- **Prometheus:** no public address. On Railway it has no domain, so only services in the project
  reach it over the private network; on a laptop it listens on 127.0.0.1 only.
- **Grafana:** sign-in required. No anonymous access, no sign-ups, no new organisations, no public
  snapshots; the admin password is `GF_SECURITY_ADMIN_PASSWORD`, set as a secret, never committed.
  Without signing in, the API answers 401 and pages redirect to the login.

## How the history is kept

Prometheus stores its history on a volume mounted at `/prometheus` and keeps 90 days
(`RETENTION`). Grafana keeps its users and settings on a volume at `/var/lib/grafana`; the
dashboard and the data source are provisioned from the image, so a fresh volume recreates them.
Restarts, rebuilds and redeploys keep both. Prometheus' scraping pauses while it is down; the
agent, spending and sync numbers come from the API's database, so once it is back they are right
again, and only the per-minute shape of that gap is missing.

## Option A: on Railway, always on (recommended)

**Live since 2026-11-17:** Grafana at https://grafana-production-9dd0690c.up.railway.app (sign in
as `admin`; the password is the `grafana` service's `GF_SECURITY_ADMIN_PASSWORD` in Railway →
Variables). Prometheus has no public address. Both secrets were generated straight into Railway.

Two services in the `patterns` project, both from this repository, each with a volume.

1. **The API's token:** `api` → Variables → `FA_METRICS_TOKEN` = `${{secret(48)}}` (Railway generates
   it; nobody has to see it). After the redeploy,
   `curl -s -o /dev/null -w "%{http_code}" https://api-production-eccff.up.railway.app/metrics` prints
   `401`.
2. **Prometheus:** New → GitHub repo → this repository; name it `prometheus`.
   - Settings: root directory `monitoring/prometheus` (so the API's `railway.json` does not apply).
   - Variables:
     `METRICS_TOKEN` = `${{api.FA_METRICS_TOKEN}}`; `RAILWAY_RUN_UID` = `0` (Railway volumes belong
     to root; Prometheus' image runs as `nobody` and could not write otherwise).
   - Volume: mount path `/prometheus`.
   - Networking: **no** public domain.
3. **Grafana:** New → GitHub repo → this repository; name it `grafana`.
   - Settings: root directory `monitoring/grafana`.
   - Variables:
     `PROMETHEUS_URL` = `http://prometheus.railway.internal:9090`;
     `GF_SECURITY_ADMIN_PASSWORD` = `${{secret(24)}}`; `GF_SERVER_ROOT_URL` = the domain from the
     next line; `GF_SECURITY_COOKIE_SECURE` = `true`; `PORT` = `3000`; `GF_SERVER_HTTP_ADDR` =
     `0.0.0.0` (**not** `::`: Grafana 10.4 exits at once with code 255 on `::`);
     `RAILWAY_RUN_UID` = `0` (as for Prometheus: the volume belongs to root).
   - Volume: mount path `/var/lib/grafana`.
   - Networking: generate a domain (port 3000). Sign in as `admin` with the generated password
     (Variables → reveal).
4. **Alerts** are provisioned from `monitoring/grafana/provisioning/alerting/patterns.yml` (in the image,
   so they come back on every deploy). Railway blocks outgoing email ports (Grafana's own email timed
   out on 465 and 2465), so Grafana posts each alert to the API's `POST /alerts/grafana` with the
   metrics token, and the API emails the admins (`FA_ADMIN_EMAILS`) through Resend's HTTPS API, like
   the Monday team email. Grafana variable: `ALERT_WEBHOOK_TOKEN` = `${{api.FA_METRICS_TOKEN}}`.

   | Alert | Fires when | Why it matters |
   |---|---|---|
   | API down | `up` < 1 for 5 min (also when the scrape is missing) | testers cannot use the app |
   | Database down | `patterns_database_up` < 1 for 5 min | nothing loads |
   | Server errors | more than 5 responses 5xx in 15 min | something is breaking |
   | Answers failing | over 30% of an hour's answers failed, with at least 5 answers | the agent is struggling |
   | Answers slow | typical answer time over 30 s for 15 min | the app feels broken |
   | Daily spend high | today's spending over 80% of the daily cap | chat stops for everyone at 100% |
   | Overall budget | all spending over 80% of the overall cap | the pilot budget is nearly gone |
   | Tester at daily limit | someone reached their daily cap | they are blocked until tomorrow |
   | Google syncs failing | more than 3 failed syncs in an hour | data stops arriving |
   | Reconnect needed | a Google sign-in expired, for 1 h | a tester's data has stopped |
   | Waiting for approval | an account waiting over 2 h | someone is stuck at the door |
   | Weekly run not finished | the due week's scheduled run never started, crashed or is still running, for 15 min, from the first week a `--scheduled` run was recorded for | the Monday job did not do its work, whatever reports exist |
   | Weekly reports missing | a team that existed at the due run has no report and no finished run recorded it as paused, for 15 min | a team got no report; withheld and paused teams do not count |
   | Weekly emails not sent | a due report is still not emailed after 1 h; demo teams' reports, built with `--no-email` on purpose, do not count | a supervisor did not get the Monday email |
   | Monday briefings missing | a ready report of the due week has no briefing, for 1 h | the supervisor sees the figures without the five-metric summary |
   | Assistant calls failing | more than 3 failed MCP calls in an hour (refused calls do not count) | a supervisor's Claude, ChatGPT or Codex cannot read the team figures |
   | Check-in alerts overdue | an alert waits 10 min past its hour, for 5 min | an alert that should have reached the team's HR contact has not (the supervisor never receives one since `checkin-v4`) |

   Check-in alerts overdue and the three weekly alerts before it were added 2026-11-29, and
   `backend/tests/test_team_monitoring.py` checks the numbers they read. On 2026-12-04, Monday
   briefings missing and Assistant calls failing were added, and the email count left demo teams
   out. The same day, "Answers failing" was found counting every code-made Monday briefing as a
   failed answer since 2026-12-01: its kind, `fixed_metrics`, was missing from the outcome map.
   Migration 0054 corrected the stored outcomes, and a test now checks every kind of briefing.
   Grafana loads the rules from the image on its next deploy, which is a production change of its
   own.

   Checked 2026-11-18: the first 11 load in Grafana 10.4 from the file, and each query runs on the live
   Prometheus (none firing: API and database up, no errors, 0.5% of the overall budget).

Railway bills the two services and their volumes by use: small, a few dollars a month at this load.

## Option B: Grafana Cloud (no services of ours)

Grafana's free hosted stack keeps the history itself. In the stack: Connections → Add new connection
→ **Metrics Endpoint**, URL `https://api-production-eccff.up.railway.app/metrics`, Bearer
authentication with the API's token, every minute; then Dashboards → Import
`monitoring/patterns-dashboard-import.json`. Grafana Cloud accounts require sign-in.

## Option C: on a laptop

```bash
cp monitoring/monitoring.env.example monitoring/monitoring.env   # git-ignored: fill in both values
docker compose --profile monitoring up -d --build prometheus grafana
open http://localhost:3001                                        # sign in as admin
```

The same images as on Railway, the history in Docker volumes (kept across restarts and rebuilds),
both bound to 127.0.0.1. It only scrapes while the laptop is on. `docker compose up -d db` still
starts only Postgres.

## Errors: Sentry

Grafana counts failures; Sentry says where they happen (`backend/app/observability.py`). It is off
until `FA_SENTRY_DSN` is set, and sends errors only (no performance tracing).

**What is sent:** exceptions the API does not handle (a 500) and every `logger.error` or
`logger.exception` record, which is how the chat and the background passes (syncs, alarms, team
alerts, reminders) report failures. Each event keeps the exception type, the stack (files, lines,
functions, the public source around them), the route, the release (`RAILWAY_GIT_COMMIT_SHA`) and
the log template ("Sync failed").

**What is not:** exception messages (replaced by `[removed]`), local variables, log arguments,
breadcrumbs, request bodies, query strings, cookies, headers other than content type and length,
host and user agent, and any user. `tests/test_observability.py` sends a failure carrying a made-up
value, email and session token through a real Sentry client into memory and checks none of them
leave; with the scrubbing switched off, it fails.

**Turning it on** (Sentry's free plan is enough for this project):

1. Sign up at sentry.io, create a **FastAPI** project, copy its DSN.
2. Railway → the `api` service → Variables: `FA_SENTRY_DSN` = the DSN (and optionally
   `FA_SENTRY_ENVIRONMENT`, `production` by default). Railway redeploys.
3. In Sentry → Alerts, keep the default "new issue" email alert (it emails on each new kind of
   error).

Locally it stays off unless the DSN is put in `.env`.

## How it was checked (2026-11-17)

- `backend/tests/test_prometheus.py`: no token configured means no endpoint; a wrong or missing
  token gets 401; the database's numbers come out right on made-up data; requests are counted by
  route pattern and no label holds an email, a date from a path or a message's words; a database
  outage gives `patterns_database_up 0` instead of a failed scrape.
- End to end on a laptop: a local API with a made-up token and database, scraped by this repo's
  Prometheus (target `up`), the dashboard provisioned in Grafana and each headline query returning
  the expected value on planted data (success 100%, median answer time 8.4 s, question types 4/4/4,
  one account waiting, $0.132 spent today).
- Protection, on the built images: Grafana's API answers 401 and its dashboard redirects to the
  login without signing in, and lists the dashboard with the admin password.
- History: the stored samples went 3, then 4 after a restart, then 5 after rebuilding the container
  (a lost history would start again at 1).
- **On Railway (2026-11-17):** Prometheus scrapes the API every 30 s with the token (the API's log
  shows `GET /metrics` 200 from `Prometheus/2.51.2`); Grafana reads Prometheus over the private
  network (`up` = 1, `patterns_database_up` = 1, 40 series); without signing in Grafana's API
  answers 401, the dashboard redirects to the login and sign-up is refused (401); a redeploy of
  Prometheus kept its history (114 stored samples before, 126 after).
- **What Railway needed beyond the images:** each service built from its own folder (the root
  `railway.json` is the API's), no `VOLUME` in the Dockerfiles, `RAILWAY_RUN_UID=0` for both, and
  `GF_SERVER_HTTP_ADDR=0.0.0.0` for Grafana.
