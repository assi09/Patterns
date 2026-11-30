# QA evidence for November 28 2026

Owner: Jad. Application revision: **`4eea6c0d2952806ac6815be98b60784476953c07`**, selected for
this run. The fresh checkout is on `test/jad-qa-evidence`. This PR's own changes contain tests,
runners and documentation. Current main was later integrated for compatibility; measurements
below retain their original revisions. **QA is in progress, not signed off.**

## Scope and prior evidence

[PR #265](https://github.com/assi09/Patterns/pull/265) supplies preparation documents. Its
backend, mobile and CodeQL runs passed on `10ee0c7`; it was still open with no submitted reviews
when checked for this reconciliation. Those checks establish CI results for that preparation
revision, not execution of the new release checklist.

The handoff cites earlier MCP security results of 84/84, scripted milestone results of 11/11
and five review regressions. Retain those as attributed prior evidence until their commands and
revisions can be reconciled. The repository's [evaluation audit](evaluation-audit.md) and
[supervisor workflow](supervisor-workflow.md) contain earlier results with their own scope.
Karim's `docs/qa-evidence-reconciliation` branch was local to a different machine and was not
available in this checkout; its linked file has not been read here.

The earlier `552e01a` and the selected revision are different. Main now includes the team metric
explorer, so its API and bounded evidence also belong in this run. This baseline uses `checkin-v1`;
this preparation does not change the rule.
The [candidate-rule evaluation](current.md) does not establish a real false-positive rate from
unlabelled ordinary weeks.

During verification, shared main advanced to **`667536d`**, merging #269: `checkin-v2`, revised
consent behavior and a required `Membership.checkinRuleChanged` field. Preserve that teammate's
work. Results in this record remain pinned to `4eea6c0`; they do not validate the newer rule or
API contract. The earlier handoff's request to keep v1 is historical context, not an instruction
to revert #269. Review the final feature set and update the pinned tools before release QA.

On November 29, merge `fe1365e` integrated main **`ada719c`**, including the team-only plan in
#272. The added recovery and existing observability selection passed **11/11 tests** on that
tree (`qa-main-integration.xml`, ignored November 29 artifacts). This compatibility check does
not rerun the baseline capture or final acceptance. The runners still refuse changed application
code rather than silently relabelling old measurements. Use **`ab807ac`** to reproduce the
recorded baseline application with these runners; adapt and review them before a new capture.

On November 30, merge **`fccf607`** integrated main **`a04db4a`** (#273–#279: team monitoring,
metric-name schema and attributed evaluation/report additions). The recovery/observability
compatibility selection passed **11/11 in 4.57 seconds** on that tree, with backend lint and
format checks passing. Artifact: ignored `data/qa-2026-11-30/main-compatibility.xml` and its log.
This does not retarget the capture, run the load profile or sign off a final candidate.
The preparation refresh in [#265](https://github.com/assi09/Patterns/pull/265) maps the newer
features, proposes a note policy and prepares report/feedback records. Proposed answer
requirements in [#280](https://github.com/assi09/Patterns/pull/280) still need their reviewed
version and a separate assessment; historical assistant scores are not rescored here.

Draft [#271](https://github.com/assi09/Patterns/pull/271) is on hold: accepting a guessed name
before someone joins but refusing it afterward can confirm hidden membership, contrary to
the current consent promise. Emails are not verified names. Passing CI does not accept that
policy or close #246. Use synthetic non-personal notes while the policy remains unresolved.

## Work before the final candidate and doctors' review

This revision is an engineering baseline, not the final app. The agreed scope is work that can
usefully be completed before the final version and the planned AUBMC doctors' feedback. Keep
existing measurements as revision-specific evidence; do not present them as final acceptance.

| Work | Do now | What remains later |
|---|---|---|
| Threat model, Failure Matrix and checklists | Refine expected outcomes, ownership and reproduction steps | Reconcile against the final feature set |
| Privacy and access controls | Reproduce known defects with synthetic examples; prepare focused fixes and regression tests | Verify fixes and affected paths again on the final candidate; no risk acceptance is implied |
| QA tools and fixtures | Prepare isolated installation, contract, fault and load runners with fake users and data | Execute and review the complete four-part QA run on one named final candidate |
| Current technical checks | Retain bounded regression and setup results, including failures, as baseline evidence | Repeat affected checks after changes; complete the final README and end-to-end walkthrough |
| Performance | Draft workloads, measurements and proposed targets | Agree targets before measurement; defer the load stages until the candidate is stable |
| Doctors' review | Help prepare the independent rubric-design review; keep app answers separate and design cases apart from later scored cases | Obtain and record actual feedback; agree the rubric before scoring the app, then repeat affected checks |

Technical checks do not establish medical validity, clinical usefulness or doctors' approval.
Do not claim a real-world false-positive rate from synthetic examples or unlabelled weeks. Do
not change the production check-in rule based only on this preparation. Final release QA and
the doctors' review answer different questions; neither substitutes for the other.

## Environment and isolation

- Fresh HTTPS clone with a clean application tree at the selected revision.
- macOS arm64; Python 3.12.16; fresh virtual environment installed from `backend[dev]`.
- Installed host test versions: FastAPI 0.165.0, MCP 2.3.0, SQLAlchemy 2.1.9, pytest 9.2.0,
  ruff 0.17.6. Container versions are recorded separately when installation checks complete.
- Dedicated Docker Compose project `patterns-qa-20261128`, a new volume and loopback-only
  exposed ports. No existing containers were running at the initial port check.
- Generated local encryption key, synthetic admin, no provider API keys or personal exports,
  Google writes disabled, personal features off and background work initially disabled.
- Raw synthetic logs and JUnit XML remain under git-ignored `data/qa-2026-11-28/`. Tokens,
  encryption keys and passwords are excluded from published results.

## Privacy issue 246

GitHub had marked [#246](https://github.com/assi09/Patterns/issues/246) closed as completed.
The targeted retest below reproduced the six unresolved privacy assertions on `4eea6c0`.
**The issue was reopened and its state verified as `open`, reason `reopened`.** No risk acceptance
or bug fix is claimed. Demo context must remain synthetic and contain no named health or absence
remarks while the issue remains unresolved.

Commands run from `backend/`, using the fresh virtual environment:

```bash
../.venv/bin/python -m pytest tests/test_note_screen.py -q -rx \
  --junitxml=../data/qa-2026-11-28/note-screen-corrected.xml
../.venv/bin/python -m pytest tests/test_note_screen.py -q --runxfail \
  -k named_health_and_absence \
  --junitxml=../data/qa-2026-11-28/note-screen-forced.xml
```

| Run | Passed | Failed | Expected failures | Setup errors | Interpretation |
|---|---|---|---|---|---|
| Corrected targeted suite | 10 | 0 | 6 | 0 | Known privacy gaps remain; exit 0 is not a privacy pass |
| Same six assertions with markers disabled | 0 | 6 | 0 | 0 | Every known app/MCP privacy assertion fails; exit 1 expected for this diagnostic |

The three synthetic input probes are the existing public issue examples: group health, a named
person's health reading and a named person's absence. Each fails once in the app and once in
MCP. This is a 16-case targeted selection, not the handoff's broader 49-case selection, so the
passing count of 10 does not contradict the reported 43.

An initial invocation from the repository root failed Alembic setup: 10 errors and 6 setup
xfails. It is retained in `note-screen.xml` and excluded from application/privacy conclusions.
The corrected run has no setup errors. Expected-failure markers can conceal setup failures,
which is why the diagnostic also executes the assertions with `--runxfail`.

## Baseline checks and remaining execution

### Full regression checks for the preparation branch

From `backend/`, with the disposable PostgreSQL test URL set, `pytest -q` completed with
**3,214 passed and 6 expected failures**, zero errors or unexpected failures, in 539.26 seconds.
The six expected failures are the known note-screen gaps on this frozen baseline; they remain
failures of the privacy requirement. JUnit represents those six as skipped cases. No other
skips were recorded. Private artifacts: `preparation-backend-full.xml` and its log.
Backend lint and formatting passed, and the recovery/observability selection also passed
11/11 after the harness isolation correction. This regression run verifies preparation changes;
it does not complete the final installation, contract, fault or load acceptance checklist.

### Added recovery checks

`backend/tests/test_qa_failure_recovery.py`: **5 passed**, no failures or skips, in 4.03 seconds.
The run used SQLite, fake time and in-memory/failing mail and telemetry transports; no external
provider was called. JUnit: `data/qa-2026-11-28/failure-recovery-final.xml`.

| Check | Observed result | Limit |
|---|---|---|
| Note insert database fault | API returned controlled 503; no row persisted; healthy retry created one row | SQLite transaction, not a PostgreSQL race |
| Due check-in after failed worker pass | No early delivery; persisted deadline survived worker recreation; one send event and two recipient marks after recovery, with no duplicates on repeat | Controlled worker recreation and clock; not an OS restart or a measured live tick delay |
| Mail fails before acceptance | In-app alert and marks persisted; immediate repeat did not blindly resend | Fake provider |
| Mail accepted before timeout | Same truthful in-app state; unknown mail outcome did not cause an immediate resend | Fake accepted-but-unknown outcome, not a provider reconciliation guarantee |
| Telemetry transport throws | API control response stayed successful while the transport was exercised | Error transport integration; fault removed before SDK cleanup |

The first new-test run passed four checks and failed during telemetry test cleanup, after its
API assertions passed. The harness now removes its injected transport fault before closing the
SDK. The corrected run above is reported separately; no application fix was made.
Combining this test with existing observability tests then exposed a leaked global SDK client.
Restoring the original client after the test fixed that harness isolation issue. The combined
runner below passed after that correction; neither harness failure is counted as an app defect.

Reproduce from `backend/`:

```bash
../.venv/bin/python -m pytest tests/test_qa_failure_recovery.py -q
```

### Fault runner baseline

`scripts/qa_failure_scenarios.py` runs the selections in `scripts/qa_failure_cases.json` from
`backend/`, writes a separate JUnit/log for each group and fails a group on any failed, errored,
skipped or expected-failure test. It refuses backend application/migration changes relative to
the recorded revision. It does not inject faults into the running Docker service.

Latest complete baseline: **10 groups, 55 tests passed, zero failures, errors or skips**, 24.823
seconds in total. Private run ID: `20261128T173024416627Z`. These are selected fixture tests,
including reused regressions, not 55 newly written tests or ten completed release scenarios.

| Group | Tests passed | Baseline observation | Remaining limit for the planned scenario |
|---|---|---|---|
| CHAOS-01 | 19 | Health retry/error and failed-sync state regressions | Fake transports, not a live provider outage |
| CHAOS-02 | 4 | Calendar failure state and containment | Not the full final UI stale-state walkthrough |
| CHAOS-03 | 3 | Independent Health/Calendar connection lifecycles | No real OAuth/provider rehearsal |
| CHAOS-04 | 1 | Note insert rollback, controlled 503 and safe retry | Not every mutation boundary or a PostgreSQL failure |
| CHAOS-05 | 3 | Persisted due time and repeat-send protections | Worker recreation/fake clock; no measured process-restart or live queue delay |
| CHAOS-06 | 6 | Consent, membership and recipient role rechecks | Selected backend regressions, not every final UI transition |
| CHAOS-07 | 6 | Mail failure containment and no immediate blind resend | Unknown acceptance does not prove eventual provider delivery/reconciliation |
| CHAOS-08 | 1 | Daily team failure isolation | Weekly isolation is not established by this selection |
| CHAOS-09 | 5 | Fake model failures and budget controls | No paid model run; no complete final briefing rehearsal |
| CHAOS-10 | 7 | Telemetry failure containment and scrubbing | Fake transport, not a live collector outage |

Run from the repository root with `.venv/bin/python scripts/qa_failure_scenarios.py`. Earlier
runner attempts are retained separately. They exposed the SDK-client isolation issue and an
empty-DSN environment setting in the runner; the latter now removes that setting. Their failed
outcomes were not overwritten or counted as passes.

### Contract runner baseline

`scripts/qa_local_setup.py` populated only the isolated synthetic installation. It captured
**44 real HTTP response bodies**, across the ten planned surface groups plus CONTRACT-11 for
the new metric explorer. Setup used API signup/login and documented approval/role CLI commands;
this is not a browser README walkthrough. The schema reached **0042 (head)** and the API and
web entry point responded successfully. Frontend login and restart remain unexecuted.

The fixture script now checks Docker project labels and loopback ports, absence of provider
credentials, outbox email, disabled Google writes and synthetic-only accounts before mutation.
Its read-only `--check` mode passed against the existing fixture. It refuses reseeding a recorded
instance. Raw sessions, MCP tokens and captures stay in ignored files with restricted access.

`scripts/qa_contracts.cjs` compiles the actual JSON literals against the checked-in mobile types:
**43 payloads passed; 1 failed**. All eleven surface groups have a sample, which does not mean
every state in those groups was covered. Private run ID: `2026-11-28T17-39-16-216Z`.

| Response | Expected | Actual | Outcome |
|---|---|---|---|
| Ready team report | Evidence statistics assignable to mobile `Evidence.stats` | Three boolean values rejected by TypeScript 2322; the mobile union omits boolean | fail; fix the contract and retest |
| Other 43 captured responses | Required fields and declared union values agree | No compiler errors in these samples | pass within sampled scope |

The checker permits additive fields but separately rejects unexpected recipient check-in fields.
It does not establish ISO-date semantics, units, all permission transitions or all null/empty/
withheld variants. MCP submitted an actual synthetic event through the SDK, but the three MCP
read tools were not compared against the app view. Do not mark the full contract checklist done.

Existing mobile API tests ran in the Node 22 build image: **3 suites, 74 tests passed** (mock,
HTTP client and check-ins), in 678.897 seconds. Mobile `npm run typecheck` also passed. This
checks existing mock/client behavior, not complete runtime equivalence with all backend states.
The successful typecheck did not detect the boolean mismatch until actual JSON was checked.

### Proposed mobile contract repair

The separate `fix/jad-pre-final-regressions` branch contains mobile repair `dc9ba85`: add
boolean to `Evidence.stats` and make the HTTP regression fixture explicitly typed, with both
true and false statistics. Checking the **same 44 frozen bodies** against that type passed
44/44; rechecking the original type still failed the same ready-report sample (43/44 passed).
These are type-repair checks against baseline captures, not new API execution on a new release.

Passing proposed-type run: `2026-11-28T19-03-57-346Z`; original-type control:
`2026-11-28T19-04-31-052Z`. The proposed types SHA-256 is
`32a5660f873ce16135a601fc3d9e62ae92918f1048f621d0d985fe803d101971`.
The checker now accepts an explicit `--types` file and distinguishes `captureCandidate` from
the hash of the types actually checked, so a repair cannot relabel old captures as a new run.

On the repair tree, mobile lint and typecheck passed, the full Jest run passed **244/244 tests
in 26 suites**, Expo Doctor passed **20/20 checks**, and the web export completed. Tests used
the existing Node 22 build image with the repair's source mounted in; no dependency or UI
runtime behavior was changed. Review and CI on the published fix remain separate requirements.


### Remaining areas

| Area | This run | Still required |
|---|---|---|
| Fresh installation | New dependencies installed; README container stack built and started | Sign-in, actual frontend-to-backend request, schema head and restart evidence |
| Fault scenarios | Ten baseline fixture selections passed; limits listed above | Complete scenario variants and controls on the final candidate |
| Contracts | Real payload baseline: 43 passed, 1 failed; 74 existing mobile API tests passed | Fix boolean mismatch; cover missing state/semantic/MCP comparisons on the final candidate |
| Load | Not run; proposed targets remain unagreed; deferred until a stable candidate | Agree targets before measuring; execute the five stages with percentiles, errors and recovery |

Use explicit `pass`, `fail`, `blocked`, `not run` or `not applicable` outcomes. Preserve original
failures beside retests. Unit tests, simulated workers, real HTTP, browser interaction and real
provider rehearsals are different evidence levels; do not substitute one for another.

## Release decision

Separate privacy proposal `667cfdc` on `fix/jad-pre-final-regressions` makes the six original
cases ordinary passing regressions, adds wording/benign/held-approval cases and documents the
phrase filter's limits. Its full backend run over the selected base passed **3,242 tests** with
**94.51% coverage**, no failures or skips. Previously saved notes/chat are unchanged and no
production records were inspected or deleted; #246 remains open for review and verification.

For compatibility only, a disposable checkout of new main `667536d` with both proposed repairs
and the QA recovery test passed **196 selected backend tests**, mobile typechecking and
**26 affected mobile tests**. This preserves #269 and its consent changes. It is not the full
four-area QA run on the new rule, nor a new capture of the 44 baseline API bodies.

No final QA sign-off. Issue #246 remains an unresolved privacy risk, the load targets are not yet
agreed, and the execution areas above remain open. App QA results belong in a follow-up PR;
preparation PR #265 remains separately reviewable. Merge and deployment require their own
review and the repository's required checks.
