import type {
  Evidence,
  ISODate,
  ReportSection,
  SupervisedTeam,
  TeamAlert,
  TeamLevel,
  TeamReport,
} from '@/api/types';
import { formatWithUnit, metricLabel } from '@/lib/format';

/** A signed change in the metric's units: "-1 h 4 min", "+12 min" for bedtime, "-1,148 steps". */
export function signedChange(metric: string, value: number): string {
  const sign = value > 0 ? '+' : value < 0 ? '−' : '±';
  const size = Math.abs(value);
  if (metric === 'bedtime_hour') return `${sign}${Math.round(size * 60)} min`;
  if (metric === 'steps') return `${sign}${Math.round(size).toLocaleString('en-US')} steps`;
  return `${sign}${formatWithUnit(metric, size)}`;
}

/** A short signed change for a small label: "+31 min", "−1.3k steps". */
export function shortChange(metric: string, value: number): string {
  if (metric === 'steps' && Math.abs(value) >= 1000) {
    const sign = value > 0 ? '+' : '−';
    return `${sign}${(Math.abs(value) / 1000).toFixed(1)}k steps`;
  }
  return signedChange(metric, value);
}

/** Which way most of a figure's people moved; never how many went each way (backend most_moved). */
export type MostMoved = 'up' | 'down' | null;

/**
 * "most of the 5 people lower" ("later" or "earlier" for bedtime), or "5 people, no clear
 * majority either way": the backend's `majority`, word for word. A count of who went which way is
 * never shown, since at the 5-person floor "5 lower" tells anyone who knows a member was counted
 * which way that member moved.
 */
export function majorityText(moved: MostMoved | undefined, members: number, metric?: string) {
  if (!moved) return `${members} people, no clear majority either way`;
  const [up, down] = metric === 'bedtime_hour' ? ['later', 'earlier'] : ['higher', 'lower'];
  return `most of the ${members} people ${moved === 'up' ? up : down}`;
}

/** "Most lower", "Most later" for bedtime, or "No clear majority": a figure's short label. */
export function movedLabel(moved: MostMoved | undefined, metric?: string): string {
  if (!moved) return 'No clear majority';
  const [up, down] = metric === 'bedtime_hour' ? ['later', 'earlier'] : ['higher', 'lower'];
  return `Most ${moved === 'up' ? up : down}`;
}

function mostMoved(value: unknown): MostMoved {
  return value === 'up' || value === 'down' ? value : null;
}

/** One metric of a team report, as its figure draws it: which way most of the people went. */
export interface ChangeRow {
  metric: string;
  label: string;
  status: 'changed' | 'steady' | 'not_enough_data';
  text: string; // the report's sentence, for screen readers
  members: number;
  moved: MostMoved;
  median: number | null;
  usual: number | null; // the team's usual level, stored units (backend analysis.team._levels)
  thisWeek: number | null; // and this week's
  minimum?: number; // with too little data: how many people were needed
  evidenceId?: string; // the record behind it, opened from the report
}

const ORDER = { changed: 0, steady: 1, not_enough_data: 2 };

/** The report's metrics with the figures their evidence holds: changes first, then steady ones. */
export function changeRows(report: TeamReport): ChangeRow[] {
  return report.sections
    .map((section) =>
      changeRow(section, report.evidence[section.evidenceId], report.minimumMembers),
    )
    .sort((a, b) => ORDER[a.status] - ORDER[b.status]);
}

function changeRow(section: ReportSection, evidence: Evidence | undefined, minimum: number) {
  const stats = evidence?.stats ?? {};
  const number = (key: string) => (typeof stats[key] === 'number' ? (stats[key] as number) : 0);
  const status = evidence?.sufficient === false ? 'not_enough_data' : (section.status ?? 'steady');
  return {
    metric: section.metric,
    label: section.label ?? metricLabel(section.metric),
    status,
    text: section.text,
    members: number('members'),
    moved: mostMoved(stats.most_moved),
    median: typeof stats.median_change === 'number' ? stats.median_change : null,
    usual: typeof stats.median_usual === 'number' ? stats.median_usual : null,
    thisWeek: typeof stats.median_week === 'number' ? stats.median_week : null,
    ...(status === 'not_enough_data' && { minimum }),
    evidenceId: section.evidenceId,
  } satisfies ChangeRow;
}

export const WEEKDAYS = [
  'monday',
  'tuesday',
  'wednesday',
  'thursday',
  'friday',
  'saturday',
  'sunday',
] as const;

export interface WeekdayBar {
  day: (typeof WEEKDAYS)[number];
  short: string; // "Mon"
  value: number; // the median deviation from each person's own usual
  size: number; // |value| as a share of the largest, 0 to 1
  highest: boolean;
  lowest: boolean;
}

/** The seven weekday bars of a weekday pattern, or null when its evidence has too few people. */
export function weekdayBars(evidence: Evidence | undefined): WeekdayBar[] | null {
  const medians = evidence?.stats.median_deviation_by_weekday as Record<string, number> | undefined;
  if (!evidence?.sufficient || !medians || WEEKDAYS.some((d) => typeof medians[d] !== 'number')) {
    return null;
  }
  const values = WEEKDAYS.map((day) => medians[day]);
  const largest = Math.max(...values.map(Math.abs)) || 1;
  const high = Math.max(...values);
  const low = Math.min(...values);
  return WEEKDAYS.map((day, i) => ({
    day,
    short: day.slice(0, 1).toUpperCase() + day.slice(1, 3),
    value: values[i],
    size: Math.abs(values[i]) / largest,
    highest: values[i] === high && high > 0,
    lowest: values[i] === low && low < 0,
  }));
}

export const LEVEL_METRICS: [string, string][] = [
  ['recovery_score', 'Recovery'],
  ['sleep_minutes', 'Sleep'],
  ['strain', 'Strain'],
  ['stress_score', 'Stress signs'], // a narrow column; physical signs, not how anyone feels
];

/** How a shared level reads in the table: an arrow and a word, never color alone. */
export function levelMark(level: TeamLevel | null | undefined): { icon: string; word: string } {
  if (level === 'above') return { icon: 'arrow-up', word: 'Above' };
  if (level === 'below') return { icon: 'arrow-down', word: 'Below' };
  if (level === 'usual') return { icon: 'remove', word: 'Usual' };
  return { icon: 'ellipsis-horizontal', word: 'Too few days' };
}

// The dashboard's reading of the team: where things stand at a glance.

export type TeamArea = 'sleep' | 'activity' | 'recovery' | 'load' | 'stress';
export type AreaState = 'steady' | 'concern' | 'change' | 'improvement';

export const TEAM_AREAS: { key: TeamArea; label: string; metrics: string[] }[] = [
  { key: 'sleep', label: 'Sleep', metrics: ['sleep_minutes', 'bedtime_hour'] },
  { key: 'activity', label: 'Activity', metrics: ['steps', 'active_zone_minutes'] },
  {
    key: 'recovery',
    label: 'Recovery',
    metrics: ['resting_hr', 'hrv_ms', 'respiratory_rate', 'recovery_score'],
  },
  { key: 'load', label: 'Load', metrics: ['strain'] },
  { key: 'stress', label: 'Physical stress signs', metrics: ['stress_score'] },
];

const WEIGHT: Record<AreaState, number> = { concern: 3, change: 2, improvement: 1, steady: 0 };

export interface AreaReading {
  key: TeamArea;
  label: string;
  state: AreaState;
  detail: string; // "Time asleep · ongoing", "Steps · this week", or "No team-wide change"
}

/**
 * Each area's state: an open alert first (the daily check is the newest word), then the latest
 * report's findings, else steady. The weightiest wins: a concern over a change over good news.
 */
export function areaReadings(alerts: TeamAlert[] = [], report?: TeamReport): AreaReading[] {
  return TEAM_AREAS.map(({ key, label, metrics }) => {
    const candidates: { state: AreaState; detail: string }[] = [];
    for (const alert of alerts) {
      if (!alert.resolvedAt && metrics.includes(alert.metric)) {
        candidates.push({ state: alert.kind, detail: `${alert.label} · ongoing` });
      }
    }
    for (const found of report?.priorities ?? []) {
      if (metrics.includes(found.metric)) {
        const when = found.status === 'lasting' ? 'lasting' : 'this week';
        candidates.push({ state: found.kind, detail: `${found.label} · ${when}` });
      }
    }
    const top = candidates.sort((a, b) => WEIGHT[b.state] - WEIGHT[a.state])[0];
    return top
      ? { key, label, state: top.state, detail: top.detail }
      : { key, label, state: 'steady', detail: 'No team-wide change' };
  });
}

export interface TeamStatus {
  level: 'attention' | 'watch' | 'good' | 'steady' | 'unknown';
  title: string;
  line: string;
}

/** The one line at the top: what most needs the supervisor, in the words the check wrote. */
export function teamStatus(alerts: TeamAlert[] = [], report?: TeamReport): TeamStatus {
  const open = alerts.filter((a) => !a.resolvedAt);
  const found = report?.priorities ?? [];
  const first = (kind: AreaState) =>
    open.find((a) => a.kind === kind)?.text ?? found.find((f) => f.kind === kind)?.text;
  const concern = first('concern');
  if (concern) return { level: 'attention', title: 'Needs attention', line: concern };
  const change = first('change');
  if (change) return { level: 'watch', title: 'Worth watching', line: change };
  const good = first('improvement');
  if (good) return { level: 'good', title: 'Good news', line: good };
  if (!report && !alerts.length) {
    return {
      level: 'unknown',
      title: 'Not enough yet',
      line: 'The first reading comes with the first weekly report.',
    };
  }
  // A withheld week says nothing about the team, so it must not read as "Steady".
  if (report?.status === 'withheld' && !open.length) {
    return {
      level: 'unknown',
      title: 'Not enough yet',
      line: `Team figures need at least ${report.minimumMembers} people with data; last week ${report.membersIncluded} had some.`,
    };
  }
  return {
    level: 'steady',
    title: 'Steady',
    line: 'No team-wide change worth acting on.',
  };
}

export interface BriefingItem {
  key: string;
  kind: AreaState;
  label: string;
  text: string;
  when: string; // "ongoing", "lasting", "this week"
}

/**
 * The week's briefing, as numbered items: open alerts first (the daily check is the newest word),
 * concerns before changes before good news, then the report's priorities on other metrics.
 */
export function briefingItems(
  alerts: TeamAlert[] = [],
  report?: TeamReport,
  most = 5,
): BriefingItem[] {
  const order: Record<AreaState, number> = { concern: 0, change: 1, improvement: 2, steady: 3 };
  const open = alerts
    .filter((a) => !a.resolvedAt)
    .sort((a, b) => order[a.kind] - order[b.kind])
    .map((a) => ({ key: a.id, kind: a.kind, label: a.label, text: a.text, when: 'ongoing' }));
  const seen = new Set(alerts.filter((a) => !a.resolvedAt).map((a) => a.metric));
  const found = (report?.status === 'ready' ? report.priorities : [])
    .filter((f) => !seen.has(f.metric))
    .map((f) => ({
      key: `${f.metric}-${f.status}`,
      kind: f.kind,
      label: f.label,
      text: f.text,
      when: f.status === 'lasting' ? 'lasting' : 'this week',
    }));
  return [...open, ...found].slice(0, most);
}

export interface TeamWeekFigures {
  median_change: number;
  members: number;
  most_moved: MostMoved;
}

/** The latest week's figures: a scan keeps them per week, a single change holds them itself. */
export function latestTeamWeek(evidence: Evidence | undefined): TeamWeekFigures | null {
  const stats = evidence?.stats;
  const weeks = stats?.weeks;
  if (Array.isArray(weeks) && weeks.length) return weeks[weeks.length - 1] as TeamWeekFigures;
  return typeof stats?.median_change === 'number' ? (stats as unknown as TeamWeekFigures) : null;
}

/** The Monday of the last full week (Monday to Sunday), as the backend's reports use, local. */
export function lastFullWeekStart(today: Date = new Date()): ISODate {
  const monday = new Date(today);
  monday.setDate(monday.getDate() - ((monday.getDay() + 6) % 7) - 7);
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${monday.getFullYear()}-${pad(monday.getMonth() + 1)}-${pad(monday.getDate())}`;
}

/**
 * Whether the team is still building the history a change needs, judged by the current weekly
 * report only (the last full week's): none yet, a withheld one, one for an older week, or one
 * where no metric had enough members with 14 earlier days. Older reports and alerts say nothing
 * about who is in the team now: five new members can have readings today. While it is, the
 * briefing card keeps showing the team's observed readings next to anything else.
 */
export function buildingHistory(report?: TeamReport, today: Date = new Date()): boolean {
  if (!report || report.status !== 'ready') return true;
  if (report.week.start < lastFullWeekStart(today)) return true;
  return report.sections.every((s) => report.evidence[s.evidenceId]?.sufficient === false);
}

export interface BriefingContent {
  main: 'briefing' | 'items' | 'line' | null; // what leads the card
  observed: string[]; // the team's readings, shown under it
  title: string;
}

/** What the briefing card shows: the briefing, its items or its status line, and the readings
 * alongside while the team builds history; "First readings" when they are all there is. */
export function briefingContent(
  status: TeamStatus,
  hasBriefing: boolean,
  itemCount: number,
  observed: string[] = [],
): BriefingContent {
  const main = hasBriefing ? 'briefing' : itemCount > 0 ? 'items' : null;
  if (main) return { main, observed, title: status.title };
  if (observed.length && status.level === 'unknown') {
    return { main: null, observed, title: 'First readings' };
  }
  return { main: 'line', observed, title: status.title };
}

/** Who holds the HR role now, and who is invited to take it over. */
export function hrDetail(team: Pick<SupervisedTeam, 'hrEmail' | 'hrInvited'>): string {
  if (team.hrInvited) {
    return team.hrEmail
      ? `${team.hrInvited} is invited to take over; ${team.hrEmail} stays until they sign up (the link lasts 7 days)`
      : `${team.hrInvited} is invited; waiting for them to sign up (the link lasts 7 days)`;
  }
  // checkin-v4: the supervisor is never a recipient (docs/escalation.md).
  return 'Check-in alerts go to HR only, for people who turned them on; you are never told of one';
}

/**
 * "usual 7 h 12 min": what a tile's change is measured from, the team's median of each person's
 * own 28-day average. This week's median level is left to the evidence page, which explains why
 * it need not equal the usual plus the median change. Nothing for a report made before levels.
 */
export function usualNote(row: Pick<ChangeRow, 'metric' | 'usual'>): string | undefined {
  return row.usual === null ? undefined : `usual ${formatWithUnit(row.metric, row.usual)}`;
}
