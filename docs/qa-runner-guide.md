# QA preparation runners

Owner: Jad. These scripts prepare repeatable technical checks before the final app and the
planned AUBMC review. They use synthetic data and target application baseline
`4eea6c0d2952806ac6815be98b60784476953c07`. They do not complete release QA, measure clinical
validity or record doctors' approval. See the [dated evidence](qa-evidence-2026-11-28.md) for
actual results, failures and coverage limits.

Main `a04db4a` was integrated on November 30 for compatibility, following the earlier November
29 integration. It does not replace the baseline revision above. To replay these pinned tools with the
recorded application code, use a separate checkout at **`ab807ac`**. On newer application code,
the setup and fault runners intentionally refuse the mismatch; review and adapt them before
capturing a new candidate. No personal-app evaluation is scheduled by this guide.

The current preparation in [PR #265](https://github.com/assi09/Patterns/pull/265) adds the explorer
contract extension, checkin-v2 consent variants and scheduled-run/AgentOps monitoring checks.
Its note-policy proposal, report section and blank doctor-feedback sheet are drafts. Keep
#271 on hold pending the membership-confidentiality policy; a roster-dependent refusal is not
a general privacy safeguard. Proposed #280 answer requirements need review and a separate
assessment before being applied to old scores. None of these documents runs the frozen tools.

## Fault regressions

For the two-case weekly report comparison and the independent README walkthrough, use the
[fresh-clone peer check](peer-report-rerun.md), which pins its own application revision.

Install the backend development dependencies in a Python 3.12+ virtual environment, as in the
[README](../README.md), then run from the repository root:

```bash
.venv/bin/python scripts/qa_failure_scenarios.py
.venv/bin/python scripts/qa_failure_scenarios.py --only CHAOS-05
```

The [manifest](../scripts/qa_failure_cases.json) names each group and its selected pytest tests.
The runner uses pytest fixtures with fake providers, not the running app or production service.
Any skipped test, including an expected failure, prevents a group from passing. Logs, JUnit and
the summary are retained per run under ignored `data/qa-2026-11-28/faults/`. No load is generated.

The baseline checks do not cover every variant in the preparation plan. In particular, a
recreated worker and a simulated clock are not a live process restart or a queue-delay
measurement; a fake email timeout is not proof of eventual delivery.

## Synthetic installation and response captures

Use a fresh, disposable README installation and the named Compose project
`patterns-qa-20261128`. Its API and database must bind only to loopback on ports 8000 and 5433;
do not reuse a teammate's database. Use a generated local token key, synthetic admin
`qa-supervisor@example.com`, no external-provider credentials, outbox email and Google writes
disabled. Personal features and background work were disabled for the baseline capture.

```bash
docker compose -p patterns-qa-20261128 --profile app up -d --build
.venv/bin/python scripts/qa_local_setup.py --check
.venv/bin/python scripts/qa_local_setup.py
```

`--check` is read-only. Setup refuses changes to the pinned application, unexpected project or
port bindings, provider credentials, non-fixture account addresses and a previously recorded
instance. It creates fake pending/member/supervisor/HR accounts, ready/withheld/empty teams,
computed reports, a sent synthetic check-in and an MCP submission. It uses actual local HTTP,
documented operator commands and direct synthetic database seeding; it is not a browser
walkthrough or a real-provider rehearsal. A partial setup failure needs inspection before reuse.

Session tokens and raw captures remain in ignored `data/qa-2026-11-28/` with restricted file
permissions. Never attach those files to a PR. Publish only sanitized counts, failure details
and revision information.

## Checking captured response shapes

The mobile build stage supplies the same Node/TypeScript dependencies without adding a runtime
dependency or changing CI. From the repository root:

```bash
docker build --target build -t patterns-qa-mobile-tools mobile
docker run --rm -e NODE_PATH=/app/node_modules -v "$PWD:/qa" -w /app \
  patterns-qa-mobile-tools node /qa/scripts/qa_contracts.cjs
```

The checker compiles captured JSON literals against the actual mobile types; it does not cast
`JSON.parse` output to a type and call that validation. It allows additive fields, checks declared
required fields and union values, and separately rejects unexpected recipient check-in fields.
Diagnostics can repeat literal values, so they stay private in timestamped output directories.
The baseline intentionally exits nonzero for the boolean evidence-statistics mismatch.

To check a proposed mobile contract against these same frozen bodies, bind-mount that types
file into the container and pass `--types /path/in/container/types.ts`. The summary records
`captureCandidate` for the API bodies and a separate SHA-256 for the types actually checked.
Changing the types does not create a new API capture or establish a pass on a new app revision.

### December 2 contract rerun

The original capture from API `4eea6c0` contained 44 synthetic responses in 11 groups.
The December 2 rerun used the same inputs with mobile types from `c4ab9a2` and TypeScript
6.0.3. The checker reported **42 passed, 2 failed**. The ready report with boolean statistics
passed after the mobile fix merged. Only these two cases failed:

| Frozen case | Expected by the December 2 types | Actual result with the older response |
|---|---|---|
| Membership list, `GET /me/teams` | Each membership includes the boolean `checkinRuleChanged` | Missing in the captured list item (TS2741) |
| Consent update, `POST /me/teams/{team_id}/checkin` | The returned membership includes the same boolean | Missing in the captured response (TS2345) |

As a separate check on the backend at `c4ab9a2`, the existing synthetic consent test read the
membership before renewal and submitted the current consent version. The GET returned the
flag as true and the POST returned it as false. The test passed. Repeat from `backend/`:

```sh
python -m pytest -q \
  tests/test_checkin.py::test_a_rule_change_pauses_whoever_agreed_to_the_old_one_until_they_agree_again
```

Keep the original [43/44 result and 44/44 repair check](qa-evidence-2026-11-28.md).
A separate current-code capture now passes 45/45 sampled responses in all 11 groups:
[December 3 follow-up](reliability-followup-2026-12-03.md). It does not relabel the older bodies
or complete every variant in the final contract checklist.

This is a sampled shape check. Date semantics, units, all empty/withheld/null variants, all
permission transitions and comparisons with the MCP read tools still need explicit cases.
Passing existing mock/HTTP-client tests is useful separate evidence, not complete parity.

## Preparing the AUBMC feedback handoff

Follow Karim's [doctor review packet](doctor-review.md): the first review designs the rubric;
it does not rate the app. Keep the app's answers separate until the doctors have submitted their
independent answers, and keep these design cases apart from later cases scored with that rubric.
Do not show app reports or suggested answers first. No actual doctor feedback is recorded here.

The fixtures below are proposed **later app-review** material to discuss with Karim, after the
independent rubric step. They are not the first-review packet, an agreed rubric or scored cases.
Keep these additional examples synthetic and record the exact screen/output revision when
assembling them. Public-data cases already in Karim's packet retain their stated provenance.

| Example to prepare | Question for the review |
|---|---|
| Ready report with its dated aggregate evidence | Can the reader distinguish the observed change, comparison period and uncertainty from a medical conclusion? |
| Three-member withheld team and an empty team | Is the reason for missing figures understandable, without implying that no signal means everyone is well? |
| Member consent, waiting alert and generic recipient notice | Is what gets shared, with whom and when clear, without implying a diagnosis or a clinically validated alert? |
| A synthetic planted change beside an ordinary unlabelled week | Are the limits explicit: planted-effect detection is not a measured real-world false-positive rate? |
| A report, an error and a withheld result | What wording or workflow could mislead the reader, and what change should be reviewed before use? |

Keep a feedback record with reviewer, date, input revision, example, actual interpretation,
concern and proposed action. Leave those fields unfilled until the review happens. Doctors'
feedback, engineering regressions and final release acceptance remain separate evidence.

## Work intentionally left for later

- Review these scripts against the final candidate before changing the pinned revision. Confirm
  that the app/container pair, migrations, types, fixtures and named tests still agree.
- Complete the four acceptance areas on one named final candidate, preserving failures and
  retests. Run the frontend login and restart walkthrough independently of API setup.
- For the final candidate, confirm the environment and whether to reuse the December 1
  [frozen local profile](../eval/load/targets_2026-12-01.md). Its five stages ran with Locust.
  The [matrix](failure-matrix.md#measured-contention-and-recovery-variants) records the
  initial failures, the contention fix and the recovery latency miss.
- Give Karim synthetic examples, technical limitations and open defects for the doctors'
  review. Record their actual feedback later. Technical results cannot supply that feedback or
  establish a real-world false-positive rate.
- Review any resulting changes and rerun affected checks. Obtain the required CI and teammate
  review before merging; this preparation does not authorize release or deployment.


## Current app and contract follow-up (2026-12-03)

Use [the completed follow-up](reliability-followup-2026-12-03.md) for the new capture and browser
commands, revisions, provenance, counts and limits. `qa_current_contracts.py` uses disposable
fully generated FastAPI/SQLite fixtures and makes no provider or production requests.
`qa_contracts.cjs --input ... --candidate <full revision>` explicitly labels a new capture and
records input/type hashes; the default remains the pinned November input. The optional
`qa_fm22_browser.py` exercises six faults and real retry requests in both themes, after expiring
the cached query. Native phones, real-provider behavior and the original full release checklist
retain their separate scope. The November Docker setup's revision refusal is unchanged.
