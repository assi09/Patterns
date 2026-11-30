# Jad's reliability and security presentation notes

**Draft speaker notes, 2026-11-30, preparation snapshot main `a52b22b`.** Suggested three-minute
outline, not a timed rehearsal or final slide deck. Reconcile the actual presented revision,
approved scope and new results before using it. The [technical report](technical-report.md)
and [preparation index](qa-preparation.md) hold the supporting records.

## Suggested spoken outline

**0:00–0:25 — My responsibility.**

"My part is reliability, QA and security. I mapped the ways the team product can fail: wrong
access, insufficient contributing data, failed providers and unsafe or unapproved context.
The team report uses aggregates from at least five contributors. Check-in identity has a
separate consent and current-role boundary; MCP cannot read check-in alerts."

Do not say the entire app never names anyone: authorized check-in recipients and separately
opted-in named weekly levels are distinct product features. A five-person minimum also does
not establish anonymity against all outside knowledge.

**0:25–1:05 — What the evidence actually shows.**

"I prepared a threat model, Failure Matrix and traceable security, contract, fault and manual
QA cases. Those are planned coverage. On the earlier selected application revision `4eea6c0`,
the backend baseline had 3,214 passes and six known privacy expected failures. Those six are
still requirement failures, not privacy passes. The selected fault-fixture groups passed 55
tests, with their coverage limits recorded."

"The 44 frozen local API bodies exposed a boolean-statistics type mismatch: 43 matched and
one did not. A separate proposed type repair matched those same bodies. That is a repair
check against old captures, not proof of every current API state."

Use the [#270 evidence record](https://github.com/assi09/Patterns/pull/270) and its named
revisions. The later 11-test compatibility selection is scoped evidence, not full acceptance.
Show current CI for the actual presented revision separately; don't substitute an old green check.

**1:05–1:45 — Failure behavior to demonstrate after rehearsal.**

"Our planned failure stories are: a report withheld for too few contributors; a visible
backend connection failure and recovery; and an assistant submission held for a human decision.
The control matters: the authorized normal flow must work, and we inspect state after failure."

Use [the three scripts](jad-demo-failure-script.md). Until the final rehearsal is observed,
say planned. If using a recording, show its date, revision and synthetic fixture. A screenshot
from an older version is not a live final-candidate result.

**1:45–2:25 — A real limitation and why a passing check is not the whole answer.**

"The note-screen issue remains open. Phrase filters miss wording variants. A proposed roster
check catches known email-derived identities, but can also reveal whether a guessed person
joined. The consent promises hidden membership, so that prototype is held for review. We have
a structured-event proposal; we have not approved or shipped it."

"A separate desk review of two saved MCP answers found their figures and dates match the tool
results, but Cedar's answer adds a chance/no-change conclusion the descriptive data cannot
establish. Both stored grades remain passing under their original checks. The newer answer
requirements need their own assessment."

Use [the note proposal](team-note-policy-proposal.md) and
[trace review](mcp-trace-desk-review-2026-11-30.md). This is a small, non-blind review with grades
visible, not a new accuracy rate or independent user validation.

**2:25–3:00 — What remains before final sign-off.**

"We need an agreed note policy, one final backend/frontend candidate, workload targets and
the final case evidence. We will preserve failures and retests. The doctors' first review
designs an independent rubric before seeing app answers; its real feedback is separate from
engineering checks and has not been filled in by us."

Refer to [the decision sheet](jad-release-decision-sheet.md) and the
[blank feedback record](doctor-feedback-record.md). Final app testing, load measurements and
doctors' actual judgments cannot be claimed from preparing this material.

## Questions to be ready for

| Question | Bounded answer |
|---|---|
| Why did CI pass while privacy was still open? | Expected-failure markers can keep the build green. Track the actual requirement outcome and open issue, not only the process exit code |
| Why not merge the roster check? | Its response can expose hidden membership and emails do not identify every real name. It needs a policy decision; passing regressions do not accept that tradeoff |
| Does 185/185 mean every answer is acceptable? | It is the original evaluation's score on its frozen checks and local instance. The two-export review shows why broader conclusion/evidence requirements need separate assessment |
| Did the trace review recompute the research data? | No. It compared the sanitized question, tool payload and answer; the original exporter attributes its expected values to recomputation |
| Have we shown a real false-positive rate or medical usefulness? | No. Unlabelled ordinary weeks and planted changes do not establish a real-world false-positive rate, and engineering tests do not establish medical usefulness |
| Did the final README walkthrough and load profile pass? | Not yet. They need the agreed final candidate and targets; name each executed result's revision instead |

## Presenter preparation record

Rehearsal date, actual duration, final slide revision, selected candidate, demonstration evidence
and reviewers: **not recorded**. Leave doctors' feedback and final acceptance fields unfilled
until those activities occur. Check every numeric claim against its source before presenting.
