import {
  HR_STEPS,
  MEMBER_STEPS,
  SUPERVISOR_STEPS,
  TOUR_STEPS,
  tourKey,
  tourSteps,
  type TourStep,
} from '../tour';

const ALL: TourStep[] = [...TOUR_STEPS, ...SUPERVISOR_STEPS, ...HR_STEPS, ...MEMBER_STEPS];
const text = (steps: TourStep[]) =>
  steps.map((s) => [s.title, s.body, ...s.points].join(' ')).join(' ');

const MEDICAL =
  /diagnos|disease|illness|condition|treat|medic(ine|ation)|doctor|supplement|diet\b/i;

describe('first-use guide', () => {
  it('covers getting the data in, the main screens, the team and privacy', () => {
    const titles = TOUR_STEPS.map((s) => s.title).join(' | ');
    for (const part of ['Connect your Fitbit', 'Today', 'Ask', 'Reminders', 'team', 'Your data']) {
      expect(titles).toContain(part);
    }
  });
  it('says nothing medical beyond saying it is not medical advice', () => {
    for (const step of ALL) {
      const text = [step.title, step.body, ...step.points]
        .join(' ')
        .replace('not medical advice', '');
      expect(text).not.toMatch(MEDICAL);
    }
  });
  it('links only to screens that exist, and keeps each step short', () => {
    for (const step of ALL) {
      if (step.action)
        expect(['/settings', '/teams', '/ask', '/overview', '/checkins']).toContain(step.action.href);
      expect(step.points.length).toBeLessThanOrEqual(3);
    }
  });
  it('gives each role of the team product its own guide, and the old one only when it is on', () => {
    expect(tourSteps('supervisor', false)).toBe(SUPERVISOR_STEPS);
    expect(tourSteps('hr', false)).toBe(HR_STEPS);
    expect(tourSteps('member', false)).toBe(MEMBER_STEPS);
    expect(tourSteps(undefined, false)).toBe(MEMBER_STEPS);
    expect(tourSteps('member', true)).toBe(TOUR_STEPS);
    expect(tourSteps('supervisor', true)).toBe(SUPERVISOR_STEPS);
  });
  it('never points the team product at the retired chat', () => {
    for (const steps of [SUPERVISOR_STEPS, HR_STEPS, MEMBER_STEPS]) {
      expect(text(steps)).not.toMatch(/Ask anything|in the chat|Reminders|Log a meal/);
      expect(steps.some((s) => s.action?.href === '/ask')).toBe(false);
    }
  });
  it('tells a supervisor they never see an individual alert, and HR that they see a name only', () => {
    expect(text(SUPERVISOR_STEPS)).toContain("only the team's HR contact is told");
    expect(text(SUPERVISOR_STEPS)).toContain('not told that an alert happened, or how many');
    expect(text(HR_STEPS)).toContain('name only: no values, metrics or reasons');
    expect(text(MEMBER_STEPS)).toContain('Your supervisor never sees it');
  });
  it('keys the seen flag per account without writing the email', () => {
    expect(tourKey('Person@Example.com ')).toBe(tourKey('person@example.com'));
    expect(tourKey('a@example.com')).not.toBe(tourKey('b@example.com'));
    expect(tourKey('person@example.com')).not.toContain('example');
    expect(tourKey('person@example.com')).toMatch(/^[A-Za-z0-9._-]+$/); // SecureStore's rule
  });
});
