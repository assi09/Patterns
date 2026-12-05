import type { TeamInvestigation, TeamReport } from '@/api/types';
import { DEMO_SUPERVISOR, mockClient } from '@/api/mock';
import { saveToken } from '@/api/token';

import { investigationFootnote, lookedAtLabels, shownInvestigation } from '../investigation';

const INVESTIGATION: TeamInvestigation = {
  writtenBy: 'the investigation agent; every finding checked against its evidence',
  summary: "The team's time asleep fell.",
  findings: [{ text: 'Time asleep fell.', kind: 'change', evidenceIds: ['e_sleep_minutes'] }],
  lookedAt: ['team_week'],
  madeAt: '2026-11-30T07:00:00Z',
};

const withInvestigation = (investigation: TeamInvestigation | null | undefined) =>
  ({ investigation }) as TeamReport;

describe('what the investigation agent looked at', () => {
  it('names each tool in plain words, in the order the agent chose them', () => {
    expect(lookedAtLabels(['team_calendar', 'team_overview', 'team_week'])).toEqual([
      'the team calendar',
      'the last four weeks',
      'this week',
    ]);
    expect(
      lookedAtLabels(['note_aftermath', 'team_pulse', 'change_options', 'team_notes']),
    ).toEqual(['your dated notes', "the team's answers", 'the playbook', 'your notes']);
  });

  it('says "past changes" once for both tools that read them', () => {
    expect(lookedAtLabels(['team_actions', 'action_result', 'team_actions'])).toEqual([
      'past changes',
    ]);
  });

  it('skips tools it has no label for instead of showing a code name', () => {
    expect(lookedAtLabels(['team_member_secret', 'team_week', ''])).toEqual(['this week']);
    expect(lookedAtLabels([])).toEqual([]);
  });
});

describe('the footnote under the findings', () => {
  it('lists what the agent looked at and says nothing starts on its own', () => {
    expect(investigationFootnote(['team_week', 'team_calendar'])).toBe(
      "Written by Patterns' investigation agent. It looked at: this week, the team calendar · " +
        "every finding checked against the report's evidence. Nothing changes unless you plan it.",
    );
  });

  it('says fixed rules picked the findings, and the agent only worded the summary', () => {
    expect(investigationFootnote([], "fixed rules over the report's evidence")).toBe(
      "Picked by fixed rules from the report's evidence. Nothing changes unless you plan it.",
    );
    const worded =
      "fixed rules over the report's evidence; the summary worded by the investigation agent " +
      'and checked against them';
    expect(investigationFootnote(['team_week'], worded)).toBe(
      "Picked by fixed rules from the report's evidence. Summary worded by Patterns' agent and " +
        'checked against them. It looked at: this week. Nothing changes unless you plan it.',
    );
  });

  it('still reads as a sentence when no tool has a label', () => {
    expect(investigationFootnote(['unknown_tool'])).toBe(
      "Written by Patterns' investigation agent. Every finding checked against the report's " +
        'evidence. Nothing changes unless you plan it.',
    );
  });
});

describe('when the card is shown', () => {
  it('shows an investigation that found something', () => {
    expect(shownInvestigation(withInvestigation(INVESTIGATION))).toBe(INVESTIGATION);
  });

  it('shows nothing without a report, an investigation or any finding', () => {
    expect(shownInvestigation(undefined)).toBeNull();
    expect(shownInvestigation(null)).toBeNull();
    expect(shownInvestigation(withInvestigation(undefined))).toBeNull();
    expect(shownInvestigation(withInvestigation(null))).toBeNull();
    expect(shownInvestigation(withInvestigation({ ...INVESTIGATION, findings: [] }))).toBeNull();
  });
});

describe('the demo report', () => {
  it('carries an investigation of one to three team-level findings with labelled tools', async () => {
    const { token } = await mockClient.logIn(DEMO_SUPERVISOR);
    await saveToken(token);
    const team = await mockClient.createTeam('Investigation');
    const report = await mockClient.makeTeamReport(team.id);
    const investigation = shownInvestigation(report);
    expect(investigation).not.toBeNull();
    expect(investigation!.findings.length).toBeGreaterThanOrEqual(1);
    expect(investigation!.findings.length).toBeLessThanOrEqual(3);
    expect(lookedAtLabels(investigation!.lookedAt).length).toBe(investigation!.lookedAt.length);
    for (const finding of investigation!.findings) {
      for (const id of finding.evidenceIds) expect(report.evidence[id]).toBeDefined();
    }
  });
});
