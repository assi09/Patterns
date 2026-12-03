/** Check daily figures before they reach the explorer; never salvage individual rows. */
import type { DailyTeamMetrics } from './types';

const record = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);
const text = (value: unknown): value is string => typeof value === 'string' && value.length > 0;
const count = (value: unknown): value is number =>
  typeof value === 'number' && Number.isInteger(value) && value >= 0;

function date(value: unknown): value is string {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const stamp = Date.parse(`${value}T00:00:00Z`);
  return Number.isFinite(stamp) && new Date(stamp).toISOString().slice(0, 10) === value;
}

function shifted(day: string, days: number): string {
  return new Date(Date.parse(`${day}T00:00:00Z`) + days * 86_400_000).toISOString().slice(0, 10);
}

function span(value: unknown, start: string, end: string): boolean {
  return record(value) && value.start === start && value.end === end;
}

function evidence(
  value: unknown,
  metric: string,
  day: string,
  minimum: number,
  change: boolean,
): boolean {
  if (
    !record(value) ||
    !text(value.id) ||
    !text(value.tool) ||
    !count(value.n) ||
    typeof value.sufficient !== 'boolean' ||
    !record(value.stats) ||
    !Array.isArray(value.metrics) ||
    value.metrics.length !== 1 ||
    value.metrics[0] !== metric ||
    !Array.isArray(value.windows) ||
    value.windows.length !== (change ? 2 : 1) ||
    !span(value.windows[0], day, day)
  )
    return false;
  if (change && !span(value.windows[1], shifted(day, -28), shifted(day, -1))) return false;
  if (!value.sufficient) return true;
  const statistic = value.stats[change ? 'median_change' : 'median'];
  return value.n >= minimum && typeof statistic === 'number' && Number.isFinite(statistic);
}

export function isDailyResponse(value: unknown): value is DailyTeamMetrics {
  if (
    !record(value) ||
    !date(value.day) ||
    typeof value.partial !== 'boolean' ||
    !count(value.minimumMembers) ||
    value.minimumMembers < 5 ||
    !span(value.usual, shifted(value.day, -28), shifted(value.day, -1)) ||
    !Array.isArray(value.metrics) ||
    value.metrics.length === 0
  )
    return false;
  const day = value.day;
  const minimum = value.minimumMembers;
  const seen = new Set<string>();
  return value.metrics.every((row) => {
    if (
      !record(row) ||
      !text(row.metric) ||
      seen.has(row.metric) ||
      !text(row.label) ||
      !text(row.category) ||
      typeof row.unit !== 'string' ||
      typeof row.changeUnit !== 'string' ||
      !evidence(row.evidence, row.metric, day, minimum, false)
    )
      return false;
    seen.add(row.metric);
    if (row.change === null) return text(row.changeNote);
    return (
      (row.changeNote === null || typeof row.changeNote === 'string') &&
      evidence(row.change, row.metric, day, minimum, true)
    );
  });
}
