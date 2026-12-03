import { httpClient } from '../http';
import { DEMO_OWNER, mockClient } from '../mock';
import { saveToken } from '../token';

const realFetch = globalThis.fetch;
afterEach(async () => {
  globalThis.fetch = realFetch;
  await saveToken(null);
  jest.useRealTimers();
});

it('sends explicit survey consent and round dates and preserves zero responses', async () => {
  const fetcher = jest
    .fn()
    .mockResolvedValue({ ok: true, status: 200, json: async () => ({ answers: [0, 0, 0, 0, 0] }) });
  globalThis.fetch = fetcher;
  const api = httpClient('https://api.test', mockClient);
  await api.saveWho5('team/one', [0, 0, 0, 0, 0], 'who5-v1', '2026-11-30');
  const [url, init] = fetcher.mock.calls[0];
  expect(url).toBe('https://api.test/teams/team%2Fone/who5/mine');
  expect(JSON.parse(init.body)).toEqual({
    answers: [0, 0, 0, 0, 0],
    consentVersion: 'who5-v1',
    roundStart: '2026-11-30',
  });
  await api.getTeamSurveys('team/one', '2026-11-30');
  expect(fetcher.mock.calls[1][0]).toBe(
    'https://api.test/teams/team%2Fone/surveys?week=2026-11-30',
  );
});

// Exercise the contract without spending wall-clock time on the demo's simulated latency.
async function fast<T>(promise: Promise<T>): Promise<T> {
  const settled = promise.then(
    (value) => ({ ok: true as const, value }),
    (error) => ({ ok: false as const, error }),
  );
  await jest.runAllTimersAsync();
  const result = await settled;
  if (!result.ok) throw result.error;
  return result.value;
}

it('mock requires membership, current consent and complete WHO-5 responses', async () => {
  jest.useFakeTimers();
  const { token } = await fast(mockClient.logIn(DEMO_OWNER));
  await saveToken(token);
  const preview = await fast(mockClient.previewTeam('DEMO2345'));
  const teams = await fast(mockClient.getMyTeams());
  const joined =
    teams.find((t) => t.team === preview.team) ??
    (await fast(mockClient.joinTeam('DEMO2345', preview.consentVersion)));
  const form = await fast(mockClient.getWho5(joined.teamId));
  expect(form.questions).toHaveLength(5);
  expect(form.scale).toHaveLength(6);
  await expect(
    fast(mockClient.saveWho5(joined.teamId, [0, 0, 0, 0, 0], 'old', form.round.start)),
  ).rejects.toMatchObject({ code: 'invalid_survey' });
  await expect(
    fast(
      mockClient.saveWho5(joined.teamId, [0, 0, 0, 0, 6], form.consentVersion, form.round.start),
    ),
  ).rejects.toMatchObject({ code: 'invalid_survey' });
  await fast(
    mockClient.saveWho5(joined.teamId, [0, 0, 0, 0, 0], form.consentVersion, form.round.start),
  );
  expect((await fast(mockClient.getWho5(joined.teamId))).answers).toEqual([0, 0, 0, 0, 0]);
  await fast(mockClient.withdrawWho5(joined.teamId));
  expect((await fast(mockClient.getWho5(joined.teamId))).answers).toBeNull();
  await expect(fast(mockClient.getWho5('another-team'))).rejects.toMatchObject({
    code: 'not_member',
  });
});

it('mock cannot reopen retired supervisor alert sharing with historical consent', async () => {
  jest.useFakeTimers();
  await saveToken((await fast(mockClient.logIn(DEMO_OWNER))).token);
  const preview = await fast(mockClient.previewTeam('DEMO2345'));
  const teams = await fast(mockClient.getMyTeams());
  const joined =
    teams.find((t) => t.team === preview.team) ??
    (await fast(mockClient.joinTeam('DEMO2345', preview.consentVersion)));
  const setting = await fast(mockClient.getAssistantAlertSharing(joined.teamId));
  expect(setting.enabled).toBe(false);
  await expect(
    fast(mockClient.setAssistantAlertSharing(joined.teamId, true, 'supervisor-assistant-v1')),
  ).rejects.toMatchObject({ code: 'invalid_consent' });
  expect((await fast(mockClient.setAssistantAlertSharing(joined.teamId, false))).enabled).toBe(false);
});
