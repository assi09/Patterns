import type {
  DailyTeamMetric,
  DailyTeamMetrics,
  ISODate,
  TeamMetricEvidence,
  TeamMetricRow,
  TeamMetrics,
} from '@/api/types';
import { formatValue, formatWithUnit, shortDate } from '@/lib/format';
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
  if (record.coverage) {
    out.push({
      label: 'People counted',
      value: `${record.coverage.contributors} of ${record.coverage.roster}`,
    });
  }
  if (record.change && record.higher != null && record.lower != null) {
    out.push({
      label: 'Higher · lower · same',
      value: `${record.higher} · ${record.lower} · ${record.unchanged ?? 0}`,
    });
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
  return formatWithUnit(row.metric, median);
}

/** The quiet line under a daily row: who it is from, or how short of the minimum. */
export function dailyDetail(row: DailyTeamMetric, minimum: number, partial: boolean): string {
  const n = row.evidence.n;
  if (row.evidence.sufficient) return `Median · ${people(n)}`;
  if (n > 0) return `${n} of the ${minimum} people needed`;
  return partial ? 'No readings synced yet today' : 'No synced readings for this day';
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
