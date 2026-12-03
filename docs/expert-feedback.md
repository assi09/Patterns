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
| Review status | Alert thresholds and score sent for review, as reported by Karim on 2026-12-02; **written reply received 2026-12-03** (below) |
| Engineering response | [Alert thresholds for review](alert-thresholds-for-review.md); `checkin-v4` (below); the experimental score in [draft #300](https://github.com/assi09/Patterns/pull/300) |
| Still open | No agreed pilot protocol, deployment approval or outcome evidence; her reply reviews thresholds, weights and routing, it does not rate cases |

An expression of interest is not an agreed pilot, participant consent or a measured user-value
result. Her questions do not establish that the proposed composite is appropriate. The current
fixed five-slot briefing lists metrics; it does not combine them into the proposed weekly score.

## Recording subsequent answers

| Date | Reviewer | Question or case | Answer and provenance | Team decision | Implementation and retest |
|---|---|---|---|---|---|
| 2026-12-03 | Dr. Romani | Weekly check-in rule | Written reply to Karim, quoted below | Her numbers measured from the person's own 28-day median: sleep −60 min, HRV −20%, resting heart rate +7 bpm; 2 of 3 signals abnormal on the same day, on at least 4 of 7 days (the day logic chosen by the team after testing both readings) | `checkin-v4`; compared with v3 and 67 other formulations on real people ([evaluation](evaluation.md#checkin-v4-dr-romanis-thresholds-2026-12-03)) |
| 2026-12-03 | Dr. Romani | Who receives an individual alert | "biometric alerts go exclusively to the employee and HR"; supervisors see "only anonymized, aggregated team-level trends … never individual flags" | Supervisor removed from every check-in path (app, email, MCP); HR only, after the person's hour | `checkin-v4`; tests in `backend/tests/test_checkin.py`, `test_supervisor_tools.py` |
| 2026-12-03 | Dr. Romani | Sick-style alert (one night, 3 of 4 signals) | 2 nights in a row; RHR +8 ok; HRV personalised (about 2 SD or about 25% below); skin temperature +0.7 °C; breathing +3 ok | Employee and HR, with consent (team decision 2026-12-03) | Evaluated under a frozen plan (#330): about 8 times the detection of the proposal she reviewed at the same firing; the 1-in-1,000 target cannot be decided on 51 people. Built as `two-nights-v1`, in the check-in pipeline |
| 2026-12-03 | Dr. Romani | Weekly label weights (HRV 30%, RHR 25%, sleep 25%, breathing 10%, steps 10%) | "all reasonable" | Weights kept; why the real-data band missed its target investigated in #301: real weeks drift (mostly resting heart rate), not the weights; a wider band is Karim's decision | [#300](https://github.com/assi09/Patterns/pull/300), [#301](https://github.com/assi09/Patterns/pull/301) |

### Her reply, 2026-12-03

Transcribed from her written answers to the three questions Karim sent (her additions in the
original were in red, after each question). Recorded as written; spelling kept.

> 1. Weekly check-in (supervisor and HR, with consent): at least 2 of 3 signals off on at least
>    4 of 7 days: sleep −45 min, HRV −8 ms, resting heart rate +5 bpm. The person can stop it
>    within 1 hour.
>    *Suggested amendments: Sleep (−60 min, or 1 SD below. Night-to-night sleep often varies by
>    45–60 min anyway) HRV: Replace fixed milliseconds with -15-20 %from baseline OR -1 SD of
>    their 28-day rolling, if the employee is 55 y.o, -8 is a massive crash HR: Replace Increase
>    to +6 or 7 rule is fine 2-3 sig*
> 2. Sick-style alert (supervisor and HR, extreme only): on one night, at least 3 of 4 signals far
>    off: resting heart rate +8 bpm, HRV −15 ms, breathing +3/min, skin temperature +1.0 °C. These
>    are starting guesses. Is one night enough, or would you want two in a row? Extreme enough?
>    What would you change?
>    *2 nights in a row(Prodromal shifts typically spike 24–48 hours before symptoms); RHR ok;
>    HRV: Personalize it (about 2 SD or about 25% below); Temp too high for a skin sensor, use
>    +0.7 °C; breathing is ok 3,*
> 3. Weekly label (worse / steady / better, never an alert): these are the weights of importance
>    of our five agreed important metrics: HRV 30%, resting heart rate 25%, sleep 25%, breathing
>    10%, steps 10%. Example: HRV about 1.5 and resting heart rate about 1 typical day-to-day
>    swing worse, sleep slightly worse, so the label is "worse". Reasonable?
>    *all reasonable*
>
> As discussed, I recommend that biometric alerts go exclusively to the employee and HR and
> supervisors should only see anonymized, aggregated team-level trends to identify systemic
> workload issues so never individual flags.

**One thing her reading and our rule did not share.** The question described v3's floors as
drops ("sleep −45 min"), but v3 measured them past the edge of the person's usual range
(25th/75th percentile) by the larger of half its width and the floor, a stricter bar than −45 from
the median. Her numbers are drops from the person's baseline, so v4 measures them from the
median. Her medical content (prodromal shifts, age and HRV) is her statement, not something this
project verified.

When she replies, record the exact answer and date before adding the team's interpretation or
changing thresholds or weights. Keep original answers separate from later revisions. Add a verbatim demo
quote only when its exact words and permitted attribution are recorded. No email was sent and
no meeting was conducted by preparing this document. The separate
[rubric-design feedback record](doctor-feedback-record.md) remains unfilled.
