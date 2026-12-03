# Check-in alert: current rule for expert review

Prepared 2026-12-02 against application revision `a086ccf`. This records existing behavior,
not new thresholds or an expert recommendation. Thresholds and score were sent for review,
as reported by Karim on 2026-12-02. **Dr. Romani answered in writing on 2026-12-03**; her words
are quoted in [expert-feedback.md](expert-feedback.md), and the column below summarises them.
The rows describe `checkin-v3` as it was reviewed; `checkin-v4` (2026-12-03, not deployed)
implements her answers ([escalation.md](escalation.md#4-what-counts-as-extreme)). The values
specified for that email are recorded separately from implemented settings below.

## What the implemented rule does

Source: [checkin.py](../backend/app/teams/checkin.py), `detect`, `_worn`, `agreed`, and the
delivery functions. Rule and consent are both `checkin-v3`.

| Setting | Implemented behavior | Code reference | Reviewer's answer/date |
|---|---|---|---|
| Comparison | Last available 7-day window against the immediately preceding 28 days | `WINDOW_DAYS`, `BASELINE_DAYS`, `detect` | Kept: 28-day baseline, 2026-12-03 |
| Signals | Less time asleep, lower HRV, higher resting heart rate; a personal comparison, not population cutoffs | `SIGNALS` | Kept: sleep, HRV, resting heart rate, 2026-12-03 |
| Usual range | Baseline 25th to 75th percentiles, computed separately for each signal | `detect` | Her thresholds are from baseline; v4 measures from the person's median, 2026-12-03 |
| Far outside | Beyond the worse edge by `max(0.5 × range width, signal floor)`; equality counts | `FAR`, `detect` | Sleep −60 min or 1 SD; HRV −15 to −20% or −1 SD; resting heart rate +6 or +7, 2026-12-03 |
| Signal floors | Sleep 45 min, HRV 8 ms, resting heart rate 5 bpm; floors apply to the gap beyond the range edge | `SIGNALS` | Replaced by the row above ("if the employee is 55 y.o, -8 is a massive crash"), 2026-12-03 |
| Persistence | At least 2 signals, each qualifying on at least 4 worn days in that window; they need not qualify on the same dates | `MIN_SIGNALS`, `DAYS_FAR`, `detect` | "2 of 3 signals" kept; v4 counts them on the same day (team's reading after testing both), 2026-12-03 |
| Coverage | At least 5 of 7 days with recorded wear of at least 600 min, plus 14 nonmissing baseline values per qualifying signal | `MIN_WORN`, `MIN_BASELINE`, `_worn` | Not addressed in her reply |
| Freshness | Latest data ends today or yesterday | `FRESH_DAYS`, `detect` | Not addressed in her reply |
| Repeat interval | No new alert within 28 days | `COOLDOWN`, `_recent_alert`, `_raise` | Not addressed in her reply |
| Authority | Member must opt in to the current rule; first told privately with one hour to send or stop | `CONSENT_VERSION`, `WAIT` | Not addressed in her reply |
| Recipients | Current supervisor and HR contact see the member's email address, without values or reasons; email/inbox notices are generic | `received` returns `person.email`; `RECIPIENT_BODY`, `send_due`, `send_now` | "biometric alerts go exclusively to the employee and HR"; supervisors only aggregated team-level trends, 2026-12-03 |

The signal floors, window lengths and persistence rule are engineering choices, not established
medical thresholds. The rule describes unusual readings and requests a check-in; it does not
identify a condition or establish that a check-in is needed in every triggered case.

## Values specified for the review email

The sustained check-in rule's floors are **45 min sleep, 8 ms HRV and 5 bpm resting heart
rate**, as above. Karim also supplied these four one-night thresholds for the email:

| Signal | Email-review value | Current `unusual-night-v2` floor | Review status |
|---|---:|---:|---|
| Resting heart rate | +8 bpm | +3 bpm | Pending Dr. Romani's answer |
| HRV | −15 ms | −8 ms | Pending Dr. Romani's answer |
| Breathing rate | +3/min | +1/min | Pending Dr. Romani's answer |
| Skin temperature variation | +1.0 °C | +0.5 °C | Pending Dr. Romani's answer |

The email values are review proposals, not settings already implemented. The current one-night
rule uses these floors beyond the relevant edge of the personal usual range, with half its
width when larger; at least three of four signals must qualify. Source:
[unusual_night.py](../backend/app/teams/unusual_night.py), `SIGNALS`, `FAR`, `MIN_SIGNALS`.
The reference point and persistence for the proposed email values need her explicit answer;
do not silently substitute them into the existing rule.

**Proposed supervisor/HR escalation from this one-night pattern: pending her answer; not
implemented.** The existing one-night message goes to the member only. This proposal is separate
from the implemented, consent-based sustained `checkin-v3` rule. No automatic identification
of illness or employer notification from the one-night message is authorized by this document.

## Evidence and reasons already recorded

See [the rule history](escalation.md#4-what-counts-as-extreme) and
[evaluation](evaluation.md#candidate-rules-2026-11-26). The frozen candidate comparison
(`9aee224`, `PYTHONPATH=backend:eval python eval/checkin_variants.py`) found the selected v2
candidate in 79/111 held-out planted weeks versus 41/111 for v1, and 0/150 ordinary weeks.
These are historical denominators; a current-rule rerun uses different eligibility counts.

V2 reduced the margin and required days, and removed recovery as an independent signal because
it partly reuses sleep. V3 removed the unsupported stress score. The research datasets lack
that score, so the recorded v3 equivalence check does not measure the effect of removing it
from live users who have it. Counts, revisions, commands and limits are retained in
[the v3 evaluation](evaluation.md#checkin-v3-without-the-stress-score-2026-12-01).

Ordinary research weeks have no labels saying whether a check-in was warranted. Their firing
rate is not a real-world false-alarm rate. Wear-time assumptions in those datasets also differ
from recorded live wear. The [one-night message](escalation.md#8-the-one-night-message-is-a-different-thing)
is a separate member-only rule and never authorizes an employer alert.

## Questions prepared for review

The thresholds and score topics were sent for review, as reported above. The questions below
are prepared follow-ups, not a transcript of that email or answers. The meeting topics are
attributed in [the meeting record](expert-feedback.md).

1. Are these signals and the persistence requirement useful for a non-medical check-in?
2. What would justify changing each window, floor or required-day count, and what evidence
   would distinguish a better rule from a more sensitive but noisier one?
3. Which cases should remain private or require additional member confirmation? Is the
   disclosure of identity to both current roles acceptable under the proposed pilot workflow?
4. What action should recipients take, and how should a future pilot measure usefulness and
   unwanted disclosure without interpreting a trigger as a medical conclusion?

## Change record

No threshold changes are made by this packet. Record dated answers before deciding. Any
implemented rule change needs a new rule/consent version, tests of consent transitions and both
delivery paths, and revision-pinned before/after evaluation. Preserve failures and do not tune
on held-out people while continuing to call them held out.
