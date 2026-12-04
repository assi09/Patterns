import type { EventCategory, ISODate } from '@/api/types';

/**
 * The team event menu, in the order the form shows it, with the name each type is called.
 * The backend writes the same wording (backend/app/teams/event_schema.py); the app shows the
 * server's label, and this copy is for the form and the mock.
 */
export const EVENT_TYPES: readonly { key: EventCategory; name: string }[] = [
  { key: 'deadline', name: 'Team deadline' },
  { key: 'launch', name: 'Launch' },
  { key: 'offsite', name: 'Team offsite' },
  { key: 'workshop', name: 'Team workshop' },
  { key: 'travel', name: 'Team travel' },
  { key: 'holiday', name: 'Team holiday' },
  { key: 'reorganisation', name: 'Team reorganisation' },
  { key: 'onboarding', name: 'Team onboarding' },
  { key: 'other', name: 'Team event' },
];

export function eventName(category: EventCategory | null | undefined): string {
  return EVENT_TYPES.find((t) => t.key === category)?.name ?? 'Team event';
}

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];

/** "Dec 3", "Dec 1 to 2", "Nov 30 to Dec 2", from ISO dates, without time zones. */
export function eventDates(start: ISODate | null, end?: ISODate | null): string {
  if (!start) return '';
  const [, sm, sd] = start.split('-').map(Number);
  const first = `${MONTHS[sm - 1]} ${sd}`;
  if (!end || end === start) return first;
  const [, em, ed] = end.split('-').map(Number);
  return em === sm && end.slice(0, 4) === start.slice(0, 4)
    ? `${first} to ${ed}`
    : `${first} to ${MONTHS[em - 1]} ${ed}`;
}

export function eventLabel(
  category: EventCategory | null | undefined,
  start: ISODate | null,
  end?: ISODate | null,
): string {
  const when = eventDates(start, end);
  return when ? `${eventName(category)}, ${when}` : eventName(category);
}

/** A real calendar date typed as YYYY-MM-DD. */
export function isIsoDate(text: string): boolean {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(text)) return false;
  const parsed = new Date(`${text}T00:00:00Z`);
  return !Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === text;
}
