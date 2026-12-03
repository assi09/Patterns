# Jad's demo failure stories

**Prepared 2026-11-30 against main `a52b22b`. The original three stories are preparation; a daily-screen variant of DEMO-02 is now observed (below).**
Use a named final candidate and disposable synthetic fixtures when the team agrees the rehearsal.
These are presenter notes and expected outcomes, not screenshots or completed QA. The older
[rehearsal](rehearsal-2026-11-26.md) records its own results and gaps on earlier revisions.

## Common setup and limits

- Freeze backend/frontend revisions, API mode, schema head, timezone and client version.
- Use an authorized synthetic supervisor, one ready team and one three-contributor team.
  Confirm each fixture's stored report and evidence before demonstrating it.
- Keep Google writes disabled, email in an outbox and model/provider transports fake unless
  a separate real-client rehearsal and budget is agreed. Prepare an owned pending submission.
- Perform a successful read before each failure story. A broken fixture is not a defense.
- Use only synthetic non-personal note context. #246 remains open and #271 is a draft; reconcile
  the [note policy](team-note-policy-proposal.md) and current MCP schema before the final demo.
- For network failure, affect only the disposable local client. This script authorizes no
  production outage, deployment, provider write or change to another person's account.

## DEMO-01: too few contributors

**Story:** the supervisor opens a week with only three eligible contributors. The product should
explain why it cannot show a team figure instead of presenting a misleading zero or steady result.

1. Open the ready control team's finished-week report and one permitted evidence record.
2. Open the precomputed three-contributor team's same-week report.
3. Look for an explicit withheld/not-enough-data state and the applicable coverage. There must
   be no forbidden figure or evidence below the five-person floor. Check sparse metrics too;
   the team's roster size alone does not establish contributor coverage.
4. Return to the separate ready control. Do not lower the threshold or edit a report to make
   the withheld team succeed. Additional eligible history and a valid recomputation, not merely
   adding names to a roster, are needed for that team's future figures.

**Presenter wording, only after observing it:** "The app is withholding this figure because
there is not enough contributing data. That does not mean everyone is well or that nothing changed."

**Evidence to capture later:** candidate, week, contributor/roster distinction, withheld payload
and screen, absence of forbidden fields, plus the successful ready control. Related: QA-11,
SEC-11 and FM-18. **Actual outcome: not observed.**

## DEMO-02: the backend cannot be reached

**Story:** an unavailable service should be visible to the user rather than look like fresh data.

1. In the disposable local client, open a ready report successfully using the intended backend.
2. Disable that client's network using its local browser tools, or use an agreed local-only
   unavailable API target. Do not stop a production service.
3. Trigger a read that actually needs the backend. Verify the failed request and visible error.
   A previously cached screen alone does not demonstrate this failure. If cached data remains,
   record whether the UI distinguishes it from a fresh successful read; an unexplained stale
   success is a defect, not a passing demo.
4. Restore local connectivity, retry the read and verify a real successful backend response.
   Use a read-only action so recovery cannot accidentally repeat an approval or external write.

**Presenter wording, only after observing it:** "This read could not reach the backend. We
should recover the connection before relying on a fresh result; missing data is not a zero."

**Evidence to capture later:** backend mode, sanitized request outcome, error screen, any cached
state and recovery response. Never capture authorization headers or tokens. The existing client
distinguishes network/timeout errors in `mobile/src/api/http.ts`; whether the final screen makes
them clear was subsequently observed for the daily supervisor view. Related: QA-19 and FM-22.
**Measured variant:** [December 3 follow-up](reliability-followup-2026-12-03.md), 12/12 controlled
fault/retry cases in light and dark mode, including connection failure and 503 after a cached
success. The selected date/input is retained after retry. The ready-weekly-report version of
this original story and a production outage remain unobserved; do not relabel the daily run.

## DEMO-03: an assistant submits; a human decides

**Story:** an MCP submission is held pending and is not an applied team event or approved decision.

1. Confirm the authorized synthetic caller, team and current note/event contract. Today's MCP
   event contract uses a title and dates; the proposed structured contract is not implemented.
2. In the agreed final rehearsal, submit one allowed synthetic event through `send_team_event`,
   using the reconciled contract. A scripted SDK call and a real assistant are different evidence
   levels; label the actual client used. Do not start a paid model call from this written script.
3. Inspect the pending item in the caller's app and confirm no team note has been applied yet.
   Explain that MCP cannot confirm its own submission or approve a team decision.
4. Only the authorized human uses the app to approve or decline this owned disposable item.
   After refresh, require exactly one saved event for approval, or none for decline. A repeated
   decision must not apply it twice; don't promise an exact response code before freezing it.
5. If a live demonstration is not approved or ready, use an honestly labelled saved synthetic
   record with its revision. A seeded pending item does not prove a new live MCP submission.

**Presenter wording, only after observing it:** "The assistant has submitted context. It is
still waiting for a human decision; submitting is not approval or proof that a change happened."

**Evidence to capture later:** client/revision, submitted payload, pending response, no applied
note before approval, authorized decision and final state. Use only synthetic content and keep
tokens out of the recording. Related: QA-18, SEC-23/24 and FM-06. **Actual outcome: not observed.**

## Recording and fallback

| Story | Candidate / fixture / client | Expected | Actual | Status | Sanitized recording / issue |
|---|---|---|---|---|---|
| DEMO-01 | Not selected | Withholding and valid control as above | Not observed | not run | None |
| DEMO-02 | Daily variant `af583be`, fully generated local fixture | Hide cached result, retain date/input and reread on retry | 12/12 fault/theme variants | daily variant pass; original weekly story not run | [follow-up](reliability-followup-2026-12-03.md) |
| DEMO-03 | Not selected | Pending before human decision; at most one application | Not observed | not run | None |

Stop on a privacy or unauthorized-state failure and record the defect. Do not disguise a failed
flow with a mock or stale screenshot. Any fallback recording names its date, revision and synthetic
fixture. Final rehearsal and release acceptance stay separate from preparing these scripts.
