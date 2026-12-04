// Removing someone who left a team (docs/teams.md, "Someone who left"): the supervisor or HR
// types the email the person used for Patterns.

/** The address as the backend compares it (trimmed, lower case), or null when it is not one. */
export function removalAddress(text: string): string | null {
  const address = text.trim().toLowerCase();
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(address) ? address : null;
}

/** What the person removing is told before they confirm: the reply will not say who was in. */
export function removalConfirm(address: string, team: string): string {
  return `Remove ${address} from ${team}? You will see the same answer whether or not they were in it.`;
}

export const REMOVAL_NOTE =
  "Enter the email they used for Patterns. You are never told who joined, so the answer is the same either way. If they were in the team they are emailed, their own data stays theirs, and from now on they are left out of the team's figures; weeks already published stay as they were.";
