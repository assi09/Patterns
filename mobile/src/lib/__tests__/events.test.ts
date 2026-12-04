import { eventDates, eventLabel, eventName, EVENT_TYPES, isIsoDate } from '@/lib/events';

describe('team event wording', () => {
  it('names every type and calls an untyped or unknown one a team event', () => {
    expect(EVENT_TYPES).toHaveLength(9);
    expect(eventName('holiday')).toBe('Team holiday');
    expect(eventName(null)).toBe('Team event');
  });

  it('writes one day, a range in a month and a range across months', () => {
    expect(eventDates('2026-12-03')).toBe('Dec 3');
    expect(eventDates('2026-12-01', '2026-12-02')).toBe('Dec 1 to 2');
    expect(eventDates('2026-11-30', '2026-12-02')).toBe('Nov 30 to Dec 2');
    expect(eventDates('2026-12-30', '2027-01-02')).toBe('Dec 30 to Jan 2');
    expect(eventDates(null)).toBe('');
    expect(eventLabel('launch', '2026-12-03', '2026-12-03')).toBe('Launch, Dec 3');
  });

  it('accepts only real dates', () => {
    expect(isIsoDate('2026-12-03')).toBe(true);
    expect(isIsoDate('2026-02-30')).toBe(false);
    expect(isIsoDate('3 Dec')).toBe(false);
  });
});
