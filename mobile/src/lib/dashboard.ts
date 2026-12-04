// What the supervisor's Overview and Metrics tabs compute from the API, kept apart from the
// screens so it can be tested: the five fixed metrics, stepping between weeks and days, trends
// across weeks and the "what changed" grid. No figure is computed here: every number is a
// median the backend already worked out from at least five people.
import type { ISODate, TeamMetricRow, TeamMetrics, TeamReport } from '@/api/types';
import { shortDate } from '@/lib/format';
import { changeRows } from '@/lib/team';

/** The briefing's five fixed slots (backend app.teams.briefing), in its order. */
export const FIXED_FIVE: { metric: string; label: string; short: string }[] = [
  { metric: 'hrv_ms', label: 'HRV', short: 'HRV' },
  { metric: 'sleep_minutes', label: 'Time asleep', short: 'Sleep' },
  { metric: 'resting_hr', label: 'Resting heart rate', short: 'Resting HR' },
  { metric: 'steps', label: 'Steps', short: 'Steps' },
  { metric: 'respiratory_rate', label: 'Breathing rate', short: 'Breathing' },
];

/**
 * The week `step` away from `current` in `weeks` (newest first), or undefined at either end.
 * `step` -1 goes back in time (an older week), +1 forward.
 */
export function stepWeek(weeks: ISODate[], current: ISODate | undefined, step: -1 | 1) {
  const index = current ? weeks.indexOf(current) : 0;
  if (index < 0) return undefined;
  return weeks[index - step];
}

/** "Nov 16 – Nov 22" for the week that starts on `start` (a Monday). */
export function weekRange(start: ISODate): string {
  return `${shortDate(start)} – ${shortDate(addDays(start, 6))}`;
}

/** The calendar date `days` away, on the date alone so no timezone can move it. */
export function addDays(day: ISODate, days: number): ISODate {
  const date = new Date(`${day}T00:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

/** One metric's row in a week's explorer figures, if the week has it. */
export function rowOf(data: TeamMetrics | undefined, metric: string): TeamMetricRow | undefined {
  for (const category of data?.categories ?? []) {
    for (const sub of category.subgroups) {
      const row = sub.metrics.find((m) => m.metric === metric);
      if (row) return row;
    }
  }
  return undefined;
}

export interface TrendPoint {
  week: ISODate;
  value: number | null; // the median change; null when withheld or without data
  text?: string; // the change as the supervisor reads it, e.g. "-46 min"
}

/**
 * One metric's median change across weeks, oldest first, for a sparkline or bars. `weeks` and
 * `data` are newest first and in step (data[i] is weeks[i], possibly still loading).
 */
export function trend(
  weeks: ISODate[],
  data: (TeamMetrics | undefined)[],
  metric: string,
): TrendPoint[] {
  return weeks
    .map((week, i) => {
      const row = data[i]?.state === 'ready' ? rowOf(data[i], metric) : undefined;
      const figure = row?.state === 'figure' ? row.change : null;
      return { week, value: figure ? figure.value : null, text: figure?.text };
    })
    .reverse();
}

/**
 * One report metric's median change across weeks, oldest first: the figures the weekly report
 * itself holds (with at least the minimum of people), so a tile's line and number agree.
 */
export function reportTrend(
  weeks: ISODate[],
  reports: (TeamReport | undefined)[],
  metric: string,
): TrendPoint[] {
  return weeks
    .map((week, i) => {
      const report = reports[i];
      const row =
        report?.status === 'ready'
          ? changeRows(report).find((r) => r.metric === metric)
          : undefined;
      const value = row && row.status !== 'not_enough_data' ? row.median : null;
      return { week, value };
    })
    .reverse();
}

export type Cell = 'changed' | 'steady' | 'short' | 'none';

/**
 * Which of the report's metrics changed in each week: a row per metric, a column per week
 * (oldest first). Each cell reads the report's own rows (`changeRows`), the same the tiles and
 * the report use, so they can never disagree. "short": fewer people than the minimum, for that
 * metric or the whole week; "none": no report for that week.
 */
export function changeGrid(
  weeks: ISODate[],
  reports: (TeamReport | undefined)[],
): { metric: string; label: string; cells: Cell[] }[] {
  const columns = weeks.map((_, i) => reports[i]).reverse();
  const rows = columns.map((report) =>
    report?.status === 'ready' ? changeRows(report) : undefined,
  );
  const metrics: { metric: string; label: string }[] = [];
  for (const report of columns) {
    for (const section of report?.sections ?? []) {
      if (!metrics.some((m) => m.metric === section.metric)) {
        metrics.push({ metric: section.metric, label: section.label ?? section.metric });
      }
    }
  }
  return metrics.map(({ metric, label }) => ({
    metric,
    label,
    cells: columns.map((report, i): Cell => {
      if (!report) return 'none';
      if (report.status !== 'ready') return 'short'; // withheld: too few people that week
      const row = rows[i]!.find((r) => r.metric === metric);
      if (!row) return 'none';
      if (row.status === 'changed') return 'changed';
      return row.status === 'not_enough_data' ? 'short' : 'steady';
    }),
  }));
}

/** How many of the team had data in the week, as the coverage ring shows it. */
export function coverage(report: TeamReport | undefined, members: number) {
  const total = report?.membersTotal ?? members;
  const counted = report?.membersIncluded ?? 0;
  return { counted, total, share: total > 0 ? Math.min(1, counted / total) : 0 };
}

/** A day's label for the date stepper: "Today", "Yesterday" or "Tue, Nov 25". */
export function dayTitle(day: ISODate, today: ISODate): string {
  if (day === today) return 'Today';
  if (day === addDays(today, -1)) return 'Yesterday';
  const weekday = new Date(`${day}T00:00:00Z`).toLocaleDateString('en-US', {
    weekday: 'short',
    timeZone: 'UTC',
  });
  return `${weekday}, ${shortDate(day)}`;
}

/** Today's date where the device is, as YYYY-MM-DD. */
export function localToday(now: Date = new Date()): ISODate {
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}
