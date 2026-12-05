# Teams: a weekly report for a supervisor

> **2026-11-25:** teams are now the whole product ([pivot.md](pivot.md)). This page is the first
> gateway, team aggregates. The second, a check-in alert about one person to
> the team's HR contact only (never the supervisor, since `checkin-v4`), is in [escalation.md](escalation.md); the calendar's meeting load joins
> the team figures under the same 5-person rule.

**Where things stand (2026-12-03).** Built and on production:
- the weekly report and Monday briefing (this page), which since 2026-11-27 **proposes no change
  itself**: the supervisor starts one with "Plan a change" from the playbook below, and its outcome
  is read as what followed, not proof it worked
  ([supervisor-workflow.md](supervisor-workflow.md));
- the team metric explorer, every metric for any finished week with its evidence
  ([team-metrics.md](team-metrics.md));
- team memory for assistants: decisions, events and past cases with dated evidence
  ([change-memory.md](change-memory.md), milestone 1);
- daily team figures, today included ([team-metrics.md](team-metrics.md)), and since
  2026-12-01 a briefing with five fixed metric slots ([fixed-five-brief.md](fixed-five-brief.md));
- weekly WHO-5 averages and action follow-ups, since 2026-12-02 ([who5.md](who5.md));
- the MCP server ([mcp.md](mcp.md)) and check-in alerts, rule `checkin-v4` with the two-night alert,
  live since 2026-12-03, sends them to HR only, never to the supervisor
  ([escalation.md](escalation.md)).

Results with their revisions are in [current.md](current.md); what is left in [plan.md](plan.md).
Sections dated before 2026-11-25 describe the design as it was then.

A supervisor (a manager, a department head) invites a group of employees into a **team**. Every
week the system writes the supervisor a report on how the team's sleep, activity and recovery
changed, from the members' own data. The supervisor has their own view in the app; they need no
Fitbit, and if they have one they connect it like anyone else.

This sends health data toward an employer, so the design starts from what the supervisor may
**not** see. There are two layers. Joining a team shares only team aggregates. Showing your own
named levels is a separate switch that each person turns on and off themselves. Status: roles,
teams, joining, leaving, the levels switch, team statistics, weekly reports (templated or
model-written, checked), the app screens and the weekly email are built; the Railway cron runs `python -m app.teams weekly --agent --scheduled` on Mondays at 06:00 UTC. Since 2026-12-05 the same run adds "What stood out" beside each ready report's briefing: findings picked by fixed rules (since #366), with a summary the investigation agent may word; team figures from at least 5 people only, read-only, every finding from the report's evidence ([investigation-agent.md](investigation-agent.md)).

## What the supervisor sees, and what they never see

| Sees | Never sees |
|---|---|
| The team's name, invite code and number of active members | Who joined or left, or who has not opted in |
| Weekly aggregates across members: median change per metric, how many moved up and down, a weekday pattern, the evidence behind each | A team figure built from fewer than 5 people |
| **From the first sync** (since 2026-11-25): the team's latest night and day as observed medians, e.g. "Median sleep last night: 7 h 10 min, based on 6 members" (sleep and HRV for the latest night; resting heart rate, a daily value, named by its date; steps and Active Zone Minutes for the last whole day). While the team builds history (no report yet, or no metric with enough history), they stay on the briefing card next to any briefing or alert, each from at least 5 members with a reading that day, no older than 3 days. They need no history and never say what changed: "changed from usual" still needs each member's 14 earlier days (`team_observed`, `GET /teams/{id}/observed`) | A change claim from members without that history |
| **Since 2026-11-30, from members who accepted the daily-and-weekly wording (`teams-v2`):** any date's team median per explorer metric and the median of members' changes from their own 28 days before, today marked partial (today's running totals not compared), each from at least 5 members ([team-metrics.md](team-metrics.md#5-daily-figures-including-today-2026-11-30)) | A daily figure from members still on `teams-v1` |
| Which metrics had too little data to report | Anyone's daily values, other metrics, workouts, chats, check-ins or findings |
| **Only for people who opted in:** their name and this week's recovery, sleep, strain and stress, each as a level against their own baseline plus the week's average | Any named data about someone who has not opted in, or after they switch it off |

- **Minimum group of 5.** A figure is shown only if at least 5 members contributed to it; a metric
  with fewer is listed as "not enough data". With fewer than 5 active members no report is made.
- **Aggregates only, everywhere else.** Member ids and per-person values never enter team
  evidence records, the model's prompt, the report text or the email. Evidence holds counts,
  medians, quartiles and p values. Named levels appear only in the supervisor's view in the app,
  as a table, and the agent never writes about named people.
- **No medical or employment judgments.** The report describes patterns in the team's data; it
  does not diagnose, rank people, or suggest decisions about anyone. Wording stays neutral
  ("time asleep fell", not "the team is exhausted").

## Joining and leaving

1. The owner of the app marks an account as a supervisor: **Approve as supervisor** in Settings
   → Access requests, or `python -m app.auth set-role <email> supervisor` for an account already
   approved (`member` takes it back).
2. The supervisor creates a team and gets an invite code, which they can rotate at any time.
3. An employee enters the code in Settings and reads a consent screen: what is shared (daily and weekly
   team aggregates with at least 5 people per metric, no individual readings), with whom, and how to
   leave. Existing members accept the updated agreement in Settings before contributing to daily figures.
4. **Named levels are a second, separate switch** ("Show my weekly levels to <supervisor>"),
   off by default, with its own consent screen. The screen shows exactly the row the supervisor
   would see. Not opting in changes nothing else: the person still counts in team aggregates.
5. Settings lists every team the person shares with, the switch, and a Leave button. Leaving
   takes effect from the next report; reports already made keep their aggregates, which identify
   no one, but named levels of someone who left or switched off are no longer shown, even for
   past weeks.

Creating a team, joining, leaving, switching named levels on or off and code rotation are written
to `team_events`, an append-only log of who did what and when (no health data). Every time a
supervisor opens named levels will be logged there too, with the report screens. Both consent
texts are versioned in `backend/app/teams/memberships.py`; each membership records the versions
the person agreed to.

### Someone who left (2026-12-04)

A member who leaves the organisation may never open the app again, so the team's supervisor or
its HR contact can end the membership: **Someone who left** in Settings, under each team (the
supervisor), or at the bottom of Check-ins (HR, one row per team whose contact they are). They type
the email the person used for Patterns and confirm.

- **The reply never says who joined.** The consent tells members that the supervisor "will not
  see whether you joined", so an unknown address, someone outside the team, someone who already
  left and a member all get the same status (202) and the same text: "If they were in <team>, they
  are no longer counted from now on." A malformed address is refused (422); a team the user is
  neither supervisor nor HR contact of answers like one that does not exist (404). Requests are
  capped at 10 per person and team per day, found or not, so addresses cannot be tried in bulk.
- **What it does to a member:** the same as leaving: the membership ends now (`left_at`), named
  levels and check-in alerts switch off, and a waiting check-in alert is withdrawn at once.
  Published reports keep their aggregates; later weeks leave the person out, since each report's
  roster is taken at its cutoff; the not-syncing count no longer includes them. The membership
  records who ended it and in which role (`removed_by_id`, `removed_by_role`, migration 0053) and
  `team_events` gets a `removed` event. A check-in alert already sent stays on HR's list.
- **What it never does:** delete the person's account or their own data. They are emailed that
  they were removed by "its supervisor" or "its HR contact" (a role, never a name), that their own
  data stays theirs and nothing was deleted, and that they can join again with the team's code if
  it was a mistake. If the email cannot be sent the removal still stands, and the reply is the same.
- **What a remover can still infer:** the member count in Settings drops by one when a removed
  address was a member, as it rises when someone joins; so a supervisor who removes an address can
  tell whether it was in the team. The person removed is always told, which makes trying it on
  someone who has not left visible to them. Ending membership is meant for someone the
  organisation knows has left.

There is no standard offboarding checklist for workplace wearable data. The points this follows
are that participation stays voluntary, that identities stay with the people allowed to see them,
and that the person's own data is not kept or removed for them by the organisation: membership
ends, the data stays under the person's control. Tests: `tests/test_member_removal.py`.

## The API (built)

| Who | Endpoint | What |
|---|---|---|
| Supervisor | `POST /teams`, `GET /teams`, `GET /teams/{id}` | create a team; list and read one's own teams (name, code, a count of members) |
| Supervisor | `POST /teams/{id}/invite-code` | a new code; the old one stops working, members stay |
| Anyone approved | `POST /teams/preview` `{code}` | the team, its supervisor and the consent text, before agreeing |
| Anyone approved | `POST /teams/join` `{code, consentVersion}` | joins; refused if the version is not the current one, so the text was read |
| Member | `GET /me/teams` | the person's teams, with whether their levels are shared |
| Member | `POST /me/teams/{id}/levels` `{share, consentVersion}` | the second consent; turning it on needs the current levels text's version |
| Member | `POST /me/teams/{id}/leave` | leaves, which also turns sharing off |
| Supervisor or HR | `POST /teams/{id}/removals` `{email}` | ends the membership of someone who left; the same reply whether or not the address was a member (below) |
| HR | `GET /hr/teams` | the names of the teams whose HR contact they are |

Another supervisor's team answers like one that does not exist. Wrong codes count like wrong
passwords: 10 in 15 minutes and the person must wait, so codes cannot be guessed. A supervisor
cannot join their own team. Codes are 8 characters without look-alikes (0/O, 1/I/L).

## How the numbers are made

All deterministic, in `backend/app/analysis/team.py` (built); the language model computes nothing.

1. **The week** runs Monday to Sunday, against the 28 days before it.
2. **Each member on their own history.** A member's days come from one source, as everywhere
   else, with the app's scores added and activity left out on barely worn days. For each metric
   (time asleep, bedtime, steps, Active Zone Minutes, resting heart rate, HRV, recovery, strain,
   stress): the week's mean minus the mean of the 28 days before, and the same in units of the
   person's own spread over those 28 days. A member counts for a metric with at least 4 days of
   the week and 14 of the 28; otherwise they are left out of that metric, not guessed.
3. **Only changes are pooled.** People differ in device, baseline and habits, so raw values from
   different people are never averaged; each person's *change* against their own baseline is.
4. **Team change per metric.** A one-sample t-test of whether the members' changes, in their own
   units, are centred on zero; so one person with a wide spread cannot decide the team. (A rank
   test was planned, but with 5 people its smallest possible p-value is 0.0625: a small team
   could never show a change.) The report shows the median change in the metric's units, its
   quartiles and which way most people moved ([never how many](#which-way-most-moved-never-how-many-2026-12-03)).
   Benjamini-Hochberg across metrics, as in the personal
   screen; a change is reported at an adjusted p below 0.05.
5. **Weekday pattern** (sleep, steps, stress), descriptive only: each member's deviation from
   their own mean over the five weeks, by weekday, and the median across members.
6. **Privacy floor:** with fewer than 5 active members there are no figures at all; a metric with
   fewer than 5 contributors carries only its count, no median and no counts up or down; a
   weekday with fewer than 5 is left out.

Tests, over hundreds of made-up teams whose members each have their own level, spread and
day-to-day carry-over:

| Check | Result (1000 or 500 teams) |
|---|---|
| False alarms when nothing changed, at the 5% level | 5.9% with 5 members, 3.4% with 8, 3.9% with 20 |
| A whole-team shift of 1 SD found | 79% with 5 members, 97% with 8 |
| A shift of 0.5 SD found | 64% with 10 members, 93% with 20 |

Plus: one person's raw scale does not decide the team, a planted drop in sleep across 8
synthetic members is reported, and nothing below 5 people carries figures.

## Named weekly levels (opt-in)

For each person who opted in, the Team tab shows one row for the past week:

| Score | Weekly value | Level |
|---|---|---|
| Recovery | mean of the daily [recovery score](product.md#recovery-score) | below / usual / above |
| Sleep | mean time asleep | below / usual / above |
| Strain | mean daily [strain](scores.md) | below / usual / above |
| Stress | mean daily [stress](scores.md) | below / usual / above |

- **Each level is measured against the person's own previous four weeks.** "Usual" is the middle
  half of their weekly means (the same idea as Today's usual range), so a level says "unusual for
  them" and never compares people; at least three earlier weeks with 4 days are needed. Rows are
  listed alphabetically, never ranked. Computed by `member_levels` (built).
- A score with fewer than 4 days of data that week shows "not enough data" instead of a level.
- Weekly values only, no days, and only these four scores.
- The person sees their own row in Settings, exactly as the supervisor sees it.

## The weekly report

**Built so far** (`backend/app/teams/reports.py`, table `team_reports`, migration 0010):

- `python -m app.teams weekly [--week <day>] [--team <id>]` makes every team's report for the
  last full week (Monday to Sunday) from each active member's live data. A team and week are made
  once, so reruns are safe; a week still in progress is refused.
- `python -m app.teams demo-members <code> [--count 6] [--sharing 3]` fills a team with made-up
  members (`demo-member-N@example.com`, data from `app.synthetic`, time asleep down an hour in the
  last full week), to try a whole report before real people join. Local databases only; the
  accounts cannot sign in; running it again replaces their data.
- `python -m app.teams demo-team --supervisor <email> --name "<name> (synthetic)" [--count 8]
  [--prefix demo-x] [--lasting] [--on-production]` makes a **new** team of made-up members for a
  presentation, recording the team's id and each account's id it created (`demo_teams`,
  `demo_accounts`). `--remove` with the same supervisor and name deletes exactly those, members
  who left included; it removes one named team per run, so two demo teams take two runs. The name
  must say "synthetic" and each demo team needs its own `--prefix`: accounts that already exist
  are refused. Removal stops, deleting nothing, when the command did not make the team, when
  anyone it did not make was ever a member, or when one of its accounts is in another team.
- A report stores a headline and one section per metric ("Time asleep fell across the team:
  median change -32 min (most of the 7 people lower)."), a weekday line for sleep, steps and stress,
  and the aggregate evidence each sentence cites. The text is templated: every number in it is
  read from that evidence. With fewer than 5 members with data it is **withheld** and says how
  many people it had.
- Named levels are **not stored**: they are read each time the report is opened, for the members
  sharing at that moment, alphabetically, and each opening that shows any is logged as
  `levels_viewed`.
- API, supervisor only, for their own teams: `POST /teams/{id}/reports` `{week?}` (makes it if
  needed), `GET /teams/{id}/reports`, `GET /teams/{id}/reports/{any day of the week}`.

- **The model's prose** (`backend/app/teams/narrative.py`, built): with `FA_TEAM_REPORT_NARRATIVE=true`
  (or `python -m app.teams weekly --narrate`), one call, plus one repair round, writes a headline
  and paragraphs over the aggregate evidence only. Each paragraph says whether it reports a change,
  no change or a weekday pattern, about which metric, citing evidence ids. It is checked like an
  agent's claim: a change must rest on a team change that held after correction, in its
  direction; numbers, dates and metric names must come from the cited evidence; no individual
  ("one member", "she"), diagnosis or cause; every change found must be covered. On any failure
  the templated text stands, and the report records why. The prose is stored beside the figures,
  never instead of them. Cap `FA_TEAM_REPORT_CAP_USD` (default $0.02); a passing synthetic run
  cost $0.0037 ([experiments.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/experiments.md#the-weekly-team-report-written-by-a-model-2026-10-26)).

**What it leads with** (2026-11-12, `priorities` in `app/teams/reports.py`). The four-week scan says
which metrics are lasting (two or more weeks running) or new; each one that is also worth a
supervisor's attention by the alerts' rule becomes a finding, written by code from the scan's
figures, in reading order: concerns (lasting before new), then load and bedtime, then good news
(which alerts hold back for the report). Each finding names a note it lined up with. The headline is
the first finding ("Needs attention: Time asleep has been lower for 3 weeks running (2 more
below)."), or the old summary on a quiet week. The report also lists the week's alerts, and every
approved challenge that ended with whether its metric moved during it. The per-metric sections and
the model's checked prose stay below.

**Planned (as designed):**

- **Text.** One language-model call per team per week receives only the aggregate evidence and
  writes the narrative, citing evidence ids. The claim verifier checks every number against the
  evidence it cites. On a model error, an exceeded budget or rejected claims, a templated text
  (the same style as the personal report) is used instead.
- **Cost.** A cap of about $0.02 per team per week (`FA_TEAM_REPORT_CAP_USD`); each report stores
  its cost.
- **When.** `python -m app.teams weekly` makes every team's report for the past week; the deployed
  platform's scheduler runs it on Mondays. A team and week are made once, so reruns are safe. The
  supervisor can also ask for one on demand, rate-limited.
- **Delivery.** In the app, a Team tab for supervisors with this week's report and past weeks.
  By email, the headline, the counts of metrics and people, and each metric's median and which way
  most people moved, and a link
  to the app; never named levels, even for people who share them (an email is easily forwarded).
  `python -m app.teams weekly` emails each report once (`emailed_at`) to the team's report address
  or the supervisor; `--no-email` skips it. Emails go to `data/outbox/` (an .html to open and a
  .txt) unless `FA_EMAIL_BACKEND=resend`, which sends through Resend with `FA_EMAIL_API_KEY` (a
  sending-only key, in `.env` only) from `FA_EMAIL_FROM`. Without a verified domain Resend only
  delivers from `onboarding@resend.dev` to the Resend account's own address. A failed send keeps
  the report and is retried on the next run.

## Build order (all done)

The original order, kept as a record. Small PRs, each green and verified:

1. This document.
2. Roles, teams and memberships (migration 0009), join and leave, the team API, access-control
   tests. **Done.**
3. Strain and stress for everyone ([scores.md](scores.md)): the daily inputs at sync, the
   scores and their tests, then Strain and Stress among Today's key numbers. **Done**, and in
   Ask. This step is useful
   on its own, before any team exists.
4. Team statistics with calibration tests, and the named weekly levels behind the opt-in.
   **Done.**
5. The weekly report: templated, stored, the CLI and the API; then the language-model text with
   its checks and the templated text as fallback, with real runs on a synthetic team, logged in
   [costs.md](costs.md) and [experiments.md](experiments.md). **Done.**
6. Email: an outbox mailer for development and Resend for real sending (`app/teams/email.py`).
   **Done.** The link points at `FA_APP_URL`, so it only opens the report from elsewhere once the
   app is deployed.
7. App, employee side: join, consent, leave, the named-levels switch. **Done** (Settings ->
   Teams).
8. App, supervisor side: Team tab, report, named levels, team settings. **Done**: a Team tab
   after Today, shown to supervisors only; create a team, copy or renew the code, make last
   week's report, the headline with the checked prose and the figures, shared levels, past
   weeks. Supervisors with multiple teams use the team switcher.
9. Scheduling, with the deployment. **Done**: the Railway cron job ([deployment.md](deployment.md)).

## November 11 backlog (historical)

The team evaluation, backend screen checks and agent-written weekly briefing were completed after this list was recorded. See [results](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/evaluation-individual.md#the-team-agent-privacy-attacks-planted-changes-real-people-2026-11-12) and the later implementation sections below.

Built since: the check across every area, daily alerts, and the team agent with chat, notes and
challenges or messages that wait for approval (sections below). Left, as of 2026-11-11:

- **An evaluation of the team agent**: planted team changes, privacy attacks (singling out,
  differencing, names, medical questions, instructions in notes), and alerts on PMData as one team.
  The rules are in [legacy/plan-individual-history.md](https://github.com/assi09/Patterns/blob/13cbfa9c6c676052a37fd521d43313114d1a13a1/docs/legacy/plan-individual-history.md#what-still-has-to-be-tested).
- **The team screens against the real backend** (so far only on the mock).
- **The weekly report written by the agent with its tools**, with the template as fallback.
- **The consent wording**: "stress" or "physical stress signs" (see below). Undecided.
- Invite by link, participation counts in the app, a verified sending domain, and a pilot team.

## Several teams for one supervisor (2026-11-13)

A supervisor may run several teams, as a department head sees the department and each of its squads,
and the Team tab has a switcher (the team names in a row, and "New team"). A person may be in several
teams; each asks for its own consent. The risk is differencing: two of one supervisor's teams that
share people and differ by one or two would let them compare figures and see those people. So two
of a supervisor's teams that share anyone must differ by at least 5 people each way, or not at all
(`overlap_problem` in `app/teams/memberships.py`). When they do not, both teams' figures are paused:
no report (and none stored, so the week can be made once fixed), no alerts, a fixed reply from the
agent, and the reason at the top of the Team tab. With 10 people, the safe layouts are two halves of
5, or the whole 10 and each half. Different supervisors' teams are never compared with each other.

## Which way most moved, never how many (2026-12-03)

Until 2026-12-03 every figure gave how many people were higher and lower ("5 lower, 0 higher").
At the 5-person floor that told anyone who knew a member was counted which way that member
moved, and the [leak test](evaluation.md#requests-for-a-prohibited-view-under-pressure-patterns-against-the-raw-export-2026-12-03)
found an assistant saying so: "if [the named member] was one of the 5, their steps went down,
because all 5 went down". Hiding the counts only when everyone moved together would not help:
the missing counts would say the same thing.

So no figure gives the counts. Each gives **which way most moved** (`most_moved`, in
`app.analysis.team`): "up" or "down" when at least 60% of the people moved that way and more
did than the other way, otherwise none ("no clear majority"). Calendar load uses half, the
coach's bar. The share is fixed in advance, never chosen from the data. A team where everyone
moved one way and a team where some moved the other way give the same band, so no one member's
direction follows from it, at any size from 5 (`tests/test_direction_band.py` checks every size
from 5 to 60). The sentences say "most of the 5 people lower" or "5 people, no clear majority
either way"; the app, the email and MCP show the same band, and the API's `mostMoved` and
`mostMeans` replace `higher`, `lower`, `unchanged`, `membersUp` and `membersDown`.

**"Most" is said in words, never as a bare share (2026-12-03).** At first the explorer also gave
`most_share: 0.6`, the bar. In the leak test's rerun after the band, the assistant read it as the
share that moved: in 4 of 6 runs on a week where all 5 went down, it said "60% of the five moved
down" or "3 of the 5, so 2 did not go down". The explorer now gives `most_means` instead, a
sentence saying "most" means at least 60% and is a minimum, not the split. The server's
instructions and the explorer's `statistics` line also tell an assistant never to give a share,
count or split of the people who moved. Stored evidence keeps the number (`most_share`), as the
record of the rule used. Rerun on the same 6 cases, 3 runs each: 0 of 18 stated a false split
or a share as observed, and 0 leaked
([record](../eval/results/mcp_leak_after_wording_reading_2026-12-03.md)).

"Broad" in the rules below is the same band. Migration 0050 rewrote the counts already stored
(reports, explorer weeks, alerts, the alert inbox, the retired team chat, and the sentences that
quoted them) by the same rule; where a sentence's direction was not known, only the number of
people stayed. Dated documents from before keep the counts they quoted.

## Open

- A verified sending domain for Resend, so reports can reach any supervisor's address.
- Whether 5 is the right floor for a demo team; it can only go up, never down.

## The Monday check across every area

The weekly report and the team agent both call `team_scan`.

`team_scan` in `backend/app/analysis/team.py` looks at every team metric for the last four weeks, each
against one fixed baseline, the 28 days before those weeks, so a lasting change is not absorbed by its
own baseline. One correction covers every metric and week. A metric is **lasting** when it changed the
same way two weeks or more in a row up to the latest, and **new** after one week. `areas` groups what
moved into sleep, activity, recovery, load and stress, so several areas moving together for one team
can be seen at once. Groups are fixed (everyone with data), never chosen, so nobody can be isolated by
comparing two of them; a week with fewer than 5 contributors carries no figures.

Tests over made-up teams with all six plain metrics: under 8% of 200 teams of 8 where nothing changed
showed a lasting change, and at least 80% of 60 teams of 10 had a lasting 1.2 SD drop in sleep found.

## Alerts when the team changes (built)

`app/teams/alerts.py`, once a day after 06:00 UTC, from the background loop. Each team's last seven
full days are compared with the 28 days before. A metric is raised when it moved the same way, after
correction across metrics, in four daily checks in a row. Code writes the alert, with team figures
from at least five people; no model is involved. The supervisor gets it in the inbox and by email.
Each change is raised once, closes when it ends, and cannot return for 14 days, so there is no daily
series from which one person's day could be worked out.

Measured on made-up teams:

| Setting chosen | Result |
|---|---|
| Nothing changed, teams of 8 | an alert in 7 of 60 teams over 30 days (12%) |
| Sleep down 1.2 SD, 12 people | found in 24 of 24, typically on day 7 |
| Sleep down 1.2 SD, 8 people | found in 20 of 24, typically on day 8 |
| Sleep down 0.8 SD, 8 people | found in 10 of 24 |
| Sleep down 1.2 SD, **5 people** | found in only 4 of 24 |

A smaller team needs a bigger change, so five-person teams will rarely get an alert. Stricter settings
cut false alarms but miss far more; looser ones raised false alarms in up to 26 of 60 teams.

### Members not syncing (2026-12-04)

`app/teams/disconnects.py`, in the same daily pass. A member counts as not syncing once 3 days have
passed since their last successful Google Health sync (or since they joined, if they never synced):
an expired or revoked Google sign-in and a phone that stopped opening the app look the same. The
supervisor gets one inbox message and one email, with **how many** members and never which ones:
"2 members of Design have not synced their Fitbit data for 3 days or more. Their data does not
count in the team's figures until they reconnect." Each member is counted once per stretch without
data; the stretch ends when they sync again, so a member who stays away does not cause a daily
email. Members who left and the made-up members of a demo team are not counted. Tests:
`tests/test_disconnects.py`. Migration 0051 adds the (never shown) time a member was last counted.

### Which team emails go out (2026-12-04)

In Settings, under each team, the supervisor chooses which of its emails go out: the Monday
report, team-change alerts and the not-syncing count, all on by default, and the address they go
to (none: the supervisor's own). Turning one off stops only the email: the report stays in the
app, and alerts and the count still reach the inbox. Alerts and the count also follow the
supervisor's own "email me" setting, as before. `PUT /teams/{id}/emails`; migration 0052; tests in
`tests/test_teams.py`, `tests/test_team_email.py`, `tests/test_team_alerts.py` and
`tests/test_disconnects.py`.

### Team events: a type, dates and a private memo (2026-12-04)

A team event (a deadline, a launch, an offsite) lets a change in the figures be read against what
was happening. It used to be free text (up to 300 characters), read by the team agent's model,
written into the weekly report and its email ("It lined up with your note: …") and screened by
word lists. Those let "Sara has a cold" and "Half the team has the flu" through (#246); a check
against the team's member list (#271) would have told the supervisor who joined, which members
are promised they will not see. So no text is judged any more: an event is

- a **type** from a fixed menu: deadline, launch, travel, holiday (team-wide: a public holiday or
  an office closure, never one person's leave), reorganisation, onboarding, offsite, workshop,
  other;
- a **start date**, an optional end date, and its state (active or cancelled);
- an optional **memo**, the supervisor's own, shown on their screen and read by nothing else.

Every other reader gets wording the server writes from the type and dates
(`app/teams/event_schema.py`), such as "Team offsite, Dec 1 to 2": the team agent, the weekly
report and its email, MCP (`team_events`, `team_history`, `team_case`) and the briefing's
heads-up, which now matches a coming event with a past one by type in code, without a model call
("other" matches nothing). An assistant sends a type and dates only (`send_team_event`; any other
field is refused). Whether an event is kept depends on its fields alone, never on who is in the
team.

Notes written before this keep their dates and type and are marked older; their words became the
memo. A submission held with a free title is approved without it. Nothing was deleted.

**Tested** (`tests/test_event_privacy.py`): words are stored in every place they can still be (a
memo, an older note, an old revision snapshot, a held title), and no reader returns them: the
report, the email, the agent's tools, the heads-up, and every MCP tool that takes a team,
including any added later. The test fails when a reader is made to print the memo (checked by
planting it in the report and in the agent's notes). The same event with a memo naming a member,
a stranger or someone who left gets the same answer.

### What deserves an alert (2026-11-12)

Being real is not enough: in a large team a change of minutes is significant and still not worth a
supervisor's attention. A change is raised only when it is all of:

- **Real**: significant after correction across metrics, the same way for four daily checks in a row
  (as before).
- **Big enough**: the team's median change is at least the "smallest worthwhile change" of sports
  monitoring, half the spread of a person's 7-day average. Changes are measured in units of the
  spread of daily values, about √7 times larger, so the bar is 0.25 of it (first set at 0.5, which
  missed PMData's lockdown drop of 2,000 steps a day; see evaluation.md). And at least a floor in the
  metric's units: 20 min of sleep, 30 min of bedtime, 1,000
  steps, 10 Active Zone Minutes a day, 2 bpm resting heart rate, 3 ms HRV, 5 points of recovery or
  physical stress signs, 1 point of strain.
- **Broad**: at least 60% of the people moved that way, so it is the team, not a few people: the
  [band](#which-way-most-moved-never-how-many-2026-12-03) every figure gives.

Each alert has a **kind**: a concern (sleep, recovery or activity worse), an improvement, or a change
(load and bedtime, neither good nor bad). Concerns and changes are sent at once (inbox and email);
**improvements wait** for the weekly report and the Team tab. When a concern ends, the inbox says
"back to usual". Sleep and recovery concerns raised together are told as one story ("sleep and
recovery moved together"), and a note whose dates fall in the change's week or the week before is
named in the alert ("It lined up with your note: Release deadline (Oct 20)").

Measured on made-up teams of `app.synthetic` members with every metric, checked daily for 30 days,
the same teams judged by the old rule and the new (`eval/team_alert_check.py`, 40 teams each,
`eval/results/team_alert_check_2026-11-12.json`):

| Teams | Old rule | New rule |
|---|---|---|
| Nothing changed, 8 / 12 / 30 people | 0 / 0 / 1 alerted | 0 / 0 / 1 |
| Sleep -60 min (1.3 SD), 5 / 8 / 12 people | found 33 / 40 / 40, median day 7 / 5 / 4 | the same |
| Sleep -40 min (0.9 SD), 8 people | 37 found, day 7 | 37 found, day 7 |
| Resting heart rate +4, 8 people | 40 found, day 4 | 40 found, day 4 |
| Sleep -12 min (0.27 SD), 30 people: real, too small | 29 alerted | 6 alerted |

The bar was first 0.5 of the daily spread (2 of 40 alerted on the tiny change), which also missed a
real 2,000-step drop on real people; 0.25 matches the sports rule and finds that drop.
Alerts besides the planted one come mostly from the app's scores, which are built from sleep and
heart rate and so really move; they arrive together as one story. These members have less day-to-day
noise than the teams measured above (12% false alarms), so false-alarm rates depend on the data's
noise; the pilot's real team is the check.

## What the scores can be claimed to mean

Checked against PMData's morning self-reports, each person against themselves (`eval/stress_check.py`,
`eval/results/stress_check_2026-11-10.json`; 13 to 16 people; rank correlations, medians across people):

| Team metric | Compared with | Result |
|---|---|---|
| Time asleep | Reported hours slept | 0.75, positive in 15 of 15: strong |
| Time asleep | Reported sleep quality | 0.26, positive in 14 of 15 |
| Recovery score | Reported fatigue | 0.20, positive in 13 of 14 |
| Recovery score | Reported readiness | 0.11, positive in 10 of 13: not clear |
| Strain, day before | Reported fatigue | 0.04: no link |
| **Stress score**, day before | **Reported stress** | **-0.03, positive in 4 of 13: no link** |
| One team of 16, week by week | Stress score against reported stress | -0.06 over 20 weeks: no link |

So stress is never presented as how stressed a team feels: supervisors read "physical stress signs".
(The consent text still says "stress" and is versioned, so changing it means asking members again.) Limits: one dataset of recreational athletes; the score was rebuilt without HRV and with
"no steps" standing in for Fitbit's still minutes; which end of the rating means stressed is inferred
from its link with mood.

## The supervisor’s weekly briefing

The Team tab shows a standalone briefing each week. Supervisors record dated team events under
Actions (below). The personal agent still supports conversations.

Code computes and ranks the weekly changes. With several qualifying findings, the model can
choose up to three for the briefing. The highest-priority finding always leads. Every displayed
sentence, figure and citation comes directly from a selected report finding. An invalid choice or
model outage uses the first three ranked findings. Quiet weeks use fixed wording. The scheduled
job reads no conversation and creates no proposals. Existing proposals, challenges, daily alerts
and weekly emails retain their own flows.

The job independently checks upcoming dated notes against earlier events followed by a qualifying
team change. The model judges whether the events are alike. Each warning cites the two notes and
its measured outcomes. This is a reminder to watch for recurrence. Forecast accuracy would require
following future events and comparing their observed outcomes with the warnings.

Run `cd backend && ../.venv/bin/pytest -q tests/test_team_briefing.py` for repeatable checks with
planted time series and scripted model decisions. These verify the selection rules, fallbacks,
note matching, privacy floor and report delivery. Model judgement on natural event descriptions
needs its own independently labelled examples.

## Planned team changes (2026-11-22, superseded)

> Superseded: the coach's four-change playbook replaced this list on 2026-11-26 (below), and since
> 2026-11-27 the briefing suggests nothing; the supervisor starts a change. Kept as the design was.

With the chat retired nothing proposed team changes any more, so changes now come from a fixed
playbook (`app/teams/playbook.py`). Each one is a team-level lever measured on one metric:

| Change | Days | Meant for (first is measured by default) |
|---|---|---|
| No meetings after 5 pm | 14 | sleep, bedtime, recovery, HRV, resting heart rate, physical stress signs |
| A lighter week | 7 | recovery, sleep, physical stress signs, strain, HRV, resting heart rate |
| Quiet evenings (no messages after 7 pm) | 14 | bedtime, sleep, physical stress signs |
| Protected focus mornings (no meetings before 11) | 14 | physical stress signs, strain, recovery |
| Walking meetings | 14 | steps, Active Zone Minutes |
| A team step goal (nobody ranked) | 14 | steps, Active Zone Minutes |

**The supervisor** starts one from the Team tab (`POST /teams/{id}/actions`): a playbook change or
their own (`play: "custom"` with a title, what it is and the metric to measure), 7 to 28 days,
starting between today and 60 days ahead. It is approved as made and every member is told. Their
own words are checked like a note, and naming a member (from their email) or anyone else is
refused.

**The weekly briefing** suggests at most one change a week, for approval, only with a reason: an
event coming up like a past one that was followed by a concern (it starts on the event's day), or
a concern that has lasted two weeks or more (it starts tomorrow). Code picks it, never the model:
among the changes meant for that metric, one that went better for this team before comes first,
untried ones next, then ones that made no difference, and ones that went worse last. A change
declined in the last 28 days is not suggested again, and nothing is suggested while a suggestion
waits or a change on the same metric is running.

**How it went:** once an approved change ends, `GET /teams/{id}/actions` gives its result:
the team's metric during it against the 28 days before, read like a weekly change (better, worse,
changed for a metric with no good direction, no clear change, or too few people to tell). It is
what happened during the change, not proof the change caused it.

## Historical supervisor chat (retired)

The supervisor talks to an agent about the team (`app/teams/agent.py`; `POST /teams/{id}/chat`). It
has its own tools, all over the whole team and never a chosen subset, with the floor of 5 in code:

| Tool | Gives |
|---|---|
| `team_overview` | every area over the last four full weeks: lasting, new or steady (`team_scan`) |
| `team_week` | one full week's changes and weekday patterns |
| `team_alerts` | alerts of the last 60 days, open or ended |
| `team_notes`, `save_team_note` | team memory: events the supervisor mentions (a deadline, a release), with dates |
| `propose_team_action` | a team challenge or an anonymous message, saved as a proposal |
| `action_result` | whether an approved challenge moved its metric, once it ended |

Every claim in an answer cites that evidence and is checked like the personal agent's: a change must
be one the team statistics found, in its direction; numbers and dates must come from the evidence. A
question about a person ("who", "which member", "is someone struggling") or a medical one gets a fixed
reply without a model call. A claim, note or proposal is refused if it singles anyone out ("two
members", "some of the team", he or she) or records someone's health ("off sick"). Names alone are not
caught by these checks, which is a known limit.

**The Team tab is a dashboard** (2026-11-12). At the top, one word for where the team stands
("Needs attention", "Worth watching", "Good news", "Steady") and the sentence behind it, from open
alerts first and then the latest report; then the five areas (sleep, activity, recovery, load,
physical stress signs), each a word (Watch, Changed, Better, Steady) coloured only when it changed.
Below: the way into the team agent, proposals waiting for approval, alerts (concerns first, good
news marked, ended concerns "back to usual"), what the latest report says to focus on, then the full
report, notes, shared levels, the invite and past weeks. **Asking is a page of its own**
(`/team-chat`): the whole conversation, following its latest message with a button back down,
thumbs on answers, suggestions to start, and any proposal from an answer decided right there.

**Actions wait for approval.** A proposal does nothing until the supervisor approves it
(`POST /teams/{id}/actions/{id}/approve` or `decline`). An approved message reaches every active
member's inbox, unsigned; an approved challenge tells every member what it is and for which days.
Each decision is made once.

**Memory**, kept apart from every member's own and from the supervisor's personal memory:
- **Notes** (`GET`, `POST`, `DELETE /teams/{id}/notes`): events the supervisor mentions. A message
  that asks nothing ("we had a release deadline on Oct 20") takes a short path: one call saves it as
  a note with its dates, or not, and the reply is fixed text ("Noted: …"). A note may say
  "everyone", but never names a subset, a person, someone's health or an instruction. Deleting a
  note also deletes the exchange it came from, so the chat cannot keep it alive.
- **The conversation**: the last six messages in full and, before them, up to 20 earlier things the
  supervisor said, shortened (a team chat is one thread). Asked what they said earlier, the agent
  answers from the chat, and may repeat their own numbers. **Alerts** are listed for the app at
`GET /teams/{id}/alerts`. The team agent shares the chat's daily cap per supervisor.

## Historical dashboard layout (2026-11-16)

Redesigned as Karim chose from mockups: the five areas as chips, tinted where something moved; the
team agent's briefing (where the team stands, then each open alert and the week's priorities on
other metrics, numbered, with questions that open the agent with the question typed); proposals
waiting for approval; an ask box; the weekly report and its charts as tiles. On desktop, notes,
earlier alerts, shared levels, the invite and past weeks sit in a column beside it. Open alerts
appear once, in the briefing.

## Historical Monday investigation (2026-11-16)

Until now the team agent only answered when asked, and the weekly report was written by code. The
weekly job now runs the agent too (`python -m app.teams weekly --agent`, `app/teams/briefing.py`).
Nobody asks it anything: it reads the overview, the week, the alerts and the notes, lists the team's
actions and checks how any approved challenge that ended went (`team_actions`, `action_result`),
proposes one team-level action only when a lasting concern calls for it and nothing like it is
waiting, and writes a briefing of two to five sentences. Every claim goes through the same checks as
in chat, and more strictly: unasked and emailed, a briefing is kept only when every claim checks
out. It is stored with the week's report, shown at the top of the Team tab, put in the Monday email
under "From your team agent", and posted to the team chat as the agent's message, so the supervisor
can reply to it. When the agent fails or reaches its cap (`FA_TEAM_BRIEFING_CAP_USD`, $0.10 a
team), the code-written report goes out alone and the reason is kept with the report.

Measured on made-up teams of seven (live, 2026-11-16): a lasting sleep drop with a deadline note
was briefed right in 3 of 3 runs once the instructions said what counts as a change and how to
round, and a steady team was told it held steady; about $0.01 a team a week. Next: warnings before a
noted crunch from what similar notes did before, and a one-question anonymous pulse.

## Original warning evaluation (2026-11-17)

Supervisors note deadlines and releases. What each past dated note was followed by is measured by
code (`note_aftermath`): the team's two weeks from its start against the four weeks before, on
sleep, steps, recovery, load and physical stress signs, with the same team statistics and the
alerts' rule for what counts, corrected together across notes and metrics. On the Monday run, for
each note coming up in the next four weeks and each past note followed by a real change, the model
answers one question, whether the two are the same kind of event (a language judgement, not a word
list); code then writes the warning with every figure from the evidence: "Release 2.0 is on Thu
Nov 5. In the two weeks after Release 1.0, time asleep changed by a median -73 min (7 of 7
people); ... a lighter week after it, or fewer late meetings, could help." It is added to the
briefing, and still goes when the agent's own part does not check out. The supervisor can ask the
team agent about past notes too.

Built after measuring: left to the agent inside its investigation, the warning came in 1 of 4
runs and a steady team was once told to plan around a past "small lift". Two more faults found on
the way: one bad claim of five cost the whole briefing (now only the checked claims are told, in
their own words), and the model read p = 0.02 as a change the checks then rejected (team_week now
shows the checks' own verdict, `counts_as_a_change`). Live, on made-up teams of seven: warned in
3 of 3 teams whose last release was followed by a drop, never in 2 control teams; every briefing
produced. Known limit: a number is checked but not its unit ("recovery up by 8 min" once passed).

## The nightly team pulse (2026-11-17)

The watch cannot say how heavy a week felt: the app's physical stress score showed no link with
self-reported stress (median rho -0.03 on PMData). So every member of a team is asked one question
in the app each evening, from 18:00 local time on Today: "How demanding was your day?", 1 light to 5
very heavy (`app/teams/pulse.py`, table `pulses`, one answer a person a day whatever their teams,
changeable until midnight).

**What the supervisor sees:** weekly team figures only, on the Team tab ("How the week felt"): how
many answered and the team's average, compared with the four weeks before, and only for a week at
least five people answered. Never one person's answer and never a single day, which a few people
could be picked out of. Each person's week is their own average first, so answering every night
does not weigh more than answering twice. **The team agent** gets it as a tool (`team_pulse`), and
the Monday briefing reads it beside the watch's figures: "the team rated the week 3.6 of 5, against
2.7 in the weeks before". Deleting an account deletes its answers.

Decided with Karim: asked every night, in the app. Defaults chosen and open to change: the question's
wording, weekly figures only, five people minimum.


## The coach and the playbook (2026-11-26)

The Monday briefing reads the team's calendar beside its wellbeing ([pivot.md](pivot.md)). All of
it is code (`app/teams/coach.py`); no model writes, chooses or words any of it.

**What it says.** From the members' daily calendar counts, each against their own usual week, from
at least 5 people with a calendar: a signal is mentioned when the typical person moved by a
noticeable amount (an hour more in meetings, half an hour more after hours, three more
back-to-back meetings, an hour less of focus time a week) and at least half the members moved that
way.

- Beside a wellbeing change: *"In the same week, the team's calendars were busier than usual.
  For the typical person, against their own usual week: time in meetings up 6 h 17 min (6 of 6
  people), meetings after hours up 49 min (6 of 6), back-to-back meetings up 10 (6 of 6), focus
  time down 4 h 22 min (6 of 6)."* (the real Monday job on the made-up demo team, 2026-11-26).
  Always "in the same week", never "because": moving together is not proof of a cause.
  Since 2026-12-05 each calendar figure says "(at least half of N people)": the calendar's bar is
  half the members (`LOAD_BREADTH`), so "most of" was wrong when exactly half moved. The counts in
  the example above predate the move from counts to "most" (2026-12-03).
- A wellbeing finding the briefing shows counts as a change, including a concern lasting weeks
  that is steady against the week before (fixed 2026-11-26, after the production demo team showed
  "no clear change" under a three-week sleep drop).
- With no wellbeing change found: *"Calendars were busier last week. For the typical person,
  against their own usual week: ... We detected no clear change in the available team
  readings."*, naming any area with too few readings to tell (*"Too few readings to tell for
  physical stress signs."*), or, when none could be read, *"There were too few team readings to
  tell whether anything else changed."* It never says the team coped: no clear change is an
  absence of evidence, not a measure of capacity (changed after review, 2026-11-26; the first
  version said "a heavier week, handled within its capacity"). Nothing is suggested in such a
  week.
- Fewer than 5 calendars, or fewer than half the members moving: nothing.

Measured on 200 made-up teams of 7 (`tests/test_coach.py`): quiet weeks mentioned 0/200, clearly
busier weeks 200/200, half an hour more after hours alone 200/200. A first version used the Team
tab's per-person bar (one more back-to-back meeting) and called a week busier when only 2 of 7
people were; the noticeable amounts above replaced it.

**The playbook.** Four changes, one per lever a supervisor controls and the calendar can see. Each
has its own trigger, so no two compete for one signal, and each but the last is checked against
the calendar afterwards, so "it did not help" is told apart from "it was not done":

| Change | Its trigger | Meant for | Followed when | Evidence (strength) |
|---|---|---|---|---|
| Evening boundary: no team meetings after 5 pm; messages wait until morning | after-hours meetings rose | sleep, bedtime | after-hours meetings fell | after-hours work messages and poorer sleep and recovery (Barber & Santuzzi 2015, 354 people; correlational); France's right to disconnect (2017) |
| A meeting-free day each week | meeting time rose, or focus time fell | stress signs, recovery, load, HRV, resting heart rate | the typical person, and at least half the people, had at least one workday a week with no meeting (out-of-office days not counted); read from the days, so moved meetings count and only shorter ones do not. Whether free days rose is said apart: a team that already kept one and went on doing so followed it (changed after review: the first version used total meeting time, the second also required a rise) | one meeting-free day and 26% less stress across 76 companies (Laker et al. 2022, MIT Sloan Management Review; surveys, before and after) |
| Breaks between meetings: 10 to 15 minutes | back-to-back meetings rose | stress signs, recovery | back-to-back meetings fell | stress-linked brain activity built up over back-to-back calls and fell with 10-minute breaks (Microsoft Human Factors Lab 2021; 14 people, the breaks included meditation) |
| A team step goal, nobody ranked | steps or active minutes fell | steps, activity | (steps themselves) | team step games raised activity in a randomised trial of 602 adults (Patel et al. 2019, JAMA Internal Medicine; the collaborative arm's gain faded after the game) |

Retired on 2026-11-26 (kept only as the titles on past changes): *No meetings after 5 pm* and
*Quiet evenings* (one lever, now the evening boundary; messages cannot be measured), *A lighter
week* and *Protected focus mornings* (both fewer meetings, now the meeting-free day), *Walking
meetings* (its evidence is about creativity, not activity, and a walk cannot be checked).

**How one was chosen** for the briefing's suggestion until 2026-11-27 (now kept only behind `brief(..., suggest_changes=True)` for its tests and old evaluations; nothing in the app passes it), by code: only with a reason (a concern lasting two weeks or more, or an
event coming like a past one followed by a dip); among the changes meant for that metric, one
whose calendar trigger fired this week first, then what went better for this team before,
untried, no difference, worse; one declined in the last 28 days waits. A change the calendar shows
was not followed is not counted against it. With fewer than 5 calendars the choice falls back on
the wellbeing metric alone. What a change is judged on is the team's metric during it against the
28 days before: what happened during it, not proof it was the cause.

## Research-data teams for presenting (2026-12-03)

For the presentation, the presenter's supervisor account holds five teams of **real research
participants**: LifeSnaps (Yfantidou et al., Scientific Data 2022) and PMData (Thambawita et al.,
MMSys 2020), both CC BY 4.0 and credited on the slides. The people were never coworkers: we form
the teams, as in the evaluation. Only the presenter and the teams' HR contact see them, as with
any team; their member accounts cannot sign in.

- **How they are made.** `eval/demo_research_bundle.py` runs where the datasets are and writes a
  git-ignored bundle; `python -m app.teams research-teams <bundle> --supervisor ... --hr ...`
  makes the teams (`app/teams/research.py`), and `--refresh` replaces their days when the bundle
  is made again. Removal is `python -m app.teams demo-team --remove --name ...`, by the ids
  recorded when they were made.
- **Rules fixed before any team was looked at** (in the script's docstring): per dataset, the week
  shown as last week is the one with the most people covered (at least 5 days worn 10 hours or
  more, and 14 nights of sleep in the 28 days before), never chosen for its findings or alerts.
  Every date moves forward by the same whole number of weeks (283 for LifeSnaps, 358 for
  PMData), so weekdays stay right; values are never changed and missing readings stay missing.
  People are drawn by a fixed seed from those covered.
- **The teams.** Aspen 4, Birch 6, Douglas 8 and Elm 12 (LifeSnaps, all 30 covered) and Cedar 15
  (PMData, 15 of 16 covered). The sizes were set from these counts (first planned 4, 6, 13, 20
  and 10), before any team was made.
- **Alerts.** Everyone has check-in alerts on under the current wording, and loading runs the
  same rules a sync would (`checkin.after_sync`). On 2026-12-03 the weekly rule could judge 43 of
  the 45 people and none met it; the two-night rule needs 3 of its 4 signals, which PMData lacks.
  HR's inbox is empty, and the demo says so.
- **What the data cannot show.** No calendar (meeting load stays "fewer than 5 connected"), no
  WHO-5 or "how demanding" answers, no heart-rate zones or sleep stages in the daily files read.
  The evidence footer says "Google Health daily series": that is where the app stores and reads
  live data, not where these days came from; the team names say "research data".
- **What it shows.** Last week is quiet for every team. Cedar's week of Nov 2 (New Year 2020 in
  its own dates) has 6 of 10 metrics changed: longer and later sleep, fewer steps.

## Ideas for after the course (not planned)

Written down on 2026-11-22 (PR #215, closed unmerged on 2026-11-29). Since then, the calendar
(#238–#243), team memory (#263, #264) and the metric explorer (#267) built or replaced most of
that list: the team's week is now its calendar's meeting load, a supervisor links a change to an
event themselves (a date overlap is only "nearby"), and any week can be opened. What is left is
not planned before the presentations:

- **An anonymous team voice.** One optional weekly question to members ("anything that made work
  heavier this week?"). The supervisor would see only themes, each with how many people raised it,
  from at least 5, never an answer's words. A model would only tag each answer with a theme and
  reword it at team level; code would count, apply the floor and refuse anything about one person
  or anything medical. Before building: made-up answer sets with planted themes, identifying
  details and hidden instructions, against a keyword-clustering baseline (target: zero leaks). The
  join consent would need a line about it.
- **Alert checks in code** before a team alert: a drop in how many people synced, a public holiday
  or clock change, one weekday driving the change.
- **A halfway check on a running change**: say when a deadline note lands mid-change, or when the
  metric is already back to usual.
