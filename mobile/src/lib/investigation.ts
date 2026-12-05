import type { TeamInvestigation, TeamReport } from '@/api/types';

// What each read-only tool the investigation agent may choose looked at, in a supervisor's words.
// A tool without a label here is left out of the footnote rather than shown by its code name.
const LOOKED_AT: Record<string, string> = {
  team_week: 'this week',
  team_overview: 'the last four weeks',
  team_calendar: 'the team calendar',
  team_actions: 'past changes',
  action_result: 'past changes',
  note_aftermath: 'your dated notes',
  team_pulse: "the team's answers",
  change_options: 'the playbook',
  team_notes: 'your notes',
};

/** The plain labels of the tools the agent chose, in its order, each once; unknown tools skipped. */
export function lookedAtLabels(tools: readonly string[]): string[] {
  const labels: string[] = [];
  for (const tool of tools) {
    const label = LOOKED_AT[tool];
    if (label && !labels.includes(label)) labels.push(label);
  }
  return labels;
}

/** The investigation to show with a report: only one that found something. */
export function shownInvestigation(report?: TeamReport | null): TeamInvestigation | null {
  const investigation = report?.investigation;
  return investigation && investigation.findings.length ? investigation : null;
}

/** The card's footnote: what the agent looked at, that each finding was checked, and that it
 * starts nothing on its own. */
export function investigationFootnote(lookedAt: readonly string[]): string {
  const labels = lookedAtLabels(lookedAt);
  const checked = "every finding checked against the report's evidence.";
  const middle = labels.length
    ? `It looked at: ${labels.join(', ')} · ${checked}`
    : checked.charAt(0).toUpperCase() + checked.slice(1);
  return `Written by Patterns' investigation agent. ${middle} Nothing changes unless you plan it.`;
}
