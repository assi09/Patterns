import type {
  DailyTeamMetric,
  DailyTeamMetrics,
  ISODate,
  TeamMetricEvidence,
  TeamMetricRow,
  TeamMetrics,
} from '@/api/types';
import { formatValue, formatWithUnit, shortDate } from '@/lib/format';
import { movedLabel } from '@/lib/team';
import { datesText } from '@/lib/teamEvidence';

/** The explorer for one team, at a week when one is given (any day of it). */
export function teamMetricsHref(teamId: string, week?: string) {
  return {
    pathname: '/team-metrics' as const,
    params: week ? { team: teamId, week } : { team: teamId },
  };
}

/** One metric's evidence, always through its own week. */
export function teamMetricHref(teamId: string, week: string, metric: string) {
  return { pathname: '/team-metric' as const, params: { team: teamId, week, metric } };
}

const people = (n: number) => `${n} ${n === 1 ? 'person' : 'people'}`;

/** The figure at the right of a row: the change, or why there is none. */
export function rowValue(row: TeamMetricRow): string {
  if (row.state === 'figure' && row.change) return row.change.text;
  return row.state === 'below_minimum' ? 'Withheld' : 'No data';
}

/** The quiet line under a row's name: who it is from, or how short of the minimum. */
export function rowDetail(row: TeamMetricRow, minimum: number): string {
  if (row.state === 'figure') return `Median change · ${people(row.contributors)}`;
  if (row.state === 'below_minimum') return `${row.contributors} of the ${minimum} people needed`;
  return 'No synced data for this week';
}

/** What every figure on the page is, and against which days. */
export function comparisonLine(data: Pick<TeamMetrics, 'week' | 'baseline'>): string {
  return `Week of ${datesText(data.week)}, against each person's own ${datesText(data.baseline)}`;
}

/** A week chip's label: its Monday, short. */
export function weekLabel(start: string): string {
  return `Week of ${shortDate(start)}`;
}

/** Which categories to show: all of them, or the one chosen. */
export function visibleCategories(
  data: TeamMetrics,
  category: string | undefined,
): TeamMetrics['categories'] {
  return category ? data.categories.filter((c) => c.name === category) : data.categories;
}

/** The figures of one metric's record, in the order the screen shows them. */
export function metricFigures(record: TeamMetricEvidence): { label: string; value: string }[] {
  const out: { label: string; value: string }[] = [];
  if (record.change) out.push({ label: 'Median change', value: record.change.text });
  if (record.change && record.usual && record.thisWeek) {
    out.push({ label: `Usual (${datesText(record.baseline)})`, value: record.usual.text });
    out.push({ label: `This week (${datesText(record.week)})`, value: record.thisWeek.text });
  }
  if (record.coverage) {
    out.push({
      label: 'People counted',
      value: `${record.coverage.contributors} of ${record.coverage.roster}`,
    });
  }
  if (record.change) {
    // Which way most of them moved, never the counts (backend analysis.team.most_moved).
    out.push({ label: 'Which way most moved', value: movedLabel(record.mostMoved, record.metric) });
  }
  return out;
}

// Daily figures (GET /teams/{id}/daily-metrics): one date's medians, today's partial.

const WEEKDAYS = ['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'];

/** The calendar date `days` away, computed on the date alone so no timezone can shift it. */
export function shiftDay(day: ISODate, days: number): ISODate {
  const [y, m, d] = day.split('-').map(Number);
  return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10);
}

/** "Mon, Nov 30", or "Today, Nov 30" for the partial day. */
export function dayLabel(day: ISODate, partial: boolean): string {
  const [y, m, d] = day.split('-').map(Number);
  const weekday = WEEKDAYS[new Date(Date.UTC(y, m - 1, d)).getUTCDay()];
  return `${partial ? 'Today' : weekday}, ${shortDate(day)}`;
}

// Patterns' scores, shown against their scale; activity counts without a unit of their own.
const SCALES: Record<string, number> = { recovery_score: 100, stress_score: 100, strain: 21 };

/** The figure at the right of a daily row: the median in its natural unit, or "Withheld". */
export function dailyValue(row: DailyTeamMetric): string {
  const median = row.evidence.stats.median;
  if (!row.evidence.sufficient || typeof median !== 'number') return 'Withheld';
  if (row.metric in SCALES) return `${formatValue(row.metric, median)} of ${SCALES[row.metric]}`;
  if (row.metric === 'steps') return `${formatValue(row.metric, median)} steps`;
  if (row.metric.startsWith('hr_zone_')) return `${formatValue(row.metric, median)} min`;
  // Already a difference from the person's own baseline, so its sign is part of the reading.
  if (row.metric === 'skin_temp_variation_c' && median > 0)
    return `+${formatWithUnit(row.metric, median)}`;
  return formatWithUnit(row.metric, median);
}

/** The quiet line under a daily row: who it is from, or how short of the minimum. */
export function dailyDetail(row: DailyTeamMetric, minimum: number, partial: boolean): string {
  const n = row.evidence.n;
  if (row.evidence.sufficient) return `Median · ${people(n)}`;
  if (n > 0) return `${n} of the ${minimum} people needed`;
  return partial ? 'No readings synced yet today' : 'No synced readings for this day';
}

// Sleep durations read best in hours and minutes; the rest as a number and the change's unit.
const SLEEP_DURATIONS = new Set([
  'sleep_minutes',
  'time_in_bed',
  'deep_sleep_minutes',
  'light_sleep_minutes',
  'rem_sleep_minutes',
  'awake_in_bed_minutes',
]);

/**
 * How the day compared with members' own usual (their 28 days before), as a quiet line: "25 min
 * below usual · 7 people", "12 min later than usual" for bedtime, or why there is no comparison.
 */
export function dailyChange(row: DailyTeamMetric, minimum: number): string {
  const change = row.change;
  if (!change) return 'Not compared with usual until the day ends';
  const value = change.stats.median_change;
  if (!change.sufficient || typeof value !== 'number') {
    return `Usual: ${change.n} of the ${minimum} people needed`;
  }
  const who = people(change.n);
  if (Math.abs(value) < 0.05) return `Same as usual · ${who}`;
  const size = Math.abs(value);
  if (row.metric === 'bedtime_hour') {
    const minutes = Math.round(size);
    return `${minutes} min ${value > 0 ? 'later' : 'earlier'} than usual · ${who}`;
  }
  const amount =
    SLEEP_DURATIONS.has(row.metric) && size >= 60
      ? formatWithUnit(row.metric, size)
      : `${formatValue(row.changeUnit, size)} ${row.changeUnit}`;
  return `${amount} ${value > 0 ? 'above' : 'below'} usual · ${who}`;
}

/** Daily rows by category, in the order the server lists them. */
export function dailyGroups(
  data: Pick<DailyTeamMetrics, 'metrics'>,
): { name: string; metrics: DailyTeamMetric[] }[] {
  const groups: { name: string; metrics: DailyTeamMetric[] }[] = [];
  for (const row of data.metrics) {
    if (groups.at(-1)?.name !== row.category) groups.push({ name: row.category, metrics: [] });
    groups.at(-1)!.metrics.push(row);
  }
  return groups;
}
