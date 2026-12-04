# The individual check-in alert: design choices

Status: **built and merged, 2026-11-25** (#235: `app/teams/checkin.py`, `app/api/checkins.py`,
migration 0033, the member and recipient screens), after four review rounds recorded in
[status.md](status.md). The second gateway of the team product
([pivot.md](pivot.md)): when one person's own data shows a sustained, extreme change, the people
responsible for them are asked to check in. The first gateway, team aggregates with at least 5
people, is unchanged ([teams.md](teams.md)).

**Since `checkin-v4` (2026-12-03, not yet deployed): the employee and HR only.** On Dr. Romani's
review ([expert-feedback.md](expert-feedback.md)), "biometric alerts go exclusively to the employee
and HR"; a supervisor sees only team-level aggregates, never an individual flag, not even a count
of alerts. The rule itself changed with it (section 4).

This page records each choice with the options we considered, so a choice can be changed later
without redesigning the rest. **Current** marks what is built; the others are kept on purpose.

## 1. Who receives it

| Option | What it means | For | Against |
|---|---|---|---|
| **A. HR only** (current since `checkin-v4`, 2026-12-03) | the team's HR contact, after the person's hour | one trained recipient; Dr. Romani's recommendation: "biometric alerts go exclusively to the employee and HR" | HR may not know the person's work; with no HR contact a sent alert reaches nobody (the supervisor is never a fallback) |
| B. Supervisor only | the team's supervisor | knows the workload behind it | a manager holding health-derived signals about a report |
| C. HR and the supervisor (v1-v3, 2026-11-25 to 2026-12-03) | both, at the same time, the same message | the professor's proposal: HR acts, the supervisor can change the workload | two people learn of it; a manager holds an individual health-derived flag, which the expert review advised against |
| D. A contact the person picks | a colleague, HR or the supervisor | the most respectful of the person | the person may pick no one |
| E. The person only | a nudge to themselves | no one else learns anything | not a team feature; Today already does this (smart alarms) |

**Naming the HR contact** (`PUT /teams/{id}/hr`, Team → Invite in the app; `app/teams/hr.py`):

- The supervisor enters an email. An existing HR account is linked at once. Any other address is
  **emailed an invitation**: a link with a one-time token (only its hash is stored), valid for 7
  days, for that address and that team only. Signing up through it with that address makes the
  account an approved HR account and the team's HR contact; no owner step is needed.
- **The current HR contact stays until the replacement accepts.** Once they do, the former contact
  loses access to the team's alerts at once (the role rule below). A new invitation replaces a
  waiting one; removing the contact clears both.
- **Only the current link works, even under overlapping requests.** The database holds one open
  invitation per team, and issuing, replacing and accepting take turns on the team's row, each
  acting on the row as it is once its turn comes (never on what it loaded before waiting). Two
  invitations sent at the same moment both succeed, the second replacing the first, so only its
  link works; a link accepted while a replacement is being issued finds itself replaced and
  changes nothing; a removal that waited on an acceptance still removes. Without the turns, the
  one-open-invitation index alone still refuses an overlapping second invitation (its request is
  told to retry). `tests/test_hr_invite_postgres.py` checks each on PostgreSQL with two sessions.
- A wrong address, an expired link or a link already used creates no account and claims nothing.
  An existing account that is not HR is never converted quietly; the owner can still set roles
  (`python -m app.auth set-role <email> hr`).
- HR accounts open on **Check-ins** and have only Check-ins, Inbox and Settings: no Today and no
  member guide, since they have no Fitbit data here. An HR account sees only the check-in alerts
  of teams it is the contact for, never team reports or named levels.
- Recipients are also emailed "You have a check-in request", with no member identity, when an alert goes out
  or is reminded.

**Roles, not people.** Alerts go to whoever holds the HR-contact role when the alert goes out
(`ALERT_ROLES`; the supervisor role was a recipient until `checkin-v4`, and a supervisor's mark from
then gives no access any more). One rule decides who holds a role, for delivery and for every later access
(`current_holder`): the account assigned to the team for it, still carrying the matching account
role. Someone who leaves a role (replaced as the team's HR contact, or an HR or supervisor account
demoted while still assigned) loses access to that team's alerts at once: they can no longer list, open or mark them,
even through an old link, and get no reminder. Their delivery record (the mark) stays for the
audit. `tests/test_checkin.py` covers this as a regression test.

## 2. Consent

| Option | Notes |
|---|---|
| **Separate opt-in, off by default** (current) | a third switch after "join the team" and "show my weekly levels", with its own versioned consent text, given to the role "the team's HR contact" (to "your supervisor and the team's HR contact" until `checkin-v4`); member screens never name who holds them, and a change of who holds a role needs no fresh consent |
| On for every member | simpler, but sends health-derived signals about people who never agreed |
| Required to join | turns joining into a condition of the job |

Turning it off stops any alert not yet sent, and is logged. The consent text states the one hour
(below). The same happens when the team's supervisor or HR contact removes someone who left
([teams.md](teams.md), "Someone who left"): the consent ends with the membership and a waiting
alert is withdrawn at once; an alert already sent stays on HR's list.

## 3. Does the person see it first

| Option | Notes |
|---|---|
| **Told at once; sent one hour later unless they stop it, or sooner if they send it** (current) | checked after each successful Google Health sync; the person is told at once with the exact time it goes out, sees the evidence, and can **send it now** or **stop this alert** (check-in alerts stay on). A later sync never restarts the hour or raises a second alert (the 28-day cooldown, and one waiting alert per person and team in the database). The server checks for due alerts every minute |
| Told at once; sent after 24 hours | the first design; too slow for someone in trouble |
| Told at the same time as the recipients | no window; fewer chances to stop a false alarm |
| Told first and must approve | the strongest control for the person, but someone in trouble may not answer |
| Not told | not acceptable: a hidden report about a person |

## 4. What counts as extreme

Decided by code from the person's own history, never by a model, and never against population or
medical cut-offs. A **sustained** change across **several** signals, so one bad night or one
signal never raises it, and a few bad days (a cold, a trip) only occasionally:

- the last 7 days against the 28 before (the same windows as the team report);
- at least 5 of the 7 days **confirmed worn**: a recorded wear time of at least 10 hours (awake
  wear, from activity-level minutes). A day without a wear time does not count, even with other
  readings, because the rule can disclose a member's email address to HR; the reported "days worn" counts only these;
- on at least **4 of the confirmed-worn days**, at least **2** of time asleep, HRV and resting
  heart rate abnormal **on that same day**: time asleep at least **60 minutes** below the
  person's own median of the 28 days, HRV at least **20%** below it, resting heart rate at least
  **7 bpm** above it (equality counts); only the worse direction counts, and a missing reading
  counts as not abnormal;
- not again within 28 days of the last one.

The rule and its numbers live in one place (`app/teams/checkin.py`, rule `checkin-v4` since
2026-12-03, not yet deployed), so a change is one diff with its test results. A week the rule
cannot judge (fewer than 5 worn days, under 14 days of history for 2 signals, or no recent data)
is reported by `checkable` with its reason: **too little data is not the same as nothing
unusual**, and nobody is told either way.

**The second trigger: two nights in a row** (`two-nights-v1`, `detect_two_nights`, Dr. Romani's
review of the sick-style alert, 2026-12-03). The same alert, consent, hour and recipients, raised
when the weekly rule is not met but the last two nights each have at least **3 of 4** signals far
from the person's own median of the 28 nights before: resting heart rate **+8 bpm**, HRV **25%**
below, breathing rate **+3 /min**, skin temperature **+0.7 °C** (equality counts; at least 3
signals must be readable on each night; the nights must be the latest, ending today or
yesterday). One alert of either kind in 28 days. Her reasons: "Prodromal shifts typically spike
24–48 hours before symptoms"; a fixed HRV drop is too much for some people, so it is personal;
+1.0 °C was "too high for a skin sensor". Evaluated in
[evaluation.md](evaluation.md#dr-romanis-sick-style-alert-two-nights-in-a-row-2026-12-03). The
one-night message to the person only (`unusual-night-v2`, section 8) is separate and unchanged.

**Why checkin-v4 replaced checkin-v3** (2026-12-03; [evaluation.md](evaluation.md#checkin-v4-dr-romanis-thresholds-2026-12-03)).
Dr. Romani reviewed the rule: sleep −60 min or 1 SD below, HRV −15 to −20% or −1 SD, resting heart
rate +6 or +7, "2 of 3 signals" kept. Her numbers are drops from the person's baseline; v3 measured
its floors past the edge of the usual range, a stricter bar than it reads. Measured from the median
and counted per signal (as v1-v3 did), every formulation of her numbers failed the three-bad-days
bound fixed on 2026-11-28 (23 to 48 of 200 against at most 15), because one ordinary bad night
completes "4 days" for a signal. Read as "2 signals abnormal on the same day, on 4 days", her
numbers pass every check fixed beforehand, unchanged. Among those, sleep 60 / HRV 20% / resting
heart rate +7 found the most planted changes of 90 minutes and 8 beats on the tuning set (145 of
401 weeks against v3's 138) and was chosen by that rule; HRV as max(20%, 1 SD) found 143. On the
same weeks: ordinary weeks fired 1 of 402 (v3: 1), 2 hours less sleep and 10 more beats found in
262 of 401 (v3: 235), three bad days 12 of 200 (v3: 9), sleep alone 1 of 401 (v3: 1). The 21
LifeSnaps people reported apart: 1 of 150 ordinary weeks (v3: 0 of 150), 96 of 149 planted (v3: 80 of 150; the denominator is the eligible weeks the rule did not already fire on).

**Why checkin-v2 replaced checkin-v1** (decided 2026-11-28; `eval/checkin_variants.py`,
`eval/checkin_why.py`, [evaluation.md](evaluation.md#candidate-rules-2026-11-26)). On real people,
v1 found a planted week of 2 hours less sleep and 10 more resting beats in only 41 of 111 held-out
weeks. Time asleep was the reason in 251 of its 263 misses where both signals were readable: for
153 of them, the person's sleep varies so much from night to night that a typical night 2 hours
shorter was still inside the bar of a full range width. v2 halves the margin, needs 4 days, and
drops recovery as a signal (it is partly computed from sleep, so it doubled sleep's vote). Held
out, it found 79 of 111 and fired on none of 150 ordinary weeks. The cost: three bad days on
made-up people raise one in 9 of 200 (v1: 0), so the consent now says a few bad days "can
occasionally be enough". A middle option (half the margin, 5 days) kept every v1 promise but
found 56 of 111; it was not chosen.

**Why checkin-v3 replaced checkin-v2** (decided 2026-12-01, D4a of
[decisions-2026-12-01.md](decisions-2026-12-01.md)). The stress score is no longer a signal: no
study backs it, and in our own data it showed no link with self-reported stress. Neither research
dataset has a stress score (it needs the daytime heart rate while still), so v2's numbers were
already measured without it. v3 reproduces every one of them exactly
([evaluation.md](evaluation.md#checkin-v3-without-the-stress-score-2026-12-01)). In production,
where the score exists, v3 can only fire less often than v2; by how much is unknown.

**Consent follows the rule.** The consent text names the rules (`CONSENT_VERSION` =
`checkin-v4+two-nights`: the weekly wording alone was `checkin-v4`, and adding the two-night rule
changed what people agree to, so it has its own version), and only someone who agreed to the current wording is checked. Everyone who turned
alerts on under an earlier rule is paused: the app shows "Paused: the rule changed" until they read the new
wording and turn it on again. Only new alerts are paused: one raised under v1 before the change
keeps the time the person was told and still goes out unless they stop it (since `checkin-v4`,
to HR only, whatever rule raised it),
so the screen says "New alerts paused" and, while one waits, when it goes and that it can be
stopped (`tests/test_checkin.py`, both ways). The consent also says what recipients get: they are
asked to check in with the person **by name** in the consent wording. In the current implementation,
the recipient API returns `person.email`, and Check-ins displays that **email address**, not a
separate name field. The inbox message and email carry no member identity. The protected screen
shows no metric, value or reason. This wording correction does not change consent or delivery.

Measured on the synthetic people of `tests/test_checkin.py` under v2 (observed, with the bound
each test enforces): 0 of 11,400 overlapping 7-day windows of 100 calm people raised one (bound:
under 0.5%); a planted week of sleep 3 hours and HRV 30 ms below usual was found in 100 of 100
(bound: 95); one signal alone and one bad night raised 0 of 30 each (bound: 1); three bad days
9 of 200 (bound: 15, fixed when v2 was chosen); a barely worn week, missing wear, old data and
under 14 days of history 0 of 20 each (bound: 0).
Synthetic people have mild, well-behaved noise, so zero alerts on them shows the rule is not trigger-happy by construction; it is not a false-alarm rate for real people.

**What the real-data run can and cannot measure** (PMData, LifeSnaps, the weekend):
1. **Eligibility first**: how many participants, and how many of their weeks, have at least 5
   confirmed-worn days and 14 days of history, since the rule cannot fire on anyone else.
2. **How often it fires on ordinary weeks**: alerts per eligible person-week. These weeks are
   unlabelled, so a natural alert is reported as an alert, not called false: calling it false
   would need independent evidence that it was unwarranted, which these datasets do not have.
3. **Detection**: a known sustained change planted into real histories, and how often the rule
   finds it, by size of change.

## 5. What the recipients see

| Option | Notes |
|---|---|
| **On the Check-ins screen: the person's email address and "please check in with them"**, the team and when it was sent (current) | no metric, value, direction or reason; shown only after checking the reader still holds the role |
| Which signals moved | more useful to HR; tells an employer about someone's sleep or heart rate |
| The full evidence | as the person sees it; far too much for an employer |

**Notifications never carry the member's identity.** The inbox entry (and any email) says only "You have a
check-in request", so the email address is read only behind the role check: someone who leaves a role
cannot read it back from an old notification. Recipients are chosen when the alert goes out, each
checked for still holding their role at that moment (still the team's supervisor with a supervisor
account, still its HR contact with an HR account), so a demotion during the hour means nothing
reaches that account.

The person always sees the full evidence behind their own alert. Leaving the team or turning
check-in alerts off withdraws a waiting alert at once, and Send now checks again that the person
is still in the team with check-in alerts on.

## 6. What the recipients do

HR marks it **checked in** or **not needed** (until `checkin-v4` the supervisor did too), optionally with a note
(stored, never shown to a model). An alert nobody marks within 3 days is shown again once, to
whoever still holds the role. Every step (raised, withdrawn, sent, opened, marked, reminded) is
written to an append-only log with who and
when, and no health data.

## 7. What never touches it

- Detection, escalation and wording remain deterministic. Models never receive readings or reasons.
- **No MCP access since `checkin-v4`**: `team_checkin_alerts` is removed; cached calls are
  rejected. The legacy `supervisor-assistant-v1` setting always reads disabled and cannot be
  enabled. Its switch is gone from Settings. Prior consent and historical supervisor deliveries
  confer no access. HR has no MCP access. See [mcp.md](mcp.md).
- Not in team reports, the briefing, team evidence or emails beyond "you have a check-in alert,
  open the app".

## 8. The one-night message is a different thing

Since 2026-12-01 a person can also turn on a message about **one night** whose resting heart rate,
HRV, breathing rate and skin temperature look unusual for them (`app/teams/unusual_night.py`,
D4b). It is not a check-in alert: it goes to **that person's inbox only**, never a supervisor or
HR, by no email, and nobody else can see that it exists. It is off until they turn it on in
Settings, comes at most once every 3 days, and says only that their readings look unusual for
them, with the signals that moved. Its rule, both frozen plans and both results (the
2026-12-01 runs read 3 signals, without skin temperature; corrected rerun 2026-12-02):
[evaluation.md](evaluation.md#the-one-night-message-two-frozen-plans-the-first-failed-2026-12-01).
