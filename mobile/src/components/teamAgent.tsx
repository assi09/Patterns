import { useState } from 'react';
import { type StyleProp, StyleSheet, TextInput, View, type ViewStyle } from 'react-native';

import { ApiError } from '@/api/http';
import { useAddTeamNote, useDeleteTeamNote, useTeamNotes } from '@/api/hooks';
import type { EventCategory } from '@/api/types';
import { Row, Section } from '@/components/list';
import { Text } from '@/components/Text';
import { Button, Chip } from '@/components/ui';
import { EVENT_TYPES, isIsoDate } from '@/lib/events';
import { fonts, radius, spacing, useColors } from '@/theme';

/**
 * The team's dated events, so a change in the figures can be read against them. An event is a
 * type and dates; everything outside this screen gets wording the server writes from those
 * (#246). The memo is the supervisor's own: shown here, read by nothing else.
 */
export function NotesSection({ teamId, style }: { teamId: string; style?: StyleProp<ViewStyle> }) {
  const colors = useColors();
  const notes = useTeamNotes(teamId);
  const add = useAddTeamNote(teamId);
  const remove = useDeleteTeamNote(teamId);
  const [category, setCategory] = useState<EventCategory | null>(null);
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [memo, setMemo] = useState('');
  const startOk = isIsoDate(start);
  const endOk = !end || (isIsoDate(end) && end >= start);
  const ready = category !== null && startOk && endOk && !add.isPending;
  const save = () => {
    if (!ready || category === null) return;
    add.mutate(
      { category, startsOn: start, endsOn: end || null, memo: memo.trim() || null },
      {
        onSuccess: () => {
          setCategory(null);
          setStart('');
          setEnd('');
          setMemo('');
        },
      },
    );
  };
  const field = [
    styles.input,
    { backgroundColor: colors.surface, borderColor: colors.border, color: colors.text },
  ];
  return (
    <Section
      style={style}
      footer="The team agent, the Monday report and assistants see only each event's type and dates. A memo stays on this screen: only you see it."
    >
      {(notes.data ?? []).map((note) => (
        <Row
          key={note.id}
          icon="calendar-outline"
          title={note.label}
          detail={note.memo ? `${note.older ? 'Older note · ' : 'Memo · '}${note.memo}` : undefined}
          value="Remove"
          onPress={() => remove.mutate(note.id)}
          accessibilityLabel={`Remove event: ${note.label}`}
        />
      ))}
      <View style={styles.form}>
        <Text variant="caption" color="muted">
          Type
        </Text>
        <View style={styles.chips} accessibilityLabel="Event type">
          {EVENT_TYPES.map((type) => (
            <Chip
              key={type.key}
              label={type.name}
              selected={category === type.key}
              onPress={() => setCategory(category === type.key ? null : type.key)}
            />
          ))}
        </View>
        <View style={styles.dates}>
          <TextInput
            value={start}
            onChangeText={setStart}
            maxLength={10}
            accessibilityLabel="Starts on, YYYY-MM-DD"
            placeholder="YYYY-MM-DD"
            placeholderTextColor={colors.faint}
            style={field}
          />
          <TextInput
            value={end}
            onChangeText={setEnd}
            maxLength={10}
            accessibilityLabel="Ends on, YYYY-MM-DD, optional"
            placeholder="End (optional)"
            placeholderTextColor={colors.faint}
            style={field}
          />
        </View>
        <View style={styles.dates}>
          <TextInput
            value={memo}
            onChangeText={setMemo}
            maxLength={300}
            accessibilityLabel="Private memo, optional: only you see it"
            placeholder="Private memo (optional)"
            placeholderTextColor={colors.faint}
            onSubmitEditing={save}
            style={field}
          />
          <Button label="Add" disabled={!ready} onPress={save} />
        </View>
        {start && !startOk ? (
          <Text variant="caption" color="danger">
            Enter the start as YYYY-MM-DD.
          </Text>
        ) : null}
        {end && !endOk ? (
          <Text variant="caption" color="danger">
            Enter the end as YYYY-MM-DD, on or after the start.
          </Text>
        ) : null}
        {add.error ? <ErrorLine error={add.error} /> : null}
      </View>
    </Section>
  );
}

function ErrorLine({ error }: { error: Error }) {
  const message = error instanceof ApiError ? error.message : 'Something went wrong. Try again.';
  return (
    <Text variant="caption" color="danger" style={styles.note}>
      {message}
    </Text>
  );
}

const styles = StyleSheet.create({
  form: { gap: spacing.sm, paddingVertical: spacing.md },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.xs },
  dates: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  input: {
    flex: 1,
    minWidth: 0, // two fields share a row on a phone
    borderWidth: 1,
    borderRadius: radius.md,
    paddingHorizontal: 16,
    paddingVertical: 11,
    fontFamily: fonts.regular,
    fontSize: 15,
  },
  note: { paddingBottom: spacing.sm },
});
