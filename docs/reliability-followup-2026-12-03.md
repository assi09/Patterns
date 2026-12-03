# App failure, response-contract and duplicate-draft follow-up

Completed 2026-12-03. Application baseline: `5714fcc` (merged #326); date-input repair:
`af583be`; fresh-server regression: `b24caf0`; capture tooling: `703742c`.
[Sanitized results](../eval/results/fm22_contract_duplicate_followup_2026-12-03.json).

All fixtures here are **fully generated**, including every team member, wearable reading,
survey/alert state and account. No LifeSnaps or PMData records are used in these failure tests.
This differs from the constructed research teams elsewhere, which contain real Fitbit records
from those named datasets. No provider, paid model, production outage or external email is used.
Raw captures, fixture credentials and screenshots remain in ignored `data/`.

## FM-22: app failure and recovery

The earlier statement that this was only planned was stale: merged #320 added malformed-JSON
handling, a runtime daily-response guard and 23 regression cases. It did not update the failure
matrix or rehearse the unavailable-backend story. This follow-up adds six network/timeout/503
query-state and display cases, for **29/29 FM-22 unit cases**.

One further app defect was reproduced: after a successful daily read, a failed refresh and a
successful retry, the selected query date survived but the date-entry text reset. Its component
was unmounted by the error gate. The repair keeps that input state in the parent screen; no
response schema, statistic, cache lifetime, permission or confirmation rule changes.

The exported app passed **12/12 browser cases**: connection failure, HTTP 503, malformed JSON,
missing metric list, a coherent response for another requested date, and a broken later metric,
each in light and dark mode. Each starts with a successful historical daily read; the browser
clock expires the app's one-minute cache and a visibility/focus transition triggers a real
refetch of that cached key. The failure is injected only into the disposable browser request.

Every case required a visible error and retry button, no cached daily figure in the error state,
a new successful request on retry, and the original requested date and entered text afterward.
There were no uncaught JavaScript page errors. Console error counts and injected-request counts
are recorded separately: failed HTTP/network requests are expected in these cases. The error
and recovered screens were inspected in both themes. The original export fails the retained
input assertion; the corrected export passes. Early harness setup errors (including starting a
query before installing its fake fetch, selectors and cache-event setup) are not product failures
or counted as successful cases.

This observes the daily supervisor screen and shared error gate. It does not claim every route
has a runtime shape guard, a native-phone rehearsal, or a live production-outage test.

## Current API response contracts

The **42/44** result remains a historical replay: November API bodies from `4eea6c0` checked
against December 2 mobile types at `c4ab9a2`. Its two failures lacked the later required
`Membership.checkinRuleChanged` field. Do not edit those bodies or rename that measurement.

A new disposable current-API capture produced **45/45 passing responses across all 11 contract
groups**, using the actual current `mobile/src/api/types.ts` and TypeScript 6.0.3. It includes
ready/withheld reports and metrics, daily figures, authorization errors, calendar responses,
consent, HR-only recipients, tokens/held lists, surveys, WHO-5 form, feedback and retired sharing.
The actual membership GET reports `checkinRuleChanged: true` before renewal; the actual consent
POST returns false afterward. Supervisor check-ins are empty; HR has the sent fixture alert.

As a negative control, removing `checkinRuleChanged` from one copied response produces exactly
one failed case (44/45), confirming the checker detects the original mismatch. The copied control
is not an actual API response and is kept separate. Compiler/type and input hashes are in the
public result; raw literals and diagnostic messages remain private. This is a new sampled
capture, not a paired rescore of the older 44 bodies or proof of all null/empty/permission variants.
The pinned November setup runner and its revision refusal remain unchanged.

Reproduce from a development installation, with mobile dependencies installed:

```bash
(cd backend && ../.venv/bin/python ../scripts/qa_current_contracts.py)
QA_CANDIDATE=$(git rev-parse HEAD)
QA_CAPTURE_SHORT=$(git rev-parse --short=12 HEAD)
NODE_PATH="$PWD/mobile/node_modules" node scripts/qa_contracts.cjs \
  --input "data/qa-current-contracts/$QA_CAPTURE_SHORT/contracts-input.json" \
  --candidate "$QA_CANDIDATE"
```

For the optional browser runner, use a Python environment with backend development dependencies,
Playwright and Chrome already installed; these are test tooling, not application dependencies:

```bash
(cd mobile && EXPO_PUBLIC_API_URL=http://patterns.test npx expo export \
  --platform web --output-dir ../data/qa-fm22-web)
(cd backend && ../.venv/bin/python ../scripts/qa_fm22_browser.py \
  --web ../data/qa-fm22-web)
```

## Duplicate drafts across fresh sessions

The root repair was already merged in #324: matching live play/date/metadata requests return the
record on file even with a different `request_id`; conflicting overlaps are refused. This is
not a global limit of one decision: distinct plays and nonoverlapping dates retain their controls.

The new MCP regression constructs **three fresh server instances and authentication contexts**,
with three different request IDs. Only database state persists. All three calls return the same
change ID; a fresh database session finds **one proposed draft and zero member notifications**.
A fourth fresh-server request with conflicting dates is refused and adds no row. The entire
decision-record selection passes **33/33**, including existing same-ID, metadata, declined,
separate-play/date and app-route controls.

This retests the server boundary, not a new external assistant conversation. The original
workflow benchmark remains **11/12**, with its C4 failure at its original revision; it is not
silently rescored to 12/12. No further runtime duplicate fix was needed.

## Verification and remaining scope

Backend lint/format and the complete local suite pass: **3,399 passed, 16 skipped, six known
expected failures**, 777.34 seconds. The skipped PostgreSQL cases retain their separate CI scope;
the six note-screen privacy failures are not fixed or counted as passes here.

Mobile lint, strict type checking and all **30 suites / 292 tests** pass with coverage above the
required floors (statements 38.57%, branches 31.68%, functions 31.58%, lines 37.12%). Expo Doctor
passes **20/20** and the updated web export succeeds. These results close the specific “only
planned” FM-22 claim for the measured daily flow and replace a stale contract concern with fresh
bounded evidence. They do not sign off every final QA item or guarantee a rubric score of 5.
