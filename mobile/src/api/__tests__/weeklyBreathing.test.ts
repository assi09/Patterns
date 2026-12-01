import { DEMO_SUPERVISOR, mockClient } from '../mock';
import { saveToken } from '../token';

it('shows breathing rate fifth in the fixed weekly mock brief with report evidence', async () => {
  const signed = await mockClient.logIn(DEMO_SUPERVISOR);
  await saveToken(signed.token);
  const teams = await mockClient.getTeams();
  const team = teams[0] ?? (await mockClient.createTeam('Design'));
  const report = await mockClient.makeTeamReport(team.id);
  const items = report.briefing!.items;
  expect(items.slice(0, 5).map((item) => item.metric)).toEqual([
    'hrv_ms',
    'sleep_minutes',
    'resting_hr',
    'steps',
    'respiratory_rate',
  ]);
  expect(items.some((item) => item.metric === 'recovery_score')).toBe(false);
  const breathing = items[4];
  expect(breathing.text).toContain('breaths/min');
  expect(breathing.evidenceIds).toHaveLength(1);
  for (const id of breathing.evidenceIds) {
    expect(report.evidence[id].metrics).toEqual(['respiratory_rate']);
    expect(report.evidence[id].n).toBeGreaterThanOrEqual(5);
  }
});
