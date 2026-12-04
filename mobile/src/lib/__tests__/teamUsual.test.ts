import type { TeamReport } from '@/api/types';
import { usualNote } from '@/lib/team';
import { comparedWith } from '@/lib/teamEvidence';

describe('what a figure is compared with', () => {
  it('reads the usual level in the metric’s own units', () => {
    expect(usualNote({ metric: 'sleep_minutes', usual: 432 })).toBe('usual 7 h 12 min');
    expect(usualNote({ metric: 'bedtime_hour', usual: 23.5 })).toBe('usual 23:30');
  });

  it('says nothing for a report made before the levels were kept', () => {
    expect(usualNote({ metric: 'steps', usual: null })).toBeUndefined();
  });

  it('names the week and the 28 days before it', () => {
    const report = {
      sections: [{ metric: 'steps', evidenceId: 'e1' }],
      evidence: {
        e1: {
          windows: [
            { start: '2026-11-23', end: '2026-11-29' },
            { start: '2026-10-26', end: '2026-11-22' },
          ],
        },
      },
    } as unknown as TeamReport;
    const line = comparedWith(report);
    expect(line).toContain('Nov 23 to Nov 29');
    expect(line).toContain('Oct 26 to Nov 22');
    expect(comparedWith({ sections: [], evidence: {} } as unknown as TeamReport)).toBeUndefined();
  });
});
