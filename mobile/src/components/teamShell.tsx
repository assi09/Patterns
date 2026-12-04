// What Overview, Metrics and Actions share: the team picker, creating a team, and the page frame
// that waits for the supervisor's teams (docs/teams.md).
import { Ionicons } from '@expo/vector-icons';
import { type ReactNode, useState } from 'react';
import { Pressable, ScrollView, StyleSheet, TextInput, View } from 'react-native';

import { ApiError } from '@/api/http';
import { useCreateTeam } from '@/api/hooks';
import type { SupervisedTeam } from '@/api/types';
import { Section } from '@/components/list';
import { QueryState, Screen } from '@/components/Screen';
import { Text } from '@/components/Text';
import { Button } from '@/components/ui';
import { chooseTeam, useCurrentTeam } from '@/lib/currentTeam';
import { isHovered } from '@/lib/platform';
import { fonts, radius, spacing, useColors } from '@/theme';

/** The supervisor's teams as pills, the open one filled; "New team" at the end. */
export function TeamPills({
  teams,
  current,
  onAdd,
}: {
  teams: SupervisedTeam[];
  current?: string;
  onAdd?: () => void;
}) {
  const colors = useColors();
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      contentContainerStyle={styles.pills}
      accessibilityRole="tablist"
      accessibilityLabel="Teams"
    >
      {teams.map((team) => {
        const open = team.id === current;
        return (
          <Pressable
            key={team.id}
            accessibilityRole="tab"
            accessibilityState={{ selected: open }}
            aria-selected={open}
            accessibilityLabel={`${team.name}, ${team.members} people`}
            onPress={() => chooseTeam(team.id)}
            style={(state) => [
              styles.pill,
              { borderColor: colors.border, backgroundColor: colors.surface },
              open && { backgroundColor: colors.text, borderColor: colors.text },
              !open && isHovered(state) && { backgroundColor: colors.track },
            ]}
          >
            <Text
              variant="caption"
              style={{
                color: open ? colors.background : colors.text,
                fontFamily: open ? fonts.semibold : fonts.medium,
                fontSize: 14,
              }}
            >
              {team.name}
            </Text>
            <Text
              variant="caption"
              style={{ color: open ? `${colors.background}99` : colors.faint, fontSize: 12 }}
            >
              {team.members}
            </Text>
            {team.paused ? <Ionicons name="pause-circle" size={14} color={colors.warning} /> : null}
          </Pressable>
        );
      })}
      {onAdd ? (
        <Pressable
          accessibilityRole="button"
          accessibilityLabel="New team"
          onPress={onAdd}
          style={(state) => [
            styles.pill,
            styles.add,
            { borderColor: colors.border },
            isHovered(state) && { backgroundColor: colors.track },
          ]}
        >
          <Ionicons name="add" size={15} color={colors.muted} />
          <Text variant="caption" color="muted" style={{ fontSize: 14 }}>
            New team
          </Text>
        </Pressable>
      ) : null}
    </ScrollView>
  );
}

/**
 * A supervisor tab's frame: waits for the teams, offers to create the first, and gives the page
 * the open team. `onRefresh` refreshes what the page shows.
 */
export function TeamPage({
  children,
  refreshing,
  onRefresh,
}: {
  children: (team: SupervisedTeam) => ReactNode;
  refreshing?: boolean;
  onRefresh?: () => unknown;
}) {
  const { teams, team } = useCurrentTeam();
  const [adding, setAdding] = useState(false);
  const all = teams.data ?? [];
  return (
    <Screen
      wide
      header={<View />}
      refreshing={refreshing || teams.isRefetching}
      onRefresh={() => {
        void teams.refetch();
        return onRefresh?.();
      }}
    >
      <QueryState query={teams}>
        {() => (
          <View style={styles.page}>
            {all.length > 0 ? (
              <TeamPills
                teams={all}
                current={adding ? undefined : team?.id}
                onAdd={() => setAdding(true)}
              />
            ) : null}
            {team && !adding ? (
              <View key={team.id} style={styles.page}>
                {children(team)}
              </View>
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
        )}
      </QueryState>
    </Screen>
  );
}

export function CreateTeam({
  first,
  onCreated,
  onCancel,
}: {
  first: boolean;
  onCreated: (id: string) => void;
  onCancel?: () => void;
}) {
  const colors = useColors();
  const create = useCreateTeam();
  const [name, setName] = useState('');
  const submit = () => name.trim() && create.mutate(name, { onSuccess: (t) => onCreated(t.id) });
  return (
    <Section
      title={first ? 'Create your team' : 'Another team'}
      footer="You get a code to share. People join with it in their Settings after reading what you will see: daily and weekly team figures from at least 5 people, and named levels only from those who choose to share them."
    >
      <View style={styles.field}>
        <TextInput
          value={name}
          onChangeText={setName}
          placeholder="Team name, e.g. Design"
          placeholderTextColor={colors.faint}
          maxLength={80}
          onSubmitEditing={submit}
          accessibilityLabel="Team name"
          style={[
            styles.input,
            { backgroundColor: colors.surface, borderColor: colors.border, color: colors.text },
          ]}
        />
        <Button label="Create" disabled={!name.trim() || create.isPending} onPress={submit} />
      </View>
      {onCancel ? <Button label="Cancel" variant="secondary" onPress={onCancel} /> : null}
      {!first ? (
        <Text variant="caption" color="muted">
          Teams that share people must differ by at least 5 people, or not at all, or their figures
          pause: comparing two nearly identical teams could single someone out.
        </Text>
      ) : null}
      {create.error ? <ErrorLine error={create.error} /> : null}
    </Section>
  );
}

export function ErrorLine({ error }: { error: Error }) {
  const message = error instanceof ApiError ? error.message : 'Something went wrong. Try again.';
  return (
    <Text variant="caption" color="danger" style={{ paddingBottom: spacing.sm }}>
      {message}
    </Text>
  );
}

export const fieldStyles = StyleSheet.create({
  field: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    paddingVertical: spacing.md,
  },
  input: {
    flex: 1,
    borderWidth: 1,
    borderRadius: radius.md,
    paddingHorizontal: 16,
    paddingVertical: 11,
    fontFamily: fonts.regular,
    fontSize: 15,
  },
});

const styles = StyleSheet.create({
  page: { gap: 20 },
  pills: { gap: spacing.sm, paddingVertical: 2 },
  pill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: radius.pill,
    borderWidth: StyleSheet.hairlineWidth,
  },
  add: { borderStyle: 'dashed', borderWidth: 1 },
  field: fieldStyles.field,
  input: fieldStyles.input,
});
