import type { SupervisedTeam, TeamMetrics, TeamReport } from '@/api/types';
import { pickTeam } from '@/lib/currentTeam';
import {
  FIXED_FIVE,
  addDays,
  changeGrid,
  coverage,
  dayTitle,
  reportTrend,
  rowOf,
  stepWeek,
  trend,
  weekRange,
} from '@/lib/dashboard';

const WEEKS = ['2026-11-16', '2026-11-09', '2026-11-02']; // newest first, as the API gives them

function report(week: string, sections: TeamReport['sections'], extra: Partial<TeamReport> = {}) {
  const evidence: TeamReport['evidence'] = {};
  for (const s of sections) {
    evidence[s.evidenceId] = {
      id: s.evidenceId,
      sufficient: s.status !== 'not_enough_data',
      stats: { median_change: s.metric === 'steps' ? 500 : -12, members: 6, most_moved: 'down' },
    } as unknown as TeamReport['evidence'][string];
  }
  return {
    week: { start: week, end: addDays(week, 6) },
    status: 'ready',
    headline: '',
    membersIncluded: 6,
    membersTotal: 8,
    minimumMembers: 5,
    createdAt: `${week}T00:00:00Z`,
    priorities: [],
    alerts: [],
    challenges: [],
    sections,
    weekdays: [],
    narrative: [],
    evidence,
    generatedBy: 'template',
    levels: [],
    ...extra,
  } as TeamReport;
}

const section = (metric: string, status: 'changed' | 'steady' | 'not_enough_data') => ({
  metric,
  label: metric,
  status,
  text: `${metric} ${status}`,
  evidenceId: `${metric}-${status}`,
});

describe('stepWeek', () => {
  it('goes back to an older week and forward to a newer one', () => {
    expect(stepWeek(WEEKS, '2026-11-09', -1)).toBe('2026-11-02');
    expect(stepWeek(WEEKS, '2026-11-09', 1)).toBe('2026-11-16');
  });
  it('has nothing beyond either end', () => {
    expect(stepWeek(WEEKS, '2026-11-16', 1)).toBeUndefined();
    expect(stepWeek(WEEKS, '2026-11-02', -1)).toBeUndefined();
  });
  it('treats no choice as the newest week, and an unknown week as nowhere', () => {
    expect(stepWeek(WEEKS, undefined, -1)).toBe('2026-11-09');
    expect(stepWeek(WEEKS, '2025-01-06', -1)).toBeUndefined();
    expect(stepWeek([], undefined, -1)).toBeUndefined();
  });
});

describe('dates', () => {
  it('labels a week from Monday to Sunday', () => {
    expect(weekRange('2026-11-16')).toBe('Nov 16 – Nov 22');
  });
  it('adds days across a month and a year without a timezone shift', () => {
    expect(addDays('2026-11-30', 1)).toBe('2026-12-01');
    expect(addDays('2026-01-01', -1)).toBe('2025-12-31');
  });
  it('names today and yesterday, and any other day by weekday', () => {
    expect(dayTitle('2026-12-03', '2026-12-03')).toBe('Today');
    expect(dayTitle('2026-12-02', '2026-12-03')).toBe('Yesterday');
    expect(dayTitle('2026-11-30', '2026-12-03')).toBe('Mon, Nov 30');
  });
});

describe('the five fixed metrics', () => {
  it('are the briefing slots, in its order', () => {
    expect(FIXED_FIVE.map((m) => m.metric)).toEqual([
      'hrv_ms',
      'sleep_minutes',
      'resting_hr',
      'steps',
      'respiratory_rate',
    ]);
  });
});

describe('reportTrend', () => {
  it('runs oldest to newest with a gap where a week has too few people or no report', () => {
    const reports = [
      report(WEEKS[0], [section('sleep_minutes', 'changed')]),
      report(WEEKS[1], [section('sleep_minutes', 'not_enough_data')]),
      undefined, // still loading
    ];
    expect(reportTrend(WEEKS, reports, 'sleep_minutes')).toEqual([
      { week: '2026-11-02', value: null },
      { week: '2026-11-09', value: null },
      { week: '2026-11-16', value: -12 },
    ]);
  });
  it('shows nothing from a withheld report', () => {
    const withheld = report(WEEKS[0], [section('steps', 'steady')], { status: 'withheld' });
    expect(reportTrend([WEEKS[0]], [withheld], 'steps')).toEqual([{ week: WEEKS[0], value: null }]);
  });
});

describe('changeGrid', () => {
  it('gives a row per metric and a column per week, oldest first', () => {
    const grid = changeGrid(WEEKS.slice(0, 2), [
      report(WEEKS[0], [section('steps', 'changed'), section('sleep_minutes', 'steady')]),
      report(WEEKS[1], [section('steps', 'not_enough_data')]),
    ]);
    expect(grid.map((r) => r.metric)).toEqual(['steps', 'sleep_minutes']);
    expect(grid[0].cells).toEqual(['short', 'changed']);
    expect(grid[1].cells).toEqual(['none', 'steady']);
  });
  it('marks a withheld week as too few people, never as steady', () => {
    const grid = changeGrid(WEEKS.slice(0, 2), [
      report(WEEKS[0], [section('steps', 'steady')], { status: 'withheld' }),
      report(WEEKS[1], [section('steps', 'steady')]),
    ]);
    expect(grid[0].cells).toEqual(['steady', 'short']);
  });
  it('follows the evidence when a section has too few people behind it', () => {
    const r = report(WEEKS[0], [section('steps', 'steady')]);
    r.evidence['steps-steady'] = { ...r.evidence['steps-steady'], sufficient: false };
    expect(changeGrid([WEEKS[0]], [r])[0].cells).toEqual(['short']);
  });
  it('is empty without reports', () => {
    expect(changeGrid(WEEKS, [undefined, undefined, undefined])).toEqual([]);
  });
});

describe('coverage', () => {
  it('counts the people the week stands on, never more than the team', () => {
    expect(coverage(report(WEEKS[0], []), 8)).toEqual({ counted: 6, total: 8, share: 0.75 });
    expect(coverage(undefined, 0)).toEqual({ counted: 0, total: 0, share: 0 });
  });
});

describe('explorer trend', () => {
  const week = (start: string, value: number | null): TeamMetrics =>
    ({
      teamId: 't',
      week: { start, end: addDays(start, 6) },
      baseline: { start, end: start },
      weeks: WEEKS,
      minimumMembers: 5,
      state: 'ready',
      categories: [
        {
          name: 'Sleep',
          subgroups: [
            {
              name: 'Duration',
              metrics: [
                {
                  metric: 'sleep_minutes',
                  label: 'Time asleep',
                  unit: 'min',
                  state: value === null ? 'below_minimum' : 'figure',
                  evidenceId: 'e',
                  contributors: 6,
                  change: value === null ? null : { value, text: `${value} min` },
                },
              ],
            },
          ],
        },
      ],
    }) as TeamMetrics;

  it('finds a metric in any category', () => {
    expect(rowOf(week(WEEKS[0], 3), 'sleep_minutes')?.label).toBe('Time asleep');
    expect(rowOf(week(WEEKS[0], 3), 'steps')).toBeUndefined();
  });
  it('keeps each figure with its text, and withheld weeks as gaps', () => {
    const data = [week(WEEKS[0], -16), week(WEEKS[1], null), undefined];
    expect(trend(WEEKS, data, 'sleep_minutes')).toEqual([
      { week: '2026-11-02', value: null, text: undefined },
      { week: '2026-11-09', value: null, text: undefined },
      { week: '2026-11-16', value: -16, text: '-16 min' },
    ]);
  });
});

describe('pickTeam', () => {
  const teams = [{ id: 'a' }, { id: 'b' }] as SupervisedTeam[];
  it('opens the chosen team, or the first when the choice is gone', () => {
    expect(pickTeam(teams, 'b')?.id).toBe('b');
    expect(pickTeam(teams, 'gone')?.id).toBe('a');
    expect(pickTeam(teams, undefined)?.id).toBe('a');
    expect(pickTeam([], 'a')).toBeUndefined();
  });
});
