import {
  checkinSwitchDetail,
  goesOut,
  waitingDetail,
  countedUnit,
  evidenceFooter,
  TWO_NIGHT_RULE,
} from '../checkin';

describe('when a check-in alert goes out', () => {
  const now = new Date(2026, 10, 25, 11, 17, 0);

  it('gives the exact time and the minutes left', () => {
    expect(goesOut(new Date(2026, 10, 25, 12, 0, 0).toISOString(), now)).toBe(
      'at 12:00 (in 43 min)',
    );
  });

  it('names the day when it is not today', () => {
    const late = new Date(2026, 10, 25, 23, 45, 0);
    const text = goesOut(new Date(2026, 10, 26, 0, 45, 0).toISOString(), late);
    expect(text).toBe('at 00:45 on Thursday 26 Nov (in 60 min)');
  });

  it('says it is due once the time has passed', () => {
    expect(goesOut(new Date(2026, 10, 25, 11, 0, 0).toISOString(), now)).toBe(
      'any moment now (it was due at 11:00)',
    );
  });
});

describe('the check-in switch after a rule change', () => {
  const now = new Date(2026, 10, 25, 11, 17, 0);
  const due = new Date(2026, 10, 25, 12, 0, 0).toISOString();
  const paused = { checkinAlerts: false, checkinRuleChanged: true };

  it('says only new alerts are paused', () => {
    expect(checkinSwitchDetail(paused, undefined, now)).toBe(
      'New alerts paused: the rule changed. Read the new wording and turn it on again if you agree',
    );
  });

  it('says when an alert raised before the change still goes, and that it can be stopped', () => {
    const text = checkinSwitchDetail(paused, due, now);
    expect(text).toContain('New alerts paused');
    expect(text).toContain("still goes to the team's HR contact at 12:00");
    expect(text).toContain('unless you stop it');
  });

  it('is plainly off or on otherwise', () => {
    expect(checkinSwitchDetail({ checkinAlerts: false, checkinRuleChanged: false }, due, now)).toBe(
      'Off: nobody is ever asked to check in with you',
    );
    expect(
      checkinSwitchDetail({ checkinAlerts: true, checkinRuleChanged: false }, due, now),
    ).toContain('you are told first');
  });

  it('gives a waiting alert its time', () => {
    expect(waitingDetail(due, now)).toBe(
      "Goes to the team's HR contact at 12:00 (in 43 min) unless you stop it. Open it to see why, or stop it",
    );
  });
});

describe('the rule behind an alert', () => {
  it('counts nights for the two-night rule and days for the weekly one', () => {
    expect(countedUnit(TWO_NIGHT_RULE)).toBe('nights');
    expect(countedUnit('checkin-v4')).toBe('days');
    expect(countedUnit(undefined)).toBe('days'); // alerts stored before the rule was kept
  });

  it('explains each rule in its own words, never as medical advice', () => {
    expect(evidenceFooter(TWO_NIGHT_RULE)).toContain('each of the last two nights');
    expect(evidenceFooter('checkin-v4')).toContain('on that same day');
    for (const rule of [TWO_NIGHT_RULE, 'checkin-v4', null]) {
      expect(evidenceFooter(rule)).toContain('not medical advice');
    }
  });
});
