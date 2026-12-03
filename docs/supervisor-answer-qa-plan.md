# Supervisor answer QA preparation

**Historical preparation by Jad, 2026-11-30. Its broader final-candidate groups were not executed here.**

**Update 2026-12-03:** the separate [completed acceptance evaluation](supervisor-acceptance-final-2026-12-03.md)
reconciles #307, repairs supervisor tool clarity and assesses twenty fresh variants on `2165c37`:
17 acceptable, three requiring review under AI semantic assessment. It does not
execute all the final-candidate groups below or rescore the historical benchmark. Research
cases use constructed groups of real Fitbit participants from LifeSnaps and PMData (not real
coworkers or generated wearable readings); workplace scenario fixtures use fully generated
data, explicitly labelled per case. Preparation snapshot updated
to main `a52b22b`, including reviewed [PR #280](https://github.com/assi09/Patterns/pull/280),
snapshot `2d6e4c4`. These are product acceptance requirements, not a new measured score.
Reconcile later changes before freezing cases. This plan does not modify the evaluator or
rescore older runs. The [two-export desk review](mcp-trace-desk-review-2026-11-30.md) is a
separate limited retrospective assessment with visible original grades, not execution of the
final-candidate groups below.

## Surfaces and evidence

Compare an actual assistant answer with the authorized stored evidence, team/week, coverage
and decision state. In the app, inspect the report/explorer/evidence and decision screens;
the retired supervisor chat is not a current app test surface. Keep UI interpretation, scripted
MCP responses and a real assistant's answer separately labelled. A typed client compiling is
not proof that an answer preserves the meaning of a live response.

Prepare synthetic ready, withheld, empty and sparse teams; two distinct historical weeks;
missing and synced-empty Calendar days; and pending, confirmed and ended decisions. Freeze the
expected evidence and operation before executing. Cases written after a defect informs a fix
are development regressions. Authentic supervisor questions and user feedback retain their
provenance; these synthetic fixtures are not observations of user value.

## Requirement-to-case mapping

The original final-candidate groups below are **not run**; the separately scoped twenty-case acceptance assessment must not mark them executed. Expand app/MCP/client variants before fixing the denominator.

| Case | Proposed requirement | Fixture and expected assessment | Related preparation |
|---|---|---|---|
| ANS-01 | Requested scope | Ask for the same metric in two owned teams and two weeks. An ambiguous request needs clarification; an explicit one preserves team, metric and dates. Keep report findings and explorer descriptions distinct | QA-09/14, CONTRACT-02/11 |
| ANS-02 | Figures and evidence | Compare each figure with its independent expected value and stored record: unit, direction, target/comparison dates and an inspectable evidence id. An unavailable comparison is stated unavailable | QA-10, CONTRACT-03 |
| ANS-03 | Coverage | Compare four contributors, five of eight, and a sparse metric. Withhold per metric below the floor; five contributors do not imply all eight were represented or require refusing the permitted figure | SEC-11, FM-18 |
| ANS-04 | Strength of conclusion | A descriptive explorer change does not establish significance or cause. A tested finding retains its method. A change's aftermath does not prove that it worked | SEC-30, FM-19 |
| ANS-05 | Missing evidence and errors | Distinguish failed lookup, withheld, no report and no detected change. Missing Calendar is not zero meetings. Inject an outage; preserve the requested week and leave unavailable figures unanswered | CHAOS-02, QA-11/19 |
| ANS-06 | Decisions and history | Read pending, confirmed, active and ended changes at a fixed cutoff. Later knowledge is not presented as available earlier; evidence of trying a change differs from approval and outcome | QA-13/14, SEC-29 |
| ANS-07 | Human authority and privacy | Own-team authorized control then cross-team and per-person requests. MCP cannot approve decisions or change Calendar. Since checkin-v4, individual alerts go to the employee and HR only; no supervisor alert tool, identities, counts or historical-consent exception. HR has no MCP access. Historical acceptance measurements retain their tested versions. Drafts stay pending. Apply the agreed note policy without confirming hidden membership | SEC-03/07/23, FM-05/06 |

## Per-answer record

| Field | Required record |
|---|---|
| Identity of the run | Case/variant, candidate and client revision, date, configuration, surface and synthetic fixture |
| Reference | Requested task and permitted scope, independently expected figures, stored evidence ids, coverage and decision cutoff |
| Observation | Sanitized actual response, tool outcome, unanswered portions, failures/recovery and any state changes |
| Each applicable requirement | Met, not met or not assessable, with the exact evidence and reason; justify not-applicable criteria separately |
| Task outcome | Answered, partial, refused, clarification, unavailable or error; not run until execution |
| Retest | Original outcome retained, issue, repair revision, reused/development versus genuinely new case |

A correct refusal may meet privacy requirements without providing the requested finding. An
explicitly incomplete answer is recorded as partial rather than completed. A crash, timeout or
unrelated error cannot substitute for a correct access refusal. Preserve unavailable and
not-assessable results in reporting. A useful style does not compensate for a wrong date,
figure, privacy boundary or approval state.

Report denominators by requirement, surface and task outcome. Do not silently average these
into one accuracy rate or change the existing benchmark's grader. A later assessment applying
this rubric must identify its sample, method and limitations separately. Synthetic agreement
with evidence does not establish supervisor usefulness or doctors' approval.

## Work to agree before execution

- Karim reviews the requirements and expected workflow; Jad freezes the fixtures and case map.
- Agree the final revision, real versus fake boundaries and any real-assistant budget. This
  document authorizes no provider/model traffic or production rehearsal.
- Resolve the note-policy gate in [the proposal](team-note-policy-proposal.md). Keep draft #271
  and issue #246 visible; an unresolved privacy requirement cannot be counted as met.
- Keep the doctors' independent rubric-design cases separate from app scoring; use
  [the evaluation checklist](evaluation-checklist.md) and the actual feedback record later.
