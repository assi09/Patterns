import { ApiError, httpClient } from '../http';
import { DEMO_SUPERVISOR, mockClient } from '../mock';
import { saveToken } from '../token';

// Which of a team's emails go out: the mock keeps the backend's rules, and the HTTP client calls
// the route the backend serves (PUT /teams/{id}/emails, docs/teams.md).
const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

const ALL_ON = { reportEmail: null, report: true, alerts: true, disconnects: true };

describe('team emails', () => {
  beforeEach(async () => {
    const { token } = await mockClient.logIn(DEMO_SUPERVISOR);
    await saveToken(token);
  });

  it('start all on, to the supervisor', async () => {
    const team = await mockClient.createTeam('Design');
    expect(team.emails).toEqual(ALL_ON);
  });

  it('keep each switch and a tidied address, and clear back to the supervisor', async () => {
    const team = await mockClient.createTeam('Ops');
    const changed = await mockClient.setTeamEmails(team.id, {
      ...ALL_ON,
      reportEmail: ' Reports@Example.com ',
      alerts: false,
    });
    expect(changed.emails).toEqual({
      ...ALL_ON,
      reportEmail: 'reports@example.com',
      alerts: false,
    });
    expect(changed.reportEmail).toBe('reports@example.com');
    const cleared = await mockClient.setTeamEmails(team.id, { ...ALL_ON, reportEmail: '' });
    expect(cleared.emails?.reportEmail).toBeNull();
  });

  it('refuse an address that is not one, and an unknown team', async () => {
    const team = await mockClient.createTeam('Sales');
    await expect(
      mockClient.setTeamEmails(team.id, { ...ALL_ON, reportEmail: 'nope' }),
    ).rejects.toBeInstanceOf(ApiError);
    await expect(mockClient.setTeamEmails('gone', ALL_ON)).rejects.toBeInstanceOf(ApiError);
  });

  it('are saved with PUT /teams/{id}/emails over HTTP', async () => {
    const calls: { url: string; method: string; body: unknown }[] = [];
    globalThis.fetch = jest.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, method: init?.method ?? 'GET', body: JSON.parse(init!.body as string) });
      return new Response(JSON.stringify({}), { status: 200 });
    }) as unknown as typeof fetch;
    await httpClient('http://api.test', mockClient).setTeamEmails('t 1', ALL_ON);
    expect(calls).toEqual([
      { url: 'http://api.test/teams/t%201/emails', method: 'PUT', body: ALL_ON },
    ]);
  });
});
