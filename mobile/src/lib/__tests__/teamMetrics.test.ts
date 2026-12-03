import type { DailyTeamMetric, TeamMetricEvidence, TeamMetricRow, TeamMetrics } from '@/api/types';
import {
  dailyChange,
  dailyDetail,
  dailyGroups,
  dailyValue,
  dayLabel,
  metricFigures,
  rowDetail,
  rowValue,
  shiftDay,
  teamMetricHref,
  teamMetricsHref,
  visibleCategories,
  weekLabel,
} from '@/lib/teamMetrics';

const row = (over: Partial<TeamMetricRow>): TeamMetricRow => ({
  metric: 'rem_sleep_minutes',
  label: 'REM sleep',
  unit: 'min',
  state: 'figure',
  evidenceId: 'abc',
  contributors: 5,
  change: { value: 20, unit: 'min', text: '+20 min' },
  withheld: null,
  ...over,
});

describe('team metric rows', () => {
  it('shows a figure with its contributors', () => {
    expect(rowValue(row({}))).toBe('+20 min');
    expect(rowDetail(row({}), 5)).toBe('Median change · 5 people');
  });

  it('says withheld below the minimum and no data with nobody, never a zero', () => {
    const short = row({ state: 'below_minimum', contributors: 4, change: null });
    expect(rowValue(short)).toBe('Withheld');
    expect(rowDetail(short, 5)).toBe('4 of the 5 people needed');
    const none = row({ state: 'no_data', contributors: 0, change: null });
    expect(rowValue(none)).toBe('No data');
  });

  it('keeps a genuine zero change as a figure', () => {
    expect(rowValue(row({ change: { value: 0, unit: 'min', text: '+0 min' } }))).toBe('+0 min');
  });
});

describe('team metric links and choices', () => {
  it('opens the explorer at a week, and a metric through its week', () => {
    expect(teamMetricsHref('t')).toEqual({ pathname: '/team-metrics', params: { team: 't' } });
    expect(teamMetricsHref('t', '2026-10-12').params).toEqual({ team: 't', week: '2026-10-12' });
    expect(teamMetricHref('t', '2026-10-12', 'steps').params).toEqual({
      team: 't',
      week: '2026-10-12',
      metric: 'steps',
    });
    expect(weekLabel('2026-10-12')).toBe('Week of Oct 12');
  });

  it('filters to one category or shows all', () => {
    const data = {
      categories: [
        { name: 'Sleep', subgroups: [] },
        { name: 'Heart', subgroups: [] },
      ],
    } as unknown as TeamMetrics;
    expect(visibleCategories(data, undefined)).toHaveLength(2);
    expect(visibleCategories(data, 'Heart').map((c) => c.name)).toEqual(['Heart']);
  });

  it('lists the figures of a record, and none for a withheld one', () => {
    const record = {
      change: { value: 20, unit: 'min', text: '+20 min' },
      coverage: { contributors: 5, minimum: 5, roster: 7, withAnyData: 7 },
      mostMoved: 'up',
      mostMeans: 'Most means at least 60% of the people counted moved that way.',
    } as TeamMetricEvidence;
    expect(metricFigures(record)).toEqual([
      { label: 'Median change', value: '+20 min' },
      { label: 'People counted', value: '5 of 7' },
      { label: 'Which way most moved', value: 'Most higher' },
    ]);
    const withheld = { ...record, change: null, mostMoved: null } as TeamMetricEvidence;
    expect(metricFigures(withheld)).toEqual([{ label: 'People counted', value: '5 of 7' }]);
  });
});

const daily = (
  metric: string,
  median: number | null,
  n = 6,
  category = 'Sleep',
): DailyTeamMetric => ({
  metric,
  category,
  label: metric,
  unit: 'min',
  evidence: {
    id: 'e1',
    tool: 'team_daily_median',
    metrics: [metric],
    windows: [{ start: '2026-11-29', end: '2026-11-29' }],
    n,
    sufficient: median !== null,
    stats: median === null ? {} : { median },
  },
  changeUnit: 'min',
  change: null,
  changeNote: null,
});

const compared = (
  metric: string,
  change: number | null,
  n = 7,
  changeUnit = 'min',
): DailyTeamMetric => ({
  ...daily(metric, 1),
  changeUnit,
  change: {
    id: 'c1',
    tool: 'team_daily_change',
    metrics: [metric],
    windows: [
      { start: '2026-11-29', end: '2026-11-29' },
      { start: '2026-11-01', end: '2026-11-28' },
    ],
    n,
    sufficient: change !== null,
    stats: change === null ? {} : { median_change: change },
  },
});

describe('daily team figures', () => {
  it('moves by calendar date across months and years, whatever the device timezone', () => {
    expect(shiftDay('2026-11-30', -1)).toBe('2026-11-29');
    expect(shiftDay('2026-11-30', 1)).toBe('2026-12-01');
    expect(shiftDay('2027-01-01', -1)).toBe('2026-12-31');
    expect(shiftDay('2028-02-28', 1)).toBe('2028-02-29');
  });

  it('names the day, and today as today', () => {
    expect(dayLabel('2026-11-29', false)).toBe('Sun, Nov 29');
    expect(dayLabel('2026-11-30', true)).toBe('Today, Nov 30');
  });

  it('shows each median in its natural unit, and bedtime as a clock time', () => {
    expect(dailyValue(daily('bedtime_hour', -0.45))).toBe('23:33');
    expect(dailyValue(daily('bedtime_hour', 0.5))).toBe('00:30');
    expect(dailyValue(daily('sleep_minutes', 355))).toBe('5 h 55 min');
    expect(dailyValue(daily('steps', 7952))).toBe('7,952 steps');
    expect(dailyValue(daily('calories', 2288.77))).toBe('2,289 kcal');
    expect(dailyValue(daily('hr_zone_moderate_minutes', 14.5))).toBe('14.5 min');
    expect(dailyValue(daily('recovery_score', 40))).toBe('40 of 100');
    expect(dailyValue(daily('strain', 4.85))).toBe('4.9 of 21');
    expect(dailyValue(daily('respiratory_rate', 15.8))).toBe('15.8 breaths/min');
    expect(dailyValue(daily('skin_temp_variation_c', 0.4))).toBe('+0.4 °C');
    expect(dailyValue(daily('skin_temp_variation_c', -0.3))).toBe('-0.3 °C');
  });

  it('withholds a metric below the minimum and says how short it is', () => {
    expect(dailyValue(daily('rem_sleep_minutes', null, 3))).toBe('Withheld');
    expect(dailyDetail(daily('rem_sleep_minutes', null, 3), 5, false)).toBe(
      '3 of the 5 people needed',
    );
    expect(dailyDetail(daily('rem_sleep_minutes', null, 0), 5, true)).toBe(
      'No readings synced yet today',
    );
    expect(dailyDetail(daily('rem_sleep_minutes', null, 0), 5, false)).toBe(
      'No synced readings for this day',
    );
    expect(dailyDetail(daily('rem_sleep_minutes', 90, 6), 5, false)).toBe('Median · 6 people');
  });

  it('groups rows by category in the order given', () => {
    const groups = dailyGroups({
      metrics: [
        daily('sleep_minutes', 1),
        daily('time_in_bed', 1),
        daily('steps', 1, 6, 'Movement'),
        daily('resting_hr', 1, 6, 'Heart'),
      ],
    });
    expect(groups.map((g) => [g.name, g.metrics.length])).toEqual([
      ['Sleep', 2],
      ['Movement', 1],
      ['Heart', 1],
    ]);
  });

  it("says how the day compared with members' own usual, or why it was not compared", () => {
    expect(dailyChange(compared('sleep_minutes', -25), 5)).toBe('25 min below usual · 7 people');
    expect(dailyChange(compared('sleep_minutes', -75), 5)).toBe(
      '1 h 15 min below usual · 7 people',
    );
    expect(dailyChange(compared('bedtime_hour', 12.4), 5)).toBe(
      '12 min later than usual · 7 people',
    );
    expect(dailyChange(compared('steps', 1000, 6, 'steps'), 5)).toBe(
      '1,000 steps above usual · 6 people',
    );
    expect(dailyChange(compared('recovery_score', -4.5, 6, 'points'), 5)).toBe(
      '4.5 points below usual · 6 people',
    );
    expect(dailyChange(compared('respiratory_rate', 0.8, 7, 'breaths/min'), 5)).toBe(
      '0.8 breaths/min above usual · 7 people',
    );
    expect(dailyChange(compared('skin_temp_variation_c', -0.4, 7, '°C'), 5)).toBe(
      '0.4 °C below usual · 7 people',
    );
    expect(dailyChange(compared('hrv_ms', 0, 5, 'ms'), 5)).toBe('Same as usual · 5 people');
    expect(dailyChange(compared('hrv_ms', null, 3, 'ms'), 5)).toBe(
      'Usual: 3 of the 5 people needed',
    );
    expect(dailyChange({ ...daily('steps', 5000), changeNote: 'not over' }, 5)).toBe(
      'Not compared with usual until the day ends',
    );
  });
});
