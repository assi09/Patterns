import { useState } from 'react';
import { View } from 'react-native';

import { useTeamReports, useTeamReport } from '@/api/hooks';
import type { SupervisedTeam } from '@/api/types';
import { PageHead, usePanelStyle } from '@/components/dash';
import { NotesSection } from '@/components/teamAgent';
import { TeamBoard } from '@/components/teamBoard';
import { TeamPage } from '@/components/teamShell';
import { Text } from '@/components/Text';
import { Button } from '@/components/ui';
import { spacing } from '@/theme';

/** What the supervisor decides: alerts, changes to approve or try, and notes (docs/teams.md). */
export default function ActionsScreen() {
  return <TeamPage>{(team) => <Actions team={team} />}</TeamPage>;
}

function Actions({ team }: { team: SupervisedTeam }) {
  const [planning, setPlanning] = useState(false);
  const reports = useTeamReports(team.id);
  const latest = useTeamReport(team.id, reports.data?.[0]?.week.start);
  const card = usePanelStyle();
  return (
    <>
      <PageHead
        title="Actions"
        kicker={
          <Text variant="label" color="muted">
            {team.name} · alerts, decisions and changes
          </Text>
        }
      >
        <Button
          label={planning ? 'Close' : 'Plan a change'}
          icon={planning ? 'close' : 'add'}
          variant={planning ? 'secondary' : 'primary'}
          onPress={() => setPlanning(!planning)}
        />
      </PageHead>
      <TeamBoard teamId={team.id} briefing={latest.data?.briefing} planning={planning} />
      <View style={{ gap: spacing.sm }}>
        <Text variant="label" color="muted" accessibilityRole="header">
          Team events
        </Text>
        <Text color="muted">
          What happened in the team, a deadline or an offsite, so a change in the figures can be
          read against it. Choose its type and dates; Patterns words it the same way everywhere.
        </Text>
      </View>
      <NotesSection teamId={team.id} style={card} />
    </>
  );
}
