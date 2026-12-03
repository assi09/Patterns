// The team a supervisor is looking at, shared by Overview, Metrics and Actions so that switching
// tabs keeps it. Kept for the session only, like the old Team tab's choice.
import { useSyncExternalStore } from 'react';

import { useTeams } from '@/api/hooks';
import type { SupervisedTeam } from '@/api/types';

let chosen: string | undefined;
const listeners = new Set<() => void>();

export function chooseTeam(id: string | undefined): void {
  chosen = id;
  listeners.forEach((listener) => listener());
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}

/** The id chosen this session, if any (the first team otherwise). */
export function useChosenTeamId(): string | undefined {
  return useSyncExternalStore(
    subscribe,
    () => chosen,
    () => chosen,
  );
}

/** Which of `teams` is open: the chosen one if it still exists, else the first. */
export function pickTeam(
  teams: SupervisedTeam[] | undefined,
  id: string | undefined,
): SupervisedTeam | undefined {
  if (!teams?.length) return undefined;
  return teams.find((team) => team.id === id) ?? teams[0];
}

/** The supervisor's teams and the open one. */
export function useCurrentTeam() {
  const teams = useTeams();
  const id = useChosenTeamId();
  return { teams, team: pickTeam(teams.data, id) };
}
