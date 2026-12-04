import type { TeamFindingEvidence, TeamFindingView, TeamReport, Window } from '@/api/types';
import { shortDate } from '@/lib/format';
import { movedLabel } from '@/lib/team';

/** A date range as the screen says it: "Sep 28 to Oct 25", with the year when it is not this one. */
export function datesText(window?: Window | null, today: Date = new Date()): string {
  if (!window) return 'dates not recorded';
  const year = window.end.slice(0, 4);
  const suffix = Number(year) === today.getFullYear() ? '' : `, ${year}`;
  return `${shortDate(window.start)} to ${shortDate(window.end)}${suffix}`;
}

/** Where a team record opens: always through its own report's week. */
export function teamEvidenceHref(teamId: string, week: string, evidenceId: string) {
  return { pathname: '/team-evidence' as const, params: { team: teamId, week, id: evidenceId } };
}

/** "Time asleep lower: -46 min" — the finding's figure, in its unit. */
export function findingSentence(finding: TeamFindingView): string {
  const way = finding.direction ? ` ${finding.direction}` : '';
  return `${finding.metricLabel}${way}: median change ${finding.change.text}`;
}

/** Its own comparison and coverage: against which dates, for how long, from how many people. */
export function findingMeta(finding: TeamFindingView): string {
  const parts = [`against ${datesText(finding.baseline)}`];
  if (finding.weeksRunning > 1) parts.push(`${finding.weeksRunning} weeks running`);
  if (finding.contributors != null) {
    const moved = finding.mostMovedThatWay ? 'most of ' : '';
    parts.push(`${moved}${finding.contributors} people with data (team of ${finding.roster})`);
  }
  return parts.join(' · ');
}

/** The record's few figures, each with its label, as the evidence screen lists them. */
export function evidenceFigures(record: TeamFindingEvidence): { label: string; value: string }[] {
  const out: { label: string; value: string }[] = [];
  const latest = record.weeks.length ? record.weeks[record.weeks.length - 1] : undefined;
  const change = record.result?.change ?? latest?.change;
  // A change's result is a difference from its reference days, as its outcome card says.
  const named = record.outcome ? 'Median difference' : 'Median change';
  if (change) out.push({ label: named, value: change.text });
  if (change && record.usual && record.thisWeek) {
    out.push({ label: `Usual (${datesText(record.baseline)})`, value: record.usual.text });
    out.push({ label: `This week (${datesText(record.target)})`, value: record.thisWeek.text });
  }
  if (change) {
    // Which way most of them moved, never the counts (backend analysis.team.most_moved).
    const moved = record.result ? record.result.mostMoved : latest?.mostMoved;
    out.push({ label: 'Which way most moved', value: movedLabel(moved, record.metric) });
  }
  const { contributors, roster, minimum } = record.coverage;
  out.push({
    label: 'People with enough data',
    value: `${contributors ?? 0} of ${roster} (at least ${minimum} needed)`,
  });
  if (record.weeksRunning) {
    out.push({ label: 'Weeks running', value: String(record.weeksRunning) });
  }
  return out;
}

/** What was compared with what, in words. */
export function comparisonText(record: TeamFindingEvidence): string {
  const scanned = record.scanned ? ` (scanned ${datesText(record.scanned)})` : '';
  const meaning = record.baselineLabel ? ` (${record.baselineLabel})` : '';
  return `${datesText(record.target)}, compared with ${datesText(record.baseline)}${meaning}${scanned}`;
}

/** "Each figure: the week against each person's own Oct 26 to Nov 22", from the report's record. */
export function comparedWith(report: TeamReport): string | undefined {
  for (const section of report.sections) {
    const windows = report.evidence[section.evidenceId]?.windows;
    if (windows && windows.length > 1) {
      return `Each figure: ${datesText(windows[0])}, against each person\u2019s own ${datesText(windows[1])} (the 28 days before)`;
    }
  }
  return undefined;
}
