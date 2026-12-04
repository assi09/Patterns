// Removing someone who left a team, for its supervisor (Settings) or HR contact (Check-ins).
// The reply reads the same whether or not the address was a member (docs/teams.md).
import { useState } from 'react';
import { TextInput, View } from 'react-native';

import { useHrTeams, useRemoveTeamMember } from '@/api/hooks';
import { Row, Section } from '@/components/list';
import { ErrorLine, fieldStyles } from '@/components/teamShell';
import { Text } from '@/components/Text';
import { Button } from '@/components/ui';
import { REMOVAL_NOTE, removalAddress, removalConfirm } from '@/lib/removal';
import { spacing, useColors } from '@/theme';

/** One team's "Someone who left" section. */
export function RemoveMember({ teamId, teamName }: { teamId: string; teamName: string }) {
  return (
    <Section title={`Someone who left ${teamName}`} footer={REMOVAL_NOTE}>
      <RemoveForm teamId={teamId} teamName={teamName} />
    </Section>
  );
}

/** HR: one form per team whose contact they are; nothing when there is none. */
export function HrRemoveMembers() {
  const teams = useHrTeams();
  const all = teams.data ?? [];
  if (!all.length) return null;
  return (
    <Section title="Someone who left" footer={REMOVAL_NOTE}>
      {all.map((team) => (
        <RemoveForm key={team.id} teamId={team.id} teamName={team.name} />
      ))}
    </Section>
  );
}

function RemoveForm({ teamId, teamName }: { teamId: string; teamName: string }) {
  const colors = useColors();
  const remove = useRemoveTeamMember();
  const [open, setOpen] = useState(false);
  const [text, setText] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [reply, setReply] = useState<string | null>(null);
  const address = removalAddress(text);
  const reset = () => {
    setOpen(false);
    setConfirming(false);
    setText('');
  };
  if (!open) {
    return (
      <Row
        icon="person-remove-outline"
        title={`Remove someone who left ${teamName}`}
        detail={reply ?? 'By the email they used for Patterns'}
        onPress={() => {
          setReply(null);
          remove.reset();
          setOpen(true);
        }}
      />
    );
  }
  const submit = () => {
    if (!address) return;
    if (!confirming) {
      setConfirming(true);
      return;
    }
    remove.mutate(
      { teamId, email: address },
      {
        onSuccess: (answer) => {
          setReply(answer.message);
          reset();
        },
      },
    );
  };
  return (
    <View style={{ gap: spacing.sm }}>
      <View style={fieldStyles.field}>
        <TextInput
          value={text}
          onChangeText={(value) => {
            setText(value);
            setConfirming(false);
          }}
          placeholder="name@company.com"
          placeholderTextColor={colors.faint}
          autoCapitalize="none"
          keyboardType="email-address"
          onSubmitEditing={submit}
          accessibilityLabel={`Email of someone who left ${teamName}`}
          style={[
            fieldStyles.input,
            { backgroundColor: colors.surface, borderColor: colors.border, color: colors.text },
          ]}
        />
        <Button
          label={confirming ? 'Confirm' : 'Remove'}
          disabled={!address || remove.isPending}
          onPress={submit}
        />
      </View>
      {confirming && address ? (
        <Text variant="caption" color="muted">
          {removalConfirm(address, teamName)}
        </Text>
      ) : null}
      <Button label="Cancel" variant="secondary" onPress={reset} />
      {remove.error ? <ErrorLine error={remove.error} /> : null}
    </View>
  );
}
