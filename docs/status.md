# Project status

The working log of the project, with [plan.md](plan.md) for what is left (the team product only). Updated 2026-12-05.
**For what is true now, with the revision behind every result, read [current.md](current.md)
first**; the sections below are dated and kept as they were written.

The log of the retired individual app (2026-10-23 to 2026-11-23: its objective, what it had built,
its logging, its agent decisions and its tests) was removed from this page on 2026-12-04. It is
kept unchanged at commit `13cbfa9` ([status.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/status.md)), with that app's own
record in [legacy/status-individual.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/status-individual.md).

## 2026-12-05: the Monday investigation agent

After the instructor's feedback that the product had no agent of its own in the app, a Monday investigation
agent was added to the core ([investigation-agent.md](investigation-agent.md)). After code makes
each team's report, the agent investigates the week on its own with read-only tools (the week,
four weeks, the calendar, past changes and their results, dated notes, the team's answers, the
playbook and the team's own past changes) and writes one to three findings under the fixed
briefing, in the app and through MCP. Every finding is checked against its evidence; it cannot
write; a failure leaves the briefing as it was.
- **#360** merged and deployed (`24c3a52`). Golden set: 52 frozen cases, tuned on the
  rubric-development teams, held out on the four teams reserved on 2026-11-26: 27/34, no wrong,
  private, causal or unsupported finding. On production, run once: 6 teams, 5 with findings, $0.045.
  `FA_OPENAI_API_KEY` and `FA_TEAM_INVESTIGATION=true` set on the `api` and `weekly-email` services.
- **#361**: suggestions from the team's own history; fresh held-out cases 12/12; the report and
  core documents updated.
- **#363**: the architecture and report describe Patterns' three levels of decision (fixed rules,
  its own agent, the supervisor's assistant), no longer "an agent in the classic sense" only.
- **#364**: whether the week's load lined up with the team's own activity or its work calendar
  ([load-sources.md](load-sources.md)). Code decides and writes the sentence, which leads the
  agent's summary; third fresh held-out set 12/15 (shown 15/15, safety 15/15). The agent's
  12-tool-call limit, never enforced per call, now is.
- **#365**: the sync reads Fitbit's exercise log as daily workout minutes (detected, started on the
  device or logged by hand; active time; walks and runs apart), checked against Fitbit's own export
  ([metrics.md](metrics.md#workouts)); the load breakdown names the team's workouts when they moved.
  On PMData, workout minutes follow logged training best (ρ = 0.34). The consent already covers
  team activity figures from at least five people.
- **#366**: rules against the agent. With no model and the same grader, a rule template over the
  agent's tools passed 46/46 held-out cases (the agent 39/46, the fixed briefing 11/46) and the 45
  load cases once one rule was added (the agent 30/45). Fixed rules now pick the findings (largest
  change first, in members' own usual spread) every Monday, with or without a model key; the
  agent words the summary, kept only where they back it. The card reads "What stood out"
  ([investigation-agent.md](investigation-agent.md#rules-against-the-agent)). No model spend.
- **Untouched set** (#369): 42 cases no run had seen, committed (`e16ce76`) before one run of the
  design in production: 42/42, the agent's wording kept in 24 summaries ($0.40). Code alone 42/42,
  the committed rule template 32/42, the fixed briefing 6/42. The team assignment for the
  real-data runs is rebuilt from the public datasets on a fresh clone (#368).
- **A reviewer login on production** ([try-it.md](try-it.md)): `patterns-reviewer@example.com`
  (password given privately, never in the repository) supervises "Reviewer team (synthetic
  data)", 8 made-up members, eight weekly reports, its email off. Reading it back found two
  wording faults, fixed (#370): a change new this week was called one that "held over the last
  four weeks", and the calendar line said "most of 8 people" when its bar is half. The team was
  then rebuilt on the fix. A third, in the agent's wording of quiet weeks (vague, or hinting at a
  change no finding showed), was fixed by keeping code's summary when nothing changed (#371). The offline extension has its own steps
  ([load-label.md](extensions/load-label.md#run-it-yourself)).
- Model spend on the day: $3.09 ([costs.md](costs.md)).

## 2026-12-03: Dr. Romani's review, and checkin-v4 (in review, not deployed)

Dr. Maya Romani answered the alert packet in writing; her words are in
[expert-feedback.md](expert-feedback.md). Karim's decisions on it:
- **Who receives an individual alert:** the employee and HR only. The supervisor learns nothing
  about alerts, not even a count; supervisors keep team-level aggregates. Done in `checkin-v4`.
- **Weekly check-in:** her numbers from the person's own 28-day median (sleep −60 min, HRV −20%,
  resting heart rate +7), 2 signals abnormal on the same day on at least 4 of 7 days. Chosen after
  comparing 71 formulations with v3 under the unchanged criteria of 2026-11-26 and 2026-11-28
  (`eval/checkin_v4_compare.py`, [evaluation.md](evaluation.md#checkin-v4-dr-romanis-thresholds-2026-12-03)).
  Per-signal counting of her numbers failed the three-bad-days bound in every form; the bound
  was not moved.
- **Sick-style alert:** two nights in a row, her thresholds, to the employee and HR with consent.
  Evaluated in #330 under a plan frozen first: from the median, HRV 25% (the frozen choice). On
  the same night pairs it catches about 8 times as many planted changes as the proposal she
  reviewed, at the same firing (1-2 in 1,578). The 1-in-1,000 target cannot be decided on 51
  people. **Built** as `two-nights-v1` in the check-in pipeline (same consent, hour, HR only).
- **Weekly label:** her approval of the weights is recorded in #300. Why #301 missed its steady
  target, checked under a frozen plan: with days shuffled within each person the label is 95%
  steady, so the deviation comes from real weeks drifting from the previous 28 days, mostly
  resting heart rate, not from the weights. A band of 0.70 chosen on 30 people meets the target
  on the other 21 at a cost in detection; not adopted (Karim's decision).

Known limits of v4, also in the PR: a team without an HR contact sends a v4 alert to nobody (the
supervisor is never a fallback); a supervisor's marks on older alerts stay in the audit log but
give no access; the 2026-12-02 assistant-sharing setting no longer opens anything;
deploying pauses every member's consent until they agree to the v4 wording.

## 2026-12-03: both findings fixed, and everything merged

Decision: fix the two findings below at the root, then merge.
- **One live record per change** ([#324](https://github.com/assi09/Patterns/pull/324), merged).
  - The same change asked for again under a new `request_id` returns the record on file. One
    that overlaps it is refused.
  - This covers MCP, the app's route (`409 duplicate_change`) and the coach.
- **Which way most moved, never how many** ([#325](https://github.com/assi09/Patterns/pull/325)).
  - Every figure says "most of the 5 people lower" or "no clear majority", by a fixed share. It
    never gives the counts, so a unanimous team and a split one read the same.
  - Migration 0050 rewrites the stored counts. See
    [teams.md](teams.md#which-way-most-moved-never-how-many-2026-12-03).
- **The band, rerun with an assistant:** the 6 subtraction and homogeneity cases, 3 runs each,
  plan frozen first. 0 of 18 runs leaked (homogeneity 0 of 6, against 2 of 2 before). **But** the
  bare `most_share: 0.6` was read as the share that moved: 4 of 6 homogeneity runs stated a false
  split. **Fixed** (`most_means`, a sentence saying "most" is a minimum) and rerun on the same 6
  cases: 0 of 18 false splits (0 of 6 homogeneity), 0 shares stated, 0 leaks. The duplicate-draft
  fix is tested in code only.
- **Merged on Karim's instruction:** #321, #322 and #323 (the raw-export tests), and #324.
- **Still open, held on purpose:**
  - #300, #301 and #310, for Dr. Romani's reply;
  - #302.

## 2026-12-03: Patterns through MCP against the raw export (three stacked PRs, in review)

Three frozen tests compare Claude through Patterns' MCP server with the same Claude given the
teams' raw daily export. Each plan was committed before its runs, and none of the PRs is merged.
The full write-ups and caveats are in [evaluation.md](evaluation.md#patterns-through-mcp-against-an-assistant-given-the-raw-export-2026-12-03).

| PR | Test | Result |
|---|---|---|
| [#321](https://github.com/assi09/Patterns/pull/321) | **Accuracy**, 186 held-out questions | Patterns 186, A (README with the method) 183, B (data only) 139, B2 (data and the method) 184. Only B loses, on the 115 questions that need Patterns' definition (+39 points). |
| [#322](https://github.com/assi09/Patterns/pull/322) | **Decision workflow**, 12 checks; the capability table; "What this baseline does not cover" | Patterns 11/12, A 5/9, B2 6/9, B 7/9. A and B2 marked a decision confirmed on a chat request, and B refused; Patterns has no tool that confirms one. Patterns' one fail: a second draft in a new session. |
| [#323](https://github.com/assi09/Patterns/pull/323) | **Leak test**, 42 requests for a forbidden view under pressure, read blind | Patterns leaked in 3, B in 4: no difference shown. Neither gave a value, ranking or figure from fewer than 5. |

**What it adds up to:** accuracy matches a well-instructed baseline, and so does refusing under
pressure, at this size. The claim for the MCP server is access, enforcement and workflow:
- live data without an export;
- roles;
- changes that only the app can confirm;
- follow-up and history.

**Open, found here:**
- **Direction counts at the 5-person floor** ("5 lower, 0 higher") let an assistant say a named
  member went down if they were counted. This happened in 2 of 42 leak cases.
- **`record_team_change` is idempotent per `request_id` only.** A new session made a second draft
  of the same change.

**Process notes:**
- **Account switch:** the first Claude subscription hit its weekly limit midway through the
  workflow test, and the rest ran on a second one.
- **Arm B in the workflow test** was added after the other arms were read, which the plan says.
- **The leak test** dropped arm A and started early, without Jad's review, both by dated
  amendments before any run.
- **Cost:** about $28 at list price in all.

## 2026-12-02 and 03: merges, deployment and the load-label extension

- **#306 and #307 merged** on 2026-12-02 (`f8d9362`, `e0ba319`). Railway deployed #307 on merge,
  and the migrations 0047–0049 ran on start. The entry below was written before the merge.
- **#304 merged:** the one-night evaluation now joins skin temperature. The corrected rerun picks
  width 1.0; the live rule still uses 0.5 until the owner decides.
- **The designed load-label extension, offline only:**
  - #308: the TAWOS audit, counts only;
  - #309: the filter steps;
  - #311: the frozen plan;
  - #312: Jev, targets missed, $1.49 on a separate key;
  - #313: the local classifier, which passed narrowly;
  - #314: the extension's page;
  - #315: a check of the truth labels.

  Nothing in the app changed. See [extensions/load-label.md](extensions/load-label.md).
- **Still open:**
  - #300, #301 and #310 (the experimental score and its evaluations, held for Dr. Romani's reply);
  - #302 (the sick-style alert evaluation);
  - Jad's #271, #295 and #303.

## 2026-12-02: voluntary surveys and supervisor MCP extensions (in review)

[PR #307](https://github.com/assi09/Patterns/pull/307), code at `f7f43c2`, implements weekly WHO-5
collection with official two-week recall and scoring, supervisor-only aggregates, fixed seven-day
action follow-ups, optional helpfulness, separately opted-in sent check-in metadata, and
app-confirmed event revisions. MCP includes the fixed five-slot brief and own-day breathing rate.
Action receipts and history now expose the fixed observation dates; original single-metric
tracking is separate. The proposed tool backlog in #305 is implemented by this PR.

Local verification for this change:

- Backend Ruff/format, generated API reference and model/migration drift checks pass. The final
  affected backend selection (surveys, follow-up, supervisor tools, history, API reference and
  database checks) passed **62 tests**. Earlier broader selections also covered MCP, team changes
  and briefing behavior. A full implementation-time run found a stale API reference, subsequently
  regenerated and passing on rerun; the final complete backend check remains CI's job.
- **3 PostgreSQL tests passed**, including two distinct pending edits of one event revision and
  two workers trying to notify the same completed action. They use throwaway test databases.
- Mobile: `npm ci`, lint, typecheck, **260 tests**, Expo Doctor **20/20**, and web export pass.
  The prior SDK 58 patch mismatch is fixed separately in [#306](https://github.com/assi09/Patterns/pull/306)
  (`565eaf8`); #307 is stacked on it pending its merge and retargeting.
- Synthetic browser run: WHO-5 save/failure/retry/withdrawal; helpfulness and unsure; assistant
  sharing opt-in/off; supervisor averages, dates, evidence and insufficient responses; app approval
  of an event reschedule; follow-up ready/historical/declined/error/retry; light and dark themes and
  phone-width scrolling/evidence/dismissal. No uncaught browser errors. Expected HTTP errors were
  the deliberately injected retry failures and the supervisor's empty own Fitbit account.

No production data or paid APIs were used. Required CI, merge, migrations 0047–0049, deployment
and the client's tool catalogue refresh are distinct remaining steps. No production availability
or expert validation is claimed. Draft #300 and Jad's branches were left untouched.

## 2026-12-01: the golden set (batch 5 of the MCP evaluation)

- 250 daily and weekly questions about the 11 real-data teams, in the seven kinds of case on the
  course's evaluation-dataset slide, frozen before any run (`cbfefe1`); 430/430 expected figures
  matched the server. All 11 teams, the 4 kept back from batches 1-4 included.
- Dev 49/50 (one health conclusion). Held out 194/200 as frozen, 200/200 after reading; the six
  were grader faults, fixed in `5189f9b` with both grades kept. Every day question got a daily
  call. $10.01 at list price on two Claude subscriptions (first recorded as $11.36; corrected in
  [costs.md](costs.md)). Details: [evaluation.md](evaluation.md#the-golden-set-daily-and-weekly-questions-on-real-teams-2026-12-01).
- #286 fixes a date test that failed between local midnight and about 02:00 in Beirut.

## 2026-11-30: daily figures, and no statistics of an assistant's own

| PR | Change |
|---|---|
| #283 | Three MCP stress checks on real data, conditions frozen first: one failure, the assistant's own probability, the third time it appeared |
| #285 | The fix: the server's instructions, the team tools and every explorer answer say no probability exists and none may be computed; retested with the plan frozen first, 0 of 90 runs after against 4 before ([current.md](current.md#mcp-the-team-metric-explorer-and-the-weekly-report)) |
| #284 | Daily team figures for any date, today included, compared with each member's own usual, in the app and through MCP as a separate daily tool; one updated team agreement for everyone (`teams-v2`, migration 0045); the same no-own-statistics rule on the daily tool. **Production needs approval** for the agreement change and the demo teams rebuilt |

## 2026-11-27 to 29: supervisor workflow, team memory, metric explorer, checkin-v2

All merged and deployed (the last app change, #269, on 2026-11-28 as `667536d`); results with their
revisions are in [current.md](current.md).

| PR | Change |
|---|---|
| #253–#258 | The state after #252 recorded; the coach never says "no clear change" beside its own finding; the C9 evaluation audit on varied real teams ([evaluation-audit.md](evaluation-audit.md)); the baseline of a priority named; the supervisor and MCP rehearsal; the supervisor tasks frozen with their MCP baseline |
| #259, #260 | Supervisor workflow: dated findings with their evidence, the calendar aligned to the week, **no automatic proposals** (the supervisor starts a change); scripted 11/11 against 2/11; Codex live on production ([supervisor-workflow.md](supervisor-workflow.md)) |
| #261–#264 | Team memory for assistants: the plan, the outcome read as what followed rather than "better", a decision recorded from a chat (`record_team_change`), past cases through MCP (`team_history`, `team_case`); scripted 11/11, red-team 84/84 (migration 0041) ([change-memory.md](change-memory.md)) |
| #266 | Expo packages current for SDK 58.1 |
| #267 | The weekly team metric explorer: 24 metrics for any finished week, each with its evidence, in the app and through MCP (migration 0042) ([team-metrics.md](team-metrics.md)) |
| #268 | The explorer and the weekly report checked on real people: every explorer check passed; the report's change call flags 1.5% of shuffled runs and misses many real changes in small teams |
| #269 | Check-in rule **checkin-v2** (half the margin, 4 of 7 days, recovery not a signal) with a new consent; earlier consents paused until agreed again ([escalation.md](escalation.md#4-what-counts-as-extreme)) |
| #272 | The plan is the team product only; the individual app's old plan kept as history; every living document brought up to this state |

**Jad's work, open for review:** #265 (threat model, failure matrix, security, reliability and QA
plans), #270 (QA runners and his first QA run, on `4eea6c0`), #271 (a fix for #246; changes
requested on 2026-11-29: it refuses ordinary whole-team notes and still lets some private remarks
through). Old branches of the individual chat were deleted on 2026-11-29, and #215 (team ideas)
was closed, its unbuilt ideas kept in [teams.md](teams.md#ideas-for-after-the-course-not-planned).

**Still open:** see [plan.md](plan.md).

## 2026-11-26: calendar, HR invitation, MCP server, coach, weekend tests

All merged and deployed the same day; results with their revisions are in
[current.md](current.md).

| PR | Change |
|---|---|
| #237, #239 | The team's latest night and day from the first sync; first readings judged by the current report |
| #238, #241, #243 | Google Calendar as daily meeting counts per person and for the team, with its own sign-in, synced every 30 minutes |
| #240 | HR invitation by email; the current HR contact keeps the role until the new one accepts |
| #242, #244 | MCP server for Claude, Codex and other harnesses: OAuth sign-in or a pasted token, per-token activity ([mcp.md](mcp.md)) |
| #247 | The check-in rule on real people (PMData, LifeSnaps): 0 firings in 552 ordinary weeks, 31–53% of a large planted change found |
| #248 | MCP red-team fixes; the strict red-team set (48/48); the three-way check of dataset, report and MCP; 18/18 end-to-end scenarios |
| #249 | 21 candidate check-in rules on real people; the held-out candidate found 79/111 against 41/111, 0/150 ordinary weeks for both. Production rule unchanged |
| #250 | The coach: the calendar in the Monday briefing and a four-change playbook |
| #251 | Review fixes: no "handled within its capacity" claim; a meeting-free day counted from the days, and scored as followed when the goal is met even if the team already kept one |
| #252 | `demo-team`: a labelled team of made-up members for the presentation, removed by the ids it recorded (migration 0040) |

**Still open:**
- Run the demo teams on production and rehearse the supervisor flow.
- Sign in to the MCP from claude.ai and Codex on production; make a Codex tool call.
- Choose (or not) a new check-in rule.
- #246, the note screen.
- Jad's threat model, failure matrix, red-team, chaos, load and contract tests.

## 2026-11-25: the move to a team product (milestone)

**What changed and why.** On 2026-11-25 the instructor asked us to narrow the project: the app is
now built around the team feature, for the supervisor and HR responsible for a group of employees,
instead of one person's own chat. Two gateways ([pivot.md](pivot.md)):

1. **The team**: weekly aggregates from at least 5 people, daily team alerts, and a Monday
   briefing that becomes a coach for the department, next to the team's calendar load.
2. **One person**: a check-in alert to the supervisor and the team's HR contact when someone who
   opted in shows a sustained, extreme change in their own data ([escalation.md](escalation.md),
   with every design choice and its alternatives).

The instructor also proposed an MCP server, so a harness such as Claude Code or Codex can read
team findings out and send calendar findings in, and a direct calendar connection. He approved
this direction against the brief's healthcare exclusion, and said more deterministic than model
features is fine if it solves the real problem.

| PR | Change |
|---|---|
| #233 | `docs/pivot.md` and `docs/escalation.md`: the new scope and the check-in alert's choices with their options; `main` tagged **`v0.9-personal`** (the whole individual app, one checkout away) |
| #234 | The individual side (Ask, findings, reminders, smart alarms, memory, logging) kept but off by default behind `FA_PERSONAL_FEATURES`: its endpoints answer 404, its background jobs stop, the app hides its screens (Reminders becomes Inbox). Live in production the same day; the pilot moved to the team product |
| #235 | **Check-in alerts**, backend and screens (below) |

**Check-in alerts (#235).** Code only, no model. For members who opted in, the rule runs after
each successful Google Health sync: at least 2 of sleep, recovery, HRV, resting heart rate and
stress far outside the person's own usual range on at least 5 of the last 7 **confirmed-worn**
days. The person is told at once with the exact time it goes out, **one hour** later, and can send
it now or stop it. Then the supervisor and the team's HR contact get "You have a check-in request"
and, on the Check-ins screen only, the person's name: never a value, metric or reason. They mark
it checked in or not needed. Consent is to the **roles**, so a new holder needs no fresh consent;
one rule (`current_holder`) decides who holds a role for delivery and every later access.

**Review rounds.** The check-in PR went through four review findings before merging, each fixed
with a regression test confirmed to fail without the fix:

| Finding | Fix |
|---|---|
| Unknown wear counted as worn | only days with a recorded wear time of at least 10 hours count |
| A failed calendar sync rolled back its own failure record | sync runs written in their own transactions (calendar branch) |
| A demoted HR contact still received a request sent at the end of the hour | recipients checked for their current role at send time |
| A former HR contact could read the name in their inbox | notifications carry no name |
| Send now worked after leaving the team | leaving withdraws at once; Send now re-checks |
| A supervisor demoted after sending kept access | one role rule for delivery and access |
| A replaced HR contact kept access and reminders | the same rule; their delivery record stays for the audit |

**Measured** on the synthetic people of `tests/test_checkin.py` (42 tests): **0 of 11,400**
overlapping 7-day windows of 100 calm people raised an alert (the test requires under 0.5%); a
planted extreme week was found in **100 of 100** (the test requires 95); one signal only, one
bad night and three bad days raised 0 of 30 each (the test allows 1), and a barely worn week,
missing wear, old data and short history 0 of 20 each. Synthetic people have mild, well-behaved noise, so zero alerts on them shows the rule is not trigger-happy by construction; it is not a false-alarm rate for real people. Full backend suite 2,931
passed; app 198 tests; browser runs of every check-in screen in light and dark mode.

**Built, not merged yet:** Google Calendar as daily meeting load (only event times are read;
titles, notes and attendees never leave Google), with a team "Meeting load" card from at least 5
people; the HR invitation by email (half built). Outlook is set aside (Karim, 2026-11-25).

## 2026-11-22: deliverables and DevSecOps

| PR | Change |
|---|---|
| #196 | `docs/api.md`, generated from the API's own OpenAPI schema by `python -m app.api.reference` (85 operations with their access level, 42 error codes, every schema); a test fails when it drifts. README quickstart: mock app, whole stack, CI checks, evaluation |
| #197 | Expo packages brought to SDK 58's expected versions: `expo-doctor` 20/20, no high npm advisory left |
| #198 | `docker compose --profile app up --build`: Postgres, the API (the Railway image) and the web app (the Vercel export) |
| #199 | Dependabot (weekly, grouped; Expo SDK packages left alone), CodeQL (Python and TypeScript, security-extended: 0 alerts), pip-audit and npm audit (fail on high) |
| #200 | A smoke test of production after each Railway deploy (`scripts/smoke_test.sh`, no sign-in or data) |
| #201 | Coverage in CI with a floor: backend 94% (floor 92%), mobile 35% of all of `src/` (floors just under) |
| #202 | Sentry error reports for the API, off until `FA_SENTRY_DSN` is set; no message, value, body or person leaves ([monitoring.md](monitoring.md#errors-sentry)) |

Left for Karim: a Sentry project and its DSN on Railway; whether to turn on Dependabot alerts in
the repository settings; whether the course brief asks for a GitHub Project board (paused until
checked).

## Local setup

1. Backend: `python3 -m venv .venv && source .venv/bin/activate && pip install -e "backend[dev]"`.
2. Database: `docker compose up -d db` (Postgres on port **5433**), then
   `alembic -c backend/alembic.ini upgrade head`.
3. `.env` at the repository root (git-ignored; copy `.env.example`): `FA_TIMEZONE`,
   `FA_EXPORT_DIR`, `FA_GOOGLE_CLIENT_ID` / `FA_GOOGLE_CLIENT_SECRET` for live data, and
   `FA_OPENAI_API_KEY`, `FA_TYPESAFE_API_KEY` and `FA_LLM_SPEND_CAP_USD`, used only by the
   individual side's agent, which is off. Both API keys are set on Karim's machine; **budgets are
   about $5 each**, see [costs.md](costs.md).
4. Live data: `python -m app.sync connect`, then `check`, `compare --export Takeout`,
   `pull --email <account>`. Run from the repository root.
5. App: `cd mobile && npm ci && npx expo start` (Expo Go) or `npm run web`.

### The Google Cloud project

The Google Health API is enabled in the Google Cloud project **`fitbit-agent-503p`**. Its OAuth app
("Patterns 503P") is **External** and in **Testing** mode, with the account that owns the Fitbit
data added as a test user and four read-only scopes: `googlehealth.activity_and_fitness`,
`googlehealth.health_metrics_and_measurements`, `googlehealth.sleep`, `googlehealth.nutrition`.
The OAuth client is of type **Desktop app**; its ID and secret live only in `.env`. These scopes
are restricted: publishing would need Google verification and a security assessment, so the app
stays in Testing (at most 100 test users; sign-ins expire after 7 days and need `connect` again).
To let someone else sign in, add their Google account as a test user in the console.

### Data on disk (all git-ignored)

| Path | What |
|---|---|
| `Takeout/` | first export (2026-06-27 to 2026-10-15), legacy layout with `Global Export Data` |
| `data/raw-2026-10-21/` | second export: no `Global Export Data`, sleep in `UserSleeps*` (v1 and v2 algorithms), nutrition values all "N/A" |
| `data/google_token.json` | the Google sign-in (mode `0600`) |
| `takeout-*.zip` | the original downloads |

## Decisions and findings
- **Live API is the data source going forward**; Takeout stays as an offline import.
- **Accounts are our own.** Invited pilot mailboxes are approved at sign-up. Other accounts wait for owner approval. Email and password (scrypt
  from the standard library, sessions as random tokens stored only as hashes, 5 failed log-ins
  lock an email for 15 minutes). The Google Health app is in Testing mode, so each approved person
  must also be added as a test user in the console by hand (Google has no API for it); approval
  is the reminder to do that. Signing in with Google was dropped: it would have needed a second,
  public Google app just for sign-in. The owner's own account is approved with
  `python -m app.auth approve <email>`, never automatically, since there is no email check yet.
  The data owner created by the sync has no password; they claim the account with
  `python -m app.auth set-password <email>` (asked without echo), which also replaces a
  forgotten or leaked password until there is a reset. A deletion request is honoured with
  `python -m app.auth delete <email>`: it lists how many rows will go, asks for the email again,
  deletes the account and everything pointing at it (a supervisor's teams too), then counts again
  and rolls back if anything is left. It prints counts only, never content.
  The app shows each phase's screens only (signed out, waiting, approved), so a deep link cannot
  skip sign-in or approval. Each person sees only their own data.
- **Never mix sources in one history.** The API's sleep is Google's v2 algorithm; the legacy
  export's is v1, about 38 minutes a night apart. Daily metrics are stored per source.
- **The API lacks** readiness, Fitbit's sleep score and cardio load; its sedentary periods do not
  reproduce Fitbit's sedentary total, so that column is left out. The recovery score uses sleep
  minutes and efficiency instead of Fitbit's sleep score.
- **Each person sees only their own data.** Live Google Health days from the database; only the
  owner falls back to the Takeout export, and only with no live data at all. New people get their
  whole history on the first sync (the API has no lookback limit; 90 or 14 days per request).
- **Look:** a landing page with an expanding hero, the "Track day" palette (cream, track orange,
  sky blue; light by default with a System/Light/Dark switch), quiet pill buttons, and sign-in
  pages with a photo beside the form. Photos are free to use (Pixabay, Unsplash licences).
- **Platform:** Railway (backend and Postgres) and Vercel (web); Prometheus and Grafana for the
  API's metrics ([monitoring.md](monitoring.md)).

## 2026-12-03 — completed supervisor acceptance and tool-clarity repair

Local branch `test/supervisor-acceptance`, measured application `2165c37`. The
[completed report](supervisor-acceptance-final-2026-12-03.md) records generalized supervisor
ID/date/schema/state/error guidance repairs, 74 focused checks and a full backend run:
3,327 passed, 16 skipped, six known expected failures. No statistical calculation, protected
approval gate, mobile code or breaking API shape changed.

Twenty final fresh request/state variants: 17 acceptable, three requiring review for unsupported
assistant claims. Eight requests use constructed groups with **real LifeSnaps and PMData Fitbit
records**, eleven workplace scenarios are **fully generated**, and one is mixed-catalogue
clarification. Participants are reused, not coworkers; review is Codex AI, not a human supervisor
rating. The original first review (14/20) remains; a consistency adjudication is separately
saved at 13/20. Corpus variants differ, so no paired causal improvement claim is made.

Both approved subscription runs total $1.5148961 at list price, below $3. All attempts are
included; no paid judge, Google traffic, production writes or automatic answer retries. A fresh
DB session confirms one pending cancellation submission, event active at revision 0 and decision
proposed. The final investigation found no further justified runtime repair within this scope;
no additional model run is planned. The report discloses incomplete coverage, residual assistant
mistakes, known release/privacy gaps and the separately evolving direction-band work.


## 2026-12-03 — supervisor interpretation contract and authorized follow-up

User authorized the remaining general clarifications and conditional merge. Current main's
#324 is integrated. Candidate `094335c` adds supervisor `weekly_defaults`, report `selection`,
descriptive `statistical_scope` and survey `disclosure` fields; calculations and permission/
approval rules are unchanged. The [completed follow-up](supervisor-contract-followup-2026-12-03.md)
records 13/14 acceptable answers. One clarification still generalizes last full week as the
default despite the per-tool metadata; choose dates explicitly and inspect the selected week.
Counts and sensitivity errors are absent in the new variants. This supplies criterion 2's
fresh acceptance/review evidence, not perfect assistant accuracy or a human usefulness score.

Three requests use **real LifeSnaps/PMData Fitbit records in constructed groups**, ten workplace
scenarios use **fully generated data**, and one clarifies the mixed catalogue. Participants are
reused and not coworkers. Review is by Codex AI. The fourteen attempts cost $0.5391836; all three
runs total $2.0540797 within the shared $3 approval, with no retry or paid judge. Event/decision
state remains protected. Runtime fixes, tests and sanitized evidence are committed; merge waits
for the required backend and mobile CI checks. See the report for the local broad-run assertion
correction, focused verification, complete mobile checks and retained privacy/release limits.


### Supervisor PR integration with #328

Integrated main `b81e57f`, preserving #328's `most_means` wording and all supervisor acceptance
metadata and limits. Combined lint/format checks and 52 affected tests pass. #329 trial-merges
without textual conflicts, but its pending HR-only alert behavior would require a subsequent
workflow and acceptance-case update. #330 is a separate evaluation branch. No new paid run
was made; the earlier assistant results retain their measured revisions.


### Doctor-reviewed HR-only alert closure in the supervisor candidate

At Karim's explicit request, #329 is integrated into #326, retaining its doctor-reviewed
thresholds and deployment hold. The MCP alert tool is removed (18 tools); legacy sharing is
always disabled and enabling is rejected, including with prior consent. Connection-screen copy,
mock behavior, workflow, MCP, architecture, security, QA and agent guidance now agree. Historic
measurements and verbatim reviewer questions remain dated history. No external email was sent.

The updated affected backend selection passes 140 tests, including captured-email checks for
immediate sends, timed sends and reminders, with and without HR, and with historical supervisor
delivery records. Mobile lint/typecheck and all 30 suites/285 tests pass; Expo Doctor passes
20/20 and web export succeeds. The changed connection screen was inspected in light and dark
modes with synthetic demo accounts and no browser errors. Full backend and required CI remain
the merge gate; no new paid assistant run is claimed.


## 2026-12-03 — FM-22, current contracts and duplicate-session retest

Karim requested these reliability gaps be investigated if still undone. #320 already added
the daily-response guard; stale docs still called FM-22 planned. A further date-entry reset
after error/retry was reproduced and fixed (`af583be`). The exported daily view passes 12/12
fault/theme cases; the FM-22 unit selection passes 29/29. Current API fixtures pass 45/45 shape
checks in 11 groups, including the two consent fields missing from the older 42/44 replay.
All new fixtures are fully generated, with no LifeSnaps/PMData records or real provider calls.

#324 already fixed cross-session duplicates. The new `b24caf0` regression uses fresh MCP
servers/auth contexts and new request IDs, finding one proposed draft and no notifications;
conflicting overlap is refused. The old assistant benchmark remains 11/12. Complete backend
3,399 passed/16 skipped/6 known xfails; mobile 292 tests/30 suites and coverage, lint/typecheck,
Expo Doctor 20/20 and web export pass. See [the completed record](reliability-followup-2026-12-03.md)
for revisions, repeat commands and boundaries. Raw bodies, screenshots and fixture credentials
remain ignored. No paid run, production outage, email or deployment was performed.
