import { QueryClient, QueryObserver } from '@tanstack/react-query';

import { httpClient, request } from '../http';
import { mockClient } from '../mock';
import type { DailyTeamMetrics } from '../types';
import { dailyValue } from '@/lib/teamMetrics';

const BASE = 'https://api.test';
const DAY = '2026-11-29';
const originalFetch = globalThis.fetch;

function figures(): DailyTeamMetrics {
  const usual = { start: '2026-11-01', end: '2026-11-28' };
  return {
    day: DAY,
    partial: false,
    minimumMembers: 5,
    usual,
    metrics: [
      {
        metric: 'hrv_ms',
        category: 'Heart',
        label: 'Heart rate variability',
        unit: 'ms',
        changeUnit: 'ms',
        changeNote: null,
        evidence: {
          id: 'synthetic-level',
          tool: 'team_daily_median',
          metrics: ['hrv_ms'],
          windows: [{ start: DAY, end: DAY }],
          n: 5,
          sufficient: true,
          stats: { median: 45 },
        },
        change: {
          id: 'synthetic-change',
          tool: 'team_daily_change',
          metrics: ['hrv_ms'],
          windows: [{ start: DAY, end: DAY }, usual],
          n: 5,
          sufficient: true,
          stats: { median_change: 3 },
        },
      },
    ],
  };
}

function respond(body: unknown, status = 200) {
  globalThis.fetch = jest
    .fn()
    .mockResolvedValue({ ok: status < 400, status, json: async () => body });
}

afterEach(() => {
  globalThis.fetch = originalFetch;
  jest.useRealTimers();
});

describe('FM-22: malformed and stale upstream responses', () => {
  it('rejects malformed JSON on a successful response with a displayable error', async () => {
    globalThis.fetch = jest.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => {
        throw new SyntaxError('synthetic broken JSON');
      },
    });
    await expect(request(BASE, '/health')).rejects.toMatchObject({
      code: 'invalid_response',
      message: 'The server returned an unreadable response. Please try again.',
    });
  });

  it.each(['day', 'metrics', 'usual', 'minimumMembers', 'partial'])(
    'rejects a missing %s instead of returning a partial answer',
    async (field) => {
      const body = figures() as unknown as Record<string, unknown>;
      delete body[field];
      respond(body);
      await expect(
        httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team', DAY),
      ).rejects.toMatchObject({ code: 'invalid_response' });
    },
  );

  it('rejects an empty metric list instead of presenting an empty complete answer', async () => {
    respond({ ...figures(), metrics: [] });
    await expect(
      httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team', DAY),
    ).rejects.toMatchObject({ code: 'invalid_response' });
  });

  it('rejects the entire answer when a later metric lacks its statistic', async () => {
    const body = figures();
    body.metrics.push({
      ...body.metrics[0],
      metric: 'steps',
      label: 'Steps',
      evidence: { ...body.metrics[0].evidence, metrics: ['steps'], stats: {} },
    });
    respond(body);
    await expect(
      httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team', DAY),
    ).rejects.toMatchObject({ code: 'invalid_response' });
  });

  it('rejects a stale response for a different requested date', async () => {
    respond(figures());
    await expect(
      httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team', '2026-11-30'),
    ).rejects.toMatchObject({
      code: 'stale_response',
      message: expect.stringContaining('requested date'),
    });
  });

  it('does not present a completed past day as the default today response', async () => {
    respond(figures());
    await expect(
      httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team'),
    ).rejects.toMatchObject({ code: 'stale_response' });
  });

  it('keeps a server-local partial day without guessing the device timezone', async () => {
    jest.useFakeTimers({ now: new Date('2026-11-30T00:30:00+14:00').getTime() });
    const body = figures();
    body.partial = true;
    respond(body);
    await expect(
      httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team'),
    ).resolves.toEqual(body);
  });

  it.each([NaN, Infinity, '45', null])(
    'rejects a non-finite or non-numeric statistic: %s',
    async (median) => {
      const body = figures();
      body.metrics[0].evidence.stats.median = median;
      respond(body);
      await expect(
        httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team', DAY),
      ).rejects.toMatchObject({ code: 'invalid_response' });
    },
  );

  it('rejects stale evidence even when the outer date is correct', async () => {
    const body = figures();
    body.metrics[0].evidence.windows[0] = { start: '2026-11-28', end: '2026-11-28' };
    respond(body);
    await expect(
      httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team', DAY),
    ).rejects.toMatchObject({ code: 'invalid_response' });
  });

  it('keeps a failed refresh in the error state even if an earlier result is cached', async () => {
    const client = new QueryClient({
      defaultOptions: { queries: { retry: false, gcTime: Infinity } },
    });
    const options = {
      queryKey: ['FM-22', DAY],
      queryFn: () => httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team', DAY),
    };
    const observer = new QueryObserver(client, options);
    respond(figures());
    const unsubscribe = observer.subscribe(() => undefined);
    try {
      await client.fetchQuery(options);
      respond({ day: DAY });
      await expect(client.fetchQuery({ ...options, staleTime: 0 })).rejects.toMatchObject({
        code: 'invalid_response',
      });
      const state = observer.getCurrentResult();
      expect(state.isError).toBe(true);
      expect(state.error?.message).toContain('incomplete or incompatible');
      expect(state.data).toEqual(figures());
    } finally {
      unsubscribe();
      client.clear();
    }
  });

  it.each(['network', 'timeout', 'unavailable'])(
    'reports a failed refresh after %s failure and recovers on retry',
    async (failure) => {
      const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
      const options = {
        queryKey: ['FM-22-outage', DAY],
        queryFn: () => httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team', DAY),
      };
      const observer = new QueryObserver(client, options);
      respond(figures());
      const unsubscribe = observer.subscribe(() => undefined);
      try {
        await client.fetchQuery(options);
        if (failure === 'unavailable') respond(null, 503);
        else globalThis.fetch = jest.fn().mockRejectedValue(
          Object.assign(new Error('Synthetic transport failure'), {
            name: failure === 'timeout' ? 'AbortError' : 'TypeError',
          }),
        );
        await expect(client.fetchQuery({ ...options, staleTime: 0 })).rejects.toMatchObject({
          code: failure === 'unavailable' ? 'http_error' : failure,
        });
        expect(observer.getCurrentResult().isError).toBe(true);
        respond(figures());
        await client.fetchQuery({ ...options, staleTime: 0 });
        expect(observer.getCurrentResult().isError).toBe(false);
        expect(observer.getCurrentResult().data?.day).toBe(DAY);
      } finally {
        unsubscribe();
        client.clear();
      }
    },
  );

  it('keeps legitimate historical data and withheld readings, without making up a figure', async () => {
    const body = figures();
    body.metrics[0].evidence = { ...body.metrics[0].evidence, n: 3, sufficient: false, stats: {} };
    respond(body);
    const result = await httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team', DAY);
    expect(result).toEqual(body);
    expect(dailyValue(result.metrics[0])).toBe('Withheld');
  });

  it('retains legitimate partial-day responses and no-content writes', async () => {
    const body = figures();
    body.partial = true;
    body.metrics[0].change = null;
    body.metrics[0].changeNote = 'Not compared until the day ends';
    respond(body);
    await expect(
      httpClient(BASE, mockClient).getDailyTeamMetrics('synthetic-team', DAY),
    ).resolves.toEqual(body);
    respond(null, 204);
    await expect(request(BASE, '/notifications/read-all', { method: 'POST' })).resolves.toBeNull();
    respond(null);
    await expect(request(BASE, '/checkins/2026-11-29')).resolves.toBeNull();
  });
});
