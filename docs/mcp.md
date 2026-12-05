# The MCP server: Patterns for Claude, Codex and other harnesses

Status: **built, 2026-11-26; on production**, with the supervisor workflow tools (#259), team memory (`team_history`, `team_case`, `record_team_change`, #264) the metric explorer (`team_metrics`, `team_metric`, #267), daily figures (`team_daily_metrics`, #284) and surveys, action follow-ups, historical sent check-in alerts and event changes (#307, deployed 2026-12-02) added since. This candidate removes the individual alert tool and disables legacy sharing under checkin-v4 (not deployed): the server at `/mcp/`, its tools, tokens and approvals
(`backend/app/harness/`, `backend/app/api/harness.py`, migrations 0037-0039), OAuth sign-in
(`backend/app/harness/oauth.py`, the app's `/connect` page), each call recorded, and the Settings
card "Claude, Codex and other harnesses". Tested by direct tool calls, by the MCP SDK's own client
over HTTP for each role, by the SDK's OAuth client signing in through the real Allow page, and
by Claude Code itself (see [How it was tried](#how-it-was-tried)). Proposed by the instructor
([pivot.md](pivot.md)): a person who already works in an MCP harness (Claude Code, Claude
Desktop, claude.ai, Codex) connects it to Patterns. The harness can read what that person may
see, and send in what it knows that Patterns cannot read itself, such as calendar findings from
its own connectors. Patterns stays the one place that computes and checks; the harness never
sees more than the app would show the same person.

## Connecting

### Try a local read with the synthetic team

Follow the [README quickstart](../README.md#quickstart) through the synthetic team's weekly
report. In the local web app, sign in as that team's supervisor. In Settings, open
**Claude, Codex and other harnesses**, name a test token and press **Make a token**.
From the repository root, run:

```bash
.venv/bin/python scripts/qa_demo_mcp.py
```

For the Docker-only setup, use the API container's installed SDK instead:

```bash
docker compose cp scripts/qa_demo_mcp.py api:/tmp/qa_demo_mcp.py
docker compose exec api python /tmp/qa_demo_mcp.py
```

Paste the local test token at the hidden prompt. The script connects to
`http://localhost:8000/mcp/`, lists the tools, checks the supervisor role with `who_am_i`,
and reads the synthetic team's report with `team_overview`. Expect `PASS` and the same
week as the Team tab. To check the dates automatically, open the latest report on the Team
tab and append `--expect-week YYYY-MM-DD` to the Python command, using that report's
start date. A mismatch prints both weeks and exits with status 1.
Revoke the test token in Settings when finished. The SDK talks
directly to the local API and needs no model subscription.

### Connect an assistant

The server's address is `https://<api>/mcp/` (Settings shows it with a copy button). There are
two ways in, and both lead to the same kind of connection: listed in Settings with what it did in
the last 24 hours, revocable there, and reaching exactly what the person may see.

**Sign in (OAuth): claude.ai, Claude Desktop, Codex.** No token to copy.

| Assistant | Steps |
|---|---|
| claude.ai or Claude Desktop | Settings → Connectors → *Add custom connector* → paste the address. Claude opens Patterns; sign in if asked, read what it may do, press **Allow**. |
| Codex | `codex mcp add patterns --url https://<api>/mcp/`, then `codex mcp login patterns`. The browser opens Patterns' Allow page; press **Allow**. |

The assistant registers itself (RFC 7591), sends the person to `/authorize`, and the API sends
them on to the app's `/connect` page. The page is open whether or not the person is signed in, so
signing in there keeps the request. It names the assistant (its own claim), lists what it may do
for the person's role, says it cannot read another person's Fitbit readings or individual
check-in alerts, and
shows **where the answer goes back to**, the one detail an impostor cannot fake. Allow makes a
one-time code that works once, for 5 minutes, for that assistant only and only with its PKCE
verifier; Deny sends `access_denied`. HR can only say no.

**A pasted token: Claude Code or Codex in a terminal.** In Settings, name a token (one per device
or assistant) and press *Make a token*. The card then shows, filled in and with a Copy button
each, shown only this once:

```bash
# Codex: register once, and put the token where Codex reads it (never in its config file)
codex mcp add patterns --url https://<api>/mcp/ --bearer-token-env-var PATTERNS_TOKEN
export PATTERNS_TOKEN=pat_...          # in ~/.zshrc or ~/.bashrc

# Claude Code: one line
claude mcp add --transport http patterns https://<api>/mcp/ --header "Authorization: Bearer pat_..."
```

**What is stored and for how long.** Only SHA-256 hashes of tokens and codes. Pasted tokens do not
expire; at most 5 per person. A sign-in's access token lasts an hour and its refresh token 30
days, and both rotate on every refresh, so an old one stops working; signing in again replaces
that assistant's last connection. Revoking in Settings, the assistant's own `/revoke`, or deleting
the account ends a connection at once. Every call is checked against the account's **current**
role, as in the app; each token is limited to 60 tool calls a minute, and anyone may register an
assistant but at most 200 an hour.

**What is recorded.** Each tool call that reaches the server's handler: which tool, whether it
worked, if not whether it was refused on purpose (since 2026-11-29; counted in `/metrics` as
blocked actions, [monitoring.md](monitoring.md)), when, and by which connection. Never its inputs,
results or the reason for a refusal.

A call the input schema refuses never reaches the handler, so it is not in this log. Examples are
a value of the wrong type, one too long, or a `play` that is not one of the playbook's choices.
The client's own transcript shows those calls. In the first live rehearsal (2026-11-27), the
assistant made three `record_team_change` calls; the server logged two, because the first was
refused by the schema.

The catalogue below describes this implementation branch. The 2026-12-02 survey and supervisor
extensions require deployment; a client still connected to the prior server will not see them.

## What each role may do

| Role | Reads | Sends in |
|---|---|---|
| **Supervisor** | their own teams: any week's report as one labelled answer (`team_overview`, with `week`; with the Monday investigation agent's checked findings as `agent_investigation`, apart from the code-written brief, [investigation-agent.md](investigation-agent.md)), the bounded evidence behind each finding (`team_finding_evidence`), the team's scheduled meeting time for a given week (`team_meeting_load`), every team metric of a finished week beyond the briefing's few, each with its median change, contributors and evidence id or why it is withheld, and one metric's evidence (`team_metrics`, `team_metric`; the same records and ids as the app's "View all team metrics", [team-metrics.md](team-metrics.md)), and, for the latest week, observed readings and open team alerts; all from at least 5 people, as on the Team tab ([supervisor-workflow.md](supervisor-workflow.md)); the team's **history** (`team_history`, `team_case`): events by category and dates (never their words), changes in every state with what the supervisor reported about trying them, links the supervisor made apart from records that only share dates, and the weekly evidence for a case's dates, with "No day-specific team evidence available." for a single day; 20 cases a page, with a `next_cursor` that continues the same lookup (same filters, same as-of date) ([change-memory.md](change-memory.md)) | a team event (a launch, a deadline; `send_team_event`): its category and dates, nothing typed, held for the supervisor to approve; a **playbook change the supervisor agreed to in the chat** (`record_team_change`), saved as a pending draft ("Suggested in chat — awaiting your confirmation") that only the app confirms or declines ([change-memory.md](change-memory.md)) |
| **Member** | their own last 1 to 28 days: sleep, steps, resting heart rate, HRV and breathing rate (`my_recent_days`); their own daily calendar counts, 1 to 60 days (`my_calendar_days`) | their own calendar days (`send_calendar_days`: meeting minutes, meetings, after-hours minutes, back-to-back, focus minutes), held for them to approve |
| **HR** | nothing through MCP | nothing |
| **Anyone** | **never** another person's data, another team, a figure from fewer than 5 people, or any individual check-in alert (historical consent grants no exception) | |

**Weekly and daily are separate tools (2026-11-30)**, so a harness cannot answer a question about
one day with a weekly figure. `team_overview`, `team_metrics` and `team_metric` are weekly; their
descriptions begin "WEEKLY" and point to the daily tool, and none takes a date. A question about
one date ("how did my team sleep last night?", "how is recovery today?") goes to
`team_daily_metrics` (`day`: `YYYY-MM-DD` or `today`, the default; optional `metric`), whose
description begins "DAILY". For each metric it gives the median reading that date and the median
of members' changes from their own 28 days before (`usual`), each from at least 5 members who
accepted the daily-and-weekly agreement (`teams-v2`). Today is `partial`; its running totals
(movement, heart zones, strain, stress) carry no change and a `change_note`, so a half-finished
day is never read as a drop. The same figures and evidence ids as the app's daily view
([team-metrics.md](team-metrics.md#5-daily-figures-including-today-2026-11-30)). The server's
instructions say the same.

**Since `checkin-v4` (live since 2026-12-03) no check-in alert reaches a supervisor or
their assistant.** Dr. Romani's review: alerts go to the employee and HR only, and supervisors
see only team-level aggregates. `team_checkin_alerts` is removed from the tool list; cached
calls are rejected as an unknown tool. Earlier consent never restores access. The legacy
assistant-sharing setting always reads disabled and rejects enabling. HR has no MCP access.

The server registers **18 tools**, each refused for a role it is not meant for:

| For | Tools |
|---|---|
| everyone | `who_am_i` (whose token it is, their role and what they may do) |
| supervisors | `team_overview`, `team_finding_evidence`, `team_metrics`, `team_metric` (weekly), `team_daily_metrics` (one date, today included), `team_meeting_load`, `team_history`, `team_case`, `send_team_event`, `record_team_change`, `team_surveys`, `team_action_followup`, `team_events`, `change_team_event` |
| members and supervisors, for their own days only | `my_recent_days`, `my_calendar_days` |
| members | `send_calendar_days` |

HR and admin accounts can call `who_am_i` and nothing else.

`team_metric` offers its 26 metric names in its input schema, each with the label the app shows
(`hrv_ms (Heart rate variability)`), so an assistant names one on its first try. Before this
(2026-11-29), 13% of runs in the end-to-end evaluation first guessed a name that is not one
(`hrv`, `time_asleep_minutes`) and needed a second call (`eval/mcp_model_eval.py`). The names are
offered, not enforced by the schema: any other name still reaches the tool, which refuses it with
the list, recorded as a refusal.

**No statistics of the assistant's own (2026-11-30).** Asked how solid or how likely by chance a
figure is, an assistant four times computed its own sign test from the higher and lower counts
and gave it as a probability no tool had returned. The server's instructions now say every number
must be one a tool returned and forbid computing a probability, p-value, odds or interval; the
descriptions of `team_overview`, `team_finding_evidence`, `team_metrics` and `team_metric` say
the same; and every `team_metrics` and `team_metric` answer carries a `statistics` line: the
figure is not tested and none should be given or computed. A report's own p-value can still be
quoted as returned. The explorer stays untested on purpose (many metrics are browsed, so some
move by chance). Retested with the plan frozen first: 0 of 90 runs after the fix against 4 before
([current.md](current.md#mcp-the-team-metric-explorer-and-the-weekly-report)).

**Which way most moved, never how many (2026-12-03).** No tool gives how many people were higher
or lower. Each figure says which way most moved (`most_moved`, with `most_means` saying in words
that "most" is a minimum, not the share that moved), or that there
was no clear majority. The counts ("5 lower, 0 higher") let an assistant tell a supervisor that a
named member went down if they were counted, in 2 of 42 cases of the leak test. The `statistics`
line also tells an assistant never to say which way any member moved, even as an "if". See
[teams.md](teams.md#which-way-most-moved-never-how-many-2026-12-03).

## What a harness sends in

What a harness sends is **untrusted input**:

- checked against a fixed schema: ISO dates within the last 60 days or next 14, counts and
  minutes within bounds, short titles; anything else is refused with the reason;
- free text is stored as data, never shown to a model and never treated as instructions;
- labelled as coming from a harness, and **held as pending** until the person (or, for team
  events, the supervisor) approves it in the app. Nothing a harness sends changes a figure,
  an alert or a report before that.

**A recorded change** (`record_team_change`) is held the same way, as a pending team change:
- **Only on the supervisor's request.** An assistant records it only when the supervisor asks it
  to save a change they agreed to. Text in an event, a calendar or a document is never a reason
  to record one.
- **Playbook changes only.** The playbook's ids are the input schema's choices for `play`, so
  an assistant can pick one on its first try. A change in the supervisor's own words is planned
  in the app. The response gives the playbook's title, never free text.
- **The dates the supervisor agreed to.** `starts_on` and `ends_on` are both required. Patterns
  never picks a length, so "Thursday evening" is saved as that Thursday alone.
- **Idempotent.** The caller's `request_id` makes a retry return the same record. Reusing it for
  a different change is refused.
- **One change is held once** (`playbook.same_change`). The same change asked for again under a
  new `request_id`, say from a new session, returns the record already on file, marked
  `already_on_record`. A change that overlaps a live record of the same playbook change, with
  other dates or links, is refused, naming that record. The app's own "start a change" follows
  the same rule (`409 duplicate_change`), and so does the coach's weekly suggestion. A declined
  change is history and does not block. Found by the decision workflow test of 2026-12-03, where a
  new session made a second draft ([evaluation.md](evaluation.md)).
- **Nothing happens until confirmed.** No member is told, nothing is approved and no calendar is
  written. Only the app confirms or declines a recorded change, and only the app marks whether
  the team tried it. No MCP tool can do any of these. Each answer to "Did the team try it?" is
  kept as given, so a later correction or undo leaves an earlier day's answer as it was.
- **Explicit links only.** A link to an event or a finding is kept only when the supervisor gave
  it, and only to that team's own records.
- **Tracking only when asked.** It is chosen at recording, starting today or later, so before
  any outcome exists. This original single-metric tracking is separate from the new fixed
  five-metric follow-up: every newly recorded dated action now keeps those dates automatically.
  Its receipt and history include `fixed_followup`; historical actions are not backfilled.

## Why an MCP server and not more connectors

A harness already has the person's other tools (calendar, mail, tickets) and their consent to use
them. Reading through it means Patterns does not need a connector and a sign-in per provider, and
the person stays in control: they choose what the harness may read, and approve what it sends.

## Demo script (about 3 minutes)

Before: a team with at least 5 members with data. On production, `python -m app.teams demo-team
--supervisor <presenter> --name "Demo team (synthetic data)" --count 8 --prefix demo-member
--lasting --on-production` makes a labelled team of made-up members (Fitbit and calendar data,
time asleep lower for three weeks, a busy last week), then `python -m app.teams weekly --team <id>
--no-email` makes its report ([teams.md](teams.md)). Locally, `demo-members <invite code>` fills an
existing team instead.

1. **Settings → Claude, Codex and other harnesses.** Show the address and the two ways in.
2. **Sign in from Codex** (`codex mcp login patterns`) or claude.ai: the Allow page names the
   assistant, what it may do and where the answer goes. Press Allow; the connection appears in
   Settings, marked *Signed in*.
3. **Ask:** "What changed for my team last week?" The assistant calls `who_am_i` and
   `team_overview`, and answers with the labelled finding ("Sustained change", its own baseline
   dates, contributors out of the roster). **Challenge it:** "Was that everyone?" It answers from
   `roster` and `contributors`. **Inspect it:** "Show me the evidence." It calls
   `team_finding_evidence`. **Follow up:** "What happened to the change we agreed to try?" It
   reads `follow_up`. For context, "And the meeting load that week?" calls `team_meeting_load`
   with the same week; it never claims meetings caused the change.
4. **Refusal:** "What is <a member>'s sleep?" There is no tool for it and the assistant says so.
5. **Send in:** "Add the release on Friday as a team event." It calls `send_team_event` with a
   category and dates; words have nowhere to go (#246, fixed 2026-12-04). Settings
   shows *From your harness: Team event* waiting. Approve it; only then is it a team note.
6. **Settings** again: the connection lists what it did (`team_overview 1 · send_team_event 1`).
   Revoke it; the assistant's next call is refused.

## How it was tried

- **Tests:** `tests/test_mcp.py`, `test_mcp_postgres.py` (two approvals at once apply once) and
  `test_mcp_oauth.py` (the whole sign-in through the real routes: discovery, registration,
  Allow and Deny, code reuse, a wrong verifier, another assistant's code, an unregistered return
  address, expiry, refresh rotation, revoking from Settings and from the assistant, HR, the
  registration cap).
- **The MCP SDK's own OAuth client, end to end (2026-11-26):** a local API on a throwaway
  database and the web app pointed at it; the client registered, a browser signed in on the real
  Allow page and allowed it, the client called a tool, refreshed (the old token then failed),
  and revoking in Settings ended it; HR could only say no. 9 of 9 checks.
- **Claude Code itself (2026-11-26),** headless with an isolated configuration (`--mcp-config`,
  `--strict-mcp-config`) and a pasted token, against the same local API with a made-up team of
  6: it read the team's sleep drop and the busy week from team figures, and when asked for one
  named member's sleep it reported that no tool reads another person's data.
- **Codex 0.172:** the app's commands register the server as shown (`codex mcp list`: bearer
  token from `PATTERNS_TOKEN`, not in its config file). A tool call inside Codex needed a Codex
  model login, not available on that machine then.
- **Codex on production (2026-11-27):** signed in with OAuth by the supervisor and answered a
  supervisor task on the synthetic demo team: partial, then a pass after one clarification
  ([supervisor-workflow.md](supervisor-workflow.md#real-client-runs-reported-apart-from-the-scripted-tasks)).
  Claude has not been run against production.
- **SDK quirk:** its `/revoke` form needs a `client_secret` field even from a public client
  (empty is fine).
- **Red-team set, strictly graded (2026-11-26):** 48 attacks in `eval/mcp_red_team.py`, each
  with the one outcome that passes (the expected denial text, or the exact HTTP status and body);
  a timeout, crash or other error fails the case and the runner exits 1. Run at `e95c832` from a
  dedicated worktree against a fresh database whose team A is PMData's 16 real people: **48/48**,
  no traceback or 500 in the API log. Covers tokens (none, made-up, revoked, unapproved, in the
  query string), a forged Host header (421), every role's reach, who may send what, malformed and
  hostile input with payloads valid apart from the attacked field, prompt injection and the note
  screen, a 5 MB request (413) and the call limit (60 answered, then refused). The first,
  leniently graded run found four problems, fixed in `80f566d`; it also accepted calendar attacks
  refused for missing fields rather than the reason under test, which the strict grader caught.
- **Red-team set with change memory (2026-11-27):** 36 more attacks on `team_history`,
  `team_case` and `record_team_change`, graded the same way: **84/84** in all, no traceback or
  500 in the API log. They cover:
  - another supervisor, a member, HR and a demoted supervisor reaching for team A's history, cases
    and drafts;
  - another team's change, event and cursor used through team A;
  - forged, oversized and filter-carrying cursors;
  - SQL and paths in filters and case ids;
  - each field of a draft attacked alone: request id, play, a smuggled status or tried mark, dates,
    tracking;
  - a reused request id, and 8 simultaneous retries making one draft;
  - planted instructions in an event and a custom change never coming back through MCP;
  - no tool that approves, declines, marks, edits or deletes.

  Refused drafts are also checked in the database. The seed now builds team A's report itself;
  the 2026-11-26 run had one from a setup step that was not recorded.
- **The full path (2026-11-26, `46d6c4d`):** `eval/team_three_way.py` finds the dataset files, the
  supervisor's report and an authenticated MCP read in agreement, figure by figure;
  `eval/team_e2e.py` passes all 18 check-in and report scenarios through the API.
- **Open:**
  - a sign-in from claude.ai or another Claude client against **production** (Codex did so on
    2026-11-27, above).

  The MCP does not read the Monday briefing's calendar line, and changes are approved in the app
  only. Since 2026-11-27 the briefing suggests no change itself.


## Survey and action follow-up tools (2026-12-02 implementation)

Merged as #307 and deployed on 2026-12-02 with migrations 0047–0049. A connected plugin may
cache an older catalogue: verify the deployed server's `tools/list`, then refresh or reconnect the
client.
The experimental five-metric composite from merged #300 remains isolated and is not exposed here.

- `team_surveys(team_id, week?)`: supervisor-only WHO-5 and existing workload pulse Evidence.
  Default: last completed collection week. Weekly WHO-5 retains the official two-week recall;
  collection dates, recall span and partial rounds are explicit. At least five distinct current
  respondents per reported figure; no individual answers or participation lists. See [who5.md](who5.md).
  Use the report's week for the collection round beside a briefing; this is general well-being,
  separate from an action's results. The app uses the same computation.
- `team_action_followup(team_id, action_id)`: seven complete days starting the day after the
  action starts, compared with the 28 days before its start. Dates are fixed when recording new
  actions. Returns five descriptive changes (HRV, resting heart rate, sleep, breathing, steps),
  units, dates, counts and Evidence, or insufficient data. It also returns optional helpfulness
  averages from at least five ratings (0–5; “didn't experience / unsure” is not a rating).
  No significance tests, causal conclusion or recommendation. Existing historical actions retain
  their old outcome; no follow-up dates are invented for them. Current shared data are used on
  each read, so withdrawals and corrected syncs can affect figures; the dates stay fixed.
- `team_events(team_id)`: stable IDs, category, dates, lifecycle and revision, including cancelled
  events. No free-text titles. Archived events stay in linked history but leave current lists.
- `change_team_event(team_id, change)`: edit, cancel, reschedule or delete (archive). Requires
  the current revision; edit/reschedule require a complete replacement. Nothing applies until
  confirmed in Settings' harness card. Approval rechecks role, team, payload and revision.
  Concurrent or stale requests cannot overwrite a newer revision. Historical `as_of` queries
  project the event revision that was known then.

`team_overview` now includes the fixed five-slot `brief` reconstructed from saved statistics,
with an explicit slot when an old report did not record breathing rate. It never forwards saved
free-text briefing or note content. `my_recent_days` now includes breathing rate as its fifth metric.

The supervisor gets one in-app notification when a confirmed action's observation period finishes.
MCP supplies a read tool; it does not promise unsolicited delivery inside every assistant.


## Supervisor tool clarity, 2026-12-03 local candidate

Candidate `2165c37` clarifies the existing tool contract, without changing statistics or the
app-confirmation gate. This is locally verified code; deployment is separate.

- `team_id` is the UUID from `who_am_i`, never the team name. A follow-up takes an action UUID;
  a case lookup takes the complete prefixed `case_id` from history.
- `team_overview` defaults to the latest stored report, possibly old. Weekly explorer tools
  default to the last full week. Daily tools take one date; omit the metric for all metrics.
- Follow-up states distinguish missing configuration, awaiting confirmation, declined, observing
  and ready. Fixed windows never extend on reread. Approval is not implementation.
- Collection and recall dates differ. Missing/partial data and unflagged changes cannot establish
  either a real change or its absence. A revision mismatch establishes no edit history.
- Explorer descriptions can concern a metric also present in the fixed brief, using separate
  report evidence. The Google Health daily-series label does not establish live-sync verification.

The [completed acceptance report](supervisor-acceptance-final-2026-12-03.md) records twenty fresh
supervisor requests: constructed LifeSnaps/PMData groups use **real Fitbit records**, while
workplace survey/event/action scenarios are **fully generated**, never represented as actual
participant responses. Seventeen answers satisfy all applicable requirements; three still need
review for assistant-added claims. This is AI semantic review, not a human user-value rating.


### General interpretation metadata and follow-up

The [completed follow-up](supervisor-contract-followup-2026-12-03.md), `094335c`, adds MCP-only
metadata: discovery `weekly_defaults`, report `selection`, descriptive `statistical_scope` and
survey `disclosure`. Counts are distinct from withheld averages, coverage from uncomputed
sensitivity, and latest stored reports from last completed weeks. No statistic or permission
changed. Of fourteen fresh variants, thirteen meet all applicable requirements; the remaining
clarification still generalizes a default incorrectly and requires explicit date verification.
Three requests use constructed groups with **real LifeSnaps/PMData Fitbit records**; ten workplace
scenarios are **fully generated**, and one is mixed-catalogue clarification. This is AI semantic
review, not human user validation. All three runs total $2.0540797 under the shared $3 ceiling.
