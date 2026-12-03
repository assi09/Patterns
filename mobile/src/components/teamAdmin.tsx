// A supervisor's team settings, in Settings: the invite code, who joined, the HR contact, and a
// new team. The figures themselves are on Overview, Metrics and Actions (docs/teams.md).
import * as Clipboard from 'expo-clipboard';
import { useState } from 'react';
import { TextInput, View } from 'react-native';

import { useRotateTeamCode, useSetTeamHr } from '@/api/hooks';
import type { SupervisedTeam } from '@/api/types';
import { Row, Section } from '@/components/list';
import { CreateTeam, ErrorLine, TeamPills, fieldStyles } from '@/components/teamShell';
import { Text } from '@/components/Text';
import { Button } from '@/components/ui';
import { chooseTeam, useCurrentTeam } from '@/lib/currentTeam';
import { hrDetail } from '@/lib/team';
import { spacing, useColors } from '@/theme';

export function TeamAdmin() {
  const { teams, team } = useCurrentTeam();
  const [adding, setAdding] = useState(false);
  const all = teams.data ?? [];
  if (teams.isPending) return null;
  return (
    <View style={{ gap: spacing.md }}>
      <Text variant="label" color="muted" accessibilityRole="header">
        Your teams
      </Text>
      {all.length > 0 ? (
        <TeamPills
          teams={all}
          current={adding ? undefined : team?.id}
          onAdd={() => setAdding(true)}
        />
      ) : null}
      {team && !adding ? (
        <InviteSection key={team.id} team={team} />
      ) : (
        <CreateTeam
          first={all.length === 0}
          onCreated={(id) => {
            chooseTeam(id);
            setAdding(false);
          }}
          onCancel={all.length ? () => setAdding(false) : undefined}
        />
      )}
    </View>
  );
}

function InviteSection({ team }: { team: SupervisedTeam }) {
  const rotate = useRotateTeamCode();
  const [copied, setCopied] = useState(false);
  return (
    <Section title={team.name}>
      <Row
        icon="key-outline"
        title={team.inviteCode}
        detail={copied ? 'Copied' : 'Tap to copy and share with your team'}
        onPress={async () => {
          await Clipboard.setStringAsync(team.inviteCode);
          setCopied(true);
        }}
        accessibilityLabel={`Invite code ${team.inviteCode.split('').join(' ')}. Copy`}
      />
      <Row
        icon="people-outline"
        title={`${team.members} ${team.members === 1 ? 'person' : 'people'} joined`}
        detail={`Reports need at least ${team.minimumMembers}`}
      />
      <Row
        icon="refresh-outline"
        title="New code"
        detail="The old code stops working; people already in stay"
        onPress={() => rotate.mutate(team.id)}
      />
      {rotate.error ? <ErrorLine error={rotate.error} /> : null}
      <HrContact team={team} />
    </Section>
  );
}

/** Who receives the team's check-in alerts; since checkin-v4 the supervisor never does (docs/escalation.md). */
function HrContact({ team }: { team: SupervisedTeam }) {
  const colors = useColors();
  const save = useSetTeamHr();
  const [editing, setEditing] = useState(false);
  const [email, setEmail] = useState('');
  if (!editing) {
    return (
      <Row
        icon="shield-checkmark-outline"
        title={team.hrEmail ? `HR: ${team.hrEmail}` : 'No HR contact'}
        detail={hrDetail(team)}
        onPress={() => {
          setEmail(team.hrInvited ?? team.hrEmail ?? '');
          setEditing(true);
        }}
      />
    );
  }
  const submit = () =>
    save.mutate(
      { teamId: team.id, email: email.trim() || null },
      { onSuccess: () => setEditing(false) },
    );
  return (
    <View>
      <View style={fieldStyles.field}>
        <TextInput
          value={email}
          onChangeText={setEmail}
          placeholder="hr@company.com"
          placeholderTextColor={colors.faint}
          autoCapitalize="none"
          keyboardType="email-address"
          onSubmitEditing={submit}
          accessibilityLabel="HR contact email"
          style={[
            fieldStyles.input,
            { backgroundColor: colors.surface, borderColor: colors.border, color: colors.text },
          ]}
        />
        <Button
          label={email.trim() ? 'Save' : 'Remove'}
          disabled={save.isPending}
          onPress={submit}
        />
      </View>
      <Text variant="caption" color="muted">
        An HR account is linked at once. Anyone else is emailed an invitation to sign up as this
        team&apos;s HR contact; until they do, the current contact stays. HR receives members&apos;
        check-in alerts, never team figures; you never receive an individual alert.
      </Text>
      <Button label="Cancel" variant="secondary" onPress={() => setEditing(false)} />
      {save.error ? <ErrorLine error={save.error} /> : null}
    </View>
  );
}
