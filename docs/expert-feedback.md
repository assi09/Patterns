# Feedback from the meetings and review follow-up

Recorded 2026-12-02. These are team-reported meeting notes, not transcripts, independent
ratings or evidence that the product improves outcomes. No direct quotation is asserted.
The December 2 improvement handoff supplied by Karim is the source for the Romani meeting;
the Sakr advice is also recorded in [D9](decisions-2026-12-01.md#d9-what-we-say-and-to-whom).

## Employee Health, 2026-12-01

| Field | Record |
|---|---|
| Participant and role | Dr. Sakr, Employee Health, as identified by the team |
| Location | Not recorded |
| What was shown | Exact materials and revision not recorded |
| Advice reported | Choose metrics supported by studies; use a consistent set rather than arbitrary highlights; give HRV and resting heart rate more importance than steps |
| Concern reported | The check-in alert presents a privacy risk |
| Engineering response | [Fixed five-metric briefing](fixed-five-brief.md), including old reports' current presentation (#297, `a086ccf`); the five-metric choice and implementation are the team's, not an expert selection |
| Still open | Metric choice, the alert's disclosure tradeoff and thresholds need their own review; no expert rating or approval is recorded |

## Maya Romani, 2026-12-02

| Field | Record |
|---|---|
| Participant and role | Dr. Maya Romani, Associate Professor of Family Medicine, founding director of AUB's Health and Wellness Center, and director of its Healthcare Professionals Development Center |
| Role source | [AUB faculty profile](https://www.aub.edu/Pages/profile.aspx?memberid=mr39), checked 2026-12-02; it confirms the role, not this meeting or feedback |
| Location | Her clinic in Sawwaf, as reported by Karim |
| What was shown | Exact materials, app revision and demonstration steps not recorded |
| Feedback reported by Karim | She had looked for a system of this kind for AUB, liked the problem, use case and scope, and offered support for a possible future AUB pilot |
| Questions reported | What thresholds the alerts use and what they should focus on; how the five metrics become one score |
| Review status | Alert thresholds and score sent for review, as reported by Karim on 2026-12-02; no reply recorded |
| Engineering response in preparation | [Alert thresholds for review](alert-thresholds-for-review.md); experimental score held in [draft #300](https://github.com/assi09/Patterns/pull/300) until her answer |
| Still open | No threshold recommendation, score rating, agreed pilot protocol, deployment approval or outcome evidence has been supplied |

An expression of interest is not an agreed pilot, participant consent or a measured user-value
result. Her questions do not establish that the proposed composite is appropriate. The current
fixed five-slot briefing lists metrics; it does not combine them into the proposed weekly score.

## Recording subsequent answers

| Date | Reviewer | Question or case | Answer and provenance | Team decision | Implementation and retest |
|---|---|---|---|---|---|
| Awaited | Dr. Romani | Alert thresholds and five-metric score | Sent for review; no reply recorded | Pending her answer | None |

When she replies, record the exact answer and date before adding the team's interpretation or
changing thresholds or weights. Keep original answers separate from later revisions. Add a verbatim demo
quote only when its exact words and permitted attribution are recorded. No email was sent and
no meeting was conducted by preparing this document. The separate
[rubric-design feedback record](doctor-feedback-record.md) remains unfilled.
