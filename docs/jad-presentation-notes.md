# Jad's reliability and security presentation notes

**Draft speaker notes, updated 2026-12-03 against main `ef3509d`.** Allow three minutes for
the outline. The spoken rehearsal is pending. Reconcile the actual presented revision,
approved scope and new results before using it. The [technical report](technical-report.md)
and [preparation index](qa-preparation.md) hold the supporting records.

## Suggested spoken outline

**0:00–0:25 — My responsibility.**

"My part is reliability, QA and security. I mapped the ways the team product can fail: wrong
access, insufficient contributing data, failed providers and unsafe or unapproved context.
The team report uses aggregates from at least five contributors. Check-in identity has a
separate consent boundary. Under the doctor-reviewed checkin-v4, individual alerts go only to
the employee and HR; the supervisor and their assistant receive no alert identity, metadata or
count. The reading and reason stay private to the member."

Do not say the entire app never names anyone: authorized check-in recipients and separately
opted-in named weekly levels are distinct product features. A five-person minimum also does
not establish anonymity against all outside knowledge.

**0:25–1:05 — What the evidence actually shows.**

"I prepared a threat model, Failure Matrix and traceable security, contract, fault and manual
QA cases. Those are planned coverage. On the earlier selected application revision `4eea6c0`,
the backend baseline had 3,214 passes and six known privacy expected failures. Those six are
still requirement failures, not privacy passes. The selected fault-fixture groups passed 55
tests, with their coverage limits recorded."

"The older 44-response replay had two missing consent fields. A separate current-API capture
now passes 45 of 45 shape checks across 11 groups, using fully generated fixtures. Both consent
responses include the field. The daily app flow also passes six controlled faults in both
themes: cached figures are hidden, and retry retains the date and input. This is local evidence,
not a production outage or a complete phone rehearsal."

Use the [#270 evidence record](https://github.com/assi09/Patterns/pull/270) and its named
revisions. The later 11-test compatibility selection is scoped evidence, not full acceptance.
Show current CI for the actual presented revision separately; don't substitute an old green check.

**1:05–1:45 — Failure behavior to demonstrate after rehearsal.**

"When an assistant submitted a team event, the backend returned pending. I checked the
database before the supervisor approved it. There was no note. After approval, the note
appeared. In a separate test, a member declined a calendar submission and the calendar
stayed empty." [Approval fixture results](security-scenarios.md#human-approval-fixture-results-december-2).

Use [the three scripts](jad-demo-failure-script.md). Until the final rehearsal is observed,
say planned. If using a recording, show its date, revision and synthetic fixture. A screenshot
from an older version is not a live final-candidate result.

**1:45–2:25 — Why I held the roster change.**

"I tried using the team roster because the phrase filter missed ordinary rewordings. The
problem is that the very same note could be accepted today and refused after someone joins.
That change could tell a supervisor who joined. We promise to keep membership hidden, so
I asked to keep my PR in draft. My proposal is to record an event type and dates. First we
need to check that those fields cover what supervisors actually record."

If asked what would change the decision, give two acceptance conditions. A supervisor must
be able to record an agreed event such as a cancelled offsite. Submitting that same event
before and after a membership change must produce the same outcome in the app and MCP.
[Field-coverage proposal](team-note-policy-proposal.md) · [Open issue](https://github.com/assi09/Patterns/issues/246) · [Draft PR](https://github.com/assi09/Patterns/pull/271).

**2:25–3:00 — What remains before final sign-off.**

"The local load retest passed all 15 contention bursts. Recovery still missed its target:
868 milliseconds at the 95th percentile, above the 828-millisecond limit. Before sign-off
we need a frozen release and its results. A friend reported that the normal and withheld reports both behaved as expected.
The walkthrough used my classmate's MacBook. The message gives the report week but omits the run date. The doctors have given meeting feedback. Independent ratings
are pending."

Use the [measured load results](failure-matrix.md#measured-contention-and-recovery-variants),
[meeting notes](expert-feedback.md) and [independent rubric record](doctor-feedback-record.md).

## Questions to be ready for

| Question | Bounded answer |
|---|---|
| What did your new Calendar test catch? | Raising the minimum from five to six in a test process still let the existing seven-person case pass. My five-person case failed. With the real minimum restored, both showed an observed zero for synced calendars with no meetings. [Run and control](failure-matrix.md#calendar-and-explorer-follow-up-on-december-4) |
| Why did CI pass while privacy was still open? | Expected-failure markers can keep the build green. Track the actual requirement outcome and open issue, not only the process exit code |
| Why not merge the roster check? | Its response can expose hidden membership and emails do not identify every real name. It needs a policy decision; passing regressions do not accept that tradeoff |
| Does 185/185 mean every answer is acceptable? | It is the original evaluation's score on its frozen checks and local instance. The two-export review shows why broader conclusion/evidence requirements need separate assessment |
| Did the trace review recompute the research data? | No. It compared the sanitized question, tool payload and answer; the original exporter attributes its expected values to recomputation |
| Have we shown a real false-positive rate or medical usefulness? | No. Unlabelled ordinary weeks and planted changes do not establish a real-world false-positive rate, and engineering tests do not establish medical usefulness |
| Did someone else reproduce the README? | The [peer record](peer-report-rerun.md#independent-result) includes both report fixtures, restart and MCP. Jad sent the guide and received the results from his classmate's MacBook. The write-up omits the run date and gives no breakdown of human and tool actions. |
| Did the load profile pass? | The local contention retest passed. Recovery missed its target. Final-candidate measurements are pending. |

## Presenter preparation record

Rehearsal date, actual duration, final slide revision, selected candidate, demonstration evidence
and reviewers: **not recorded**. Leave doctors' feedback and final acceptance fields unfilled
until those activities occur. Check every numeric claim against its source before presenting.
