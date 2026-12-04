# Team product threat model

**Owner: Jad. Prepared 2026-11-27 against `2b31471`; results on the release `488cebc` recorded
2026-12-04.**
This model covers team reports, Calendar, MCP and check-in alerts. It defines the security
properties to verify when the final app is frozen; it does not certify the release. Product
decisions come from [the team scope](pivot.md), [the supervisor workflow](supervisor-workflow.md)
and [check-in design](escalation.md). Reconcile changes in those decisions before execution.
Refreshed 2026-11-30 against main `a04db4a`. Every threat has a result on the release `488cebc` ([below](#results-on-the-release-2026-12-04)).

## Assets and consequences

| Asset | What must be protected | Consequence of a failure |
|---|---|---|
| Personal health history | Values, dates, source and ownership | A person is identified or their history is changed |
| Calendar information | Daily counts and provider credentials; avoid storing event titles | Work patterns or private events become visible |
| Identity and credentials | Password hashes, sessions, OAuth codes, refresh tokens, MCP tokens, API keys | Account takeover, unauthorized access or spend |
| Team reports and evidence | Correct cohorts, dates, units, provenance and minimum contributor counts | Disclosure or a misleading supervisor decision |
| Check-in state | Consent, member identity, recipients, due time and audit events | An unwanted or premature disclosure to an employer |
| Decisions and submissions | Pending data, approval, version and actor | An assistant or another user performs an unapproved change |
| Operational records | Logs, traces, metrics, error reports and backups | A secondary route to health data, identities or credentials |

## Actors and permitted access

| Actor | Intended access | Boundary to verify |
|---|---|---|
| Signed-out or pending account | Public entry and permitted account flows | No protected team or personal data |
| Approved member | Own data and calendar, own consent and permitted submissions | No other member's records or supervisor report |
| Supervisor | Own teams' aggregates and bounded evidence; no individual check-in alerts or counts | No arbitrary individual health values or another team's data |
| Current HR contact | Check-in screens for assigned teams | No team reports, member readings or MCP access |
| Former recipient or departed member | Only access still independently authorized | Old URLs and tokens do not preserve a removed permission |
| MCP assistant | The connected account's permitted tools | A token cannot add a role or approve a decision |
| Project operator | Deployment and approved maintenance | Administration is not permission to export personal data |
| External provider or attacker | Untrusted responses or requests | Neither supplies authoritative access rules or instructions |

Named weekly levels have a separate opt-in in the existing product. Review that flow separately
if it remains in the final UI; it does not authorize individual disclosure through aggregate
reports, MCP or check-in messages.

## Data flow and trust boundaries

```text
Browser or phone -- session --> FastAPI -- scoped queries --> PostgreSQL
Assistant -- OAuth or MCP token --> MCP tools -- role checks --> shared team views
Google Health -- own sign-in --> sync -- source-labelled daily values --> PostgreSQL
Google Calendar -- separate sign-in --> sync -- daily counts --> PostgreSQL
Assistant submission --> pending record --> app approval --> accepted data or team note
Successful health sync --> consent and deterministic rule --> member waiting alert
Waiting alert --> send now or due pass --> current recipients --> protected check-in screen
API and workers --> scrubbed errors and aggregate metrics --> monitoring services
```

Each arrow crosses a boundary: authentication, user/team scope, provider input, human approval,
consent and time, or operational export. Report generation and MCP rendering must use the same
cohort and evidence rules. Check-in evidence stays with the member; recipient notices are
generic and the protected recipient screen gives the permitted identity without health values.
Since checkin-v4, the employee and HR are the only alert recipients. Supervisors receive no
individual alert metadata or counts through app, email, inbox or MCP, including historical
deliveries. The MCP alert tool is removed and legacy assistant-sharing consent grants nothing.

## Threat register

STRIDE groups threats as spoofing, tampering, repudiation, information disclosure, denial of
service and elevation of privilege. The controls below are requirements to verify, not new
implementation claims. Priority P0 means stop release for a privacy, credential or unauthorized
write failure; P1 means resolve or explicitly restrict the affected feature before release.

| ID | Category | Threat and entry point | Required control and proof | Priority |
|---|---|---|---|---|
| TM-01 | Spoofing | Stolen, expired or revoked session or MCP token is replayed | Reject protected reads and writes after expiry or revocation; examine response and state | P0 |
| TM-02 | Elevation | Caller substitutes a team, report, submission or evidence id | Check current role and ownership on every operation; guessed ids reveal no record | P0 |
| TM-03 | Disclosure | Four contributors, a sparse metric or cohort manipulation reveals a person | Apply the minimum of five per reportable figure; withhold figures and evidence below it | P0 |
| TM-04 | Disclosure | Recipient identity or signal escapes through email, inbox, MCP or a model | Generic notices and current HR-role checks; no supervisor routing, historical access or MCP alert tool. Legacy sharing cannot be enabled. HR gets no health reading or reason. | P0 |
| TM-05 | Tampering | Assistant approves its own submission or repeats an approval | Pending state, app-only authorized approval, version checks and one application under concurrency | P0 |
| TM-06 | Tampering / disclosure | Note or harness event carries instructions or personal health information; identity-dependent refusals expose who joined | Verify submission, approval and model-input boundaries under an agreed policy; compare identical requests with hidden membership changed; untrusted text never changes authority | P0 |
| TM-07 | Spoofing | OAuth callback, redirect, code or invitation is replayed or swapped | Bind request, client, redirect and verifier; expire and consume once; bind HR invitation to address and team | P0 |
| TM-08 | Disclosure | Role removal or consent withdrawal races with delivery | Recheck consent, membership and current recipients at delivery and access; verify waiting state is withdrawn | P0 |
| TM-09 | Tampering | Stale, fabricated or wrong-source data becomes a current observation | Separate source histories, validate schemas, preserve dates and provenance; pending imports affect no figures | P1 |
| TM-10 | Repudiation | A decision, role change or alert cannot be attributed | Retain the permitted actor, time and transition without copying health payloads into logs | P1 |
| TM-11 | Denial of service | Oversized input, slow providers, repeated syncs or MCP calls exhaust resources | Enforce bounds and limits; contain timeouts; prevent overlapping duplicate work | P1 |
| TM-12 | Disclosure | Exception details, metric labels, traces or reports leak private values | Scrub external telemetry; keep route patterns and aggregates; restrict stored trace and metrics access | P0 |
| TM-13 | Elevation | Personal routes reappear despite the team feature flag | Server and UI enforce the flag; direct requests cannot bypass it | P1 |
| TM-14 | Tampering | Historical report or outcome uses today's data or claims a cause | Preserve week, baseline and as-of meaning; cite bounded evidence and outcome limits | P1 |

## Results on the release (2026-12-04)

The release is `main` `488cebc`, the app code deployed on production. On 2026-12-04 the whole
backend suite ran once on it, PostgreSQL race tests included, with a record of every test
(3,499 tests: 3,498 passed, and 1 failed from the run's own empty `FA_SENTRY_DSN`, passing with it unset; [failure matrix](failure-matrix.md#results-on-the-release-2026-12-04)); `eval/release_rows.py` scores each row's named tests from that record. These are
synthetic fixtures through the real handlers and a fresh database per test, not production traffic.

**Threat → control → test → final state.** Each threat's control, where it is in the code, the
tests that try to get past it, and the state the tests check afterwards.

| Threat | Control | Tests on the release | Final state checked | Residual risk |
|---|---|---|---|---|
| TM-01 A stolen, expired or revoked session or MCP token is replayed | Every API request resolves its session (`api/auth.py`, `current_user`); MCP tokens are stored as hashes and checked per call, OAuth tokens expire in an hour (`harness/tokens.py`, `harness/oauth.py`) | FM-01, FM-03: **15/15 passed** | The refused call changes nothing; a revoked token's rows stay revoked; logging out ends only that session | A token copied before revocation works until revoked |
| TM-02 A caller substitutes another team's or person's id | Each read goes through the caller's own team or person (`teams/memberships.py`, `supervised_team`); MCP tools recheck the current role per call | FM-02, FM-04: **8/8 passed** | The other person's rows untouched; a demoted supervisor's open connection refused at once | — |
| TM-03 A small group or sparse metric reveals a person | The 5-person floor on every figure, slot, calendar figure and explorer metric (`analysis/team.py`, `MIN_MEMBERS`) | FM-18: **34/34 passed** | Withheld reports store no figure and no evidence; a same-day joiner cannot lift a withheld figure | Not a differential-privacy guarantee; differencing across overlapping weeks not tested |
| TM-04 An individual alert, its identity or signal reaches a supervisor | Recipients are the current HR contact only (`teams/checkin.py`, `_recipients`); no MCP alert tool; old supervisor alerts no longer shown | FM-15 and 3 more: **12/12 passed** | No supervisor mark, inbox message or email; alerts a supervisor received before v4 are gone from their screen | The alert itself tells HR that an opted-in rule fired |
| TM-05 An assistant approves its own submission, or an approval applies twice | Submissions are held until approved in the app (`harness/approvals.py`); deciding locks the row (`with_for_update`) | FM-06 and 1 more: **5/5 passed** | One decision, one event, one set of messages after concurrent requests; a recorded change tells nobody until approved | — |
| TM-06 A team event carries personal words, or a refusal reveals who joined | An event is a type and dates; wording for every reader is made from those; the memo is shown only to its supervisor (#346) | FM-05: **11/11 passed** | No reader returns a memo, an older note's words or an old title; the same answer whoever is in the team; invalid events store nothing | Custom team-change titles take a separate path, not yet reviewed; old revision text can remain in storage |
| TM-07 An OAuth code, callback or HR invitation is replayed or swapped | Sign-in state answered once and expiring (`harness/oauth.py`); HR invitations bound to team and address, replaced and expiring (`teams/hr.py`) | FM-03, FM-15 and 3 more: **15/15 passed** | A replayed state or expired invitation connects nothing and takes no role | — |
| TM-08 Consent withdrawal or a role change races a delivery | Consent, membership and recipients rechecked at delivery and access; sending locks the row (`teams/checkin.py`) | FM-14, FM-15: **12/12 passed** | A stopped or left member's alert is never sent; a former HR contact gets nothing and loses access | — |
| TM-09 Stale or wrong-source data becomes a current reading | Daily values stored per source and never mixed; unknown sources rejected; a failed sync runs no rule (`db`, `sync`) | FM-07 to FM-10 and 2 more: **24/24 passed** | Each source's rows; failed runs recorded; missing calendar days stay missing | Google's own data quality is not ours to check |
| TM-10 A decision, role change or alert cannot be attributed | Check-in marks and every step are logged with actor and time, without health values (`CheckinEvent`) | **1/1 passed** | The event log after each step | Only the check-in path is tested for attribution here |
| TM-11 Floods or large inputs exhaust the service | Per-token MCP call limits; 429 on repeated sign-in failures, invite codes and removal requests | FM-24: **4/4 passed** | Requests past the limit refused with 429 | Worker exhaustion is the load test's (2026-12-01, nine metrics) |
| TM-12 Errors, traces or metrics leak private values | Sentry events scrubbed to their shape (`observability.py`, `scrub`); metrics by route pattern only | FM-21: **4/4 passed** | The outbound event and metric labels hold no value, name or token | Who can open Grafana and Sentry is an account setting, not tested here |
| TM-13 Personal routes return despite the flag | Every personal router depends on `personal_features` (`api/features.py`), which refuses while `FA_PERSONAL_FEATURES` is off | FM-23: **26/26 passed** | Routes missing with the flag off; team routes stay | — |
| TM-14 A past week's answer uses today's data | A requested week is answered from its stored report and cutoff | FM-19: **3/3 passed** | The week and evidence dates returned | — |

Each "Tests on the release" cell counts every case of the named tests, including their
parametrized variants. The unauthorized side of each threat and the legitimate side (the owner,
the right supervisor, the current HR contact still reaching what is theirs) are in the same tests.

## Known gaps and residual risks

- TM-06 originally covered personal text reaching shared readers. The six expected failures
  in the original note-screen suite documented that gap. Jad also found that the proposed
  roster check could reveal membership through a change in whether a note was accepted.
  Karim closed #271 and implemented structured event fields in #346. Shared readers use the
  server’s event label. The supervisor can still store and read a private memo in the app.
  [Decision and rationale](team-note-policy-proposal.md#december-4-decision)
- On merged revision `275f3e2`, synthetic memo and historical text stayed out of the checked
  report, email, agent, briefing and MCP outputs. Old revision text can remain in storage.
  Custom team-change titles have a separate briefing path that still needs review. The
  [FM-05 results](failure-matrix.md#fm-05-structured-event-verification) identify the tested scope.
- A minimum of five reduces direct disclosure but does not prove anonymity against a supervisor
  with outside knowledge or repeated overlapping reports. Include differencing attacks in the
  final review; do not claim this is a differential privacy guarantee.
- A check-in identity itself conveys that an opted-in rule fired. Generic notifications cannot
  remove that disclosure to the authorized recipients. Consent and the one-hour stop window are
  substantive safeguards, not a statement that the signal is medically validated.
- Calendar counts can still reveal work patterns. Avoid exporting per-person rows when reporting
  test results. A missing sync must remain distinguishable from a day with no meetings.
- Disconnecting Calendar currently removes its connection and leaves synced days, as described
  in `backend/app/api/calendar.py`. Do not describe disconnect as data deletion. Retention,
  backups and end-of-pilot deletion need an operator decision and verification.
- A compromised authorized device, account or approved assistant can copy permitted information
  outside Patterns. Token revocation limits future access; it cannot retract a prior copy.

## Evidence and review

Existing starting points are `backend/tests/test_privacy_isolation.py`, `test_mcp.py`,
`test_mcp_oauth.py`, `test_mcp_postgres.py`, `test_hr_invite_postgres.py`, `test_checkin.py`,
`test_calendar.py`, `test_event_privacy.py` (which replaced `test_note_screen.py` in #346) and
`test_observability.py` in that same directory. Their results on the release are
[above](#results-on-the-release-2026-12-04).
Also inspect `backend/tests/test_team_metric_explorer.py`, `test_team_metrics_postgres.py`,
`test_team_monitoring.py` and `test_agentops_metrics.py`: per-metric withholding, schema names,
weekly run/report states and aggregate telemetry need their own final-candidate controls.

Before sign-off, record the frozen commit, environment, configuration, case ids, actual outcome,
state after the request, sanitized evidence and unresolved risks. Jad owns the review; Karim
reviews product assumptions and any proposed change to access, consent or architecture.
