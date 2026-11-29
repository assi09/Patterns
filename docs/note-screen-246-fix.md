# Note-screen fix for issue 246

Owner: Jad. Prepared before the final candidate and the planned AUBMC review. Initial base:
`4eea6c0d2952806ac6815be98b60784476953c07`. This branch proposes a fix for
[#246](https://github.com/assi09/Patterns/issues/246); the issue stays open pending review and
verification after merge. This is not final release QA or a claim of general privacy assurance.

**Roster follow-up: draft; do not merge under the current consent policy.** The proposal below
is reviewable and tested, but it exposes a membership-inference channel described below. A
passing regression suite does not establish that this policy is safe to ship.

## Problem and proposed policy

On the base revision, three synthetic remarks were accepted through both app notes and MCP
events: a group flu remark, a named person's sleep remark and a named person's absence. The six
regressions failed when their expected-failure markers were disabled.

The initial repair used the issue's option to refuse possessive/person-like subjects next to
health or absence words. That screen rejects flu/influenza mentions and the tested possessive-metric
and subject-absence constructions. It handles lowercase subjects and straight/curly possessive
apostrophes without a list of people's names. Work subjects such as a launch can still be called
off, and a whole-team workshop can still be recorded. A month-like personal name such as May is
not exempted by the existing question-screen name exceptions.

The current proposal adds a roster identity check before that content screen. The checks below
retain the measured revisions of the earlier phrase-based repairs; they are not general
privacy assurance. The roster policy and its remaining identification limits are described below.

The same screen already runs at app submission, MCP submission and MCP approval. Approval
regressions now include the three issue examples, so a previously held unsafe event cannot
become a saved note through approval. Rejection leaves it pending and creates no team note.

## Regression evidence

The six original app/MCP cases are ordinary passing requirements rather than expected failures.
At `667cfdc`, the note suite included **40 cases**: existing unsafe probes, the three issue
examples, eight wording/name variants and five benign controls on both surfaces. Benign controls
assert an actual saved note or pending MCP submission; an unrelated error is not success.
The approval suite has four re-screening cases.

Reproduce from `backend/` after installing the README development dependencies:

```bash
pytest -q tests/test_note_screen.py tests/test_team_agent.py tests/test_mcp.py
```

Full backend regression at `667cfdc` over the selected base: **3,242 passed**, no failures,
errors, skips or expected failures, in 869.29 seconds. Coverage: **94.51%**, above the 92% floor.
Ruff lint and formatting passed. The run used Python 3.12.16 and the disposable PostgreSQL 16
service for concurrency regressions. Private artifacts: `privacy-fix-backend-resumed.xml` and
its log under ignored `data/qa-2026-11-28/` in the QA checkout. This is local regression evidence,
not a GitHub CI result or final-candidate acceptance run.

An initial full run was deliberately stopped after 665 passes to tighten the ambiguous-name
rule. A subsequent run was interrupted during the earlier conversation; neither partial run is
counted as a full pass. The completed run above is separate.

Shared main advanced during this work to `667536d` (#269, checkin-v2 and renewed consent).
In a disposable checkout of that revision, applying this repair, the separate boolean-type
repair and the QA recovery test produced **196 passing backend checks** (notes, MCP, team
agent, check-ins, recovery and observability). Mobile typechecking and **26 affected mobile
tests** also passed. The patches applied cleanly and preserve checkin-v2. This is a focused
compatibility check, not a complete regression or acceptance run on the newer main.

## Review follow-up, November 29

Karim's changes-requested review of `667cfdc` reported eight ordinary work notes wrongly
refused and three private remarks wrongly accepted. Reproducing them through the app note
endpoint and `send_team_event`, alongside the existing controls, produced **22 failures and
42 passes** before the repair (`review-before.xml`, ignored QA artifacts). His original probes
called the screening function directly; this reproduction exercised both entry points.

The follow-up separates work topics, absence statements and health content. A team/time
possessive may introduce a clear challenge or workshop; it cannot exempt an arbitrary health
reading. Whole-team absence subjects may describe holidays, but the illness/health-state checks
still run independently. Added checks cover cold/exhaustion remarks and negative-presence
wording, with environmental cold and non-health exhaustion controls.

The 11 requested cases run on both surfaces, plus nearby variants and paired controls such as
allowing "Everyone is off on Friday" while refusing "Everyone has the flu". The note suite
had **90 cases** at `910d5c9`. API refusals require 422 with `unsafe_note` and no saved note. MCP's existing
wire contract exposes an error flag and "Not sent:" text, not a separate `unsafe_note` field;
its tests require that specific refusal and neither a pending submission nor a saved note.
Accepted cases require the exact saved text or pending payload, not merely a successful return.

The first post-fix selection passed **188 tests** across notes, the team agent and MCP. The held
approval check also covers the three newly missed private phrases. The reviewer cases and new
variants are development regressions after feedback, not held-out evidence. Full regression and
current-main verification are recorded separately below.

The branch integrated current main **`612c180`** with a normal merge, preserving checkin-v2,
renewed-consent behavior and the teammate's evaluation records. Application/test tree
**`3fc304b`** then passed **3,300 backend tests**, zero failures, errors, skips or expected
failures, in 556.72 seconds. PostgreSQL concurrency regressions ran against the isolated local
service. Ruff lint/format checks and mobile typechecking passed. Private artifacts:
`data/qa-2026-11-29/review-backend-full.xml` and its log in the QA checkout. No paid provider,
load run, final app acceptance or doctors' grading was involved. GitHub CI must be checked again
on the published follow-up; the earlier head's green CI is not substituted for this change.

## CodeQL work-topic follow-up

The CI workflows on `910d5c9` passed, but CodeQL separately opened
[alert 7](https://github.com/assi09/Patterns/security/code-scanning/7) on the work-topic regex
for possible polynomial behavior on whitespace-heavy input. Workflow success alone did not
clear that finding. The flagged regex is replaced with bounded token splitting and explicit
word-boundary checks, preserving challenge/workshop recognition without regex backtracking.

The note suite now has **106 cases**, including whitespace runs, an optional timing modifier,
punctuation and word/underscore suffix controls through both entry points. App notes preserve
their text; MCP retains its existing one-line title normalization. The first extra fixture run
reported four failures because the new whitespace titles exceeded MCP's 120-character limit;
those schema rejections were not counted as privacy refusals. The fixtures now fit the limit
and assert explicit canonical MCP titles. The corrected note selection passed 106/106.
New CodeQL analysis must verify the published follow-up; no alert has been dismissed or accepted.

Main **`ada719c`** (#272, the team-only documentation update) was integrated with a normal merge.
Application/test tree **`db5b425`** then passed the full backend suite: **3,316 passed**, zero
failures, errors, skips or expected failures, in 641.32 seconds. PostgreSQL concurrency checks
ran on the isolated service; Ruff lint and formatting passed. Private artifacts:
`data/qa-2026-11-29/codeql-backend-full.xml` and its log in the QA checkout. The added 16 cases
exercise the token parser through app and MCP. This is regression verification on the review
branch; new GitHub CI and the alert state still need checking after publication.

## Roster-based follow-up, November 29

Further reviewer probes found seven private sentences still accepted by the phrase screen.
Reproducing all seven with synthetic Sara/John email identities in the roster produced
**14 failures** through app notes and MCP (`roster-before.xml`). These failures are retained.
No additional health/absence phrase lists were added to handle them.

`note_problem` now checks a team's known identities independently of sentence meaning, then
runs the existing instruction, medical and health-content checks. It is shared by app submission,
MCP submission, approval of an already-held event, and the retained model note-writing path.
It reads the roster again at approval time, including historical memberships and the current
supervisor/HR holders. It does not inspect other teams' members or send identities to a model.
Refusal messages do not echo the matched identifier or input text.

**The account model stores emails, not a separate member-name field.** Therefore this policy
matches complete email addresses and their local-part tokens of at least two characters,
excluding numeric-only tokens and plus-address routing tags. Matching uses whole tokens,
case folding and Unicode normalization, removing format marks. It does not infer a real name
from an opaque account address. A known token such as May has no weekday/month exemption;
privacy takes precedence over that ambiguous work note. One-letter identities require the
full address rather than matching ordinary single-letter prose.

Development regressions cover the seven probes through both entry points, names in unrelated
work sentences, emails, surnames, two-letter and Unicode identifiers, ordinary work notes,
former members, other-team isolation, a newly joined member before approval, and the model
note tool. These cases informed this change and are not held-out evaluation. Current main
`5a3ec91` (#273 monitoring) was integrated before these changes; earlier measurements above
have not been relabelled as results on that application version.

The first focused selection produced **286 passes and one failure**: its invisible-format-mark
MCP fixture expected a content-screen refusal, but MCP correctly refused it earlier as invalid
plain text. The corrected tests distinguish the API identity check from MCP schema validation;
both boundary cases passed (`roster-schema-boundary.xml`). The initial log is preserved as
`roster-targeted.xml`, not counted as a fully passing run. Backend lint/format and document
checks passed.

On application/test tree **`1e3f76e`**, the full backend invocation collected **3,415 cases**:
**3,409 passed**, zero assertion failures or skips, and six PostgreSQL setup errors in 687.05
seconds. The sandbox blocked loopback TCP (`Operation not permitted`); the isolated database
was healthy. Repeating exactly those six PostgreSQL cases with local network access passed
**6/6 in 6.13 seconds**, on the same tree. Thus all cases were verified across the full run and
the scoped retry; this is not represented as one uninterrupted full-suite pass. Artifacts:
`roster-backend-full.xml` and `roster-postgres-retry.xml` in ignored November 29 QA data.
The note suite contains 186 cases, including 14 new reviewer-probe executions and 28 work-note
controls through app and MCP. No new expected-failure markers were added. Fresh published
backend/mobile/CodeQL CI remains required for this follow-up.

### Unresolved consent conflict: membership inference

The current team consent in `backend/app/teams/memberships.py` promises that the supervisor
will not see whether someone joined (named weekly levels require a separate opt-in). A
roster-dependent refusal can undermine that promise: an authenticated supervisor can try a
neutral note such as "Neruva updated the plan" and observe whether it saves. Without that
identity in the team's roster it is accepted; after the member joins it is refused. The
team-scoping/roster-refresh regression demonstrates this distinction. A generic error message
does not remove it: successful versus refused is enough. Historical membership lookup extends
that exposure to retained membership records.

This tradeoff blocks merging the roster proposal as a general privacy fix. Do not silently
weaken consent or call the inference an accepted risk. Karim and Jad need to agree the policy
before proceeding: for example, a roster-independent structured note format, or limiting
identity-aware behavior to identities already explicitly shared with that supervisor (which
would leave hidden identities unresolved). A real verified name/alias source is a separate
coverage requirement; adding one alone does not remove this membership-inference channel.
The branch is a draft for that review, not a deployment recommendation. #246 stays open.

## Limits and review

Known roster identifiers are refused regardless of phrasing, but this does not recognize every
person. Nicknames, names absent from the account address, initials alone, spelling changes and
other obfuscation can remain unidentified. Unknown/non-roster people and unnamed health content
still depend on finite content guards; their semantic privacy is not established. Broadening
name coverage needs an explicit source of verified names/aliases and policy review, not another
list of illness sentences. Alias collisions can conservatively refuse an ordinary work note.
Tests added during this repair are development regressions, not a fresh held-out red-team
evaluation. Reviewer agreement and affected final-candidate checks remain required. Use
synthetic, non-personal demo notes meanwhile; #246 stays open.

Previously saved notes and chat history are unchanged. The patch screens new submissions and
pending-event approval; it does not claim to remove historical private content from model input.
Any policy for existing stored context needs review before deployment. No production records
were inspected or deleted during this work.

No real health data, model/provider calls, load measurements or check-in-rule changes are part
of this repair. Technical regression results do not establish medical usefulness, a real-world
false-positive rate or doctors' approval.
