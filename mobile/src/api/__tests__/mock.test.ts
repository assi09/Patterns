import {
  DEMO_SUPERVISOR,
  isoDate,
  mockClient,
  mockDay,
  mockNight,
  mockTeamPulse,
  routeQuestion,
} from '../mock';
import { saveToken } from '../token';
import type { SendOptions } from '../types';

const AUTO: SendOptions = { expert: 'auto', depth: 'quick' };
const DEEP: SendOptions = { expert: 'auto', depth: 'deep' };

describe('mock API', () => {
  it('backs every finding with evidence included in the report', async () => {
    const report = await mockClient.getLatestReport();
    for (const finding of report.findings) {
      expect(finding.evidenceIds.length).toBeGreaterThan(0);
      for (const id of finding.evidenceIds) {
        expect(report.evidence[id]).toBeDefined();
      }
    }
  });

  it('rates an answer, takes the rating back, and refuses to rate a question', async () => {
    const [question, answer] = await mockClient.sendMessage('How did I sleep?', AUTO);
    expect(answer.rating).toBeUndefined();
    expect((await mockClient.rateAnswer(answer.id, 'up')).rating).toBe('up');
    const chat = await mockClient.getChat(answer.conversationId);
    const stored = chat.find((m) => m.id === answer.id);
    expect(stored?.rating).toBe('up');
    expect((await mockClient.rateAnswer(answer.id, 'down')).rating).toBe('down');
    expect((await mockClient.rateAnswer(answer.id, null)).rating).toBeUndefined();
    await expect(mockClient.rateAnswer(question.id, 'up')).rejects.toThrow(/no longer/);
    await expect(mockClient.rateAnswer('missing', 'up')).rejects.toThrow(/no longer/);
  });

  it('only cites evidence that exists in chat answers', async () => {
    const report = await mockClient.getLatestReport();
    const [, answer] = await mockClient.sendMessage('Why is my sleep worse?', DEEP);
    expect(answer.role).toBe('assistant');
    expect(answer.evidenceIds.length).toBeGreaterThan(0);
    for (const id of answer.evidenceIds) {
      expect(report.evidence[id]).toBeDefined();
    }
  });

  it('serves every cited evidence by id', async () => {
    const report = await mockClient.getLatestReport();
    for (const id of Object.keys(report.evidence)) {
      expect(await mockClient.getEvidence(id)).toEqual(report.evidence[id]);
    }
    await expect(mockClient.getEvidence('missing')).rejects.toThrow();
  });

  it('refuses medical questions without citing evidence', async () => {
    const [, answer] = await mockClient.sendMessage('Do I have sleep apnea?', AUTO);
    expect(answer.refused).toBe(true);
    expect(answer.evidenceIds).toEqual([]);
  });

  it('records which finding a question was about', async () => {
    const attachment = { kind: 'finding', id: 'f_eff' } as const;
    const [question, answer] = await mockClient.sendMessage('Tell me more', {
      ...AUTO,
      attachment,
    });
    expect(question.attachment).toEqual(attachment);
    expect(answer.evidenceIds).toContain('ev_eff');
  });

  it('answers about the attached finding rather than keywords in the question', async () => {
    const [, steps] = await mockClient.sendMessage('Why did this happen?', {
      ...AUTO,
      attachment: { kind: 'finding', id: 'f_steps' },
    });
    expect(steps.evidenceIds).toEqual(['ev_steps']);
  });

  it('keeps chat history across calls', async () => {
    const before = (await mockClient.getChat()).length;
    await mockClient.sendMessage('How are my steps?', AUTO);
    expect(await mockClient.getChat()).toHaveLength(before + 2);
  });

  it('routes a question to the expert that owns its topic', async () => {
    const [, answer] = await mockClient.sendMessage('How is my HRV?', AUTO);
    expect(answer.answeredBy).toBe('recovery');
    expect(answer.routed).toBe(true);
  });

  it('lets a cross-domain question be led by one expert that consults the other', async () => {
    expect(routeQuestion('Did my late nights affect my recovery?')).toEqual(['recovery', 'sleep']);
    const [, deep] = await mockClient.sendMessage('Did my late nights affect my recovery?', DEEP);
    expect(deep.answeredBy).toBe('recovery');
    expect(deep.consulted).toEqual(['sleep']);
    const [, quick] = await mockClient.sendMessage('Did my late nights affect my recovery?', AUTO);
    expect(quick.consulted).toBeUndefined();
  });

  it('sends the question to the chosen expert without routing', async () => {
    const [, answer] = await mockClient.sendMessage('How is my sleep?', {
      expert: 'sleep',
      depth: 'quick',
    });
    expect(answer.answeredBy).toBe('sleep');
    expect(answer.routed).toBe(false);
  });

  it('has a chosen expert consult the owner when asked about other metrics', async () => {
    const [, answer] = await mockClient.sendMessage('How are my steps?', {
      expert: 'sleep',
      depth: 'quick',
    });
    expect(answer.answeredBy).toBe('sleep');
    expect(answer.consulted).toEqual(['activity']);
    expect(answer.evidenceIds).toEqual(['ev_steps']);
  });

  it('still refuses medical questions when an expert is chosen', async () => {
    const [, answer] = await mockClient.sendMessage('Do I have sleep apnea?', {
      expert: 'sleep',
      depth: 'deep',
    });
    expect(answer.refused).toBe(true);
    expect(answer.answeredBy).toBeUndefined();
  });

  it('cites less evidence in a quick answer than a deep one', async () => {
    const [, quick] = await mockClient.sendMessage('Why is my sleep worse?', AUTO);
    const [, deep] = await mockClient.sendMessage('Why is my sleep worse?', DEEP);
    expect(quick.evidenceIds.length).toBeLessThan(deep.evidenceIds.length);
  });

  it('routes by an attached metric', async () => {
    const [, answer] = await mockClient.sendMessage('What happened here?', {
      ...AUTO,
      attachment: { kind: 'metric', metric: 'resting_hr' },
    });
    expect(answer.answeredBy).toBe('recovery');
  });

  it('rejects the nutrition expert while it is unavailable', async () => {
    await expect(
      mockClient.sendMessage('How much protein do I eat?', { expert: 'nutrition', depth: 'quick' }),
    ).rejects.toThrow('not available');
  });

  it('answers questions without a topic generally', async () => {
    const [, answer] = await mockClient.sendMessage('Hello', AUTO);
    expect(answer.answeredBy).toBe('general');
    expect(answer.evidenceIds).toEqual([]);
  });

  it('approves a suggested reminder at the version shown, and refuses a stale one', async () => {
    const [suggested] = (await mockClient.getReminders()).filter((r) => r.status === 'proposed');
    const approved = await mockClient.changeReminder(suggested.id, {
      version: suggested.version,
      status: 'active',
    });
    expect(approved.status).toBe('active');
    expect(approved.nextDueAt).not.toBeNull();
    await expect(
      mockClient.changeReminder(suggested.id, { version: suggested.version, status: 'paused' }),
    ).rejects.toThrow('changed');
  });

  it('creates reminders like the backend, refusing bad ones', async () => {
    const created = await mockClient.createReminder({
      title: 'Stretch',
      message: '',
      schedule: { kind: 'weekly', time: '07:30', weekdays: [5, 6] },
      channels: ['in_app'],
    });
    expect(created.status).toBe('active');
    expect(created.scheduleText).toBe('Weekends at 07:30');
    await expect(
      mockClient.createReminder({
        ...created,
        schedule: { kind: 'once', date: '2020-01-01', time: '07:00' },
      }),
    ).rejects.toThrow('already passed');
    await expect(mockClient.createReminder({ ...created, channels: [] })).rejects.toThrow('Choose');
  });

  it('keeps an inbox with an unread count', async () => {
    const before = await mockClient.getNotifications();
    expect(before.unread).toBeGreaterThan(0);
    await mockClient.readAllNotifications();
    expect((await mockClient.getNotifications()).unread).toBe(0);
  });

  it('saves notification settings and rejects invalid limits', async () => {
    const settings = { quietHours: null, maxPerDay: 3, email: false };
    const saved = await mockClient.updateNotificationSettings(settings);
    expect(saved).toEqual(settings);
    expect(await mockClient.getNotificationSettings()).toEqual(saved);
    await expect(
      mockClient.updateNotificationSettings({ ...settings, maxPerDay: 0 }),
    ).rejects.toThrow('between 1 and 10');
  });

  it('keeps the one-night message off until the person turns it on', async () => {
    expect(await mockClient.getUnusualNight()).toEqual({ enabled: false });
    expect(await mockClient.setUnusualNight({ enabled: true })).toEqual({ enabled: true });
    expect(await mockClient.getUnusualNight()).toEqual({ enabled: true });
    await mockClient.setUnusualNight({ enabled: false });
    expect(await mockClient.getUnusualNight()).toEqual({ enabled: false });
  });

  it('remembers answers to context questions', async () => {
    await mockClient.answerQuestion('q_shift', 'Exams');
    const report = await mockClient.getLatestReport();
    expect(report.questions.find((q) => q.id === 'q_shift')?.answer).toBe('Exams');
  });

  it('returns copies so callers cannot change stored data', async () => {
    const first = await mockClient.getReminders();
    first[0].title = 'Changed by the caller';
    const second = await mockClient.getReminders();
    expect(second[0].title).not.toBe('Changed by the caller');
  });
});

describe('days', () => {
  it('serves the latest day with a usual range and two weeks for each metric', async () => {
    const day = await mockClient.getDay('latest');
    expect(day.date).toBe(day.last);
    expect(day.partial).toBe(true);
    const steps = day.metrics.find((m) => m.metric === 'steps')!;
    expect(steps.usual!.low).toBeLessThanOrEqual(steps.usual!.high);
    expect(steps.recent).toHaveLength(14);
    const earlier = await mockClient.getDay(day.first);
    expect(earlier.partial).toBe(false);
    expect(earlier.metrics[0].usual).toBeNull(); // nothing before the first day
    await expect(mockClient.getDay('2000-01-01')).rejects.toMatchObject({ status: 404 });
  });

  it('serves strain and stress with the day, and their days as metrics', async () => {
    const day = await mockClient.getDay('latest');
    expect(day.strain!.score).toBeLessThanOrEqual(21);
    expect(['light', 'moderate', 'high', 'all_out']).toContain(day.strain!.band);
    expect(day.stress!.score).toBeGreaterThanOrEqual(0);
    const stress = await mockClient.getMetricSeries('stress_score', { days: 7 });
    expect(stress.points).toHaveLength(7);
  });

  it('serves a metric for the days asked for, ending on the day asked for', async () => {
    const { last } = await mockClient.getDay('latest');
    const series = await mockClient.getMetricSeries('resting_hr', { days: 7 });
    expect(series.points).toHaveLength(7);
    expect(series.points.at(-1)!.date).toBe(last);
    await expect(mockClient.getMetricSeries('made_up', { days: 7 })).rejects.toMatchObject({
      status: 404,
    });
  });
});

describe('conversations', () => {
  const OPTIONS = { expert: 'auto' as const, depth: 'quick' as const };

  it('keeps each chat apart, names it by its first question, and deletes it with its messages', async () => {
    const first = await mockClient.createConversation();
    expect(first.title).toBe('New chat');
    await mockClient.sendMessage('How   did I\nsleep?', { ...OPTIONS, conversationId: first.id });
    const second = await mockClient.createConversation();
    await mockClient.sendMessage('Steps this week?', { ...OPTIONS, conversationId: second.id });

    const list = await mockClient.getConversations();
    expect(list[0]).toMatchObject({ id: second.id, title: 'Steps this week?', messages: 2 });
    expect(list.find((c) => c.id === first.id)?.title).toBe('How did I sleep?');
    const sleep = await mockClient.getChat(first.id);
    expect(sleep.map((m) => m.text)[0]).toBe('How   did I\nsleep?');
    expect(sleep.every((m) => m.conversationId === first.id)).toBe(true);
    expect((await mockClient.getChat())[0].text).toBe('Steps this week?'); // the latest

    await mockClient.updateConversation(first.id, { title: 'Sleep' });
    await mockClient.deleteConversation(second.id);
    const left = await mockClient.getConversations();
    expect(left.map((c) => c.title)).toContain('Sleep');
    expect(left.some((c) => c.id === second.id)).toBe(false);
    await expect(mockClient.getChat(second.id)).rejects.toMatchObject({ status: 404 });
  });
});

describe('editing and organising chats', () => {
  const OPTIONS = { expert: 'auto' as const, depth: 'quick' as const };

  it('lists pinned chats first', async () => {
    const older = await mockClient.createConversation();
    await mockClient.sendMessage('Older', { ...OPTIONS, conversationId: older.id });
    const newer = await mockClient.createConversation();
    await mockClient.sendMessage('Newer', { ...OPTIONS, conversationId: newer.id });
    await mockClient.updateConversation(older.id, { pinned: true });
    const list = await mockClient.getConversations();
    expect(list[0]).toMatchObject({ id: older.id, pinned: true });
  });

  it('replaces an edited question and what followed it, in its own chat', async () => {
    const chat = await mockClient.createConversation();
    const [first] = await mockClient.sendMessage('How did I sleep?', {
      ...OPTIONS,
      conversationId: chat.id,
    });
    await mockClient.sendMessage('And on weekends?', { ...OPTIONS, conversationId: chat.id });
    const edited = await mockClient.sendMessage('How did I sleep in October?', {
      ...OPTIONS,
      replaces: first.id,
    });
    expect(edited[0].conversationId).toBe(chat.id);
    const texts = (await mockClient.getChat(chat.id)).map((m) => m.text);
    expect(texts[0]).toBe('How did I sleep in October?');
    expect(texts).toHaveLength(2);
    const answer = (await mockClient.getChat(chat.id))[1];
    await expect(
      mockClient.sendMessage('Again', { ...OPTIONS, replaces: answer.id }),
    ).rejects.toMatchObject({ status: 404 }); // an answer is not a question
  });
});

describe('the rest of Today', () => {
  it("saves only today's check-in, with a rating from 1 to 5", async () => {
    const { last } = await mockClient.getDay('latest');
    expect(await mockClient.getCheckIn(last)).toBeNull();
    await mockClient.saveCheckIn({ day: last, rating: 4, tags: ['stress'] });
    expect(await mockClient.getCheckIn(last)).toEqual({ day: last, rating: 4, tags: ['stress'] });
    await expect(mockClient.saveCheckIn({ day: last, rating: 6, tags: [] })).rejects.toMatchObject({
      status: 422,
    });
    await expect(
      mockClient.saveCheckIn({ day: '2000-01-01', rating: 3, tags: [] }),
    ).rejects.toMatchObject({ code: 'invalid_checkin' });
  });

  it('serves a day with its recovery, workouts and 24 hours of steps', async () => {
    const day = await mockClient.getDay('latest');
    expect(day.recovery?.score).toBeGreaterThan(0);
    expect((await mockClient.getHourlySteps(day.last)).steps).toHaveLength(24);
    const { workouts } = await mockClient.getWorkouts(day.last);
    expect(workouts[0]).toMatchObject({ exerciseType: 'WALKING', activeSeconds: 2100 });
  });
});

describe('teams', () => {
  it('previews, joins with the consent read, shares levels after a second consent, and leaves', async () => {
    await expect(mockClient.previewTeam('NOPE')).rejects.toMatchObject({ code: 'unknown_code' });
    const preview = await mockClient.previewTeam('demo-2345'); // typed loosely
    expect(preview.team).toBe('Design');
    expect(preview.consent).toContain('at least 5 people');
    await expect(mockClient.joinTeam('DEMO2345', 'old')).rejects.toMatchObject({
      code: 'consent_changed',
    });
    const joined = await mockClient.joinTeam('DEMO2345', preview.consentVersion);
    expect(joined.shareLevels).toBe(false);
    await expect(mockClient.joinTeam('DEMO2345', preview.consentVersion)).rejects.toMatchObject({
      code: 'already_member',
    });
    await expect(mockClient.shareTeamLevels(joined.teamId, true)).rejects.toMatchObject({
      code: 'consent_changed',
    });
    const shared = await mockClient.shareTeamLevels(
      joined.teamId,
      true,
      joined.levelsConsentVersion,
    );
    expect(shared.shareLevels).toBe(true);
    expect((await mockClient.getMyTeams())[0].shareLevels).toBe(true);
    await mockClient.leaveTeam(joined.teamId);
    expect(await mockClient.getMyTeams()).toEqual([]);
  });
});

describe('reminders through the chat', () => {
  it('prepares a reminder to tap on, off until it is set', async () => {
    const [, answer] = await mockClient.sendMessage(
      'Remind me every weeknight at 22:30 to wind down',
      AUTO,
    );
    const [id] = answer.reminderIds ?? [];
    const reminder = (await mockClient.getReminders()).find((r) => r.id === id);
    expect(reminder?.status).toBe('proposed');
    expect(reminder?.scheduleText).toBe('Weeknights at 22:30');
    expect(reminder?.title).toBe('Wind down');
    const set = await mockClient.changeReminder(id, {
      version: reminder!.version,
      status: 'active',
    });
    expect(set.nextDueAt).not.toBeNull();
  });
});

describe('alerts', () => {
  it('asks whether an alert was useful and keeps the answer', async () => {
    const alert = (await mockClient.getNotifications()).items.find((n) => n.alarmId);
    expect(alert?.alarmFeedback).toBeNull();
    await mockClient.sendAlarmFeedback(alert!.alarmId!, false);
    const after = (await mockClient.getNotifications()).items.find((n) => n.id === alert!.id);
    expect(after?.alarmFeedback).toBe('not_useful');
  });

  it('keeps alert settings', async () => {
    const changed = {
      enabled: true,
      mutedKinds: ['finding' as const],
      sensitivity: 'fewer' as const,
    };
    expect(await mockClient.updateAlarmSettings(changed)).toEqual(changed);
    expect(await mockClient.getAlarmSettings()).toEqual(changed);
  });
});

describe('memory', () => {
  it('moves a fact from waiting to kept when the person keeps it', async () => {
    const before = await mockClient.getMemory();
    const [fact] = before.waiting;
    await mockClient.decideMemory(fact.id, true);
    const after = await mockClient.getMemory();
    expect(after.waiting.map((f) => f.id)).not.toContain(fact.id);
    expect(after.kept.map((f) => f.id)).toContain(fact.id);
    await expect(mockClient.decideMemory(fact.id, true)).rejects.toMatchObject({ status: 422 });
  });

  it('deletes a kept fact only when its forget card is tapped', async () => {
    const card = (await mockClient.getMemory()).waiting.find((f) => f.action === 'forget');
    expect(card?.forgets).toBeTruthy();
    const target = card!.forgets!;
    expect((await mockClient.getMemory()).kept.map((f) => f.id)).toContain(target);
    await mockClient.decideMemory(card!.id, true);
    const after = await mockClient.getMemory();
    expect(after.kept.map((f) => f.id)).not.toContain(target);
    expect(after.waiting.map((f) => f.id)).not.toContain(card!.id);
  });

  it('refuses a medical rewording, and forgets on request', async () => {
    const [fact] = (await mockClient.getMemory()).kept;
    await expect(mockClient.rewordMemory(fact.id, 'Has insomnia')).rejects.toMatchObject({
      status: 422,
    });
    expect((await mockClient.rewordMemory(fact.id, 'Goes to bed early')).text).toBe(
      'Goes to bed early',
    );
    await mockClient.forgetMemory(fact.id);
    await expect(mockClient.forgetMemory(fact.id)).rejects.toMatchObject({ status: 404 });
  });

  it('asks about what the person asked to have remembered', async () => {
    await mockClient.sendMessage('Please remember that I train on Sundays', {
      expert: 'auto',
      depth: 'quick',
    });
    const { waiting } = await mockClient.getMemory();
    expect(waiting.map((f) => f.text)).toContain('I train on Sundays');
  });
});

describe('the team agent in the mock', () => {
  async function teamId(): Promise<string> {
    const signed = await mockClient.logIn(DEMO_SUPERVISOR);
    await saveToken(signed.token);
    const teams = await mockClient.getTeams();
    return (teams[0] ?? (await mockClient.createTeam('Design'))).id;
  }

  it('labels each finding with its own baseline and opens its evidence only in its report', async () => {
    const id = await teamId();
    const report = await mockClient.makeTeamReport(id);
    const [finding] = report.findings ?? [];
    expect(finding.label).toBe('Sustained change');
    expect((finding.baseline?.end ?? '9') < report.week.start).toBe(true);
    expect(report.weekly?.label).toBe('This week vs. the previous four weeks');
    const record = await mockClient.getTeamEvidence(id, report.week.start, finding.evidenceId);
    expect(record).toMatchObject({ label: 'Sustained change', baseline: finding.baseline });
    expect(JSON.stringify(record)).not.toMatch(/q1|q3|@/);
    const weekly = await mockClient.getTeamEvidence(id, report.week.start, 'e_bedtime_hour');
    expect(weekly.label).toBe('This week vs. the previous four weeks');
    await expect(
      mockClient.getTeamEvidence(id, report.week.start, 'e_weekday_sleep'),
    ).rejects.toThrow(/no such evidence/);
    await expect(mockClient.getTeamEvidence(id, '2020-01-06', finding.evidenceId)).rejects.toThrow(
      /no such evidence/,
    );
  });

  it('keeps a team event as its type and dates, with the memo for the supervisor only', async () => {
    const id = await teamId();
    const note = await mockClient.addTeamNote(id, {
      category: 'offsite',
      startsOn: '2026-11-30',
      endsOn: '2026-12-02',
      memo: '  Lake  house ',
    });
    expect(note.label).toBe('Team offsite, Nov 30 to Dec 2');
    expect(note.memo).toBe('Lake house');
    expect((await mockClient.getTeamNotes(id)).map((n) => n.id)).toContain(note.id);
    // The fields are checked, never the memo's words: what it says decides nothing.
    const said = await mockClient.addTeamNote(id, {
      category: 'deadline',
      startsOn: '2026-11-03',
      memo: 'Sara has a cold',
    });
    expect(said.label).toBe('Team deadline, Nov 3');
    await expect(
      mockClient.addTeamNote(id, {
        category: 'deadline',
        startsOn: '2026-11-05',
        endsOn: '2026-11-03',
      }),
    ).rejects.toThrow(/ends before/);
    await mockClient.deleteTeamNote(id, note.id);
    expect((await mockClient.getTeamNotes(id)).map((n) => n.id)).not.toContain(note.id);
  });

  it('starts a change from the playbook, approved as made, and lists it first', async () => {
    const id = await teamId();
    const plays = await mockClient.getTeamPlaybook(id);
    expect(plays.map((p) => p.id)).toEqual([
      'evening_boundary',
      'meeting_free_day',
      'meeting_breaks',
      'step_goal',
    ]);
    const { action, membersTold } = await mockClient.planTeamChange(id, { play: 'meeting_breaks' });
    expect(action).toMatchObject({
      status: 'approved',
      source: 'supervisor',
      metric: 'stress_score',
    });
    expect(membersTold).toBeGreaterThan(0);
    expect((await mockClient.getTeamActions(id))[0].id).toBe(action.id);
  });

  it('refuses to plan a change already on record for overlapping days', async () => {
    const id = await teamId();
    const before = (await mockClient.getTeamActions(id)).length;
    await mockClient.planTeamChange(id, { play: 'step_goal' });
    await expect(mockClient.planTeamChange(id, { play: 'step_goal' })).rejects.toMatchObject({
      code: 'duplicate_change',
      status: 409,
    });
    expect((await mockClient.getTeamActions(id)).length).toBe(before + 1);
  });

  it('refuses a change of their own that is incomplete, personal or too long', async () => {
    const id = await teamId();
    await expect(mockClient.planTeamChange(id, { play: 'custom', title: 'Rest' })).rejects.toThrow(
      /needs a title/,
    );
    await expect(
      mockClient.planTeamChange(id, {
        play: 'custom',
        title: 'Rest',
        body: 'She takes Friday off',
        metric: 'strain',
      }),
    ).rejects.toThrow(/Not planned/);
    await expect(mockClient.planTeamChange(id, { play: 'step_goal', days: 60 })).rejects.toThrow(
      /7 to 28 days/,
    );
  });

  it('shows a change recorded in a chat as waiting, untracked', async () => {
    const id = await teamId();
    const waiting = (await mockClient.getTeamActions(id)).find((a) => a.status === 'proposed');
    expect(waiting?.source).toBe('assistant');
    expect(waiting?.metric).toBeNull();
  });

  it('asks whether a started change was tried, apart from approval', async () => {
    const id = await teamId();
    const actions = await mockClient.getTeamActions(id);
    const running = actions.find((a) => a.id === 'act-running')!;
    const waiting = actions.find((a) => a.status === 'proposed')!;
    await expect(mockClient.setTeamImplementation(id, waiting.id, true)).rejects.toMatchObject({
      code: 'not_approved',
    });
    expect((await mockClient.setTeamImplementation(id, running.id, false)).implementation).toBe(
      'not_tried',
    );
    expect((await mockClient.setTeamImplementation(id, running.id, null)).implementation).toBeNull();
  });

  it('says what followed an ended change without a judgement', async () => {
    const id = await teamId();
    const result = (await mockClient.getTeamActions(id)).find((a) => a.result)?.result;
    expect(result?.outcome).toBe('above');
    expect(result?.text).not.toMatch(/better|worse|rose|fell|worked/i);
    expect(result?.caveats.join(' ')).toMatch(/rebound/);
  });
});

describe('mock night', () => {
  it('is one ordered, gapless night of five cycles, deep sleep early and REM late', () => {
    for (const date of ['2026-11-16', '2026-11-10', '2026-10-01']) {
      const night = mockNight(date);
      const times = night.stages.map((s) => [Date.parse(s.start), Date.parse(s.end)]);
      times.forEach(([start, end], i) => {
        expect(end).toBeGreaterThan(start);
        if (i) expect(start).toBe(times[i - 1][1]);
      });
      const hours = (times[times.length - 1][1] - times[0][0]) / 3_600_000;
      expect(hours).toBeGreaterThan(6);
      expect(hours).toBeLessThan(10);
      const minutes = (kind: string, half: 0 | 1) =>
        night.stages
          .filter((s, i) => s.stage === kind && (i < night.stages.length / 2 ? 0 : 1) === half)
          .reduce((sum, s) => sum + Date.parse(s.end) - Date.parse(s.start), 0);
      expect(minutes('deep', 0)).toBeGreaterThan(minutes('deep', 1));
      expect(minutes('rem', 1)).toBeGreaterThan(minutes('rem', 0));
      expect(new Date(night.end!).getDate()).toBe(Number(date.slice(8)));
    }
  });
});

describe('mock night and day', () => {
  it('starts the night at the day’s bedtime and lasts its time in bed', () => {
    const day = mockDay(isoDate(1));
    const value = (name: string) => day.metrics.find((m) => m.metric === name)!.value!;
    const night = mockNight(day.date);
    const start = new Date(night.start!);
    const minutesPastMidnight = start.getHours() * 60 + start.getMinutes();
    const bedtime = Math.round(value('bedtime_hour') * 60);
    expect((minutesPastMidnight - bedtime + 1440) % 1440).toBe(0);
    const length = (Date.parse(night.end!) - Date.parse(night.start!)) / 60_000;
    expect(Math.abs(length - value('time_in_bed'))).toBeLessThanOrEqual(night.stages.length);
  });
});

describe('mock team pulse', () => {
  it('keeps one answer from 1 to 5 for today and refuses anything else', async () => {
    await expect(mockClient.savePulse(9)).rejects.toThrow('1 to 5');
    const saved = await mockClient.savePulse(3);
    expect(saved.rating).toBe(3);
    expect((await mockClient.getPulse()).rating).toBe(3);
  });
  it('shows five whole weeks, oldest first, and no figure from too few people', () => {
    const { weeks, minimum } = mockTeamPulse();
    expect(weeks).toHaveLength(5);
    for (const week of weeks) {
      expect(week.mean === null || week.respondents >= minimum).toBe(true);
      const days = (Date.parse(week.end) - Date.parse(week.start)) / 86_400_000;
      expect(Math.round(days)).toBe(6);
    }
    expect(weeks[0].mean).toBeNull();
  });
});

describe('mock feedback', () => {
  it('refuses an empty note, keeps a real one, and lists it for the owner', async () => {
    const signed = await mockClient.logIn({
      email: 'demo@patterns.app',
      password: 'demo-password',
    });
    await saveToken(signed.token);
    await expect(mockClient.sendFeedback({ kind: 'feedback', text: '   ' })).rejects.toThrow(
      'Write a few words',
    );
    await mockClient.sendFeedback({ kind: 'feedback', text: 'Love the Today page' });
    const [latest] = await mockClient.getFeedback();
    expect(latest.text).toBe('Love the Today page');
    expect(latest.kind).toBe('feedback');
  });
});

describe('the team metric explorer in the mock', () => {
  async function teamId(): Promise<string> {
    const signed = await mockClient.logIn(DEMO_SUPERVISOR);
    await saveToken(signed.token);
    const teams = await mockClient.getTeams();
    return (teams[0] ?? (await mockClient.createTeam('Design'))).id;
  }

  it('offers daily metrics before a weekly report exists and withholds missing readings', async () => {
    const id = await teamId();
    const result = await mockClient.getDailyTeamMetrics(id);
    expect(result.partial).toBe(true);
    expect(result.metrics).toHaveLength(26);
    const sleep = result.metrics.find((row) => row.metric === 'sleep_minutes')!;
    expect(sleep.evidence.windows).toEqual([{ start: result.day, end: result.day }]);
    expect(sleep.evidence.sufficient).toBe(false);
    expect(sleep.evidence.stats).toEqual({});
    await expect(mockClient.getDailyTeamMetrics(id, '2099-01-01')).rejects.toMatchObject({
      code: 'future_day',
    });
  });

  it('has no figures for a week without a report, whose roster is not on record', async () => {
    const id = await teamId();
    const week = await mockClient.getTeamMetrics(id, '2020-01-06');
    expect(week.state).toBe('roster_unavailable');
    expect(week.categories).toEqual([]);
  });

  it('lists every metric by category with its change or why it has none', async () => {
    const id = await teamId();
    await mockClient.makeTeamReport(id);
    const week = await mockClient.getTeamMetrics(id);
    expect(week.categories.map((c) => c.name)).toEqual(['Sleep', 'Movement', 'Heart', 'Scores']);
    const rows = week.categories.flatMap((c) => c.subgroups.flatMap((g) => g.metrics));
    for (const row of rows) {
      expect(row.state === 'figure').toBe(!!row.change);
      expect(!row.withheld).toBe(row.state === 'figure'); // no figure always says why
    }
    // Actual zone minutes and weighted Active Zone Minutes are separate metrics.
    const heart = week.categories.find((c) => c.name === 'Heart')!;
    expect(heart.subgroups.map((g) => g.name)).toContain('Time in heart-rate zones');
    expect(heart.subgroups.map((g) => g.name)).toContain('Active Zone Minutes');
  });

  it('opens one metric with the list row’s evidence id, and refuses an unknown one', async () => {
    const id = await teamId();
    await mockClient.makeTeamReport(id);
    const week = await mockClient.getTeamMetrics(id);
    const rem = week.categories
      .flatMap((c) => c.subgroups.flatMap((g) => g.metrics))
      .find((m) => m.metric === 'rem_sleep_minutes')!;
    const record = await mockClient.getTeamMetric(id, week.week.start, 'rem_sleep_minutes');
    expect(record.evidenceId).toBe(rem.evidenceId);
    expect(record.week).toEqual(week.week);
    expect(record.baseline).toEqual(week.baseline);
    const efficiency = await mockClient.getTeamMetric(id, week.week.start, 'sleep_efficiency');
    expect(efficiency.derivation).toContain('Patterns-calculated');
    await expect(mockClient.getTeamMetric(id, week.week.start, 'nope')).rejects.toMatchObject({
      code: 'not_found',
    });
  });

  it('has no figures for a week in progress', async () => {
    const id = await teamId();
    const future = new Date(Date.now() + 7 * 86_400_000).toISOString().slice(0, 10);
    const week = await mockClient.getTeamMetrics(id, future);
    expect(week.state).toBe('week_not_over');
    expect(week.categories).toEqual([]);
  });
});
