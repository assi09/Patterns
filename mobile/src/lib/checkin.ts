/**
 * When a waiting check-in alert goes out, exactly: "at 12:00 (in 43 min)", in the device's own
 * time, with the day added when it is not today. After the time: "any moment now".
 */
export function goesOut(iso: string, now: Date = new Date()): string {
  const when = new Date(iso);
  const hh = String(when.getHours()).padStart(2, '0');
  const mm = String(when.getMinutes()).padStart(2, '0');
  const sameDay = when.toDateString() === now.toDateString();
  const day = sameDay
    ? ''
    : ` on ${when.toLocaleDateString('en-GB', { weekday: 'long', day: 'numeric', month: 'short' })}`;
  const minutes = Math.ceil((when.getTime() - now.getTime()) / 60_000);
  if (minutes <= 0) return `any moment now (it was due at ${hh}:${mm}${day})`;
  return `at ${hh}:${mm}${day} (in ${minutes} min)`;
}

// checkin-v4: the person and the team's HR contact only; the supervisor is never told (Dr. Romani's
// review, 2026-12-03, docs/escalation.md).
const RECIPIENTS = "the team's HR contact";

/**
 * The line under "Check-in alerts" on the Teams screen. After a rule change only new alerts are
 * paused: one already waiting keeps the time the person was told, so the line says when it goes
 * and that it can still be stopped.
 */
export function checkinSwitchDetail(
  membership: { checkinAlerts: boolean; checkinRuleChanged: boolean },
  waitingSendAfter: string | undefined,
  now: Date = new Date(),
): string {
  if (membership.checkinAlerts) {
    return `If your data shows a sustained, extreme change, you are told first; then ${RECIPIENTS} is asked to check in. Your supervisor is never told. No values are shared`;
  }
  if (!membership.checkinRuleChanged) return 'Off: nobody is ever asked to check in with you';
  const paused =
    'New alerts paused: the rule changed. Read the new wording and turn it on again if you agree';
  if (!waitingSendAfter) return paused;
  return `${paused}. One raised before the change still goes to ${RECIPIENTS} ${goesOut(waitingSendAfter, now)} unless you stop it below`;
}

/** The row for a waiting alert: when it goes out, and that it can be stopped until then. */
export function waitingDetail(sendAfter: string, now: Date = new Date()): string {
  return `Goes to ${RECIPIENTS} ${goesOut(sendAfter, now)} unless you stop it. Open it to see why, or stop it`;
}

// The two rules that can raise a check-in alert (backend app/teams/checkin.py): the weekly one
// counts days of the last week, the two-night one the last two nights (Dr. Romani, 2026-12-03).
export const TWO_NIGHT_RULE = 'two-nights-v1';

/** "days" or "nights": what daysFar and daysWorn count for the rule that raised the alert. */
export function countedUnit(rule: string | null | undefined): 'days' | 'nights' {
  return rule === TWO_NIGHT_RULE ? 'nights' : 'days';
}

/** The footer under "What raised it", for the rule that raised the alert. */
export function evidenceFooter(rule: string | null | undefined): string {
  const usual =
    rule === TWO_NIGHT_RULE
      ? 'Your own data, each signal against your usual: your own median of the 28 nights before. It was raised because at least three signals were past their line on each of the last two nights.'
      : 'Your own data, each signal against your usual: your own median of the four weeks before. A day counted when at least two signals were past their line on that same day.';
  return `${usual} Only you see this. Patterns in your data, not medical advice.`;
}
