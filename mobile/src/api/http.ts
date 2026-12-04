// Client for the real backend API. Endpoints the backend does not serve yet fall back to
// `fallback` (the mock), so the app can move to the real API one endpoint at a time.
import { getToken } from './token';
import { isDailyResponse } from './dailyResponse';
import type {
  AccessRequest,
  Account,
  AlarmSettings,
  ApiClient,
  AppNotification,
  ChatMessage,
  CheckIn,
  Conversation,
  MemoryFact,
  MemoryPage,
  Credentials,
  DataStatus,
  DaySummary,
  DayWorkouts,
  Evidence,
  GoogleStatus,
  HealthAction,
  HourlySteps,
  NightStages,
  FeedbackRow,
  OpsMetrics,
  ActionFollowup,
  ActionFeedbackForm,
  AssistantAlertSharing,
  Who5Form,
  TeamSurveys,
  PulseToday,
  TeamPulse,
  Inbox,
  CalendarDay,
  CalendarStatus,
  AccessTokenInfo,
  ConnectRequest,
  HarnessSubmission,
  MadeAccessToken,
  Membership,
  TeamCalendar,
  TeamObserved,
  OwnCheckin,
  ReceivedCheckin,
  MetricSeries,
  NotificationSettings,
  UnusualNight,
  Reminder,
  Report,
  SignedIn,
  SupervisedTeam,
  TeamAction,
  TeamPlay,
  TeamAlert,
  TeamChatMessage,
  TeamNote,
  TeamPreview,
  TeamFindingEvidence,
  TeamMetricEvidence,
  TeamMetrics,
  TeamReport,
  TeamReportSummary,
  HrTeam,
  RemovalReply,
} from './types';

const TIMEOUT_MS = 15_000;
// An answer can take up to a minute; the server stops waiting after about 55 s.
const CHAT_TIMEOUT_MS = 70_000;

/** An error the screens can show as is. */
export class ApiError extends Error {
  constructor(
    message: string,
    readonly code: string,
    readonly status?: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export async function request<T>(
  baseUrl: string,
  path: string,
  init?: RequestInit,
  timeoutMs = TIMEOUT_MS,
): Promise<T> {
  const token = getToken();
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  let response: Response;
  try {
    response = await fetch(`${baseUrl.replace(/\/$/, '')}${path}`, {
      ...init,
      headers: {
        'Content-Type': 'application/json',
        ...(token && { Authorization: `Bearer ${token}` }),
        ...init?.headers,
      },
      signal: controller.signal,
    });
  } catch (error) {
    const timedOut = error instanceof Error && error.name === 'AbortError';
    throw new ApiError(
      timedOut ? 'The server took too long to answer.' : 'Could not reach the server.',
      timedOut ? 'timeout' : 'network',
    );
  } finally {
    clearTimeout(timer);
  }

  const body = await response.json().catch(() => {
    if (response.ok && response.status !== 204 && response.status !== 205) {
      throw new ApiError(
        'The server returned an unreadable response. Please try again.',
        'invalid_response',
        response.status,
      );
    }
    return null;
  });
  if (!response.ok) {
    // The backend answers errors as {"error": {"code", "message"}}.
    const error = body?.error;
    throw new ApiError(
      typeof error?.message === 'string' ? error.message : `Request failed (${response.status}).`,
      typeof error?.code === 'string' ? error.code : 'http_error',
      response.status,
    );
  }
  return body as T;
}

function post<T>(baseUrl: string, path: string, body?: unknown, timeoutMs?: number): Promise<T> {
  return request<T>(
    baseUrl,
    path,
    { method: 'POST', ...(body !== undefined && { body: JSON.stringify(body) }) },
    timeoutMs,
  );
}

export function httpClient(baseUrl: string, fallback: ApiClient): ApiClient {
  return {
    ...fallback,
    getActions: () => request<HealthAction[]>(baseUrl, '/actions'),
    getAction: (id) => request<HealthAction>(baseUrl, `/actions/${encodeURIComponent(id)}`),
    proposeAction: (requestKey, log) =>
      post<HealthAction>(baseUrl, '/actions', { requestKey, log }),
    reviseAction: (id, version, log) =>
      post<HealthAction>(baseUrl, `/actions/${encodeURIComponent(id)}/revise`, { version, log }),
    cancelAction: (id, version) =>
      post<HealthAction>(baseUrl, `/actions/${encodeURIComponent(id)}/cancel`, { version }),
    confirmAction: (id, version) =>
      post<HealthAction>(
        baseUrl,
        `/actions/${encodeURIComponent(id)}/confirm`,
        { version },
        30_000,
      ),
    undoAction: (id, version) =>
      post<HealthAction>(baseUrl, `/actions/${encodeURIComponent(id)}/undo`, { version }, 30_000),
    signUp: (credentials: Credentials) => post<SignedIn>(baseUrl, '/auth/signup', credentials),
    logIn: (credentials: Credentials) => post<SignedIn>(baseUrl, '/auth/login', credentials),
    logOut: () => post<void>(baseUrl, '/auth/logout'),
    getAccount: () => request<Account>(baseUrl, '/auth/me'),
    getAccessRequests: () => request<AccessRequest[]>(baseUrl, '/admin/access-requests'),
    decideAccessRequest: (id, approve, role) =>
      post<Account>(
        baseUrl,
        `/admin/access-requests/${encodeURIComponent(id)}/${approve ? 'approve' : 'reject'}`,
        approve && role ? { role } : undefined,
      ),
    getDataStatus: () => request<DataStatus>(baseUrl, '/data/status'),
    getReminders: () => request<Reminder[]>(baseUrl, '/reminders'),
    createReminder: (reminder) => post<Reminder>(baseUrl, '/reminders', reminder),
    changeReminder: (id, change) =>
      request<Reminder>(baseUrl, `/reminders/${encodeURIComponent(id)}`, {
        method: 'PATCH',
        body: JSON.stringify(change),
      }),
    deleteReminder: (id) =>
      request<void>(baseUrl, `/reminders/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    getNotificationSettings: () => request<NotificationSettings>(baseUrl, '/notification-settings'),
    updateNotificationSettings: (settings) =>
      request<NotificationSettings>(baseUrl, '/notification-settings', {
        method: 'PUT',
        body: JSON.stringify(settings),
      }),
    getNotifications: () => request<Inbox>(baseUrl, '/notifications'),
    readNotification: (id) =>
      post<AppNotification>(baseUrl, `/notifications/${encodeURIComponent(id)}/read`),
    readAllNotifications: () => post<void>(baseUrl, '/notifications/read-all'),
    getAlarmSettings: () => request<AlarmSettings>(baseUrl, '/alarm-settings'),
    updateAlarmSettings: (settings) =>
      request<AlarmSettings>(baseUrl, '/alarm-settings', {
        method: 'PUT',
        body: JSON.stringify(settings),
      }),
    sendAlarmFeedback: (alarmId, useful) =>
      post<unknown>(baseUrl, `/alarms/${encodeURIComponent(alarmId)}/feedback`, { useful }).then(
        () => undefined,
      ),
    getMemory: () => request<MemoryPage>(baseUrl, '/memory'),
    decideMemory: (id, keep) =>
      post<MemoryFact>(baseUrl, `/memory/facts/${encodeURIComponent(id)}/decision`, { keep }),
    rewordMemory: (id, text) =>
      request<MemoryFact>(baseUrl, `/memory/facts/${encodeURIComponent(id)}`, {
        method: 'PATCH',
        body: JSON.stringify({ text }),
      }),
    forgetMemory: (id) =>
      request<void>(baseUrl, `/memory/facts/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    noteOpened: (topic) => post<void>(baseUrl, '/memory/interests', { topic }),
    muteInterest: (topic) =>
      request<void>(baseUrl, `/memory/interests/${encodeURIComponent(topic)}`, {
        method: 'DELETE',
      }),
    forgetEpisode: (id) =>
      request<void>(baseUrl, `/memory/episodes/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    setTimezone: (timezone) =>
      request<void>(baseUrl, '/me/timezone', { method: 'PUT', body: JSON.stringify({ timezone }) }),
    getUnusualNight: () => request<UnusualNight>(baseUrl, '/me/unusual-night'),
    setUnusualNight: (setting) =>
      request<UnusualNight>(baseUrl, '/me/unusual-night', {
        method: 'PUT',
        body: JSON.stringify(setting),
      }),
    previewTeam: (code) => post<TeamPreview>(baseUrl, '/teams/preview', { code }),
    joinTeam: (code, consentVersion) =>
      post<Membership>(baseUrl, '/teams/join', { code, consentVersion }),
    getMyTeams: () => request<Membership[]>(baseUrl, '/me/teams'),
    shareTeamLevels: (teamId, share, consentVersion) =>
      post<Membership>(baseUrl, `/me/teams/${encodeURIComponent(teamId)}/levels`, {
        share,
        consentVersion,
      }),
    leaveTeam: (teamId) => post<void>(baseUrl, `/me/teams/${encodeURIComponent(teamId)}/leave`),
    shareTeamCheckin: (teamId, share, consentVersion) =>
      post<Membership>(baseUrl, `/me/teams/${encodeURIComponent(teamId)}/checkin`, {
        share,
        consentVersion,
      }),
    getMyCheckins: () => request<OwnCheckin[]>(baseUrl, '/me/checkins'),
    getCalendarStatus: () => request<CalendarStatus>(baseUrl, '/calendar/status'),
    getAccessTokens: () => request<AccessTokenInfo[]>(baseUrl, '/me/tokens'),
    makeAccessToken: (name) => post<MadeAccessToken>(baseUrl, '/me/tokens', { name }),
    revokeAccessToken: (id) =>
      request<void>(baseUrl, `/me/tokens/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    getHarnessSubmissions: () => request<HarnessSubmission[]>(baseUrl, '/me/harness'),
    decideHarnessSubmission: (id, approve) =>
      post<HarnessSubmission>(
        baseUrl,
        `/me/harness/${encodeURIComponent(id)}/${approve ? 'approve' : 'decline'}`,
      ),
    getConnectRequest: (id) =>
      request<ConnectRequest>(baseUrl, `/oauth/requests/${encodeURIComponent(id)}`),
    decideConnectRequest: (id, allow) =>
      post<{ redirectTo: string }>(baseUrl, `/oauth/requests/${encodeURIComponent(id)}`, {
        allow,
      }),
    disconnectCalendar: () => post<CalendarStatus>(baseUrl, '/calendar/disconnect'),
    getMyCalendar: () => request<CalendarDay[]>(baseUrl, '/me/calendar'),
    getTeamCalendar: (teamId, week) =>
      request<TeamCalendar>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/calendar${week ? `?week=${week}` : ''}`,
      ),
    sendCheckinNow: (id) =>
      post<OwnCheckin>(baseUrl, `/me/checkins/${encodeURIComponent(id)}/send`),
    stopCheckin: (id) => post<OwnCheckin>(baseUrl, `/me/checkins/${encodeURIComponent(id)}/stop`),
    getReceivedCheckins: () => request<ReceivedCheckin[]>(baseUrl, '/checkins'),
    openCheckin: (id) => post<ReceivedCheckin>(baseUrl, `/checkins/${encodeURIComponent(id)}/open`),
    markCheckin: (id, outcome, note) =>
      post<ReceivedCheckin>(baseUrl, `/checkins/${encodeURIComponent(id)}/mark`, {
        outcome,
        note,
      }),
    setTeamHr: (teamId, email) =>
      request<{ email: string | null; invited: boolean }>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/hr`,
        {
          method: 'PUT',
          body: JSON.stringify({ email }),
        },
      ),
    setTeamEmails: (teamId, emails) =>
      request<SupervisedTeam>(baseUrl, `/teams/${encodeURIComponent(teamId)}/emails`, {
        method: 'PUT',
        body: JSON.stringify(emails),
      }),
    removeTeamMember: (teamId, email) =>
      post<RemovalReply>(baseUrl, `/teams/${encodeURIComponent(teamId)}/removals`, { email }),
    getHrTeams: () => request<HrTeam[]>(baseUrl, '/hr/teams'),
    getTeams: () => request<SupervisedTeam[]>(baseUrl, '/teams'),
    createTeam: (name) => post<SupervisedTeam>(baseUrl, '/teams', { name }),
    rotateTeamCode: (teamId) =>
      post<SupervisedTeam>(baseUrl, `/teams/${encodeURIComponent(teamId)}/invite-code`),
    getTeamReports: (teamId) =>
      request<TeamReportSummary[]>(baseUrl, `/teams/${encodeURIComponent(teamId)}/reports`),
    getTeamReport: (teamId, week) =>
      request<TeamReport>(baseUrl, `/teams/${encodeURIComponent(teamId)}/reports/${week}`),
    getTeamEvidence: (teamId, week, evidenceId) =>
      request<TeamFindingEvidence>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/reports/${week}/evidence/${encodeURIComponent(evidenceId)}`,
      ),
    renewTeamAgreement: (id, consentVersion) =>
      post<Membership>(baseUrl, `/me/teams/${encodeURIComponent(id)}/agreement`, {
        consentVersion,
      }),
    getDailyTeamMetrics: async (id, day) => {
      const result = await request<unknown>(
        baseUrl,
        `/teams/${encodeURIComponent(id)}/daily-metrics${day ? '?day=' + encodeURIComponent(day) : ''}`,
      );
      if (!isDailyResponse(result)) {
        throw new ApiError(
          'The server returned incomplete or incompatible daily figures. Please try again.',
          'invalid_response',
        );
      }
      if ((day && result.day !== day) || (!day && !result.partial)) {
        throw new ApiError(
          'The server returned figures for a different requested date. Please try again.',
          'stale_response',
        );
      }
      return result;
    },
    getTeamMetrics: (teamId, week) =>
      request<TeamMetrics>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/metrics${week ? `?week=${week}` : ''}`,
      ),
    getTeamMetric: (teamId, week, metric) =>
      request<TeamMetricEvidence>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/metrics/${week}/${encodeURIComponent(metric)}`,
      ),
    getTeamChat: (teamId) =>
      request<TeamChatMessage[]>(baseUrl, `/teams/${encodeURIComponent(teamId)}/chat`),
    rateTeamAnswer: (teamId, messageId, rating) =>
      request<TeamChatMessage>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/chat/${encodeURIComponent(messageId)}/rating`,
        { method: 'PUT', body: JSON.stringify({ rating }) },
      ),
    getTeamNotes: (teamId) =>
      request<TeamNote[]>(baseUrl, `/teams/${encodeURIComponent(teamId)}/notes`),
    addTeamNote: (teamId, event) =>
      post<TeamNote>(baseUrl, `/teams/${encodeURIComponent(teamId)}/notes`, {
        category: event.category,
        startsOn: event.startsOn,
        endsOn: event.endsOn ?? null,
        memo: event.memo ?? null,
      }),
    deleteTeamNote: (teamId, noteId) =>
      request<void>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/notes/${encodeURIComponent(noteId)}`,
        { method: 'DELETE' },
      ),
    getTeamAlerts: (teamId) =>
      request<TeamAlert[]>(baseUrl, `/teams/${encodeURIComponent(teamId)}/alerts`),
    getTeamActions: (teamId) =>
      request<TeamAction[]>(baseUrl, `/teams/${encodeURIComponent(teamId)}/actions`),
    decideTeamAction: (teamId, actionId, approve) =>
      post<{ membersTold: number; action: TeamAction }>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/actions/${encodeURIComponent(actionId)}/${
          approve ? 'approve' : 'decline'
        }`,
      ),
    setTeamImplementation: (teamId, actionId, tried) =>
      request<TeamAction>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/actions/${encodeURIComponent(actionId)}/implementation`,
        { method: 'PUT', body: JSON.stringify({ tried }) },
      ),
    getTeamPlaybook: (teamId) =>
      request<TeamPlay[]>(baseUrl, `/teams/${encodeURIComponent(teamId)}/playbook`),
    planTeamChange: (teamId, change) =>
      post<{ membersTold: number; action: TeamAction }>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/actions`,
        change,
      ),
    makeTeamReport: (teamId, week) =>
      post<TeamReport>(baseUrl, `/teams/${encodeURIComponent(teamId)}/reports`, { week }, 60_000),
    getLatestReport: () => request<Report>(baseUrl, '/reports/latest'),
    getDay: (date) => request<DaySummary>(baseUrl, `/days/${encodeURIComponent(date)}`),
    getWorkouts: (date) => request<DayWorkouts>(baseUrl, `/days/${date}/workouts`),
    getHourlySteps: (date) => request<HourlySteps>(baseUrl, `/days/${date}/hourly`),
    getSleepStages: (date) => request<NightStages>(baseUrl, `/days/${date}/sleep`),
    getCheckIn: (date) => request<CheckIn | null>(baseUrl, `/checkins/${date}`),
    getActionFollowup: (teamId, actionId) =>
      request<ActionFollowup>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/actions/${encodeURIComponent(actionId)}/followup`,
      ),
    getActionFeedback: (teamId) =>
      request<ActionFeedbackForm[]>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/action-feedback`,
      ),
    saveActionFeedback: async (teamId, actionId, rating, consentVersion) => {
      await request<unknown>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/actions/${encodeURIComponent(actionId)}/feedback`,
        { method: 'PUT', body: JSON.stringify({ rating, consentVersion }) },
      );
    },
    withdrawActionFeedback: async (teamId, actionId) => {
      await request<unknown>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/actions/${encodeURIComponent(actionId)}/feedback`,
        { method: 'DELETE' },
      );
    },
    getAssistantAlertSharing: (teamId) =>
      request<AssistantAlertSharing>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/assistant-alert-sharing`,
      ),
    setAssistantAlertSharing: (teamId, enabled, consentVersion) =>
      request<AssistantAlertSharing>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/assistant-alert-sharing`,
        { method: 'PUT', body: JSON.stringify({ enabled, consentVersion }) },
      ),
    getWho5: (teamId) =>
      request<Who5Form>(baseUrl, `/teams/${encodeURIComponent(teamId)}/who5/mine`),
    saveWho5: (teamId, answers, consentVersion, roundStart) =>
      request<Who5Form>(baseUrl, `/teams/${encodeURIComponent(teamId)}/who5/mine`, {
        method: 'PUT',
        body: JSON.stringify({ answers, consentVersion, roundStart }),
      }),
    withdrawWho5: async (teamId) => {
      await request<unknown>(baseUrl, `/teams/${encodeURIComponent(teamId)}/who5/mine`, {
        method: 'DELETE',
      });
    },
    getTeamSurveys: (teamId, week) =>
      request<TeamSurveys>(
        baseUrl,
        `/teams/${encodeURIComponent(teamId)}/surveys${week ? `?week=${encodeURIComponent(week)}` : ''}`,
      ),
    getPulse: () => request<PulseToday>(baseUrl, '/pulse/today'),
    getOpsMetrics: (days) => request<OpsMetrics>(baseUrl, `/admin/metrics?days=${days}`),
    sendFeedback: async (feedback) => {
      await request<unknown>(baseUrl, '/feedback', {
        method: 'POST',
        body: JSON.stringify(feedback),
      });
    },
    getFeedback: () => request<FeedbackRow[]>(baseUrl, '/admin/feedback'),
    savePulse: (rating) =>
      request<PulseToday>(baseUrl, '/pulse/today', {
        method: 'PUT',
        body: JSON.stringify({ rating }),
      }),
    getTeamPulse: (teamId) =>
      request<TeamPulse>(baseUrl, `/teams/${encodeURIComponent(teamId)}/pulse`),
    getTeamObserved: (teamId) =>
      request<TeamObserved>(baseUrl, `/teams/${encodeURIComponent(teamId)}/observed`),
    saveCheckIn: (checkIn) =>
      request<CheckIn>(baseUrl, `/checkins/${checkIn.day}`, {
        method: 'PUT',
        body: JSON.stringify(checkIn),
      }),
    getMetricSeries: (metric, { end, days }) =>
      request<MetricSeries>(
        baseUrl,
        `/metrics/${encodeURIComponent(metric)}?days=${days}${end ? `&end=${end}` : ''}`,
      ),
    getEvidence: (id) => request<Evidence>(baseUrl, `/evidence/${encodeURIComponent(id)}`),
    getChat: (conversationId) =>
      request<ChatMessage[]>(
        baseUrl,
        conversationId ? `/chat?conversation=${encodeURIComponent(conversationId)}` : '/chat',
      ),
    getConversations: () => request<Conversation[]>(baseUrl, '/conversations'),
    createConversation: () => post<Conversation>(baseUrl, '/conversations'),
    updateConversation: (id, changes) =>
      request<Conversation>(baseUrl, `/conversations/${encodeURIComponent(id)}`, {
        method: 'PATCH',
        body: JSON.stringify(changes),
      }),
    deleteConversation: (id) =>
      request<void>(baseUrl, `/conversations/${encodeURIComponent(id)}`, { method: 'DELETE' }),
    getGoogleStatus: () => request<GoogleStatus>(baseUrl, '/google/status'),
    connectGoogle: (capability) =>
      post<{ url: string }>(baseUrl, '/google/connect', capability ? { capability } : undefined),
    syncGoogle: (options) =>
      post<GoogleStatus>(baseUrl, '/google/sync', { force: options?.force ?? false }),
    disconnectGoogle: () => post<GoogleStatus>(baseUrl, '/google/disconnect'),
    rateAnswer: (messageId, rating) =>
      request<ChatMessage>(baseUrl, `/chat/${encodeURIComponent(messageId)}/rating`, {
        method: 'PUT',
        body: JSON.stringify({ rating }),
      }),
    sendMessage: (text, { expert, depth, attachment, conversationId, replaces }) =>
      post<ChatMessage[]>(
        baseUrl,
        '/chat',
        { text, expert, depth, attachment, conversationId, replaces },
        CHAT_TIMEOUT_MS,
      ),
  };
}
