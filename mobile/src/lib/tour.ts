// The first-use guide: what Patterns does and the few steps to get going, shown once per account
// on this device after sign-in, and again from Settings. Plain copy, nothing medical.
import type { Ionicons } from '@expo/vector-icons';
import * as SecureStore from 'expo-secure-store';
import { Platform } from 'react-native';

export interface TourStep {
  icon: keyof typeof Ionicons.glyphMap;
  title: string;
  body: string;
  points: string[];
  // A step that needs the person to do something links to where it is done.
  action?: { label: string; href: TourHref };
}

export type TourHref = '/settings' | '/teams' | '/ask' | '/overview' | '/checkins';
export type TourRole = 'member' | 'supervisor' | 'hr';

/** The individual app's guide, shown only while its features are on (docs/pivot.md). */
export const TOUR_STEPS: TourStep[] = [
  {
    icon: 'pulse',
    title: 'Welcome to Patterns',
    body: 'Patterns reads your own Fitbit data and tells you what changed, and why it might have.',
    points: [
      'Every claim comes with the statistic behind it: tap it to see the numbers.',
      'It compares you with your own usual range, never with other people.',
      'It describes patterns in your data. It is not medical advice.',
    ],
  },
  {
    icon: 'link',
    title: 'Connect your Fitbit',
    body: 'Patterns needs your data first. Connect it once; it then stays up to date by itself.',
    points: [
      'Settings → Google Health → Connect, and sign in with the Google account your Fitbit uses.',
      'Allow every permission Google asks for, so sleep, heart and activity all come in.',
      'Your history appears after the first sync; wear the watch at night for sleep data.',
    ],
    action: { label: 'Connect now', href: '/settings' },
  },
  {
    icon: 'today',
    title: 'Today',
    body: 'Your day at a glance: recovery, strain and sleep, your night stage by stage, steps by the hour, and heart and body against your usual range.',
    points: [
      'Tap the insight line or any figure for what is behind it.',
      'Each morning, answer "How do you feel?" in one tap: it helps explain changes.',
      'The arrows at the top go back to earlier days.',
    ],
  },
  {
    icon: 'chatbubble-ellipses',
    title: 'Ask anything about your data',
    body: 'Write as you would to a friend.',
    points: [
      '"How did I sleep this week?", "Why was my recovery low on Tuesday?", "Am I more active on weekends?"',
      'Log a meal or a workout in words ("chicken and rice, 100 g each"): a card shows what will be saved, and nothing is saved until you tap Log it.',
      'Ask for habit ideas too: it suggests options grounded in your own numbers.',
    ],
    action: { label: 'Try a question', href: '/ask' },
  },
  {
    icon: 'notifications',
    title: 'Reminders and alerts',
    body: 'Ask in the chat for a reminder ("remind me to sleep by 11 on weeknights") and it appears under Reminders.',
    points: [
      'Patterns also tells you when something in your data changes clearly.',
      'You can edit or remove any reminder at any time.',
    ],
  },
  {
    icon: 'people',
    title: 'Join your team',
    body: 'If you were given a team code, join from Settings → Teams.',
    points: [
      'Each evening Today asks one question: "How demanding was your day?" One tap.',
      'Your supervisor only ever sees team totals from five or more people, never your own data or answers.',
      'Sharing your own weekly levels is optional, and you can stop at any time.',
    ],
    action: { label: 'Join a team', href: '/teams' },
  },
  {
    icon: 'shield-checkmark',
    title: 'Your data',
    body: 'Your data and questions are stored to answer you, and only used in totals that describe nobody.',
    points: [
      'Thumbs up or down on an answer tells us what to fix.',
      'You can ask for your account and everything in it to be deleted.',
      'That is it. Start with Today, or connect your Fitbit if you have not yet.',
    ],
  },
];

// The team product's guides, one per role (docs/pivot.md, docs/escalation.md).
const NOT_MEDICAL = 'It describes patterns in data. It is not medical advice.';

export const SUPERVISOR_STEPS: TourStep[] = [
  {
    icon: 'pulse',
    title: 'Welcome to Patterns',
    body: "Patterns turns your team's Fitbit data into weekly team figures and a Monday briefing.",
    points: [
      'Every figure comes with the statistic behind it: tap it to see the numbers.',
      'A figure comes only from 5 or more people, each against their own usual, never one person.',
      NOT_MEDICAL,
    ],
  },
  {
    icon: 'people',
    title: "Your team's week",
    body: "Overview: the week's five figures, the briefing, what changed week by week, which way most of the team moved, meeting load and reported well-being.",
    points: [
      'A figure from fewer than 5 people is withheld, and the screen says so.',
      'Past weeks keep each report as it was made.',
      'Members who choose to can share their own weekly levels with you.',
    ],
    action: { label: 'Open Overview', href: '/overview' },
  },
  {
    icon: 'analytics',
    title: 'Explore and plan',
    body: 'Metrics shows every team metric week by week or day by day; Actions is where you plan a change for the whole team.',
    points: [
      'The briefing may suggest a change; you decide, and nothing happens without you.',
      'A change you try is followed up after seven days with the same figures.',
    ],
  },
  {
    icon: 'sparkles',
    title: 'Ask from your assistant',
    body: 'Connect Claude or Codex in Settings, then ask about your teams in your own words.',
    points: [
      'It reads the same team figures and evidence you see, never one person.',
      'Anything it would add waits for your approval in the app.',
    ],
    action: { label: 'Connect an assistant', href: '/settings' },
  },
  {
    icon: 'shield-checkmark',
    title: 'What you never see',
    body: "No one's own data, and no individual alert.",
    points: [
      "If a member turned check-in alerts on and their data meets the rule, only the team's HR contact is told, after the person had an hour to stop it.",
      'You are not told that an alert happened, or how many.',
      'You name the HR contact in Settings, under your team.',
    ],
  },
];

export const HR_STEPS: TourStep[] = [
  {
    icon: 'pulse',
    title: 'Welcome to Patterns',
    body: "As a team's HR contact, you receive its check-in alerts, and nothing else about the team.",
    points: ["No team figures and no one's data.", NOT_MEDICAL],
  },
  {
    icon: 'hand-left',
    title: 'Check-ins',
    body: 'When a member who turned check-in alerts on meets the rule, their name appears under Check-ins, and you get an email.',
    points: [
      'You see the name only: no values, metrics or reasons.',
      'The person was told first and had an hour to stop it.',
      'Mark it once you have checked in; one still open after three days is shown again.',
    ],
    action: { label: 'Open Check-ins', href: '/checkins' },
  },
  {
    icon: 'shield-checkmark',
    title: 'What stays private',
    body: 'The supervisor never sees an alert, or how many there were.',
    points: [
      'A member can turn check-in alerts off at any time, which withdraws one still waiting.',
    ],
  },
];

export const MEMBER_STEPS: TourStep[] = [
  {
    icon: 'pulse',
    title: 'Welcome to Patterns',
    body: "Patterns turns your team's Fitbit data into weekly team totals for your supervisor.",
    points: [
      'A total comes only from 5 or more people, never from you alone.',
      'Each person is compared with their own usual, never with other people.',
      NOT_MEDICAL,
    ],
  },
  TOUR_STEPS[1], // Connect your Fitbit
  {
    icon: 'people',
    title: 'Join your team',
    body: 'If you were given a team code, join from Settings → Teams.',
    points: [
      'Your supervisor only ever sees team totals from five or more people, never your own data or answers.',
      'Sharing your own weekly levels is optional, and you can stop at any time.',
    ],
    action: { label: 'Join a team', href: '/teams' },
  },
  {
    icon: 'hand-left',
    title: 'Check-in alerts, if you want them',
    body: 'Off unless you turn them on in Settings → Teams.',
    points: [
      "If your data meets the rule, you are told first and have an hour to stop it; then only the team's HR contact sees your name.",
      'Your supervisor never sees it.',
    ],
  },
  {
    icon: 'shield-checkmark',
    title: 'Your data',
    body: 'Your data is stored to make the team totals, and is only used in totals that describe nobody.',
    points: ['You can ask for your account and everything in it to be deleted.'],
  },
];

/** The guide for this account: its role's, or the individual app's while that is on. */
export function tourSteps(role: TourRole | undefined, personal: boolean): TourStep[] {
  if (role === 'supervisor') return SUPERVISOR_STEPS;
  if (role === 'hr') return HR_STEPS;
  return personal ? TOUR_STEPS : MEMBER_STEPS;
}

const PREFIX = 'patterns.tour.';

/** The storage key for one account: a plain hash, so the email is not written as a key name. */
export function tourKey(email: string): string {
  let hash = 0;
  for (const char of email.trim().toLowerCase()) hash = (hash * 31 + char.charCodeAt(0)) >>> 0;
  return `${PREFIX}${hash.toString(36)}`;
}

/** Whether this account has seen the guide on this device; a storage failure counts as seen. */
export async function tourSeen(email: string): Promise<boolean> {
  try {
    const key = tourKey(email);
    const value =
      Platform.OS === 'web'
        ? (globalThis.localStorage?.getItem(key) ?? null)
        : await SecureStore.getItemAsync(key);
    return value === '1';
  } catch {
    return true; // blocked storage: never show it on every launch
  }
}

export async function markTourSeen(email: string): Promise<void> {
  try {
    const key = tourKey(email);
    if (Platform.OS === 'web') globalThis.localStorage?.setItem(key, '1');
    else await SecureStore.setItemAsync(key, '1');
  } catch {
    // Blocked storage: the guide may show again next launch, which is harmless.
  }
}
