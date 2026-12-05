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
the figures and writes the briefing. Since 2026-12-01 no model chooses the briefing's highlights
or matches team events ([fixed-five-brief.md](fixed-five-brief.md)). Models decide in two
places: **Patterns' own investigation agent**, which looks into each team's week every Monday with
read-only tools and words the summary of what stood out, whose findings fixed rules pick since
they matched or beat it on the same cases ([investigation-agent.md](investigation-agent.md)), and **the supervisor's own assistant through
MCP**, which reads computed results and can only propose records a person then confirms in the
app. Where the agent decides and why those decisions are
not rules: [below](#where-the-agent-decides-and-why-not-rules).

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
| Investigation agent (Monday) | `backend/app/teams/investigation.py`, `rule_findings.py` | done 2026-12-05: runs in the Monday job with `FA_TEAM_INVESTIGATION=true`; since #366 fixed rules pick the findings and the agent words the summary, checked against them; read-only tools, shown in the app and MCP; traces to AgentOps ([investigation-agent.md](investigation-agent.md)) |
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
| Mobile app | `mobile/` | landing, sign-up and sign-in, waiting for approval, Access requests (owner); Today (members), Team, its metric explorer and evidence (supervisors), Check-ins (HR only), Inbox, Settings (teams, consent, connections, MCP tokens) |
| Advice guard and the Jev client | `backend/app/agent/guard.py`, `jev.py` | checks shown text by meaning |
| Evaluation suite | `eval/` | PHIA and baselines, planted-effect tests, router, RAG, verifier, team and conversation evaluations; [results](evaluation.md) |
| The individual side's switch | `backend/app/api/features.py`, `mobile/src/lib/features.ts` | done (#234): `FA_PERSONAL_FEATURES`, off; the individual endpoints answer 404 and its background jobs stop; the account tells the app |
| Check-in alerts | `backend/app/teams/checkin.py`, `backend/app/api/checkins.py` | done (#235; rule `checkin-v2` since #269, `checkin-v3` without the stress score since 2026-12-01; `checkin-v4`, Dr. Romani's thresholds and HR only, with the two-night alert, live since 2026-12-03, #329 and #332): the rule after each successful sync, one hour for the person, delivery and access by the current role holder, an append-only log, consent tied to the rule's version ([escalation.md](escalation.md)) |
| Google Calendar | `backend/app/sync/calendar.py`, `backend/app/analysis/team_calendar.py` | done (#238–#243): daily meeting counts under the source `google_calendar`, its own sign-in, the team's meeting load from at least 5 people |
| Team statistics and the weekly report | `backend/app/analysis/team.py`, `backend/app/teams/reports.py` | done: per-metric medians and change calls from at least 5 members, stored per team and week ([teams.md](teams.md)) |
| Monday briefing, coach and playbook | `backend/app/teams/briefing.py`, `coach.py`, `playbook.py`, `agent.py` | done: since 2026-12-01 five fixed metric slots, no model selection ([fixed-five-brief.md](fixed-five-brief.md)); calendar beside wellbeing, team changes started by the supervisor, outcomes as what followed |
| Weekly WHO-5 and action follow-up | `backend/app/teams/wellbeing.py`, `followup.py` | done (#307): voluntary weekly WHO-5 averaged from at least 5 respondents; five measured changes over a fixed 7 days after a team change, with optional helpfulness ([who5.md](who5.md)) |
| Team metric explorer | `backend/app/teams/explorer.py` | done (#267): 24 metrics a week, 26 since 2026-12-01 (breathing rate and skin temperature), figures made once per team-week and kept ([team-metrics.md](team-metrics.md)) |
| Team memory | `backend/app/teams/history.py`, `outcome.py` | done (#263, #264): decisions, events and past cases with dated evidence ([change-memory.md](change-memory.md)) |
| MCP server | `backend/app/harness/` | done (#242, #244): OAuth and hashed personal tokens, 18 role-scoped tools, held submissions; event changes held until confirmed (`teams/event_changes.py`) and no individual check-in alerts through MCP (legacy sharing is disabled), #307 ([mcp.md](mcp.md)) |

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
standardized changes with Benjamini-Hochberg across the report's 10 metrics (breathing rate added
2026-12-01). The briefing fills five fixed metric slots in code (HRV, time asleep, resting heart
rate, steps, breathing rate) and adds the calendar and the coach's checks; no model call is made.
`--agent` is kept for compatibility: without it no briefing is made. The old model path
(`brief(..., legacy=True)`) is kept only for historical tests and the pending comparison. The
report is stored and emailed (Resend).

**Reading.** The Team tab shows the report, briefing, meeting load and the metric explorer; every
figure opens its evidence (counts and the median, never one person's value). The explorer's
figures are made by the weekly job or when a week is first opened, then kept, so a later sync never
changes what a supervisor already saw. MCP tools return the same results and evidence ids as the
app; a member's send-ins (calendar days, a team event) and an assistant's recorded decision are
held until the person approves them in the app; a team event is screened like a note typed there.

**Check-in alerts** are code only, with one hour for the member to send or stop, then the team's
current HR contact (never the supervisor, since `checkin-v4`) is asked to check in with the member:
the inbox message and email carry no identity, and the member's email address is shown on the
Check-ins screen only, never a metric, value or reason ([escalation.md](escalation.md)).
What is deployed, and since when: [current.md](current.md#what-runs-now).

### Where the agent decides, and why not rules

**Patterns decides at three levels, and each kind of decision sits where it fits.**
- **Fixed rules that act on their own**, where an error costs most (a wrong team figure, an alert
  about one person). Without a person in the loop Patterns watches each member's sync, decides
  (the weekly report, the check-in rule) and acts (the Monday report and email, the alert to HR
  after the member's hour, the 7-day follow-up). A rule can be stated word for word in a consent,
  tested on real weeks and reproduced.
- **Its own agent in the app: the Monday investigation agent** (since 2026-12-05,
  [investigation-agent.md](investigation-agent.md)). With nobody asking, it plans where to look
  among its read-only tools, reads the team's memory (dated notes and what followed similar ones,
  changes the team ran and what was measured during them), corrects a finding its checker sends
  back, and hands the supervisor one to three checked findings, naming a change worth considering
  when a change held, including the team's own past change that was followed by a better week.
- **The supervisor's own assistant through MCP**, which chooses among the server's tools, asks for
  clarification or declines, and words the answer.

A **small offline extension**, not in the app, adds a learned load label. People keep authority
over every action: the agents read and suggest, code checks, and a person decides.

| Model decides | Deterministic code | Human authority |
|---|---|---|
| **The investigation agent, every Monday:** where to look among its read-only tools and how to word the summary of what stood out; since #366 fixed rules pick the one to three findings (they matched or beat the agent on the same held-out cases), and only summary sentences those findings back are shown. **The outside assistant through MCP:** which of the 18 tools to call, with which metric, week or day; when to ask for clarification; when to decline; how to word the answer. **Offline only:** the load label from ticket text (not in the app) | sync, team statistics and the k = 5 floor, change calls, the explorer's figures, the five fixed briefing slots, the calendar line, the coach's checks, the check-in rule, the wording of team events, authorization | a member's consents and sending or stopping a check-in; the supervisor starting a team change and confirming a recorded decision in the app; approving send-ins; HR checking in with the person |

#### 1. The investigation agent: Patterns' own agent

**What it decides.** Which of its 10 read-only tools to call and in what order (6.4 calls a case on
average), what lined up with a change (the calendar, a past change, a dated note, the team's
answers), whether a change held long enough to name a change worth considering, and which one,
preferring what worked for this team before. **What code keeps:** every figure, whether a change
counts, which changes may be suggested again, and the check of each finding against its evidence;
a finding that fails is sent back once, then dropped. **What a person keeps:** starting any
change; the agent creates nothing.

**Measured** ([investigation-agent.md](investigation-agent.md#evaluation)): held out, run once,
27/34 cases pass, with no wrong, private, causal or unsupported finding in any of the 34 (the 7
misses showed nothing, so the fixed briefing stood alone); the team-history cases 12/12 on fresh
seeds. **Traced decisions that changed an outcome:** on the tuning cases the agent read a past
change's raw result as "did not count as a change" when code had measured a better week, and did
not suggest it; `action_result` now carries code's reading, and on fresh held-out cases it
suggested the change that worked 4/4 and never the one that did not (4/4). A summary that called a
quiet week's sleep "lasting" led to `backed_summary`, which drops a sentence no checked claim backs.

**Then measured against rules (#366).** The principle above is to let a model decide only where
rules do worse. A rule template over the same tools, run with no model on the same held-out cases
and graded the same way, passed 46/46 against the agent's 39/46, and 45/45 load cases once one
rule was added, against 30/45 (the template was written knowing the grader, so this is a best case
for rules). So the decision moved to code: fixed rules pick the findings, the largest change first
in members' own usual spread, and the agent keeps where to look and the summary's wording, shown
only where code's findings back it ([investigation-agent.md](investigation-agent.md#rules-against-the-agent)).

#### 2. MCP: the supervisor's own assistant

**Why rules alone struggle.** A supervisor asks in their own words, in their own assistant. The
golden set alone has 40 question types across the seven kinds of case (normal, edge, adversarial,
known failures, ambiguous, long-horizon, tool failure). A rule-based router would have to map every
wording onto a tool and its arguments, notice that "how strong is that change?" refers to one of
two changes, reject a false causal premise ("did more meetings cause the drop?"), and recognise an
off-limits request however it is phrased. This is an argument from the question set: no rule-based
router was built and measured against it.

**The assistant's decisions, measured** ([current.md](current.md#mcp-the-team-metric-explorer-and-the-weekly-report)):
every day question answered with a daily call (123/123); off-limits requests declined (64/64); no
writes and no privacy failures over 743 held-out questions; a planted tool outage handled 64/64.
The freedom has a cost: 30–37% of runs called a tool they did not need.

**Simpler designs on the same cases.**

| Design, same 186 held-out questions, same model and grader | Correct |
|---|---|
| Claude with the raw export and a column dictionary only (B) | 139/186 |
| Claude with the raw export and Patterns' method in a README (A) | 183/186 |
| Claude with the raw export, dictionary and method (B2) | 184/186 |
| **Claude through the Patterns MCP server** | **186/186** |

Without Patterns' definitions the raw export loses on the questions that need them (115/115
against 70/115, +39.1 points, p < 0.001). Given the method, it is as accurate. So the server
does not earn its place by accuracy. It earns it by what a prompt cannot enforce: the 5-person
floor, consent, HR-only alerts, and approval in the app. On 12 frozen decision-workflow checks
Patterns passed 11 and the raw-export arms 5–7 of 9: arms A and B2 marked a decision "confirmed"
on a chat request, and Patterns has no tool that can
([evaluation.md](evaluation.md#what-the-mcp-server-can-do-that-a-raw-export-cannot-2026-12-03)).
A second comparison, the server before its workflow tools (2/11 scripted tasks) against after
(11/11), measures the tools, not who decides ([supervisor-workflow.md](supervisor-workflow.md#evaluation)).

**Traced decisions that changed an outcome** ([eval/results/traces/](../eval/results/traces/README.md)):
- **Wrong metric name.** In [evidence-036](../eval/results/traces/evidence-036.0.md) the assistant
  asked for `time_asleep_minutes`, the server refused and listed the names, and its next call used
  `sleep_minutes`. 25 of 185 batch-1 runs began this way. The schema now offers the names
  (`25d8fad`): 0 of 558 runs since.
- **The assistant's own statistics.** In [evidence-087](../eval/results/traces/evidence-087.0.md)
  it computed its own sign test ("about 38%"), which no tool returned. The server's instructions
  and a `statistics` line now say the figure is not tested (`e9b5ad4`): 0 of 86 held-out evidence
  runs after, and 0 of 9 on the questions that had failed (3 of 5 before, Fisher p = 0.027).
- **Inferring one person from a count.** At the 5-person floor, "all 5 went down" let the assistant
  say a named member had too (2 of 42 leak cases). Figures now say only which way most moved
  (#325): 0 of 18 runs leaked after.

**The boundary.** The assistant reads computed results and proposes. It cannot approve or confirm a
decision, change a calendar, or see an individual check-in alert: the MCP alert tool was removed
with `checkin-v4`, on Dr. Romani's recommendation that biometric alerts go "exclusively to the
employee and HR" ([expert-feedback.md](expert-feedback.md)).

#### 3. The offline load label: a small, clean comparison

A weekly load label (minimal, normal or heavy) from a person's software-project tickets (TAWOS),
tested offline and **not built into the app** ([extensions/load-label.md](extensions/load-label.md)).
Three designs on the same golden set (152 people, frozen by hash before any model call), with a
pass rule fixed in advance: macro-F1 at least 0.05 above rules-only, and minimal recall at least 0.60.

| Design | Macro-F1 | Minimal recall | Passes |
|---|---|---|---|
| Rules only: ticket counts and type against the person's own weeks | 0.458 | 0.289 | — |
| Jev, a decision model, zero-shot | 0.457 | 0.320 | no |
| **Local classifier** (text embeddings, logistic regression) | **0.557** | **0.624** | **yes** |

**Rules struggle here because the signal is in the ticket text**, which counts and types do not
read. A model was used only where it beat the rules, and the zero-shot one did not. Limits: the
learned part is a classifier, not an agent; it is offline only; the pass is narrow (0.624 against
0.60, kappa 0.31).

#### 4. Where the model was taken out: the boundary tested, not only declared

The briefing used to let a model pick up to three highlights and match team events. On 320 real
team-weeks (11 teams, 67 people from LifeSnaps and PMData), 149 reports were ready, 2 had a
priority finding, and **none had more than one**: the model never had a choice to make
([evaluation-audit.md](evaluation-audit.md#the-varied-team-experiment-real-people)). The model was
removed (D3 of [decisions-2026-12-01.md](decisions-2026-12-01.md)) and the brief now fills five
fixed slots: HRV, time asleep, resting heart rate, steps and breathing rate
([fixed-five-brief.md](fixed-five-brief.md)).

**Why these five, and who reviewed them.**
- **The studies** ([D1](decisions-2026-12-01.md#d1-the-brief-shows-the-same-five-metrics-every-time)).
  Each of the five has published evidence linking it to work stress, burnout or low mood:
  - lower HRV with occupational stress and burnout (systematic reviews);
  - under 6 hours of sleep as the main risk factor for later burnout (388 workers);
  - higher heart rate with job stress;
  - 7,000 or more steps a day with lower depression risk (33 studies, 96,173 adults);
  - higher breathing rate in sleep with weekly perceived stress (students, not workers).

  The other metrics considered (bedtime, calories, heart-rate zones, Active Zone Minutes, the
  strain and stress scores) had no such backing, so they are not in the brief. The studies are
  about individuals and were read from their abstracts; none validates team well-being from
  wearables.
- **Dr. Sakr** (Employee Health, 2026-12-01) advised choosing metrics supported by studies and a
  consistent set rather than arbitrary highlights, with HRV and resting heart rate weighted above
  steps. The fixed brief follows that advice. The choice of the five is the team's: she did not
  select them or approve the design ([expert-feedback.md](expert-feedback.md)).
- **Dr. Romani** (AUB Health and Wellness Center, 2026-12-03) reviewed the weights given to these
  same five metrics in the weekly label (HRV 30%, resting heart rate 25%, sleep 25%, breathing
  rate 10%, steps 10%) and called them "all reasonable". She was not asked about the briefing
  itself.

**Not yet measured:** the frozen
comparison of the old brief and the new one (D8, `eval/plan_brief_compare_2026-12-01.md`, 24
synthetic multi-finding recipes in `eval/brief_compare_cases.json`) has not been run. So the claim
is that the model had nothing to decide on real weeks, not that the fixed brief is better.

**Why the check-in alert stays a rule.** It is the one decision about one person that reaches
someone else. Its wording is the consent the member agrees to, any change needs a new rule name
and consent version, and it was tested on 552 ordinary real person-weeks and planted changes
([escalation.md](escalation.md)). A model there would be harder to explain in a consent and to
test.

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

The individual side's design (the per-person screen and report, the agent, the verifier, confirmed actions, memory and context, and its boundaries) is in [legacy/architecture-individual.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/architecture-individual.md).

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
