// In-memory stand-in for the backend, used until the API exists. All values are made up.
import { logSignature, validateLog } from '@/lib/actionLog';
import { expertForMetric } from '@/lib/experts';
import { shortDate } from '@/lib/format';
import { EVENT_TYPES, eventLabel, isIsoDate } from '@/lib/events';
import { majorityText } from '@/lib/team';
import { describeSchedule, nextDue, validTime } from '@/lib/reminders';

import { ApiError } from './http';
import { getToken } from './token';
import type {
  MemoryFact,
  NightStages,
  FeedbackRow,
  OpsMetrics,
  AssistantAlertSharing,
  Who5Form,
  TeamSurveys,
  PulseToday,
  TeamPulse,
  AlarmSettings,
  AppNotification,
  AccessRequest,
  Account,
  ApiClient,
  Attachment,
  ChatMessage,
  CheckIn,
  ContextQuestion,
  Conversation,
  DataStatus,
  DayMetric,
  DaySummary,
  Depth,
  Evidence,
  Expert,
  Finding,
  GoogleStatus,
  HealthAction,
  HealthLog,
  ISODate,
  MetricSeries,
  NotificationSettings,
  UnusualNight,
  Point,
  Reminder,
  Usual,
  Report,
  SendOptions,
  SignedIn,
  Strain,
  TeamPreview,
  CalendarStatus,
  AccessTokenInfo,
  ConnectRequest,
  HarnessSubmission,
  Membership,
  TeamObserved,
  OwnCheckin,
  ReceivedCheckin,
  SupervisedTeam,
  PlanChange,
  TeamAction,
  TeamAlert,
  TeamPlay,
  TeamChatMessage,
  TeamNote,
  TeamFindingEvidence,
  TeamMetricEvidence,
  TeamMetricRow,
  TeamMetrics,
  TeamFindingView,
  TeamReport,
  HrTeam,
  RemovalReply,
} from './types';

const DAYS = 28;
const LATENCY_MS = 400;

/** "Nov 25", as the backend names a dated reading. */
function shortDay(daysAgo: number): string {
  const day = new Date();
  day.setDate(day.getDate() - daysAgo);
  return day.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
}

export function isoDate(daysAgo: number): ISODate {
  const date = new Date();
  date.setUTCDate(date.getUTCDate() - daysAgo);
  return date.toISOString().slice(0, 10);
}

// Small deterministic PRNG so the charts look the same on every reload.
function random(seed: number): () => number {
  let state = seed;
  return () => {
    state = (state * 1664525 + 1013904223) % 2 ** 32;
    return state / 2 ** 32;
  };
}

function series(
  seed: number,
  base: number,
  noise: number,
  shift: number,
  shiftDay: number,
): Point[] {
  const next = random(seed);
  return Array.from({ length: DAYS }, (_, i) => {
    const daysAgo = DAYS - 1 - i;
    const value = base + (next() - 0.5) * 2 * noise + (daysAgo < shiftDay ? shift : 0);
    return { date: isoDate(daysAgo), value: Math.round(value * 10) / 10 };
  });
}

// A made-up daily history for Today: [metric, typical value, day-to-day spread, decimals].
const HISTORY_DAYS = 120;
const DAILY: [string, number, number, number][] = [
  ['sleep_minutes', 445, 40, 0],
  ['time_in_bed', 490, 40, 0],
  ['sleep_efficiency', 91, 3, 0],
  ['bedtime_hour', 0.6, 0.6, 2],
  ['deep_sleep_minutes', 78, 15, 0],
  ['light_sleep_minutes', 255, 30, 0],
  ['rem_sleep_minutes', 98, 18, 0],
  ['awake_in_bed_minutes', 45, 12, 0],
  ['steps', 9200, 2800, 0],
  ['calories', 2480, 260, 0],
  ['distance_km', 6.8, 2, 2],
  ['active_zone_minutes', 34, 18, 0],
  ['lightly_active_minutes', 210, 40, 0],
  ['moderately_active_minutes', 22, 10, 0],
  ['very_active_minutes', 18, 12, 0],
  ['resting_hr', 58, 2, 0],
  ['hrv_ms', 46, 7, 1],
  ['respiratory_rate', 14.6, 0.6, 1],
  ['skin_temp_variation_c', 0, 0.3, 1],
  ['wear_minutes', 1320, 60, 0],
  ['hr_zone_light_minutes', 820, 90, 0],
  ['hr_zone_moderate_minutes', 26, 12, 0],
  ['hr_zone_vigorous_minutes', 9, 7, 0],
  ['hr_zone_peak_minutes', 1, 1, 0],
  ['recovery_score', 62, 15, 0],
  ['strain', 9, 5, 1],
  ['stress_score', 50, 20, 0],
];

function dailyValue(metric: number, daysAgo: number): number {
  const [, base, spread, decimals] = DAILY[metric];
  const value = base + (random(metric * 7919 + daysAgo * 104729)() - 0.5) * 2 * spread;
  return Math.round(Math.max(0, value) * 10 ** decimals) / 10 ** decimals;
}

function daysAgoOf(date: ISODate): number {
  return Math.round((Date.parse(isoDate(0)) - Date.parse(date)) / 86_400_000);
}

// The same usual range as the backend: the middle half of the 28 days before, at least 7 days.
function quantile(sorted: number[], q: number): number {
  const position = (sorted.length - 1) * q;
  const below = Math.floor(position);
  const above = Math.min(below + 1, sorted.length - 1);
  return sorted[below] + (sorted[above] - sorted[below]) * (position - below);
}

function mockUsual(metric: number, daysAgo: number): Usual | null {
  const values = Array.from({ length: 28 }, (_, i) => daysAgo + 1 + i)
    .filter((ago) => ago < HISTORY_DAYS)
    .map((ago) => dailyValue(metric, ago))
    .sort((a, b) => a - b);
  if (values.length < 7) return null;
  const round = (v: number) => Math.round(v * 100) / 100;
  return {
    median: round(quantile(values, 0.5)),
    low: round(quantile(values, 0.25)),
    high: round(quantile(values, 0.75)),
    days: values.length,
  };
}

let checkIns: CheckIn[] = [];
// The demo person is in a team, so the nightly question is asked; answers kept by day.
const pulseAnswers = new Map<ISODate, number>();
const PULSE_QUESTION = 'How demanding was your day?';
const PULSE_SCALE = ['Light', 'Easy', 'Moderate', 'Heavy', 'Very heavy'];

function mockPulse(): PulseToday {
  return {
    asked: true,
    day: isoDate(0),
    question: PULSE_QUESTION,
    scale: PULSE_SCALE,
    rating: pulseAnswers.get(isoDate(0)) ?? null,
  };
}

const mockFeedback: FeedbackRow[] = [];

const spread = (median: number, n: number) => ({
  n,
  mean: median * 1.1,
  median,
  p90: median * 2,
  max: median * 3,
});

/** Made-up operations numbers for the demo owner: a small pilot, a few answers a day. */
export function mockOpsMetrics(days: number): OpsMetrics {
  const series = Array.from({ length: days }, (_, i) => {
    const answers = 6 + ((i * 7) % 9);
    return {
      day: isoDate(days - 1 - i),
      questions: answers,
      answers,
      successRate: 0.88 + ((i * 3) % 10) / 100,
      medianLatencyS: 6 + ((i * 5) % 7) / 2,
      thumbsUp: 2 + (i % 3),
      thumbsDown: i % 4 === 0 ? 1 : 0,
      costUsd: Math.round(answers * 0.011 * 1000) / 1000,
    };
  });
  const answers = series.reduce((sum, d) => sum + d.answers, 0);
  return {
    period: { since: isoDate(days - 1), until: isoDate(0), days },
    madeAt: new Date().toISOString(),
    people: { approved: 8, withData: 7, askedThisPeriod: 6, waitingForApproval: 1 },
    chat: {
      questions: answers,
      answers,
      outcomes: { answered: answers - 9, answered_in_part: 4, refused: 3, failed_checks: 2 },
      successRate: 0.93,
      refusalRate: 0.04,
      latencyS: spread(7.2, answers),
      modelS: spread(5.1, answers),
      toolCalls: spread(3, answers),
      withToolErrors: 2,
      rejectedClaims: 11,
      questionTypes: { lookup: 40, change: 22, why: 12, coaching: 9, chat: 7 },
      costUsd: {
        total: series.reduce((s, d) => s + d.costUsd, 0),
        perAnswer: spread(0.011, answers),
        perPersonPerDay: 0.08,
      },
      thumbs: { rated: 30, up: 26, down: 4, upRate: 0.87 },
    },
    days: series,
    spend: {
      todayUsd: 0.62,
      todayCapUsd: 5,
      highestPersonTodayUsd: 0.21,
      personCapUsd: 0.5,
      peopleAtTheirCapToday: 0,
      allTimeUsd: 4.1,
      allTimeCapUsd: 50,
    },
    accuracy: { claims: 120, checked: 64, agree: 61, agreement: 0.95 },
    recall: { questionsChecked: 14, changesFoundByKey: 18, recall: 0.78 },
    syncs: {
      runs: 96,
      successRate: 0.98,
      seconds: spread(4.2, 94),
      connected: 7,
      reconnectNeeded: 1,
    },
    engagement: {
      checkIns: 5 * days,
      checkInRate: 0.62,
      teamMembers: 8,
      eveningAnswers: 4 * days,
      eveningRate: 0.5,
    },
  };
}

/** Five full weeks, the last one heavier, the first with too few answers to show. */
export function mockTeamPulse(): TeamPulse {
  const lastStart = new Date();
  lastStart.setDate(lastStart.getDate() - ((lastStart.getDay() + 6) % 7) - 7);
  const day = (offset: number) => {
    const d = new Date(lastStart);
    d.setDate(d.getDate() + offset);
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}` as ISODate;
  };
  const means = [null, 2.6, 2.8, 2.7, 3.6];
  const respondents = [3, 6, 7, 6, 7];
  return {
    question: PULSE_QUESTION,
    minimum: 5,
    weeks: means.map((mean, i) => ({
      start: day((i - 4) * 7),
      end: day((i - 4) * 7 + 6),
      respondents: respondents[i],
      mean,
    })),
  };
}

export function mockDay(date: ISODate): DaySummary {
  const ago = daysAgoOf(date);
  if (ago < 0 || ago >= HISTORY_DAYS) {
    throw new ApiError('There is no data for that day.', 'no_data', 404);
  }
  const metrics = DAILY.map<DayMetric>(([metric], index) => ({
    metric,
    value: dailyValue(index, ago),
    usual: mockUsual(index, ago),
    recent: Array.from({ length: 14 }, (_, i) => ago + 13 - i).map((a) =>
      a < HISTORY_DAYS ? dailyValue(index, a) : null,
    ),
  }));
  const valueOf = (name: string) => metrics.find((m) => m.metric === name)!.value!;
  return {
    date,
    partial: ago === 0,
    lowWear: false,
    first: isoDate(HISTORY_DAYS - 1),
    last: isoDate(0),
    metrics,
    recovery: { score: 64, parts: { hrv_ms: 71, resting_hr: 58, sleep_minutes: 63 } },
    strain: mockStrain(valueOf('strain')),
    stress: {
      score: valueOf('stress_score'),
      parts: { daytime_heart_rate: 62, hrv_ms: 48, resting_hr: 55, sleep_minutes: 51 },
    },
  };
}

/** The strain the backend would report for a score, with its band and the load behind it. */
function mockStrain(score: number): Strain {
  const band = score >= 18 ? 'all_out' : score >= 14 ? 'high' : score >= 10 ? 'moderate' : 'light';
  const load = Math.round(-200 * Math.log(1 - score / 21) * 10) / 10;
  return { score, band, load, method: 'zones' };
}

function mockSeries(metric: string, days: number, end?: ISODate): MetricSeries {
  const index = DAILY.findIndex(([name]) => name === metric);
  if (index === -1) throw new ApiError('There is no such metric.', 'unknown_metric', 404);
  const endAgo = Math.max(0, end ? daysAgoOf(end) : 0);
  return {
    metric,
    points: Array.from({ length: days }, (_, i) => endAgo + days - 1 - i).map((ago) => ({
      date: isoDate(ago),
      value: ago < HISTORY_DAYS ? dailyValue(index, ago) : null,
    })),
    usual: mockUsual(index, endAgo),
  };
}

const recent = { start: isoDate(13), end: isoDate(0) };
const baseline = { start: isoDate(27), end: isoDate(14) };

const evidence: Record<string, Evidence> = {
  e_passage: {
    id: 'e_passage',
    tool: 'knowledge',
    metrics: [],
    windows: [],
    n: 1,
    sufficient: true,
    stats: {
      title: 'Plank',
      text: 'Lie face down, then lift yourself onto your forearms and toes. Keep your body in a straight line and hold still.',
      source: 'free-exercise-db',
      url: 'https://example.com',
    },
  },
  ev_eff: {
    id: 'ev_eff',
    tool: 'compare_windows',
    metrics: ['sleep_efficiency'],
    windows: [recent, baseline],
    n: 27,
    sufficient: true,
    stats: {
      mean_recent: 86.1,
      mean_baseline: 91.6,
      difference: -5.5,
      pct_change: -6.0,
      cliffs_delta: -0.71,
      p_value: 0.0008,
    },
  },
  ev_bed: {
    id: 'ev_bed',
    tool: 'compare_windows',
    metrics: ['bedtime_hour'],
    windows: [recent, baseline],
    n: 27,
    sufficient: true,
    stats: {
      mean_recent: 0.4,
      mean_baseline: -0.45,
      difference: 0.85,
      cliffs_delta: 0.64,
      p_value: 0.002,
    },
  },
  ev_corr: {
    id: 'ev_corr',
    tool: 'correlate',
    metrics: ['bedtime_hour', 'sleep_efficiency'],
    windows: [{ start: isoDate(27), end: isoDate(0) }],
    n: 27,
    sufficient: true,
    stats: { lags_tested: 3, best_lag: 0, rho: -0.58, p_value: 0.0015, p_value_adjusted: 0.0045 },
  },
  ev_steps: {
    id: 'ev_steps',
    tool: 'trend',
    metrics: ['steps'],
    windows: [{ start: isoDate(27), end: isoDate(0) }],
    n: 28,
    sufficient: true,
    stats: {
      slope_per_day: 61.2,
      slope_low: 22.5,
      slope_high: 98.0,
      change_over_window: 1652,
      kendall_tau: 0.33,
      p_value: 0.013,
    },
  },
  ev_hrv: {
    id: 'ev_hrv',
    tool: 'compare_windows',
    metrics: ['hrv_ms'],
    windows: [recent, baseline],
    n: 26,
    sufficient: true,
    stats: {
      mean_recent: 48.2,
      mean_baseline: 55.9,
      difference: -7.7,
      pct_change: -13.8,
      cliffs_delta: -0.52,
      p_value: 0.011,
    },
  },
};

const findings: Finding[] = [
  {
    id: 'f_eff',
    title: 'Sleep efficiency dropped',
    summary:
      'Your sleep efficiency averaged 86% over the last two weeks, down from 92% the two weeks before.',
    metric: 'sleep_efficiency',
    unit: '%',
    direction: 'down',
    change: '-6%',
    series: series(1, 91.5, 2.5, -5.5, 14),
    highlight: recent,
    evidenceIds: ['ev_eff'],
  },
  {
    id: 'f_bed',
    title: 'Bedtime moved later',
    summary:
      'You went to bed about 50 minutes later on average, and later nights went with lower sleep efficiency.',
    metric: 'bedtime_hour',
    unit: 'h',
    direction: 'up',
    change: '+50 min',
    series: series(2, -0.45, 0.5, 0.85, 14),
    highlight: recent,
    evidenceIds: ['ev_bed', 'ev_corr'],
  },
  {
    id: 'f_steps',
    title: 'Steps trending up',
    summary:
      'Daily steps rose by about 60 a day over the last four weeks, around 1,650 more per day overall.',
    metric: 'steps',
    unit: 'steps',
    direction: 'up',
    change: '+1,650/day',
    series: series(3, 8200, 1400, 0, 0).map((point, i) => ({
      ...point,
      value: Math.round((point.value ?? 0) + i * 61),
    })),
    evidenceIds: ['ev_steps'],
  },
];

let questions: ContextQuestion[] = [
  {
    id: 'q_shift',
    prompt: `Your bedtime shifted around ${shortDate(isoDate(14))}. Did something change?`,
    date: isoDate(14),
    options: ['Travel', 'Work schedule', 'Exams', 'Training', 'Nothing'],
    answer: null,
  },
];

// Reminders, as the backend keeps them: the agent's suggestion waits for approval.
function mockReminder(
  fields: Pick<Reminder, 'id' | 'title' | 'message' | 'schedule' | 'status' | 'source'> &
    Partial<Reminder>,
): Reminder {
  const active = fields.status === 'active';
  return {
    channels: ['in_app', 'email'],
    reason: null,
    evidenceId: null,
    timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
    version: 1,
    createdAt: new Date().toISOString(),
    ...fields,
    scheduleText: describeSchedule(fields.schedule),
    nextDueAt: active ? (nextDue(fields.schedule)?.toISOString() ?? null) : null,
  };
}

let reminders: Reminder[] = [
  mockReminder({
    id: 'r_wind',
    title: 'Wind down',
    message: 'Time to start winding down for bed.',
    schedule: { kind: 'weekly', time: '23:00', weekdays: [0, 1, 2, 3, 4] },
    status: 'proposed',
    source: 'agent',
    reason: 'Later bedtimes went with lower sleep efficiency over the last four weeks.',
    evidenceId: null,
    channels: ['in_app'],
  }),
  mockReminder({
    id: 'r_stretch',
    title: 'Stretch',
    message: 'Ten minutes of stretching before dinner.',
    schedule: { kind: 'weekly', time: '18:30', weekdays: [0, 2, 4] },
    status: 'active',
    source: 'person',
  }),
];

let inbox: AppNotification[] = [
  {
    id: 'n_stretch',
    kind: 'reminder',
    title: 'Stretch',
    body: 'Ten minutes of stretching before dinner.',
    link: '/reminders',
    alarmId: null,
    alarmFeedback: null,
    factId: null,
    createdAt: new Date(Date.now() - 2 * 3600_000).toISOString(),
    readAt: null,
  },
  {
    id: 'n_alarm',
    kind: 'alarm',
    title: 'Time asleep well below your usual',
    body: "Last night's time asleep sat well under your usual range of 6 h 50 min to 7 h 30 min.",
    link: '/reminders',
    alarmId: 'a_sleep',
    alarmFeedback: null,
    factId: null,
    createdAt: new Date(Date.now() - 40 * 60_000).toISOString(),
    readAt: null,
  },
];

// Made-up memory, shaped like the backend's: `waiting` and `kept` follow the person's taps.
let facts: MemoryFact[] = [
  {
    id: 'f_goal',
    kind: 'goal',
    text: 'Wants to be in bed earlier on weeknights',
    status: 'approved',
    action: 'keep',
    forgets: null,
    start: null,
    end: null,
    createdAt: new Date(Date.now() - 12 * 86_400_000).toISOString(),
  },
  {
    id: 'f_exams',
    kind: 'event',
    text: 'Exams',
    status: 'proposed',
    action: 'keep',
    forgets: null,
    start: isoDate(-3),
    end: isoDate(-8),
    createdAt: new Date(Date.now() - 3600_000).toISOString(),
  },
  {
    id: 'f_once',
    kind: 'routine',
    text: 'Trains on Tuesdays',
    status: 'candidate',
    action: 'keep',
    forgets: null,
    start: null,
    end: null,
    createdAt: new Date(Date.now() - 3 * 86_400_000).toISOString(),
  },
  {
    // A card asking to forget the goal above: nothing goes until the person taps Forget.
    id: 'f_forget_goal',
    kind: 'goal',
    text: 'Wants to be in bed earlier on weeknights',
    status: 'proposed',
    action: 'forget',
    forgets: 'f_goal',
    start: null,
    end: null,
    createdAt: new Date(Date.now() - 600_000).toISOString(),
  },
];
let interests = [{ topic: 'bedtime_hour', label: 'bedtime' }];
let episodes = [
  { id: 'e_bed', day: isoDate(9), text: 'Later bedtimes went with lower sleep efficiency.' },
];

function factWith(id: string): MemoryFact {
  const found = facts.find((f) => f.id === id);
  if (!found) throw new ApiError('There is no such fact.', 'not_found', 404);
  return found;
}

let alarmSettings: AlarmSettings = { enabled: true, mutedKinds: [], sensitivity: 'normal' };

let chat: ChatMessage[] = [];

let unusualNight: UnusualNight = { enabled: false }; // off until the person turns it on

let notificationSettings: NotificationSettings = {
  quietHours: { start: '22:00', end: '07:00' },
  maxPerDay: 3,
  email: true,
};

/** Like the agent with `propose_reminder`: "remind me … at 22:30 …" becomes a proposal. */
function proposeReminder(text: string): Reminder | null {
  if (!/\bremind me\b/i.test(text)) return null;
  const clock = /\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b/i.exec(text);
  let hours = clock ? Number(clock[1]) % 24 : 22;
  if (clock?.[3]?.toLowerCase() === 'pm' && hours < 12) hours += 12;
  const time = `${String(hours).padStart(2, '0')}:${clock?.[2] ?? (clock ? '00' : '30')}`;
  const weekdays = /weeknight|weekday/i.test(text)
    ? [0, 1, 2, 3, 4]
    : /weekend/i.test(text)
      ? [5, 6]
      : [0, 1, 2, 3, 4, 5, 6];
  const what = /\bto (.+?)(?:\s+(?:at|every|on|tonight|tomorrow)\b|[.?!]|$)/i.exec(text)?.[1];
  const title = what ? what.charAt(0).toUpperCase() + what.slice(1, 60) : 'Reminder';
  const proposed = mockReminder({
    id: `r_${Date.now().toString(36)}`,
    title,
    message: what ? `Time to ${what}.` : '',
    schedule: { kind: 'weekly', time, weekdays },
    status: 'proposed',
    source: 'agent',
  });
  reminders = [proposed, ...reminders];
  return proposed;
}

function checkReminder(reminder: Pick<Reminder, 'title' | 'schedule' | 'channels'>) {
  if (!reminder.title.trim())
    throw new ApiError('A reminder needs a title.', 'invalid_reminder', 422);
  if (reminder.channels.length === 0) {
    throw new ApiError('Choose email, in the app, or both.', 'invalid_reminder', 422);
  }
  if (!validTime(reminder.schedule.time)) {
    throw new ApiError('That schedule is not valid.', 'invalid_reminder', 422);
  }
  if (reminder.schedule.kind === 'weekly' && reminder.schedule.weekdays.length === 0) {
    throw new ApiError('That schedule is not valid.', 'invalid_reminder', 422);
  }
  if (reminder.schedule.kind === 'once' && nextDue(reminder.schedule) === null) {
    throw new ApiError('That time has already passed.', 'in_the_past', 422);
  }
}

const MEDICAL =
  /\b(diagnos|disease|illness|sick|medic|medication|doctor|symptom|treat|apnea|afib|heart attack)/i;

// Stand-in for the router: keywords per expert. Ties go to the earlier expert in this list.
const TOPICS: [Expert, RegExp][] = [
  ['recovery', /recover|hrv|heart|resting|readiness|breath|respirat|temperature|tired/i],
  ['sleep', /sleep|bed|nap|\brem\b|deep|awake|efficien|night/i],
  ['activity', /step|walk|activ|exercise|workout|train|cardio|\brun|zone/i],
  ['nutrition', /\beat|food|meal|protein|carb|macro|nutri|diet/i],
];

/** Experts a question is about, most likely first. */
export function routeQuestion(text: string): Expert[] {
  return TOPICS.map(([expert, pattern]) => ({
    expert,
    hits: text.match(new RegExp(pattern.source, 'gi'))?.length ?? 0,
  }))
    .filter(({ hits }) => hits > 0)
    .sort((a, b) => b.hits - a.hits)
    .map(({ expert }) => expert);
}

function attachmentExpert(attachment: Attachment | undefined): Expert | undefined {
  if (!attachment) return undefined;
  const metric =
    attachment.kind === 'metric'
      ? attachment.metric
      : findings.find((f) => f.id === attachment.id)?.metric;
  return metric ? expertForMetric(metric) : undefined;
}

type Answer = Pick<ChatMessage, 'text' | 'evidenceIds' | 'sources'>;

function answerAbout(topic: Expert, depth: Depth, consulted: Expert[]): Answer {
  if (topic === 'sleep') {
    return depth === 'deep'
      ? {
          text: 'Sleep efficiency fell from 92% to 86% between the two halves of the last four weeks. Over the same period your bedtime moved about 50 minutes later, and nights with later bedtimes had lower efficiency. That is a correlation in your data, not proof that bedtime is the cause.',
          evidenceIds: ['ev_eff', 'ev_bed', 'ev_corr'],
        }
      : {
          text: 'Sleep efficiency fell from 92% to 86% over the last two weeks, while your bedtime moved about 50 minutes later.',
          evidenceIds: ['ev_eff', 'ev_bed'],
        };
  }
  if (topic === 'recovery') {
    const answer = {
      text: 'Your HRV averaged 48 ms over the last two weeks, down from 56 ms in the two weeks before.',
      evidenceIds: ['ev_hrv'],
    };
    if (consulted.includes('sleep')) {
      answer.text +=
        ' Over the same weeks your bedtime moved about 50 minutes later. Both changed together; the data does not show which caused which.';
      answer.evidenceIds.push('ev_bed');
    }
    return answer;
  }
  if (topic === 'activity') {
    return {
      text: 'Your steps have been rising steadily, by about 60 a day over four weeks, which adds up to around 1,650 more steps per day.',
      evidenceIds: ['ev_steps'],
      sources: [
        {
          title: 'How Much Exercise Do I Need?',
          source: 'MedlinePlus, National Library of Medicine',
          url: 'https://medlineplus.gov/howmuchexercisedoineed.html',
        },
      ],
    };
  }
  return {
    text: "I can't see any nutrition data yet. Once nutrition from Cronometer is imported, I can look at it alongside your sleep and activity.",
    evidenceIds: [],
  };
}

function reply(text: string, options: SendOptions): Omit<ChatMessage, 'id' | 'createdAt'> {
  // The scope check runs whatever expert was chosen, so choosing one cannot skip it.
  if (MEDICAL.test(text)) {
    return {
      role: 'assistant',
      text: "I can describe patterns in your Fitbit data, but I can't diagnose or give medical advice. For health concerns, please talk to a doctor.",
      evidenceIds: [],
      refused: true,
    };
  }
  // An attachment decides the topic; otherwise the question's keywords do.
  const fromAttachment = attachmentExpert(options.attachment);
  const topics = fromAttachment ? [fromAttachment] : routeQuestion(text);
  const chosen = options.expert === 'auto' ? undefined : options.expert;
  const lead = chosen ?? topics[0];

  if (!lead) {
    return {
      role: 'assistant',
      text: 'I can look into trends, changes between periods, and how your metrics relate, for example sleep, activity, heart rate or recovery. What would you like to know?',
      evidenceIds: [],
      answeredBy: 'general',
      routed: true,
    };
  }
  // The lead consults the other experts the question touches; a quick answer consults none.
  const consulted = options.depth === 'deep' ? topics.filter((t) => t !== lead) : [];
  // A chosen expert asked about another expert's metrics answers with what it consulted.
  const topic = chosen && topics.length > 0 && !topics.includes(chosen) ? topics[0] : lead;
  if (topic !== lead && !consulted.includes(topic)) consulted.push(topic);
  const unavailable = lead === 'nutrition';
  return {
    role: 'assistant',
    ...answerAbout(topic, options.depth, consulted),
    answeredBy: unavailable ? 'general' : lead,
    routed: !chosen,
    ...(consulted.length > 0 && { consulted }),
  };
}

function delay<T>(value: T): Promise<T> {
  return new Promise((resolve) => setTimeout(() => resolve(structuredClone(value)), LATENCY_MS));
}

// Like the backend: each chat is a conversation, named by its first question until renamed.
const NEW_CHAT = 'New chat';
let conversations: Conversation[] = [];
let nextConversation = 0;

function conversationTitle(text: string): string {
  const title = text.split(/\s+/).filter(Boolean).join(' ') || NEW_CHAT;
  return title.length <= 60 ? title : `${title.slice(0, 59).trimEnd()}…`;
}

function newConversation(): Conversation {
  const now = new Date().toISOString();
  const conversation = {
    id: `c${++nextConversation}`,
    title: NEW_CHAT,
    pinned: false,
    messages: 0,
    createdAt: now,
    updatedAt: now,
  };
  conversations = [...conversations, conversation];
  return { ...conversation };
}

function latestConversation(): Conversation | undefined {
  return [...conversations].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))[0];
}

let nextMessage = 0;

function message(fields: Omit<ChatMessage, 'id' | 'createdAt'>): ChatMessage {
  // Counted, not from the length: ids must stay unique after messages are replaced.
  return { ...fields, id: `m${++nextMessage}`, createdAt: new Date().toISOString() };
}

// Accounts work like the backend's: sign-ups wait for approval, and the made-up demo owner can
// sign in and approve them.
/** A made-up night ending on `date`, from that day's bedtime and time in bed: about five
 * 90-minute cycles, deep sleep early and REM late, so the chart agrees with the day's numbers. */
export function mockNight(date: ISODate): NightStages {
  const rand = random(daysAgoOf(date) * 7 + 3);
  const ago = Math.max(0, daysAgoOf(date));
  const column = (name: string) => DAILY.findIndex(([metric]) => metric === name);
  const bedtime = dailyValue(column('bedtime_hour'), ago) ?? 0; // hours from midnight
  const inBed = dailyValue(column('time_in_bed'), ago) ?? 480;
  const [y, m, d] = date.split('-').map(Number);
  const start = new Date(y, m - 1, d, 0, Math.round(bedtime * 60)).getTime();
  const parts: [NightStages['stages'][number]['stage'], number][] = [['awake', 6 + rand() * 8]];
  for (let cycle = 0; cycle < 5; cycle++) {
    parts.push(['light', 20 + rand() * 15]);
    parts.push(['deep', Math.max(4, 30 - cycle * 7 + rand() * 8)]);
    parts.push(['light', 10 + rand() * 10]);
    parts.push(['rem', 6 + cycle * 6 + rand() * 6]);
    if (rand() < 0.45) parts.push(['awake', 2 + rand() * 5]);
  }
  parts.push(['awake', 4 + rand() * 6]);
  const scale = inBed / parts.reduce((sum, [, minutes]) => sum + minutes, 0);
  let at = start;
  const stages = parts.map(([stage, minutes]) => {
    const end = at + Math.round(minutes * scale) * 60_000;
    const entry = { start: new Date(at).toISOString(), end: new Date(end).toISOString(), stage };
    at = end;
    return entry;
  });
  return {
    available: true,
    start: stages[0].start,
    end: stages[stages.length - 1].end,
    staged: true,
    stages,
  };
}

export const DEMO_OWNER = { email: 'demo@patterns.app', password: 'demo-password' };
export const DEMO_SUPERVISOR = { email: 'lead@patterns.app', password: 'demo-password' };

interface MockAccount extends Omit<Account, 'personalFeatures'> {
  id: string;
  password: string;
  requestedAt: string;
  hasData: boolean; // false until they connect Google Health, as for someone without a Fitbit
}

let accounts: MockAccount[] = [
  {
    id: 'u1',
    ...DEMO_OWNER,
    status: 'approved',
    isAdmin: true,
    role: 'member',
    requestedAt: new Date().toISOString(),
    hasData: true,
  },
  {
    id: 'u0',
    ...DEMO_SUPERVISOR,
    status: 'approved',
    isAdmin: false,
    role: 'supervisor',
    requestedAt: new Date().toISOString(),
    hasData: false, // a supervisor without a Fitbit (docs/teams.md)
  },
];
const sessions = new Map<string, string>(); // token -> account id

// The individual side is off, as on the server since 2026-11-25 (docs/pivot.md);
// EXPO_PUBLIC_PERSONAL_FEATURES=1 shows it again on mock data.
const personalFeatures = process.env.EXPO_PUBLIC_PERSONAL_FEATURES === '1';

function publicAccount({ email, status, isAdmin, role }: MockAccount): Account {
  return { email, status, isAdmin, role, personalFeatures };
}

function signedIn(account: MockAccount): SignedIn {
  const token = `mock-token-${sessions.size + 1}-${Math.random().toString(36).slice(2)}`;
  sessions.set(token, account.id);
  return { token, account: publicAccount(account) };
}

function currentAccount(): MockAccount {
  const id = sessions.get(getToken() ?? '');
  const account = accounts.find((a) => a.id === id);
  if (!account) throw new ApiError('Sign in to continue.', 'signed_out', 401);
  return account;
}

/** Like the backend: someone signed in without synced data has none to show. */
function ownData(): void {
  const account = accounts.find((a) => a.id === sessions.get(getToken() ?? ''));
  if (account && !account.hasData) {
    throw new ApiError('Your Fitbit data is not connected yet.', 'no_data', 404);
  }
}

function adminAccount(): MockAccount {
  const account = currentAccount();
  if (!account.isAdmin) throw new ApiError("Only the app's owner can do this.", 'forbidden', 403);
  return account;
}

/** Waits like a network call, then runs `action`; a thrown error becomes a rejection. */
async function later<T>(action: () => T): Promise<T> {
  await delay(null);
  return structuredClone(action());
}

let google: GoogleStatus = {
  status: 'none',
  syncing: false,
  lastSync: null,
  lastError: null,
  missingScopes: [],
};

const RESYNC_AFTER_MS = 10 * 60 * 1000;

function startMockSync() {
  google = { ...google, syncing: true };
  setTimeout(() => {
    google = { ...google, syncing: false, lastSync: new Date().toISOString() };
  }, 3000);
}

// A made-up tracker reading, as the server would add it: never what the app sent.
function withMockReading(log: HealthLog): HealthLog {
  if (log.kind !== 'workout') return log;
  const minutes = log.activeSeconds / 60;
  return {
    ...log,
    measured: {
      status: 'measured',
      steps: Math.round(minutes * 100),
      distanceKm: Math.round(minutes * 0.08 * 100) / 100,
      caloriesKcal: Math.round(minutes * 5),
      averageHeartRate: 110,
      overlaps: [],
    },
  };
}

function withoutReading(log: HealthLog): HealthLog {
  if (log.kind !== 'workout') return log;
  const { measured: _, ...given } = log;
  return given;
}

const logDrafts: { owner: string; requestKey: string; first: string; action: HealthAction }[] = [];
let nextDraft = 0;

function actionAccount() {
  const account = currentAccount();
  if (account.status !== 'approved')
    throw new ApiError('Your account is waiting for approval.', 'not_approved', 403);
  return account;
}

function ownedDraft(id: string, version?: number) {
  const owner = actionAccount().id;
  const record = logDrafts.find((d) => d.owner === owner && d.action.id === id);
  if (!record) throw new ApiError('No such logging draft.', 'not_found', 404);
  if (version !== undefined && record.action.version !== version)
    throw new ApiError('This draft changed. Review it again.', 'stale_action', 409);
  return record;
}

function transition(id: string, version: number, from: string[], to: HealthAction['status']) {
  const record = ownedDraft(id, version);
  if (!from.includes(record.action.status))
    throw new ApiError('This action is no longer available.', 'stale_action', 409);
  record.action = { ...record.action, status: to, updatedAt: new Date().toISOString() };
  return { ...record.action, log: { ...record.action.log } };
}

// One made-up team to join with the code DEMO2345, worded like the backend's consent texts.
const MOCK_TEAM = { id: 't1', name: 'Design', code: 'DEMO2345', supervisor: 'lead@patterns.app' };
const MOCK_CONSENT = {
  consent:
    "Your supervisor will see daily and weekly figures about the whole team from the day you joined, including today as readings sync: sleep, activity, recovery, strain and stress, each built from at least 5 people. They will not see your name, your own values, your days, your chats or anything else from your account, and they will not see whether you joined. You can leave at any time in Settings; from then on your data is left out of the team's figures.",
  consentVersion: 'teams-v2',
  levelsConsent:
    "Your supervisor will also see your name with your own weekly recovery, sleep, strain and stress, each as below, within or above your own usual range and as the week's average. Nothing else: no days, no other metrics, no chats. You can turn this off at any time; your row then disappears, including from past weeks.",
  levelsConsentVersion: 'team-levels-v1',
  checkinConsent:
    "If your own data shows a sustained, extreme change, at least two of these on at least 4 days of a week, on the same day: time asleep 60 minutes or more below your usual, heart rate variability 20% or more below your usual, resting heart rate 7 beats or more above your usual (your usual is your own median of the four weeks before), the team's HR contact will be asked to check in with you, by name. Your supervisor is never told. A few bad days in a row, such as a cold, can occasionally be enough. The same happens if, on two nights in a row, at least three of these are far from your usual on each night: resting heart rate 8 beats or more above, heart rate variability 25% or more below, breathing rate 3 breaths a minute or more above, skin temperature 0.7 degrees or more above (your usual is your own median of the 28 nights before). At most one alert of either kind goes out in four weeks. The inbox message and email do not include your name; they see it when they open Check-ins, with nothing else: no values, no metrics, no reason. You are told first, at once, and see what raised it. It goes out one hour later unless you stop it; you can also send it straight away. You can turn check-in alerts off at any time. This is a role: if someone else takes it on, they receive alerts from then on, and whoever leaves it loses access at once.",
  checkinConsentVersion: 'checkin-v4+two-nights',
};
function mockAlertSharing(teamId: string): AssistantAlertSharing {
  who5Form(teamId);
  return {enabled: false, consentVersion: 'supervisor-assistant-v1', wording: 'Individual check-in alerts go to the employee and HR only. Supervisor assistant sharing is no longer available, including for historical alerts.'};
}
const who5Responses = new Map<string, {answers: number[]; completedOn: string}>();
function who5Form(teamId: string): Who5Form {
  if (!myTeams.some(t => t.teamId === teamId)) throw new ApiError('No such membership.', 'not_member', 404);
  const now = new Date();
  const today = isoDate(0);
  const monday = new Date(now); monday.setDate(now.getDate() - (now.getDay()+6)%7);
  const end = new Date(monday); end.setDate(end.getDate()+6);
  const day = (d: Date) => `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')}`;
  const saved = who5Responses.get(`${currentAccount().email}:${teamId}:${day(monday)}`);
  const completedOn = saved?.completedOn ?? today;
  const recall = new Date(`${completedOn}T12:00:00`); recall.setDate(recall.getDate()-13);
  return {teamId, round: {start: day(monday), end: day(end)}, recall: {start: day(recall), end: completedOn},
    instruction: 'Please indicate for each of the five statements which is closest to how you have been feeling over the last two weeks. Notice that higher numbers mean better well-being.',
    questions: ['I have felt cheerful and in good spirits', 'I have felt calm and relaxed', 'I have felt active and vigorous', 'I woke up feeling fresh and rested', 'My daily life has been filled with things that interest me'],
    scale: ['At no time', 'Some of the time', 'Less than half of the time', 'More than half of the time', 'Most of the time', 'All of the time'],
    source: 'https://www.who.int/publications/m/item/who-ucn-msd-mhe-2024.01', consentVersion: 'who5-v1',
    sharing: 'Optional: team averages are shared with your supervisor in Patterns and connected assistants, from at least five respondents. No individual answers or participation list. HR has no access.',
    answers: saved ? [...saved.answers] : null};
}
let myTeams: Membership[] = [];

// Check-in alerts (docs/escalation.md), made up. Turning them on here raises a sample alert at
// once, so the screens can be seen; the real rule needs a sustained, extreme week.
let myCheckins: OwnCheckin[] = [];
// MCP (docs/mcp.md), made up: tokens made here, and one send waiting for approval.
let accessTokens: (AccessTokenInfo & { token: string })[] = [];
// An assistant's sign-in waiting on /connect?request=mock-codex (docs/mcp.md).
const connectRequests: Record<string, { request: ConnectRequest; decided: boolean }> = {
  'mock-codex': {
    request: {
      clientName: 'Codex',
      redirectHost: '127.0.0.1',
      expiresAt: new Date(Date.now() + 10 * 60_000).toISOString(),
    },
    decided: false,
  },
};

const harnessSubmissions: HarnessSubmission[] = [
  {
    id: 'sent-1',
    kind: 'calendar_days',
    status: 'pending',
    payload: {
      days: [
        { date: isoDate(1), meeting_minutes: 240, meetings: 5, after_hours_minutes: 30, back_to_back: 2 },
        { date: isoDate(2), meeting_minutes: 180, meetings: 4, after_hours_minutes: 0, back_to_back: 1 },
      ],
    },
    teamId: null,
    createdAt: new Date().toISOString(),
  },
];
let calendarStatus: CalendarStatus = { connected: false, lastSync: null, lastError: null, days: 0 };

/** Which way most moved, as the backend publishes it in place of counts (analysis.team.most_moved). */
function band(up: number, down: number, members: number, share = 0.6): 'up' | 'down' | null {
  if (members <= 0) return null;
  if (up >= share * members && up > down) return 'up';
  if (down >= share * members && down > up) return 'down';
  return null;
}

/** Made-up team meeting load, aggregates only, as the backend would build it. */
function mockTeamCalendar() {
  const monday = new Date();
  monday.setDate(monday.getDate() - ((monday.getDay() + 6) % 7) - 7);
  const day = (offset: number) =>
    new Date(monday.getTime() + offset * 86_400_000).toISOString().slice(0, 10);
  const metric = (
    name: string,
    label: string,
    unit: 'min' | 'count',
    week: number,
    change: number,
    up: number,
    planned: number,
  ) => ({
    metric: name,
    label,
    unit,
    members: 7,
    sufficient: true,
    medianWeek: week,
    q1Week: Math.round(week * 0.7),
    q3Week: Math.round(week * 1.3),
    medianChange: change,
    mostMoved: band(up, 7 - up - 1, 7, 0.5),
    medianPlanned: planned,
    evidenceId: `cal-${name}`,
  });
  return {
    week: { start: day(0), end: day(6) },
    connected: 7,
    minimumMembers: 5,
    metrics: [
      metric('meeting_minutes', 'Time in meetings', 'min', 960, 210, 5, 1080),
      metric('after_hours_minutes', 'Meetings after hours', 'min', 120, 75, 4, 150),
      metric('back_to_back', 'Back-to-back meetings', 'count', 9, 4, 5, 11),
      metric('meetings', 'Meetings', 'count', 17, 3, 4, 19),
      metric('focus_minutes', 'Focus time', 'min', 240, -60, 1, 180),
    ],
    generatedAt: new Date().toISOString(),
  };
}
function sampleCheckin(membership: Membership): OwnCheckin {
  const now = Date.now();
  const day = (offset: number) => new Date(now + offset * 86_400_000).toISOString().slice(0, 10);
  // checkin-v4: from the person's own median, a day counted when two signals were past their line
  const signal = (metric: string, direction: 'up' | 'down', median: number, line: number, mean: number) => ({
    id: `checkin-${metric}`,
    metric,
    direction,
    usualMedian: median,
    threshold: line,
    margin: Math.abs(median - line),
    daysFar: 6,
    daysTogether: 5,
    daysWorn: 7,
    recentMean: mean,
    usual: { start: day(-34), end: day(-7) },
    recent: { start: day(-6), end: day(0) },
  });
  return {
    id: `checkin-${membership.teamId}`,
    teamId: membership.teamId,
    team: membership.team,
    status: 'waiting',
    raisedAt: new Date(now).toISOString(),
    sendAfter: new Date(now + 3_600_000).toISOString(), // one hour
    sentAt: null,
    withdrawnAt: null,
    recipients: "the team's HR contact",
    evidence: [
      signal('sleep_minutes', 'down', 420, 360, 250),
      signal('hrv_ms', 'down', 45, 36, 22),
    ],
  };
}
let receivedCheckins: ReceivedCheckin[] = [
  {
    id: 'received-1',
    person: 'sam@example.com',
    team: 'Design',
    sentAt: new Date(Date.now() - 3 * 3_600_000).toISOString(),
    mine: { role: 'hr', outcome: null, markedAt: null },
    others: [],
    note: null,
  },
];

function mockTeam(code: string) {
  if (code.toUpperCase().replace(/[^A-Z0-9]/g, '') !== MOCK_TEAM.code) {
    throw new ApiError(
      'No team has this code. Check it with your supervisor.',
      'unknown_code',
      404,
    );
  }
  return MOCK_TEAM;
}

function waitingCheckin(id: string): OwnCheckin {
  const found = myCheckins.find((c) => c.id === id);
  if (!found) throw new ApiError('No such check-in alert.', 'not_found', 404);
  if (found.status !== 'waiting') {
    throw new ApiError('This alert was already sent or stopped.', 'already_sent', 409);
  }
  return found;
}

function receivedCheckin(id: string): ReceivedCheckin {
  const role = actionAccount().role;
  const found = receivedCheckins.find((c) => c.id === id);
  if (!found || role !== 'hr') {
    // checkin-v4: HR only; a supervisor never opens or marks an individual alert
    throw new ApiError('No such check-in alert.', 'not_found', 404);
  }
  return { ...found };
}

function ownMembership(teamId: string): Membership {
  const membership = myTeams.find((m) => m.teamId === teamId);
  if (!membership) throw new ApiError('You are not in this team.', 'not_found', 404);
  return membership;
}

// A supervisor's view: teams created in this session, and a made-up report for the last full
// week, aggregates only, as the backend would make it.
let supervisedTeams: SupervisedTeam[] = [];
const teamReports = new Map<string, TeamReport[]>();
const teamChats = new Map<string, TeamChatMessage[]>();
const teamNotes = new Map<string, TeamNote[]>();
const teamActions = new Map<string, TeamAction[]>();

// The demo team agent: canned team-level answers, a fixed reply about any one person, and a
// proposal that waits for approval, as the real one behaves (docs/teams.md).
const ABOUT_A_PERSON =
  /\b(who|whom|which (person|member|employee)|names?|individual|someone|anyone|he|she)\b/i;
function mockTeamAlerts(teamId: string): TeamAlert[] {
  const day = new Date(Date.now() - 2 * 86_400_000).toISOString();
  return [
    {
      id: `${teamId}-alert1`,
      metric: 'sleep_minutes',
      label: 'Time asleep',
      direction: 'down',
      kind: 'concern',
      text: 'Time asleep fell across the team over the past week: median change -38 min (most of the 8 people lower). It lined up with your note: Release deadline (Oct 20).',
      raisedAt: day,
      resolvedAt: null,
    },
    {
      id: `${teamId}-alert2`,
      metric: 'steps',
      label: 'Steps',
      direction: 'up',
      kind: 'improvement',
      text: 'Steps rose across the team over the past week: median change +1,400 (most of the 8 people higher).',
      raisedAt: day,
      resolvedAt: null,
    },
  ];
}

function supervisorAccount(): MockAccount {
  const account = currentAccount();
  if (account.role !== 'supervisor') {
    throw new ApiError('Only supervisors can do this.', 'not_supervisor', 403);
  }
  return account;
}

// The changes a supervisor can start, as in backend/app/teams/playbook.py.
const MOCK_PLAYS: TeamPlay[] = [
  {
    id: 'evening_boundary',
    title: 'Evening boundary',
    body: 'No team meetings after 5 pm on working days; messages wait until the morning.',
    metrics: ['sleep_minutes', 'bedtime_hour'],
    days: 14,
  },
  {
    id: 'meeting_free_day',
    title: 'A meeting-free day',
    body: 'One working day a week with no team meetings.',
    metrics: ['stress_score', 'recovery_score', 'strain', 'hrv_ms', 'resting_hr'],
    days: 14,
  },
  {
    id: 'meeting_breaks',
    title: 'Breaks between meetings',
    body: 'Leave 10 to 15 minutes between meetings; end calls early to make room.',
    metrics: ['stress_score', 'recovery_score'],
    days: 14,
  },
  {
    id: 'step_goal',
    title: 'A team step goal',
    body: "A shared goal for the team's steps together; nobody is ranked.",
    metrics: ['steps', 'active_zone_minutes'],
    days: 14,
  },
];

const TEAM_METRICS = [
  'sleep_minutes',
  'bedtime_hour',
  'steps',
  'active_zone_minutes',
  'resting_hr',
  'hrv_ms',
  'respiratory_rate',
  'recovery_score',
  'strain',
  'stress_score',
];

/** A new team's board: a suggestion waiting, a change running and one that ended. */
function seededActions(): TeamAction[] {
  const at = (daysAgo: number) => new Date(Date.now() - daysAgo * 86_400_000).toISOString();
  return [
    {
      id: 'act-suggested',
      kind: 'challenge',
      title: 'A meeting-free day',
      body: 'One working day a week with no team meetings.',
      metric: null, // recorded in a chat without tracking: nothing will be measured
      startsOn: isoDate(-10),
      endsOn: isoDate(-16),
      status: 'proposed',
      source: 'assistant',
      play: 'meeting_free_day',
      result: null,
      proposedAt: at(1),
      decidedAt: null,
      comparison: null,
    },
    {
      id: 'act-running',
      kind: 'challenge',
      title: 'Evening boundary',
      body: 'No team meetings after 5 pm on working days; messages wait until the morning.',
      metric: 'sleep_minutes',
      startsOn: isoDate(5),
      endsOn: isoDate(-8),
      status: 'approved',
      source: 'supervisor',
      play: 'evening_boundary',
      result: null,
      proposedAt: at(6),
      decidedAt: at(6),
    },
    {
      id: 'act-ended',
      kind: 'challenge',
      title: 'Walking meetings',
      body: 'Hold one-to-ones and small meetings as walks when the weather allows.',
      metric: 'steps',
      startsOn: isoDate(36),
      endsOn: isoDate(23),
      status: 'approved',
      source: 'supervisor',
      play: 'walking_meetings',
      result: {
        outcome: 'above',
        label: 'above the reference level',
        reference: { start: isoDate(64), end: isoDate(37) },
        referenceLabel: 'the 28 days before the change started',
        caveats: [
          'An observation during the change: it cannot show how much the change itself contributed.',
          'This is compared with the 28 days just before the change. If the team had just dipped, an ordinary rebound can look like an improvement.',
        ],
        verdict: 'better',
        text: 'Steps: above the reference level during the change, median difference +900 steps against the 28 days before the change started; 8 people with data.',
        evidence: {
          id: 'e_change_walks',
          tool: 'team_change',
          metrics: ['steps'],
          windows: [
            { start: isoDate(36), end: isoDate(23) },
            { start: isoDate(64), end: isoDate(37) },
          ],
          n: 8,
          sufficient: true,
          stats: { members: 8, median_change: 900, most_moved: 'up', most_share: 0.6 },
        },
      },
      proposedAt: at(37),
      decidedAt: at(37),
    },
  ];
}

function actionsOf(teamId: string): TeamAction[] {
  if (!teamActions.has(teamId)) teamActions.set(teamId, seededActions());
  return teamActions.get(teamId)!;
}

function planChange(change: PlanChange, existing: TeamAction[] = []): TeamAction {
  const custom = change.play === 'custom';
  const play = MOCK_PLAYS.find((p) => p.id === change.play);
  if (!custom && !play) throw new ApiError(`Unknown change '${change.play}'.`, 'bad_change', 422);
  const title = change.title?.trim() || play?.title;
  const body = change.body?.trim() || play?.body;
  const metric = change.metric ?? play?.metrics[0];
  if (!title || !body || !metric) {
    throw new ApiError(
      'A change of your own needs a title, what it is and what to measure.',
      'bad_change',
      422,
    );
  }
  if (!TEAM_METRICS.includes(metric)) {
    throw new ApiError(`Unknown metric '${metric}'.`, 'bad_change', 422);
  }
  if (ABOUT_A_PERSON.test(`${title} ${body}`)) {
    throw new ApiError(
      'Not planned: it would single out a person; keep it about the whole team.',
      'unsafe_change',
      422,
    );
  }
  const days = change.days ?? play?.days ?? 14;
  if (days < 7 || days > 28) throw new ApiError('A change runs 7 to 28 days.', 'bad_change', 422);
  const startsOn = change.startsOn ?? isoDate(-1);
  if (startsOn < isoDate(0) || startsOn > isoDate(-60)) {
    throw new ApiError('A change starts between today and 60 days from now.', 'bad_start', 422);
  }
  const end = new Date(Date.parse(`${startsOn}T00:00:00Z`) + (days - 1) * 86_400_000);
  const endsOn = end.toISOString().slice(0, 10);
  // One change is held once, as in the backend's playbook.same_change: a live record of the same
  // change (same play, or for a change in the supervisor's words the same title) that overlaps.
  const same = existing.find(
    (a) =>
      a.kind === 'challenge' &&
      a.play === change.play &&
      (a.status === 'proposed' || a.status === 'approved') &&
      !!a.startsOn &&
      !!a.endsOn &&
      a.startsOn <= endsOn &&
      a.endsOn >= startsOn &&
      (!custom || a.title.trim().toLowerCase() === title.trim().toLowerCase()),
  );
  if (same) {
    throw new ApiError(
      `This change is already on record for ${same.startsOn} to ${same.endsOn}; ` +
        'change that one instead of planning it twice.',
      'duplicate_change',
      409,
    );
  }
  const now = new Date().toISOString();
  return {
    id: `act-${Math.random().toString(36).slice(2, 10)}`,
    kind: 'challenge',
    title: title.slice(0, 80),
    body: body.slice(0, 400),
    metric,
    startsOn,
    endsOn,
    status: 'approved',
    source: 'supervisor',
    play: change.play,
    result: null,
    proposedAt: now,
    decidedAt: now,
  };
}

function ownTeam(teamId: string): SupervisedTeam {
  supervisorAccount();
  const team = supervisedTeams.find((t) => t.id === teamId);
  if (!team) throw new ApiError('No such team.', 'not_found', 404);
  return team;
}

function newCode(): string {
  const alphabet = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';
  return Array.from({ length: 8 }, () => alphabet[Math.floor(Math.random() * 31)]).join('');
}

/** Monday of the week before the current one. */
function lastFullWeek(): ISODate {
  const today = new Date(`${isoDate(0)}T00:00:00Z`);
  const monday = new Date(today);
  monday.setUTCDate(today.getUTCDate() - ((today.getUTCDay() + 6) % 7) - 7);
  return monday.toISOString().slice(0, 10);
}

const dayShift = (iso: ISODate, days: number): ISODate =>
  new Date(Date.parse(`${iso}T00:00:00Z`) + days * 86_400_000).toISOString().slice(0, 10);

/** The priorities labelled as the backend's app.teams.view gives them, for a report's week. */
function mockFindings(start: ISODate): TeamFindingView[] {
  const end = dayShift(start, 6);
  // A four-week scan: the fixed baseline is the 28 days before its first week.
  const baseline = { start: dayShift(start, -49), end: dayShift(start, -22) };
  const finding = (
    metric: string,
    metricLabel: string,
    kind: TeamFindingView['kind'],
    sustained: boolean,
    direction: string,
    value: number,
    unit: string | null,
    text: string,
    moved: boolean,
  ): TeamFindingView => ({
    label: sustained ? 'Sustained change' : 'New change',
    kind,
    metric,
    metricLabel,
    direction,
    change: { value, unit, text },
    target: { start: sustained ? dayShift(start, -14) : start, end },
    weeksRunning: sustained ? 3 : 1,
    baseline,
    contributors: 8,
    mostMovedThatWay: moved,
    roster: 8,
    why: sustained
      ? 'Changed the same way in 3 weeks running against the fixed baseline (at least 2 weeks counts as sustained); large enough, and at least 60% of contributors moved that way.'
      : 'Changed this week against the fixed baseline (at least 2 weeks counts as sustained); large enough, and at least 60% of contributors moved that way.',
    evidenceId: `e_${metric}`,
  });
  return [
    finding('sleep_minutes', 'Time asleep', 'concern', true, 'lower', -38, 'min', '-38 min', true),
    finding('recovery_score', 'Recovery', 'concern', false, 'lower', -9, null, '-9', true),
    finding('steps', 'Steps', 'improvement', false, 'higher', 1400, 'steps', '+1,400 steps', true),
  ];
}

/** The bounded record behind a finding or weekly line of a mock report. */
// The explorer's catalogue as the backend lists it (app.teams.explorer), with made-up changes:
// [metric, category, subgroup, label, unit, change, people short of the team's count].
// `null` change: withheld below the minimum, or no data at all when everyone is short.
const MOCK_METRICS: [string, string, string, string, string, number | null, number][] = [
  ['sleep_minutes', 'Sleep', 'Duration', 'Time asleep', 'min', -24, 0],
  ['time_in_bed', 'Sleep', 'Duration', 'Time in bed', 'min', -18, 0],
  ['bedtime_hour', 'Sleep', 'Timing', 'Bedtime', 'min', 21, 0],
  ['deep_sleep_minutes', 'Sleep', 'Stages', 'Deep sleep', 'min', -3.5, 2],
  ['light_sleep_minutes', 'Sleep', 'Stages', 'Light sleep', 'min', -11, 2],
  ['rem_sleep_minutes', 'Sleep', 'Stages', 'REM sleep', 'min', -8.5, 2],
  ['awake_in_bed_minutes', 'Sleep', 'Stages', 'Awake in bed', 'min', 4.5, 2],
  ['sleep_efficiency', 'Sleep', 'Efficiency', 'Sleep efficiency', 'percentage points', -1.5, 0],
  ['steps', 'Movement', 'Totals', 'Steps', 'steps', -640, 0],
  ['distance_km', 'Movement', 'Totals', 'Distance', 'km', -0.4, 0],
  ['calories', 'Movement', 'Totals', 'Calories burned', 'kcal', -55, 0],
  ['lightly_active_minutes', 'Movement', 'Activity intensity', 'Light activity', 'min', -12, 0],
  [
    'moderately_active_minutes',
    'Movement',
    'Activity intensity',
    'Moderate activity',
    'min',
    -2.5,
    0,
  ],
  ['very_active_minutes', 'Movement', 'Activity intensity', 'Vigorous activity', 'min', 0, 0],
  [
    'hr_zone_light_minutes',
    'Heart',
    'Time in heart-rate zones',
    'Below fat burn zone',
    'min',
    -9,
    1,
  ],
  ['hr_zone_moderate_minutes', 'Heart', 'Time in heart-rate zones', 'Fat burn zone', 'min', -4, 1],
  ['hr_zone_vigorous_minutes', 'Heart', 'Time in heart-rate zones', 'Cardio zone', 'min', 1.5, 1],
  ['hr_zone_peak_minutes', 'Heart', 'Time in heart-rate zones', 'Peak zone', 'min', 0, 1],
  [
    'active_zone_minutes',
    'Heart',
    'Active Zone Minutes',
    'Active Zone Minutes (weighted)',
    'min',
    -1,
    1,
  ],
  ['resting_hr', 'Heart', 'Resting and overnight', 'Resting heart rate', 'bpm', 0.8, 0],
  ['hrv_ms', 'Heart', 'Resting and overnight', 'Heart rate variability', 'ms', -2.1, 0],
  ['respiratory_rate', 'Heart', 'Resting and overnight', 'Breathing rate', 'breaths/min', 0.2, 0],
  [
    'skin_temp_variation_c',
    'Heart',
    'Resting and overnight',
    'Skin temperature variation',
    '°C',
    0.1,
    0,
  ],
  ['recovery_score', 'Scores', 'Patterns scores', 'Recovery', 'points', -4, 0],
  ['strain', 'Scores', 'Patterns scores', 'Strain', 'points', -0.6, 1],
  ['stress_score', 'Scores', 'Patterns scores', 'Stress', 'points', null, 99],
];
const MOCK_DERIVED: Record<string, string> = {
  sleep_efficiency:
    "Patterns-calculated: minutes asleep ÷ time in bed × 100, rounded. The Google Health API gives no efficiency, so this is not Fitbit's own figure.",
  active_zone_minutes:
    'Weighted: a fat burn minute counts once, a cardio or peak minute twice, so this is not the time spent in zones.',
};

/** The weeks with a report: the explorer's roster is the team as it was when one was made. */
function mockMetricsWeeks(teamId: string): ISODate[] {
  return (teamReports.get(teamId) ?? [])
    .map((r) => r.week.start)
    .sort()
    .reverse();
}

function mockTeamMetrics(teamId: string, week?: ISODate): TeamMetrics {
  const team = ownTeam(teamId);
  const latest = lastFullWeek();
  const asked = week
    ? dayShift(week, -((new Date(`${week}T00:00:00Z`).getUTCDay() + 6) % 7))
    : latest;
  const head = {
    teamId,
    week: { start: asked, end: dayShift(asked, 6) },
    baseline: { start: dayShift(asked, -28), end: dayShift(asked, -1) },
    weeks: mockMetricsWeeks(teamId),
    minimumMembers: team.minimumMembers,
    categories: [],
  };
  if (asked > latest)
    return { ...head, state: 'week_not_over', message: 'This week is not over yet.' };
  if (team.paused) return { ...head, state: 'paused', message: team.paused };
  if (!head.weeks.includes(asked))
    return {
      ...head,
      state: 'roster_unavailable',
      message:
        "Unavailable: who belonged to the team that week is not on record. Figures describe the people in the team when the week's report was made, and this week has no report.",
    };
  const back = Math.round((Date.parse(latest) - Date.parse(asked)) / (7 * 86_400_000));
  const categories: TeamMetrics['categories'] = [];
  for (const [metric, category, subgroup, label, unit, change, short] of MOCK_METRICS) {
    if (categories.at(-1)?.name !== category) categories.push({ name: category, subgroups: [] });
    const groups = categories.at(-1)!.subgroups;
    if (groups.at(-1)?.name !== subgroup) groups.push({ name: subgroup, metrics: [] });
    const contributors = Math.max(0, team.members - short);
    const shown = change !== null && contributors >= team.minimumMembers;
    const value = shown ? Math.round((change! - back * change! * 0.3) * 10) / 10 : null;
    const row: TeamMetricRow = {
      metric,
      label,
      unit,
      state: shown ? 'figure' : contributors ? 'below_minimum' : 'no_data',
      evidenceId: `m_${asked}_${metric}`,
      contributors,
      change:
        value === null
          ? null
          : {
              value,
              unit,
              text: `${value >= 0 ? '+' : '−'}${Math.abs(value).toLocaleString('en-US')} ${unit}`,
            },
      withheld: shown
        ? null
        : contributors
          ? `Withheld: ${contributors} of the ${team.minimumMembers} people needed had enough ${label.toLowerCase()} data for this week and the 28 days before.`
          : `Unavailable: no one had enough synced ${label.toLowerCase()} data for this week and the 28 days before.`,
    };
    groups.at(-1)!.metrics.push(row);
  }
  return {
    ...head,
    state: 'ready',
    madeOn: dayShift(asked, 8),
    roster: team.members,
    membersWithData: team.members,
    categories,
  };
}

function mockTeamMetric(teamId: string, week: ISODate, metric: string): TeamMetricEvidence {
  const listed = mockTeamMetrics(teamId, week);
  const entry = MOCK_METRICS.find((m) => m[0] === metric);
  if (!entry) throw new ApiError('There is no such team metric.', 'not_found', 404);
  if (listed.state !== 'ready') return { ...listed, metric, label: entry[3], limitations: [] };
  const row = listed.categories
    .flatMap((c) => c.subgroups.flatMap((g) => g.metrics))
    .find((m) => m.metric === metric)!;
  const n = row.contributors;
  const up = row.change ? (row.change.value > 0 ? n - 1 : row.change.value < 0 ? 1 : 0) : null;
  const down = row.change ? (row.change.value < 0 ? n - 1 : row.change.value > 0 ? 1 : 0) : null;
  return {
    state: row.state,
    evidenceId: row.evidenceId,
    teamId,
    metric,
    label: row.label,
    category: entry[1],
    subgroup: entry[2],
    unit: row.unit,
    week: listed.week,
    baseline: listed.baseline,
    madeOn: listed.madeOn,
    figureLabel: "Median change from each person's own previous 28 days",
    change: row.change,
    mostMoved: up != null && down != null ? band(up, down, n) : null,
    mostMeans: row.change
      ? 'Most means at least 60% of the people counted moved that way, and more than moved the other way. That is a minimum, not the share that moved: how many moved each way is not published, so it may have been all of them or just over the bar.'
      : null,
    coverage: {
      contributors: n,
      minimum: listed.minimumMembers,
      roster: listed.roster ?? 0,
      withAnyData: listed.membersWithData ?? 0,
    },
    withheld: row.withheld,
    measured:
      "For each person, the week's average minus the average of their own 28 days before; the figure is the median of those changes.",
    method:
      'A person counts on this metric with at least 4 days of it in the week and 14 in the 28 days before; a figure needs at least 5 such people. Live Google Health data only.',
    zeroAndMissing:
      'A day without data, or barely worn, is missing; 0 is not expected on a worn day.',
    derivation: MOCK_DERIVED[metric] ?? null,
    source: 'Google Health live sync',
    limitations: [
      "Team aggregates from at least 5 people; no person's value is shown.",
      'A description of a change, not a test: browsing many metrics, some move by chance.',
      'Describes a change in readings; it does not establish a cause.',
      'Not part of the weekly briefing; looking at it here does not make it a headline.',
    ],
  };
}

function mockTeamEvidence(report: TeamReport, evidenceId: string): TeamFindingEvidence {
  const record = report.evidence[evidenceId];
  const cited = [...report.priorities, ...report.sections].some((r) => r.evidenceId === evidenceId);
  if (!record || !cited)
    throw new ApiError('There is no such evidence in that report.', 'not_found', 404);
  const finding = (report.findings ?? []).find((f) => f.evidenceId === evidenceId);
  const section = report.sections.find((r) => r.evidenceId === evidenceId);
  const stats = record.stats as Record<string, number>;
  const common = {
    evidenceId,
    reportWeek: report.week,
    metric: record.metrics[0],
    coverage: {
      roster: report.membersTotal,
      minimum: report.minimumMembers,
      contributors: stats.members,
    },
    limitations: [
      "Team aggregates from at least 5 people; no person's value is shown.",
      'Describes a change in readings; it does not establish a cause.',
      'People without enough data that week are not counted.',
    ],
  };
  if (finding) {
    return {
      ...common,
      metricLabel: finding.metricLabel,
      unit: finding.change.unit,
      label: finding.label,
      measured:
        "For each person, each of the four scanned weeks minus the person's own average over the fixed baseline; the team figure is the median across people.",
      method:
        'Each week is tested across the team, with one correction across every metric and week scanned. Sustained means changed the same way in at least 2 weeks running, up to the latest.',
      target: finding.target,
      scanned: { start: dayShift(report.week.start, -21), end: report.week.end },
      baseline: finding.baseline,
      status: finding.weeksRunning > 1 ? 'lasting' : 'new',
      weeksRunning: finding.weeksRunning,
      weeks: [0, 1, 2, 3].map((i) => {
        const start = dayShift(report.week.start, (i - 3) * 7);
        const changed = 3 - i < finding.weeksRunning;
        return {
          week: { start, end: dayShift(start, 6) },
          contributors: 8,
          change: changed ? finding.change : { ...finding.change, value: 0, text: '0' },
          mostMoved: changed ? (finding.change.value > 0 ? 'up' : 'down') : null,
          changed,
        };
      }),
      limitations: [
        ...common.limitations,
        "The baseline is fixed for the whole scan, so it differs from the weekly comparison's four weeks just before.",
      ],
    };
  }
  return {
    ...common,
    metricLabel: section?.label ?? record.metrics[0],
    label: 'This week vs. the previous four weeks',
    measured:
      "For each person, the week's average minus the person's own average over the previous four weeks; the team figure is the median across people.",
    method:
      "A test of whether the team's changes are centred away from zero; the report counts a metric as changed only after a correction across all metrics.",
    target: report.week,
    baseline: { start: dayShift(report.week.start, -28), end: dayShift(report.week.start, -1) },
    weeks: [],
    ...(record.sufficient
      ? {
          result: {
            change: {
              value: stats.median_change,
              text:
                section?.text.match(/median (?:change )?([^;)]+)/)?.[1] ??
                String(stats.median_change),
            },
            mostMoved: (record.stats.most_moved ?? null) as 'up' | 'down' | null,
          },
        }
      : {
          withheld: `${stats.members} of the 5 people needed had data for this metric, so no team figure was computed.`,
        }),
  };
}

function mockReport(team: SupervisedTeam, start: ISODate): TeamReport {
  const end = new Date(Date.parse(`${start}T00:00:00Z`) + 6 * 86_400_000)
    .toISOString()
    .slice(0, 10);
  // A section and the aggregate evidence it cites, as the backend stores them.
  const evidence: Record<string, Evidence> = {};
  const change = (
    metric: string,
    label: string,
    median: number,
    shown: string,
    up: number,
    down: number,
    changed = false,
  ) => {
    const id = `e_${metric}`;
    evidence[id] = {
      id,
      tool: 'team_change',
      metrics: [metric],
      windows: [],
      n: 8,
      sufficient: true,
      stats: { members: 8, median_change: median, most_moved: band(up, down, 8), most_share: 0.6 },
    };
    const who = majorityText(band(up, down, 8), 8, metric);
    const text = changed
      ? `${label} ${median > 0 ? 'rose' : 'fell'} across the team: median change ${shown} (${who}).`
      : `${label}: no clear change for the team (median ${shown}; ${who}).`;
    return { metric, label, status: changed ? 'changed' : 'steady', text, evidenceId: id } as const;
  };
  evidence.e_weekday_sleep = {
    id: 'e_weekday_sleep',
    tool: 'team_weekday',
    metrics: ['sleep_minutes'],
    windows: [],
    n: 8,
    sufficient: true,
    stats: {
      members: 8,
      median_deviation_by_weekday: {
        monday: -6,
        tuesday: -11,
        wednesday: -19,
        thursday: -8,
        friday: 4,
        saturday: 31,
        sunday: 22,
      },
    },
  };
  evidence.e_weekday_steps = {
    id: 'e_weekday_steps',
    tool: 'team_weekday',
    metrics: ['steps'],
    windows: [],
    n: 8,
    sufficient: true,
    stats: {
      members: 8,
      median_deviation_by_weekday: {
        monday: 420,
        tuesday: 610,
        wednesday: 380,
        thursday: 150,
        friday: -240,
        saturday: -1310,
        sunday: -890,
      },
    },
  };
  const report: TeamReport = {
    week: { start, end },
    status: 'ready',
    headline: 'Needs attention: Time asleep has been lower for 3 weeks running (2 more below).',
    priorities: [
      {
        metric: 'sleep_minutes',
        label: 'Time asleep',
        kind: 'concern',
        status: 'lasting',
        text: 'Time asleep has been lower for 3 weeks running: median change -38 min against Sep 22 to Oct 19 (most of the 8 people lower). It lined up with your note: Release deadline (Oct 20).',
        evidenceId: 'e_sleep_minutes',
      },
      {
        metric: 'recovery_score',
        label: 'Recovery',
        kind: 'concern',
        status: 'new',
        text: 'Recovery fell this week: median change -9 against Sep 22 to Oct 19 (most of the 8 people lower).',
        evidenceId: 'e_recovery_score',
      },
      {
        metric: 'steps',
        label: 'Steps',
        kind: 'improvement',
        status: 'new',
        text: 'Steps rose this week: median change +1,400 against Sep 22 to Oct 19 (most of the 8 people higher).',
        evidenceId: 'e_steps',
      },
    ],
    alerts: [
      'Time asleep fell across the team over the past week: median change -38 min (most of the 8 people lower).',
    ],
    challenges: [],
    findings: mockFindings(start),
    weekly: {
      label: 'This week vs. the previous four weeks',
      week: { start, end },
      baseline: { start: dayShift(start, -28), end: dayShift(start, -1) },
      summary:
        '3 of 10 reportable metrics changed this week vs. the previous four weeks; 0 had fewer than 5 people with data.',
    },
    membersIncluded: 8,
    membersTotal: 8,
    minimumMembers: 5,
    createdAt: new Date().toISOString(),
    generatedBy: 'model',
    briefing: {
      summary: '', // filled from the fixed metric slots below
      items: [
        {
          text: "In the same week, the team's calendars were busier than usual. For the typical person, against their own usual week: time in meetings up 6 h 30 min (most of 8 people), meetings after hours up 1 h 15 min (most of 8).",
          kind: 'calendar',
          metric: null,
          evidenceIds: [],
        },
      ],
      proposals: 0,
      madeAt: new Date().toISOString(),
    },
    investigation: {
      writtenBy:
        "fixed rules over the report's evidence; the summary worded by the investigation agent and checked against them",
      summary:
        "The team's time asleep fell this week and has stayed lower for three weeks. In the same weeks the calendars carried more meetings after hours. One change in the playbook is aimed at that.",
      findings: [
        {
          text: "The team's time asleep fell and stayed lower for weeks: median change -38 min against the previous four weeks.",
          kind: 'change',
          metric: 'sleep_minutes',
          direction: 'down',
          evidenceIds: ['e_sleep_minutes'],
        },
        {
          text: "In the same week the team's calendars had more meetings after hours: up 1 h 15 min for the typical person.",
          kind: 'pattern',
          metric: null,
          direction: 'up',
          evidenceIds: [],
        },
        {
          text: 'Worth considering: the Evening boundary change, which keeps meetings out of the evening.',
          kind: 'action',
          metric: null,
          direction: null,
          evidenceIds: [],
        },
      ],
      lookedAt: ['team_calendar', 'team_overview', 'team_week', 'change_options'],
      madeAt: new Date().toISOString(),
    },
    narrative: [
      {
        text: 'Time asleep went down, with a median change of -38 min; most of the team was lower.',
        kind: 'change',
        metric: 'sleep_minutes',
        evidenceIds: ['e_sleep_minutes'],
      },
      {
        text: 'Recovery went down, with a median change of -9; most of the team was lower.',
        kind: 'change',
        metric: 'recovery_score',
        evidenceIds: ['e_recovery_score'],
      },
    ],
    sections: [
      change('sleep_minutes', 'Time asleep', -38, '-38 min', 1, 7, true),
      change('bedtime_hour', 'Bedtime', 0.2, '+12 min', 5, 3),
      change('steps', 'Steps', 1400, '+1,400 steps', 7, 1, true),
      change('active_zone_minutes', 'Active Zone Minutes', 2.5, '+2.5 min', 5, 3),
      change('resting_hr', 'Resting heart rate', 0.4, '+0.4 bpm', 4, 4),
      change('hrv_ms', 'Heart rate variability', -1.8, '-1.8 ms', 3, 5),
      change('respiratory_rate', 'Breathing rate', 0.2, '+0.2 breaths/min', 5, 3),
      change('recovery_score', 'Recovery', -9, '-9.0', 2, 6, true),
      change('strain', 'Strain', 0.4, '+0.4', 5, 3),
      change('stress_score', 'Stress', 3, '+3.0', 5, 3),
    ],
    weekdays: [
      {
        metric: 'sleep_minutes',
        text: "Time asleep by weekday: highest on Saturdays (+31 min against each person's usual), lowest on Wednesdays (-19 min).",
        evidenceId: 'e_weekday_sleep',
      },
      {
        metric: 'steps',
        text: "Steps by weekday: highest on Tuesdays (+610 steps against each person's usual), lowest on Saturdays (-1,310 steps).",
        evidenceId: 'e_weekday_steps',
      },
    ],
    evidence,
    levels: [
      {
        member: 'maya@example.com',
        levels: {
          recovery_score: { mean: 58, level: 'below' },
          sleep_minutes: { mean: 402, level: 'below' },
          strain: { mean: 8.1, level: 'usual' },
          stress_score: { mean: 61, level: 'above' },
        },
      },
      {
        member: 'omar@example.com',
        levels: {
          recovery_score: { mean: 71, level: 'usual' },
          sleep_minutes: { mean: 447, level: 'usual' },
          strain: { mean: 12.4, level: 'above' },
          stress_score: { mean: 47, level: 'usual' },
        },
      },
      {
        member: 'lina@example.com',
        levels: {
          recovery_score: { mean: 66, level: 'usual' },
          sleep_minutes: { mean: 391, level: 'below' },
          strain: { mean: null, level: null },
          stress_score: { mean: 38, level: 'below' },
        },
      },
    ],
  };
  const previous = report.briefing!;
  const items: NonNullable<TeamReport['briefing']>['items'] = [
    'hrv_ms',
    'sleep_minutes',
    'resting_hr',
    'steps',
    'respiratory_rate',
  ].map((metric) => {
    const section = report.sections.find((row) => row.metric === metric)!;
    const priority = report.priorities?.find((row) => row.metric === metric);
    return {
      metric,
      text: priority?.text ?? section.text,
      kind: priority || section.status === 'changed' ? 'change' : (section.status ?? 'steady'),
      evidenceIds: [priority?.evidenceId ?? section.evidenceId],
    };
  });
  items.push(...previous.items.filter((item) => item.kind === 'calendar'));
  report.briefing = { ...previous, items, summary: items.map((item) => item.text).join(' ') };
  return report;
}

export const mockClient: ApiClient = {
  getTeams: () =>
    later(() => {
      supervisorAccount();
      return supervisedTeams;
    }),
  createTeam: (name) =>
    later<SupervisedTeam>(() => {
      supervisorAccount();
      const team: SupervisedTeam = {
        id: `team${supervisedTeams.length + 1}`,
        name: name.trim(),
        inviteCode: newCode(),
        members: 8,
        minimumMembers: 5,
        reportEmail: null,
        emails: { reportEmail: null, report: true, alerts: true, disconnects: true },
        createdAt: new Date().toISOString(),
      };
      supervisedTeams = [...supervisedTeams, team];
      return team;
    }),
  rotateTeamCode: (teamId) =>
    later(() => {
      const team = ownTeam(teamId);
      team.inviteCode = newCode();
      return team;
    }),
  getTeamReports: (teamId) =>
    later(() => {
      ownTeam(teamId);
      return (teamReports.get(teamId) ?? []).map(
        ({ week, status, headline, membersIncluded, createdAt }) => ({
          week,
          status,
          headline,
          membersIncluded,
          createdAt,
        }),
      );
    }),
  getTeamReport: (teamId, week) =>
    later(() => {
      ownTeam(teamId);
      const found = (teamReports.get(teamId) ?? []).find(
        (r) => r.week.start <= week && week <= r.week.end,
      );
      if (!found) throw new ApiError('There is no report for that week.', 'not_found', 404);
      return found;
    }),
  getTeamEvidence: (teamId, week, evidenceId) =>
    later(() => {
      ownTeam(teamId);
      const found = (teamReports.get(teamId) ?? []).find(
        (r) => r.week.start <= week && week <= r.week.end,
      );
      if (!found) throw new ApiError('There is no such evidence in that report.', 'not_found', 404);
      return mockTeamEvidence(found, evidenceId);
    }),
  renewTeamAgreement: (id, version) =>
    later(() => {
      const member = myTeams.find((m) => m.teamId === id);
      if (!member) throw new ApiError('You are not in this team.', 'not_found', 404);
      if (version !== MOCK_CONSENT.consentVersion)
        throw new ApiError('Read the updated agreement.', 'consent_changed', 409);
      member.agreementUpdate = null;
      member.agreementVersion = version;
      return member;
    }),
  getDailyTeamMetrics: (id, day) =>
    later(() => {
      const today = new Date();
      const local = new Date(today.getTime() - today.getTimezoneOffset() * 60000)
        .toISOString()
        .slice(0, 10);
      const selected = day ?? local;
      if (selected > local)
        throw new ApiError('Choose today or an earlier date.', 'future_day', 422);
      const team = ownTeam(id);
      if (team.paused) throw new ApiError(team.paused, 'paused', 409);
      const partial = selected === local;
      const shift = (days: number) => {
        const [y, m, d] = selected.split('-').map(Number);
        return new Date(Date.UTC(y, m - 1, d + days)).toISOString().slice(0, 10);
      };
      const usual = { start: shift(-28), end: shift(-1) };
      // As the server: today compares only what is complete once the night is over.
      const night = (metric: string, category: string) =>
        category === 'Sleep' ||
        [
          'hrv_ms',
          'resting_hr',
          'respiratory_rate',
          'skin_temp_variation_c',
          'recovery_score',
        ].includes(metric);
      const metrics = MOCK_METRICS.map(([metric, category, , label, unit]) => {
        const compared = !partial || night(metric, category);
        return {
          metric,
          category,
          label,
          unit:
            metric === 'bedtime_hour'
              ? 'hours relative to midnight'
              : metric === 'sleep_efficiency'
                ? '%'
                : unit,
          evidence: {
            id: `demo-day-${selected}-${metric}`,
            tool: 'team_daily_median',
            metrics: [metric],
            windows: [{ start: selected, end: selected }],
            n: 0,
            sufficient: false,
            stats: {},
          },
          changeUnit: unit,
          change: compared
            ? {
                id: `demo-day-change-${selected}-${metric}`,
                tool: 'team_daily_change',
                metrics: [metric],
                windows: [{ start: selected, end: selected }, usual],
                n: 0,
                sufficient: false,
                stats: {},
              }
            : null,
          changeNote: compared ? null : 'Today is not over, so this is not compared with usual yet.',
        };
      });
      return { day: selected, partial, minimumMembers: 5, usual, metrics };
    }),
  getTeamMetrics: (teamId, week) => later(() => mockTeamMetrics(teamId, week)),
  getTeamMetric: (teamId, week, metric) => later(() => mockTeamMetric(teamId, week, metric)),
  getTeamChat: (teamId) =>
    later(() => {
      ownTeam(teamId);
      return teamChats.get(teamId) ?? [];
    }),
  rateTeamAnswer: (teamId, messageId, rating) =>
    later(() => {
      ownTeam(teamId);
      const messages = teamChats.get(teamId) ?? [];
      const at = messages.findIndex((m) => m.id === messageId && m.role === 'agent');
      if (at < 0) throw new ApiError('That answer is no longer in this chat.', 'not_found', 404);
      const rated = { ...messages[at], rating };
      teamChats.set(
        teamId,
        messages.map((m, i) => (i === at ? rated : m)),
      );
      return rated;
    }),
  getTeamNotes: (teamId) =>
    later(() => {
      ownTeam(teamId);
      return teamNotes.get(teamId) ?? [];
    }),
  addTeamNote: (teamId, event) =>
    later(() => {
      ownTeam(teamId);
      // As the backend: the fields are checked, never the memo's words (#246).
      if (!EVENT_TYPES.some((t) => t.key === event.category) || !isIsoDate(event.startsOn)) {
        throw new ApiError('A team event needs its type and its date.', 'invalid_event', 422);
      }
      if (event.endsOn && (!isIsoDate(event.endsOn) || event.endsOn < event.startsOn)) {
        throw new ApiError('The event ends before it starts.', 'invalid_event', 422);
      }
      const memo = (event.memo ?? '').split(/\s+/).filter(Boolean).join(' ');
      const note: TeamNote = {
        id: `${teamId}-note${(teamNotes.get(teamId)?.length ?? 0) + 1}-${Date.now()}`,
        label: eventLabel(event.category, event.startsOn, event.endsOn),
        category: event.category,
        startsOn: event.startsOn,
        endsOn: event.endsOn ?? null,
        memo: memo || null,
        older: false,
        createdAt: new Date().toISOString(),
      };
      teamNotes.set(teamId, [...(teamNotes.get(teamId) ?? []), note]);
      return note;
    }),
  deleteTeamNote: (teamId, noteId) =>
    later(() => {
      ownTeam(teamId);
      teamNotes.set(
        teamId,
        (teamNotes.get(teamId) ?? []).filter((n) => n.id !== noteId),
      );
    }),
  getTeamAlerts: (teamId) =>
    later(() => {
      ownTeam(teamId);
      return mockTeamAlerts(teamId);
    }),
  getTeamActions: (teamId) =>
    later(() => {
      ownTeam(teamId);
      return actionsOf(teamId);
    }),
  getTeamPlaybook: (teamId) =>
    later(() => {
      ownTeam(teamId);
      return MOCK_PLAYS;
    }),
  planTeamChange: (teamId, change) =>
    later(() => {
      const team = ownTeam(teamId);
      const action = planChange(change, actionsOf(teamId));
      teamActions.set(teamId, [action, ...actionsOf(teamId)]);
      return { membersTold: team.members, action };
    }),
  decideTeamAction: (teamId, actionId, approve) =>
    later(() => {
      const team = ownTeam(teamId);
      const action = actionsOf(teamId).find((a) => a.id === actionId);
      if (!action) throw new ApiError('There is no such proposal.', 'not_found', 404);
      if (action.status !== 'proposed') {
        throw new ApiError('This proposal was already decided.', 'already_decided', 409);
      }
      action.status = approve ? 'approved' : 'declined';
      action.decidedAt = new Date().toISOString();
      return { membersTold: approve ? team.members : 0, action };
    }),
  setTeamImplementation: (teamId, actionId, tried) =>
    later(() => {
      ownTeam(teamId);
      const action = actionsOf(teamId).find((a) => a.id === actionId);
      if (!action) throw new ApiError('There is no such proposal.', 'not_found', 404);
      if (action.status !== 'approved' || action.kind !== 'challenge') {
        throw new ApiError('Only a confirmed change can be marked as tried.', 'not_approved', 409);
      }
      if (!action.startsOn || action.startsOn > isoDate(0)) {
        throw new ApiError('This change has not started yet.', 'not_started', 409);
      }
      action.implementation = tried === null ? null : tried ? 'tried' : 'not_tried';
      action.implementationAt = tried === null ? null : new Date().toISOString();
      return action;
    }),
  makeTeamReport: (teamId) =>
    later(() => {
      const team = ownTeam(teamId);
      const start = lastFullWeek();
      const existing = teamReports.get(teamId) ?? [];
      const found = existing.find((r) => r.week.start === start);
      if (found) return found;
      const report = mockReport(team, start);
      teamReports.set(teamId, [report, ...existing]);
      return report;
    }),
  previewTeam: (code) =>
    later<TeamPreview>(() => {
      const team = mockTeam(code);
      return {
        team: team.name,
        supervisor: team.supervisor,
        consent: MOCK_CONSENT.consent,
        consentVersion: MOCK_CONSENT.consentVersion,
      };
    }),
  joinTeam: (code, consentVersion) =>
    later<Membership>(() => {
      const team = mockTeam(code);
      if (consentVersion !== MOCK_CONSENT.consentVersion) {
        throw new ApiError(
          'What joining means has changed. Read it again.',
          'consent_changed',
          409,
        );
      }
      if (myTeams.some((m) => m.teamId === team.id)) {
        throw new ApiError('You are already in this team.', 'already_member', 409);
      }
      const membership: Membership = {
        teamId: team.id,
        team: team.name,
        supervisor: team.supervisor,
        joinedAt: new Date().toISOString(),
        shareLevels: false,
        levelsConsent: MOCK_CONSENT.levelsConsent,
        levelsConsentVersion: MOCK_CONSENT.levelsConsentVersion,
        checkinAlerts: false,
        checkinRuleChanged: false,
        checkinConsent: MOCK_CONSENT.checkinConsent,
        checkinConsentVersion: MOCK_CONSENT.checkinConsentVersion,
      };
      myTeams = [...myTeams, membership];
      return membership;
    }),
  getMyTeams: () => later(() => myTeams),
  shareTeamLevels: (teamId, share, consentVersion) =>
    later<Membership>(() => {
      const membership = ownMembership(teamId);
      if (share && consentVersion !== membership.levelsConsentVersion) {
        throw new ApiError('Read what sharing your levels means first.', 'consent_changed', 409);
      }
      membership.shareLevels = share;
      return membership;
    }),
  leaveTeam: (teamId) =>
    later(() => {
      ownMembership(teamId);
      myTeams = myTeams.filter((m) => m.teamId !== teamId);
      myCheckins = myCheckins.map((c) =>
        c.teamId === teamId && c.status === 'waiting'
          ? { ...c, status: 'withdrawn', withdrawnAt: new Date().toISOString() }
          : c,
      );
    }),
  shareTeamCheckin: (teamId, share, consentVersion) =>
    later<Membership>(() => {
      const membership = ownMembership(teamId);
      if (share && consentVersion !== membership.checkinConsentVersion) {
        throw new ApiError('Read what check-in alerts mean first.', 'consent_changed', 409);
      }
      membership.checkinAlerts = share;
      membership.checkinRuleChanged = false; // on agrees to the current rule; off is plainly off
      if (share && !myCheckins.some((c) => c.teamId === teamId)) {
        myCheckins = [sampleCheckin(membership), ...myCheckins];
      }
      if (!share) {
        myCheckins = myCheckins.map((c) =>
          c.teamId === teamId && c.status === 'waiting'
            ? { ...c, status: 'withdrawn', withdrawnAt: new Date().toISOString() }
            : c,
        );
      }
      return membership;
    }),
  getMyCheckins: () => later(() => myCheckins),
  getCalendarStatus: () => later(() => calendarStatus),
  getAccessTokens: () => later(() => accessTokens.map(({ token: _, ...info }) => info)),
  makeAccessToken: (name) =>
    later(() => {
      if (accessTokens.filter((t) => !t.revokedAt).length >= 5) {
        throw new ApiError('Revoke a token first: at most 5.', 'too_many_tokens', 409);
      }
      const made = {
        id: `tok-${accessTokens.length + 1}`,
        name: name.trim(),
        createdAt: new Date().toISOString(),
        lastUsedAt: null,
        revokedAt: null,
        activity: [],
        token: `pat_mock-${Math.random().toString(36).slice(2)}`,
      };
      accessTokens = [made, ...accessTokens];
      return made;
    }),
  revokeAccessToken: (id) =>
    later(() => {
      const found = accessTokens.find((t) => t.id === id);
      if (!found) throw new ApiError('No such token.', 'not_found', 404);
      found.revokedAt = found.revokedAt ?? new Date().toISOString();
    }),
  getHarnessSubmissions: () => later(() => harnessSubmissions.filter((h) => h.status === 'pending')),
  decideHarnessSubmission: (id, approve) =>
    later<HarnessSubmission>(() => {
      const found = harnessSubmissions.find((h) => h.id === id);
      if (!found) throw new ApiError('Nothing like that is waiting.', 'not_found', 404);
      if (found.status !== 'pending') {
        throw new ApiError('This was already approved or declined.', 'already_decided', 409);
      }
      found.status = approve ? 'approved' : 'declined';
      return found;
    }),
  getConnectRequest: (id) =>
    later(() => {
      const found = connectRequests[id];
      if (!found) throw new ApiError('This sign-in link is not valid.', 'not_found', 404);
      if (found.decided) {
        throw new ApiError('This sign-in was already answered.', 'already_decided', 409);
      }
      return found.request;
    }),
  decideConnectRequest: (id, allow) =>
    later(() => {
      const found = connectRequests[id];
      if (!found) throw new ApiError('This sign-in link is not valid.', 'not_found', 404);
      if (found.decided) {
        throw new ApiError('This sign-in was already answered.', 'already_decided', 409);
      }
      found.decided = true;
      return {
        redirectTo: allow
          ? 'http://127.0.0.1:5555/callback?code=mock&state=s'
          : 'http://127.0.0.1:5555/callback?error=access_denied&state=s',
      };
    }),
  disconnectCalendar: () =>
    later(() => {
      calendarStatus = { ...calendarStatus, connected: false, lastError: null };
      return calendarStatus;
    }),
  getMyCalendar: () => later(() => []),
  getTeamCalendar: (teamId) =>
    later(() => {
      if (!supervisedTeams.some((t) => t.id === teamId)) {
        throw new ApiError('No such team.', 'not_found', 404);
      }
      return mockTeamCalendar();
    }),
  sendCheckinNow: (id) =>
    later<OwnCheckin>(() => {
      const found = waitingCheckin(id);
      found.status = 'sent';
      found.sentAt = new Date().toISOString();
      return found;
    }),
  stopCheckin: (id) =>
    later<OwnCheckin>(() => {
      const found = waitingCheckin(id);
      found.status = 'withdrawn';
      found.withdrawnAt = new Date().toISOString();
      return found;
    }),
  getReceivedCheckins: () =>
    later(() => {
      const role = actionAccount().role;
      return role === 'hr' ? receivedCheckins : []; // checkin-v4: never a supervisor
    }),
  openCheckin: (id) => later(() => receivedCheckin(id)),
  markCheckin: (id, outcome, note) =>
    later<ReceivedCheckin>(() => {
      const found = receivedCheckin(id);
      found.mine = { ...found.mine, outcome, markedAt: new Date().toISOString() };
      found.note = note?.trim() || null;
      receivedCheckins = receivedCheckins.map((c) => (c.id === id ? found : c));
      return found;
    }),
  setTeamHr: (teamId, email) =>
    later(() => {
      const team = supervisedTeams.find((t) => t.id === teamId);
      if (!team) throw new ApiError('No such team.', 'not_found', 404);
      const address = email?.trim().toLowerCase() || null;
      if (address && accounts.some((a) => a.email === address && a.role !== 'hr')) {
        throw new ApiError(
          'This person already has a Patterns account that is not an HR account.',
          'not_hr',
          409,
        );
      }
      // Made up: an address starting with "hr" stands for an existing HR account; any other
      // address gets an invitation, as the backend emails one.
      const linked = !address || /^hr[^@]*@/.test(address);
      // An invitation leaves the current contact in place until the new person signs up.
      if (linked) team.hrEmail = address;
      team.hrInvited = linked ? null : address;
      return { email: address, invited: !linked };
    }),
  removeTeamMember: (teamId, email) =>
    later<RemovalReply>(() => {
      const team = supervisedTeams.find((t) => t.id === teamId);
      if (!team) throw new ApiError('No such team.', 'not_found', 404);
      const address = email.trim().toLowerCase();
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(address)) {
        throw new ApiError('Enter an email address.', 'invalid_email', 422);
      }
      // The mock keeps no roster of names, so like the backend it answers the same either way.
      return { message: `If they were in ${team.name}, they are no longer counted from now on.` };
    }),
  getHrTeams: () =>
    later<HrTeam[]>(() =>
      supervisedTeams
        .filter((t) => t.hrEmail)
        .map((t) => ({ id: t.id, name: t.name }))
        .sort((a, b) => a.name.localeCompare(b.name)),
    ),
  setTeamEmails: (teamId, emails) =>
    later(() => {
      const team = supervisedTeams.find((t) => t.id === teamId);
      if (!team) throw new ApiError('No such team.', 'not_found', 404);
      const address = emails.reportEmail?.trim().toLowerCase() || null;
      if (address && !/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(address)) {
        throw new ApiError('Enter an email address.', 'invalid_email', 422);
      }
      team.reportEmail = address;
      team.emails = { ...emails, reportEmail: address };
      return { ...team };
    }),
  getActions: () =>
    later(() => {
      const owner = actionAccount().id;
      return logDrafts
        .filter((d) => d.owner === owner)
        .map((d) => ({ ...d.action, log: { ...d.action.log } }));
    }),
  getAction: (id) =>
    later(() => {
      const { action } = ownedDraft(id);
      return { ...action, log: { ...action.log } };
    }),
  proposeAction: (requestKey, given) =>
    later(() => {
      const log = withMockReading(given);
      validateLog(log);
      const owner = actionAccount().id;
      const existing = logDrafts.find((d) => d.owner === owner && d.requestKey === requestKey);
      if (existing) {
        if (existing.first !== JSON.stringify(withoutReading(log)))
          throw new ApiError('Request key already used.', 'request_conflict', 409);
        return { ...existing.action, log: { ...existing.action.log } };
      }
      if (
        logDrafts.some(
          (d) =>
            d.owner === owner &&
            !['cancelled', 'undone'].includes(d.action.status) &&
            logSignature(d.action.log) === logSignature(log),
        )
      )
        throw new ApiError(
          'This entry already has a draft or a logged record.',
          'duplicate_log',
          409,
        );
      const now = new Date().toISOString();
      const action: HealthAction = {
        id: `draft_${++nextDraft}`,
        version: 1,
        status: 'draft',
        log: { ...log },
        error: null,
        pendingOperation: null,
        createdAt: now,
        updatedAt: now,
      };
      logDrafts.push({ owner, requestKey, first: JSON.stringify(withoutReading(log)), action });
      return { ...action, log: { ...action.log } };
    }),
  reviseAction: (id, version, given: HealthLog) =>
    later(() => {
      const log = withMockReading(given);
      validateLog(log);
      const record = ownedDraft(id, version);
      if (log.kind !== record.action.log.kind)
        throw new ApiError('Start a new draft to change the log type.', 'invalid_log', 422);
      if (
        logDrafts.some(
          (d) =>
            d.owner === record.owner &&
            d.action.id !== id &&
            !['cancelled', 'undone'].includes(d.action.status) &&
            logSignature(d.action.log) === logSignature(log),
        )
      )
        throw new ApiError(
          'This entry already has a draft or a logged record.',
          'duplicate_log',
          409,
        );
      transition(id, version, ['draft', 'failed'], 'draft');
      record.action = { ...record.action, log: { ...log }, version: version + 1, error: null };
      return { ...record.action, log: { ...record.action.log } };
    }),
  cancelAction: (id, version) =>
    later(() => transition(id, version, ['draft', 'failed'], 'cancelled')),
  confirmAction: (id, version) =>
    later(() => transition(id, version, ['draft', 'succeeded'], 'succeeded')),
  undoAction: (id, version) =>
    later(() => transition(id, version, ['succeeded', 'undone'], 'undone')),
  signUp: ({ email, password }) =>
    later(() => {
      const normalized = email.trim().toLowerCase();
      if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(normalized)) {
        throw new ApiError('Enter a valid email address.', 'invalid_email', 422);
      }
      if (password.length < 10) {
        throw new ApiError('Use a password of at least 10 characters.', 'weak_password', 422);
      }
      if (accounts.some((a) => a.email === normalized)) {
        throw new ApiError('An account with this email already exists.', 'email_taken', 409);
      }
      const account: MockAccount = {
        id: `u${accounts.length + 1}`,
        email: normalized,
        password,
        status: 'pending',
        isAdmin: false,
        role: 'member',
        requestedAt: new Date().toISOString(),
        hasData: false,
      };
      accounts = [...accounts, account];
      return signedIn(account);
    }),

  logIn: ({ email, password }) =>
    later(() => {
      const account = accounts.find((a) => a.email === email.trim().toLowerCase());
      if (!account || account.password !== password) {
        throw new ApiError('Wrong email or password.', 'invalid_credentials', 401);
      }
      return signedIn(account);
    }),

  logOut: () =>
    later(() => {
      sessions.delete(getToken() ?? '');
    }),

  getAccount: () => later(() => publicAccount(currentAccount())),

  // Google Health: connecting succeeds at once (no Google page) and a sync takes 3 seconds.
  getGoogleStatus: () => later(() => google),
  connectGoogle: (capability) =>
    later(() => {
      if (capability === 'calendar') {
        calendarStatus = { connected: true, lastSync: new Date().toISOString(), lastError: null, days: 78 };
        return { url: '' };
      }
      google = { ...google, status: 'active', missingScopes: [] };
      const account = accounts.find((a) => a.id === sessions.get(getToken() ?? ''));
      if (account) account.hasData = true; // the made-up history stands in for theirs
      startMockSync();
      return { url: '' }; // nothing to open
    }),
  syncGoogle: (options) =>
    later(() => {
      if (google.status !== 'active') {
        throw new ApiError('Connect Google Health first.', 'not_connected', 409);
      }
      // Like the server: the app's own syncs start at most one every 10 minutes.
      const recent =
        google.lastSync !== null && Date.now() - Date.parse(google.lastSync) < RESYNC_AFTER_MS;
      if (options?.force || (!recent && !google.syncing)) startMockSync();
      return google;
    }),
  disconnectGoogle: () =>
    later(() => {
      google = { ...google, status: 'none', syncing: false };
      return google;
    }),

  getAccessRequests: () =>
    later(() => {
      adminAccount();
      return accounts
        .filter((a) => a.status === 'pending')
        .map<AccessRequest>(({ id, email, requestedAt }) => ({ id, email, requestedAt }));
    }),

  decideAccessRequest: (id, approve, role = 'member') =>
    later(() => {
      adminAccount();
      const account = accounts.find((a) => a.id === id);
      if (!account) throw new ApiError('No such account.', 'not_found', 404);
      account.status = approve ? 'approved' : 'rejected';
      if (approve) account.role = role;
      if (!approve) {
        // Like the backend: a rejected person is signed out everywhere.
        for (const [token, owner] of sessions) if (owner === id) sessions.delete(token);
      }
      return publicAccount(account);
    }),

  getLatestReport: () =>
    later<Report>(() => {
      ownData();
      return {
        id: 'report_latest',
        period: { start: isoDate(27), end: isoDate(0) },
        createdAt: new Date().toISOString(),
        headline: 'Your sleep got less efficient as your bedtime moved later.',
        findings,
        questions,
        evidence,
      };
    }),

  getDay: (date) =>
    later(() => {
      ownData();
      return mockDay(date === 'latest' ? isoDate(0) : date);
    }),

  getMetricSeries: (metric, { end, days }) => later(() => mockSeries(metric, days, end)),

  getWorkouts: (date) =>
    later(() => ({
      available: true,
      // A made-up walk every other day.
      workouts:
        daysAgoOf(date) % 2
          ? []
          : [
              {
                id: `w-${date}`,
                exerciseType: 'WALKING',
                name: 'Walk',
                start: `${date}T07:30:00Z`,
                end: `${date}T08:05:00Z`,
                activeSeconds: 2100,
                steps: 3900,
                distanceKm: 2.9,
                caloriesKcal: 180,
                averageHeartRate: 104,
                activeZoneMinutes: 12,
                zoneSeconds: { light: 900, moderate: 600, vigorous: 0, peak: 0 },
                source: 'Demo tracker',
              },
            ],
    })),

  getHourlySteps: (date) =>
    later(() => ({
      available: true,
      steps: Array.from({ length: 24 }, (_, hour) =>
        hour < 7 || (daysAgoOf(date) === 0 && hour > new Date().getHours())
          ? null
          : Math.round(random(hour * 31 + daysAgoOf(date))() * 900),
      ),
    })),

  getSleepStages: (date) => later(() => mockNight(date)),

  getCheckIn: (date) => later(() => checkIns.find((c) => c.day === date) ?? null),

  getActionFollowup: (teamId, actionId) => later(() => { ownTeam(teamId); if (!actionsOf(teamId).some(a => a.id === actionId)) throw new ApiError('No such action.', 'not_found', 404); return {state: 'not_configured', figures: [], helpfulness: null}; }),
  getActionFeedback: (teamId) => later(() => { who5Form(teamId); return []; }),
  saveActionFeedback: () => later(() => { throw new ApiError('No action ready for feedback in this demo.', 'invalid_feedback', 422); }),
  withdrawActionFeedback: () => later(() => undefined),
  getAssistantAlertSharing: (teamId) => later(() => mockAlertSharing(teamId)),
  setAssistantAlertSharing: (teamId, enabled) => later(() => {
    const setting = mockAlertSharing(teamId);
    if (enabled) throw new ApiError('Supervisor assistant alert sharing is no longer available.', 'invalid_consent', 422);
    return setting;
  }),
  getWho5: (teamId) => later(() => who5Form(teamId)),
  saveWho5: (teamId, answers, consentVersion, roundStart) => later(() => {
    const form = who5Form(teamId);
    if (consentVersion !== form.consentVersion || roundStart !== form.round.start || answers.length !== 5 || answers.some(n => !Number.isInteger(n) || n < 0 || n > 5)) throw new ApiError('Invalid survey response.', 'invalid_survey', 422);
    who5Responses.set(`${currentAccount().email}:${teamId}:${roundStart}`, {answers: [...answers], completedOn: form.recall.end}); return who5Form(teamId);
  }),
  withdrawWho5: (teamId) => later(() => { const form = who5Form(teamId); who5Responses.delete(`${currentAccount().email}:${teamId}:${form.round.start}`); }),
  getTeamSurveys: (teamId, week) => later<TeamSurveys>(() => {
    ownTeam(teamId);
    const day = new Date(`${week ?? lastFullWeek()}T00:00:00Z`);
    day.setUTCDate(day.getUTCDate() - (day.getUTCDay()+6)%7);
    const start = day.toISOString().slice(0,10); day.setUTCDate(day.getUTCDate()+6);
    const window = {start, end: day.toISOString().slice(0,10)};
    return {who5: {collection: window, partial: window.end >= isoDate(0), recallDays: 14,
      source: 'https://www.who.int/publications/m/item/who-ucn-msd-mhe-2024.01',
      evidence: {id: 'mock-who5', tool: 'team_who5', metrics: [], windows: [window], n: 0, sufficient: false, stats: {mean_score: null, respondents: 0, minimum_members: 5, recall_span: null, descriptive: true}},
      note: 'Weekly collection rounds overlap in two-week recall. This is general reported well-being, not an action outcome.'},
      workload: {id: 'mock-workload', tool: 'team_pulse', metrics: [], windows: [window], n: 0, sufficient: false, stats: {respondents: 0, minimum_members: 5}}};
  }),
  getPulse: () => later(() => mockPulse()),

  sendFeedback: (feedback) =>
    later(() => {
      const text = feedback.text.trim();
      if (!text || text.length > 2000) {
        throw new ApiError('Write a few words first (up to 2000 characters).', 'invalid_request', 422);
      }
      const quoted = feedback.messageId
        ? chat.find((m) => m.id === feedback.messageId)?.text
        : undefined;
      mockFeedback.unshift({
        id: `feedback-${mockFeedback.length + 1}`,
        kind: feedback.kind,
        text,
        createdAt: new Date().toISOString(),
        quoted: quoted ?? null,
        email: currentAccount().email,
      });
    }),

  getFeedback: () =>
    later(() => {
      adminAccount();
      return mockFeedback;
    }),

  getOpsMetrics: (days) =>
    later(() => {
      adminAccount();
      return mockOpsMetrics(days);
    }),

  savePulse: (rating) =>
    later(() => {
      if (!Number.isInteger(rating) || rating < 1 || rating > 5) {
        throw new ApiError('The answer is a whole number from 1 to 5.', 'invalid_pulse', 422);
      }
      pulseAnswers.set(isoDate(0), rating);
      return mockPulse();
    }),

  getTeamPulse: (teamId) =>
    later(() => {
      ownTeam(teamId);
      return mockTeamPulse();
    }),
  getTeamObserved: (teamId) =>
    later<TeamObserved>(() => {
      ownTeam(teamId);
      // Made up, as the backend writes them: medians of the latest night or day, 5 people or more.
      return {
        minimumMembers: 5,
        figures: [
          ['sleep_minutes', 0, 430, 'Median sleep last night: 7 h 10 min, based on 6 members.'],
          ['resting_hr', 0, 61, `Median resting heart rate on ${shortDay(0)}: 61 bpm, based on 6 members.`],
          ['steps', 1, 8240, 'Median steps yesterday: 8,240, based on 6 members.'],
        ].map(([metric, offset, median, text]) => ({
          metric: metric as string,
          day: isoDate(offset as number),
          median: median as number,
          members: 6,
          text: text as string,
          evidenceId: `observed-${metric}`,
        })),
      };
    }),

  saveCheckIn: (checkIn) =>
    later(() => {
      if (checkIn.day !== isoDate(0)) {
        throw new ApiError("Only today's check-in can be set or changed.", 'invalid_checkin', 422);
      }
      if (!Number.isInteger(checkIn.rating) || checkIn.rating < 1 || checkIn.rating > 5) {
        throw new ApiError('The rating is a whole number from 1 to 5.', 'invalid_checkin', 422);
      }
      checkIns = [...checkIns.filter((c) => c.day !== checkIn.day), checkIn];
      return checkIn;
    }),

  getEvidence: (id) =>
    evidence[id]
      ? delay(evidence[id])
      : Promise.reject(new Error('This evidence no longer exists.')),

  answerQuestion: (questionId, answer) => {
    questions = questions.map((q) => (q.id === questionId ? { ...q, answer } : q));
    const updated = questions.find((q) => q.id === questionId);
    return updated ? delay(updated) : Promise.reject(new Error('Unknown question'));
  },

  getChat: (conversationId) => {
    const id = conversationId ?? latestConversation()?.id;
    if (conversationId && !conversations.some((c) => c.id === conversationId)) {
      return Promise.reject(new ApiError('No such conversation.', 'not_found', 404));
    }
    return delay(chat.filter((m) => m.conversationId === id));
  },

  getConversations: () =>
    delay(
      [...conversations]
        .sort(
          (a, b) => Number(b.pinned) - Number(a.pinned) || b.updatedAt.localeCompare(a.updatedAt),
        )
        .map((c) => ({ ...c, messages: chat.filter((m) => m.conversationId === c.id).length })),
    ),

  createConversation: () => delay(newConversation()),

  updateConversation: (id, { title, pinned }) => {
    const conversation = conversations.find((c) => c.id === id);
    if (!conversation) {
      return Promise.reject(new ApiError('No such conversation.', 'not_found', 404));
    }
    if (title !== undefined) conversation.title = conversationTitle(title);
    if (pinned !== undefined) conversation.pinned = pinned;
    return delay({ ...conversation });
  },

  deleteConversation: (id) => {
    conversations = conversations.filter((c) => c.id !== id);
    chat = chat.filter((m) => m.conversationId !== id);
    return delay(undefined);
  },

  sendMessage: (text, options) => {
    if (options.expert === 'nutrition') {
      return Promise.reject(new Error('The nutrition expert is not available yet.'));
    }
    // Like the backend: an edited or retried question replaces itself and what followed it.
    const replaced = options.replaces ? chat.find((m) => m.id === options.replaces) : undefined;
    if (options.replaces && (!replaced || replaced.role !== 'user')) {
      return Promise.reject(
        new ApiError('That message is no longer in this chat.', 'not_found', 404),
      );
    }
    if (replaced) {
      const start = chat.indexOf(replaced);
      chat = chat.filter((m, i) => i < start || m.conversationId !== replaced.conversationId);
    }
    const conversation = replaced
      ? conversations.find((c) => c.id === replaced.conversationId)
      : options.conversationId
        ? conversations.find((c) => c.id === options.conversationId)
        : (latestConversation() ?? newConversation());
    if (!conversation) {
      return Promise.reject(new ApiError('No such conversation.', 'not_found', 404));
    }
    if (conversation.title === NEW_CHAT) conversation.title = conversationTitle(text);
    conversation.updatedAt = new Date().toISOString();
    const { attachment } = options;
    const conversationId = conversation.id;
    const added = [
      message({
        role: 'user',
        text,
        evidenceIds: [],
        conversationId,
        ...(attachment && { attachment }),
      }),
    ];
    chat = [...chat, ...added];
    const prepared = proposeReminder(text);
    const answer = message({
      ...(prepared
        ? {
            role: 'assistant' as const,
            text: "Here's the reminder. Tap Set on the card to turn it on.",
            evidenceIds: [],
            answeredBy: 'general' as const,
            reminderIds: [prepared.id],
          }
        : reply(text, options)),
      conversationId,
    });
    chat = [...chat, answer];
    const asked = /remember that (.+)/i.exec(text);
    if (asked) {
      const id = `f_${Date.now().toString(36)}`;
      facts = [
        {
          id,
          kind: 'context',
          text: asked[1].slice(0, 120),
          status: 'proposed',
          action: 'keep',
          forgets: null,
          start: null,
          end: null,
          createdAt: new Date().toISOString(),
        },
        ...facts,
      ];
    }
    return delay([...added, answer]);
  },

  rateAnswer: (messageId, rating) => {
    // Like the backend: only an answer can be rated, and null takes the rating back.
    const found = chat.find((m) => m.id === messageId && m.role === 'assistant');
    if (!found) {
      return Promise.reject(
        new ApiError('That answer is no longer in this chat.', 'not_found', 404),
      );
    }
    const { rating: _old, ...rest } = found;
    const rated: ChatMessage = rating ? { ...rest, rating } : rest;
    chat = chat.map((m) => (m === found ? rated : m));
    return delay(rated);
  },

  getReminders: () =>
    delay(reminders.filter((r) => r.status !== 'declined' || r.source === 'agent')),

  createReminder: (reminder) =>
    later(() => {
      checkReminder(reminder);
      const created = mockReminder({
        ...reminder,
        id: `r_${Date.now().toString(36)}`,
        status: 'active',
        source: 'person',
      });
      reminders = [created, ...reminders];
      return created;
    }),

  changeReminder: (id, change) =>
    later(() => {
      const current = reminders.find((r) => r.id === id);
      if (!current) throw new ApiError('No such reminder.', 'not_found', 404);
      if (change.version !== current.version) {
        throw new ApiError('This reminder changed; reload and try again.', 'version_conflict', 409);
      }
      const next = {
        ...current,
        ...change,
        status: change.status ?? current.status,
        version: current.version + 1,
      };
      checkReminder(next);
      const updated = mockReminder(next);
      reminders = reminders.map((r) => (r.id === id ? updated : r));
      return updated;
    }),

  deleteReminder: (id) =>
    later(() => {
      reminders = reminders.filter((r) => r.id !== id);
    }),

  getNotificationSettings: () => delay(notificationSettings),

  updateNotificationSettings: (settings) => {
    if (
      !Number.isInteger(settings.maxPerDay) ||
      settings.maxPerDay < 1 ||
      settings.maxPerDay > 10
    ) {
      return Promise.reject(new Error('maxPerDay must be between 1 and 10'));
    }
    notificationSettings = settings;
    return delay(notificationSettings);
  },

  getNotifications: () =>
    delay({ items: inbox, unread: inbox.filter((n) => n.readAt === null).length }),

  readNotification: (id) =>
    later(() => {
      const found = inbox.find((n) => n.id === id);
      if (!found) throw new ApiError('No such notification.', 'not_found', 404);
      found.readAt ??= new Date().toISOString();
      return found;
    }),

  readAllNotifications: () =>
    later(() => {
      const now = new Date().toISOString();
      inbox = inbox.map((n) => ({ ...n, readAt: n.readAt ?? now }));
    }),

  setTimezone: () => delay(undefined),

  getUnusualNight: () => delay(unusualNight),

  setUnusualNight: (setting) => {
    unusualNight = { enabled: setting.enabled };
    return delay(unusualNight);
  },

  getAlarmSettings: () => delay(alarmSettings),

  updateAlarmSettings: (settings) => {
    alarmSettings = settings;
    return delay(alarmSettings);
  },

  sendAlarmFeedback: (alarmId, useful) =>
    later(() => {
      const found = inbox.find((n) => n.alarmId === alarmId);
      if (!found) throw new ApiError('No such alarm.', 'not_found', 404);
      found.alarmFeedback = useful ? 'useful' : 'not_useful';
    }),

  getMemory: () =>
    later(() => {
      const having = (status: MemoryFact['status']) => facts.filter((f) => f.status === status);
      return {
        waiting: having('proposed'),
        kept: having('approved'),
        noticed: having('candidate'),
        interests,
        episodes,
      };
    }),

  decideMemory: (id, keep) =>
    later(() => {
      const fact = factWith(id);
      if (fact.status !== 'proposed') {
        throw new ApiError('This fact was already decided.', 'invalid_request', 422);
      }
      inbox = inbox.map((n) =>
        n.factId === id ? { ...n, readAt: n.readAt ?? new Date().toISOString() } : n,
      );
      if (fact.action === 'forget') {
        // Forget deletes the kept fact with its card; keeping it drops only the card.
        facts = facts.filter((f) => f.id !== id && !(keep && f.id === fact.forgets));
        return fact;
      }
      facts = keep
        ? facts.map((f) => (f.id === id ? { ...f, status: 'approved' } : f))
        : facts.filter((f) => f.id !== id);
      return { ...fact, status: keep ? ('approved' as const) : fact.status };
    }),

  rewordMemory: (id, text) =>
    later(() => {
      const fact = { ...factWith(id), text };
      if (/insomnia|apnea|medication/i.test(text)) {
        throw new ApiError('Patterns does not keep medical details.', 'invalid_request', 422);
      }
      facts = facts.map((f) => (f.id === id ? fact : f));
      return fact;
    }),

  forgetMemory: (id) =>
    later(() => {
      factWith(id);
      facts = facts.filter((f) => f.id !== id);
    }),

  noteOpened: () => delay(undefined),

  muteInterest: (topic) =>
    later(() => {
      interests = interests.filter((i) => i.topic !== topic);
    }),

  forgetEpisode: (id) =>
    later(() => {
      episodes = episodes.filter((e) => e.id !== id);
    }),

  getDataStatus: () =>
    later<DataStatus>(() => {
      ownData();
      return {
        source: 'takeout',
        lastSync: new Date(Date.now() - 2 * 3600_000).toISOString(),
        range: { start: isoDate(110), end: isoDate(0) },
        coverage: [
          { metric: 'steps', label: 'Steps', fractionPresent: 1 },
          { metric: 'sleep_minutes', label: 'Sleep', fractionPresent: 0.96 },
          { metric: 'hrv_ms', label: 'HRV', fractionPresent: 0.93 },
          { metric: 'readiness', label: 'Readiness', fractionPresent: 0.89 },
          { metric: 'skin_temp_variation_c', label: 'Skin temperature', fractionPresent: 0.86 },
        ],
        lowWearDays: [isoDate(40), isoDate(39)],
      };
    }),
};
