import type { Evidence, TeamAlert, TeamReport } from '@/api/types';
import {
  areaReadings,
  briefingItems,
  changeRows,
  latestTeamWeek,
  levelMark,
  majorityText,
  movedLabel,
  shortChange,
  signedChange,
  teamStatus,
  weekdayBars,
} from '@/lib/team';

function evidence(id: string, stats: Evidence['stats'], sufficient = true): Evidence {
  return { id, tool: 'team_change', metrics: [], windows: [], n: 6, sufficient, stats };
}

describe('team report figures', () => {
  it('writes signed changes in each metric’s unit', () => {
    expect(signedChange('sleep_minutes', -64)).toBe('−1 h 4 min');
    expect(signedChange('sleep_minutes', 12)).toBe('+12 min');
    expect(signedChange('bedtime_hour', 0.2)).toBe('+12 min');
    expect(signedChange('steps', -1148.4)).toBe('−1,148 steps');
    expect(signedChange('resting_hr', 0)).toBe('±0 bpm');
    expect(shortChange('steps', -1310)).toBe('−1.3k steps');
    expect(shortChange('steps', 610)).toBe('+610 steps');
    expect(shortChange('steps', -1310)).toBe('−1.3k steps');
    expect(shortChange('steps', 610)).toBe('+610 steps');
  });

  it('puts changes first and reads which way most moved from each section’s evidence', () => {
    const report = {
      minimumMembers: 5,
      sections: [
        { metric: 'steps', status: 'steady', text: 'Steps…', evidenceId: 'a' },
        { metric: 'stress_score', status: 'steady', text: 'Stress…', evidenceId: 'c' },
        { metric: 'sleep_minutes', status: 'changed', text: 'Sleep…', evidenceId: 'b' },
      ],
      evidence: {
        a: evidence('a', { members: 6, most_moved: 'down', median_change: -1148 }),
        b: evidence('b', { members: 6, most_moved: null, median_change: -64 }),
        c: evidence('c', { members: 3, minimum_members: 5 }, false),
      },
    } as unknown as TeamReport;
    const rows = changeRows(report);
    expect(rows.map((r) => [r.metric, r.status])).toEqual([
      ['sleep_minutes', 'changed'],
      ['steps', 'steady'],
      ['stress_score', 'not_enough_data'],
    ]);
    expect(rows[0]).toMatchObject({
      label: 'Time asleep',
      moved: null,
      members: 6,
      median: -64,
    });
    expect(rows[1]).toMatchObject({ moved: 'down' });
    expect(rows[2]).toMatchObject({ members: 3, minimum: 5, median: null, moved: null });
  });

  it('scales weekday bars to the largest and marks the highest and lowest day', () => {
    const medians = {
      monday: -6,
      tuesday: -11,
      wednesday: -20,
      thursday: 0,
      friday: 4,
      saturday: 40,
      sunday: 22,
    };
    const bars = weekdayBars(evidence('w', { median_deviation_by_weekday: medians }))!;
    expect(bars.map((b) => b.short)).toEqual(['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']);
    expect(bars[5]).toMatchObject({ size: 1, highest: true, lowest: false });
    expect(bars[2]).toMatchObject({ size: 0.5, lowest: true });
    expect(bars.filter((b) => b.highest || b.lowest)).toHaveLength(2);
  });

  it('draws no weekday chart without every day or with too few people', () => {
    expect(weekdayBars(undefined)).toBeNull();
    expect(weekdayBars(evidence('w', { median_deviation_by_weekday: { monday: 1 } }))).toBeNull();
    const all = Object.fromEntries(
      ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'].map((d) => [
        d,
        1,
      ]),
    );
    expect(weekdayBars(evidence('w', { median_deviation_by_weekday: all }, false))).toBeNull();
  });

  it('reads levels with a word, not color alone', () => {
    expect(levelMark('above').word).toBe('Above');
    expect(levelMark('below').icon).toBe('arrow-down');
    expect(levelMark(null).word).toBe('Too few days');
  });
});

describe('the team at a glance', () => {
  const alert = (metric: string, kind: TeamAlert['kind'], resolved = false): TeamAlert => ({
    id: metric,
    metric,
    label: metric,
    direction: 'down',
    kind,
    text: `${metric} moved.`,
    raisedAt: '2026-11-10T09:00:00Z',
    resolvedAt: resolved ? '2026-11-11T09:00:00Z' : null,
  });
  const report = (priorities: TeamReport['priorities']) =>
    ({ priorities }) as unknown as TeamReport;

  it('reads each area from open alerts first, then the report, the weightiest winning', () => {
    const readings = areaReadings(
      [alert('sleep_minutes', 'concern'), alert('steps', 'improvement', true)],
      report([
        {
          metric: 'steps',
          label: 'Steps',
          kind: 'improvement',
          status: 'new',
          text: 'Steps rose.',
          evidenceId: 'e',
        },
        {
          metric: 'bedtime_hour',
          label: 'Bedtime',
          kind: 'change',
          status: 'lasting',
          text: 'Bedtime later.',
          evidenceId: 'e',
        },
      ]),
    );
    const by = Object.fromEntries(readings.map((r) => [r.key, r]));
    expect(by.sleep.state).toBe('concern'); // the open alert beats the report's change
    expect(by.sleep.detail).toBe('sleep_minutes · ongoing');
    expect(by.activity).toMatchObject({ state: 'improvement', detail: 'Steps · this week' });
    expect(by.recovery.state).toBe('steady');
    expect(readings.map((r) => r.key)).toEqual(['sleep', 'activity', 'recovery', 'load', 'stress']);
  });

  it('puts what most needs the supervisor first, in the check’s own words', () => {
    expect(teamStatus([alert('sleep_minutes', 'concern')])).toMatchObject({
      level: 'attention',
      line: 'sleep_minutes moved.',
    });
    expect(teamStatus([alert('strain', 'change')]).level).toBe('watch');
    expect(teamStatus([alert('steps', 'improvement')]).level).toBe('good');
    expect(teamStatus([alert('sleep_minutes', 'concern', true)], report([])).level).toBe('steady');
    expect(teamStatus([], undefined).level).toBe('unknown');
  });

  it('does not call a team steady when its week was withheld for too few people', () => {
    const withheld = {
      status: 'withheld',
      priorities: [],
      minimumMembers: 5,
      membersIncluded: 3,
    } as unknown as TeamReport;
    expect(teamStatus([], withheld)).toMatchObject({
      level: 'unknown',
      line: 'Team figures need at least 5 people with data; last week 3 had some.',
    });
    // An alert still open from an earlier week is still what needs the supervisor.
    expect(teamStatus([alert('sleep_minutes', 'concern')], withheld).level).toBe('attention');
  });
});

describe('briefingItems', () => {
  const raised = (id: string, metric: string, kind: TeamAlert['kind'], resolved = false) =>
    ({
      id,
      metric,
      label: metric,
      direction: 'down',
      kind,
      text: `${metric} moved`,
      raisedAt: '2026-11-10T08:00:00Z',
      resolvedAt: resolved ? '2026-11-12T08:00:00Z' : null,
    }) as TeamAlert;
  const report = (priorities: TeamReport['priorities'], status: TeamReport['status'] = 'ready') =>
    ({ status, priorities }) as unknown as TeamReport;

  it('puts open alerts first, concerns before good news, and leaves ended ones out', () => {
    const items = briefingItems([
      raised('a', 'steps', 'improvement'),
      raised('b', 'sleep_minutes', 'concern'),
      raised('c', 'hrv_ms', 'concern', true),
    ]);
    expect(items.map((i) => i.key)).toEqual(['b', 'a']);
    expect(items[0].when).toBe('ongoing');
  });
  it('adds the report’s priorities on other metrics, and not the same metric twice', () => {
    const items = briefingItems(
      [raised('b', 'sleep_minutes', 'concern')],
      report([
        {
          metric: 'sleep_minutes',
          label: 'Time asleep',
          kind: 'concern',
          status: 'new',
          text: 't',
          evidenceId: 'e1',
        },
        {
          metric: 'strain',
          label: 'Strain',
          kind: 'change',
          status: 'lasting',
          text: 'u',
          evidenceId: 'e2',
        },
      ]),
    );
    expect(items.map((i) => i.label)).toEqual(['sleep_minutes', 'Strain']);
    expect(items[1].when).toBe('lasting');
  });
  it('says nothing from a withheld week, and keeps to the limit', () => {
    const found = {
      metric: 'strain',
      label: 'Strain',
      kind: 'change',
      status: 'new',
      text: 'u',
      evidenceId: 'e',
    } as const;
    expect(briefingItems([], report([found], 'withheld'))).toEqual([]);
    const many = Array.from({ length: 8 }, (_, i) => raised(`x${i}`, `m${i}`, 'change'));
    expect(briefingItems(many)).toHaveLength(5);
  });
});

describe('latestTeamWeek', () => {
  const base = {
    id: 'e',
    tool: 'team_scan',
    metrics: ['steps'],
    windows: [],
    n: 8,
    sufficient: true,
  };
  const week = (median: number) => ({
    median_change: median,
    members: 8,
    most_moved: 'up' as const,
  });

  it('reads the last week of a scan', () => {
    const evidence = { ...base, stats: { weeks: [week(200), week(1400)] } };
    expect(latestTeamWeek(evidence)?.median_change).toBe(1400);
  });

  it('reads a single change as it is', () => {
    const evidence = { ...base, tool: 'team_change', stats: week(-38) };
    expect(latestTeamWeek(evidence)?.most_moved).toBe('up');
  });

  it('gives nothing without figures', () => {
    expect(latestTeamWeek(undefined)).toBeNull();
    expect(latestTeamWeek({ ...base, stats: { members: 3 } })).toBeNull();
  });
});

describe('which way most moved', () => {
  it('says the band in the backend words, and never a count', () => {
    expect(majorityText('down', 5, 'steps')).toBe('most of the 5 people lower');
    expect(majorityText('up', 7, 'bedtime_hour')).toBe('most of the 7 people later');
    expect(majorityText(null, 5)).toBe('5 people, no clear majority either way');
    expect(majorityText(undefined, 6)).toBe('6 people, no clear majority either way');
    expect(movedLabel('down', 'bedtime_hour')).toBe('Most earlier');
    expect(movedLabel('up')).toBe('Most higher');
    expect(movedLabel(null)).toBe('No clear majority');
  });
});
