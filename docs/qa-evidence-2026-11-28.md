# QA evidence for November 28 2026

Owner: Jad. Application revision: **`4eea6c0d2952806ac6815be98b60784476953c07`**, selected for
this run. The fresh checkout is on `test/jad-qa-evidence`. Application code is unchanged;
follow-up commits contain tests, runners and this record. **QA is in progress, not signed off.**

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
explorer, so its API and bounded evidence also belong in this run. Keep `checkin-v1` unchanged.
The [candidate-rule evaluation](current.md) does not establish a real false-positive rate from
unlabelled ordinary weeks.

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
| Doctors' review | Prepare synthetic examples, review questions and an evidence record | Obtain and record the doctors' actual feedback; assess changes and repeat affected tests afterward |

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

## Outstanding execution areas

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

Reproduce from `backend/`:

```bash
../.venv/bin/python -m pytest tests/test_qa_failure_recovery.py -q
```

### Remaining areas

| Area | This run | Still required |
|---|---|---|
| Fresh installation | New dependencies installed; README container stack built and started | Sign-in, actual frontend-to-backend request, schema head and restart evidence |
| Fault scenarios | Five additional recovery checks above; privacy regressions reproduced separately | Per-case reconciliation of all ten planned fault scenarios |
| Contracts | Not yet executed | Actual responses compared with mobile types and mocks, including the new explorer |
| Load | Not run; proposed targets remain unagreed; deferred until a stable candidate | Agree targets before measuring; execute the five stages with percentiles, errors and recovery |

Use explicit `pass`, `fail`, `blocked`, `not run` or `not applicable` outcomes. Preserve original
failures beside retests. Unit tests, simulated workers, real HTTP, browser interaction and real
provider rehearsals are different evidence levels; do not substitute one for another.

## Release decision

No final QA sign-off. Issue #246 remains an unresolved privacy risk, the load targets are not yet
agreed, and the execution areas above remain open. App QA results belong in a follow-up PR;
preparation PR #265 remains separately reviewable. Merge and deployment require their own
review and the repository's required checks.
