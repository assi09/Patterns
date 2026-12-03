import { StyleSheet, Switch, View } from 'react-native';

import { useNotificationSettings, useUpdateNotificationSettings } from '@/api/hooks';
import type { NotificationSettings } from '@/api/types';
import { Row, Section } from '@/components/list';
import { QueryState } from '@/components/Screen';
import { Text } from '@/components/Text';
import { Chip } from '@/components/ui';
import { spacing, useColors } from '@/theme';

const QUIET_HOURS: { label: string; value: NotificationSettings['quietHours'] }[] = [
  { label: '22:00 – 07:00', value: { start: '22:00', end: '07:00' } },
  { label: '23:00 – 08:00', value: { start: '23:00', end: '08:00' } },
  { label: 'Off', value: null },
];
const MAX_PER_DAY = [1, 2, 3, 5];

/**
 * How the person hears from Patterns: email on or off, quiet hours and a daily limit. It lives in
 * Settings, so the inbox holds messages only; each team's own emails are under Your teams.
 */
export function NotificationsSection({ supervisor }: { supervisor?: boolean }) {
  const colors = useColors();
  const settings = useNotificationSettings();
  const update = useUpdateNotificationSettings();

  return (
    <Section
      title="Notifications"
      footer="Quiet hours and the daily limit apply to suggestions and alerts. Reminders you set come at the time you chose."
    >
      <QueryState query={settings}>
        {() => {
          const current = update.isPending ? update.variables! : settings.data!;
          const save = (next: Partial<NotificationSettings>) =>
            update.mutate({ ...current, ...next });
          return (
            <View style={styles.settings}>
              <Row
                icon="mail-outline"
                title="Email me too"
                detail={
                  supervisor
                    ? 'Team-change alerts and the not-syncing count, for teams that have them on.'
                    : 'Messages that can go by email.'
                }
                accessory={
                  <Switch
                    accessibilityLabel="Email me too"
                    value={current.email}
                    onValueChange={(email) => save({ email })}
                    trackColor={{ true: colors.accent, false: colors.track }}
                    thumbColor="#FFFFFF"
                    {...({ activeThumbColor: '#FFFFFF' } as object)}
                  />
                }
              />
              <Text variant="caption" color="muted" style={styles.label}>
                Quiet hours
              </Text>
              <View style={styles.chips}>
                {QUIET_HOURS.map(({ label, value }) => (
                  <Chip
                    key={label}
                    label={label}
                    selected={JSON.stringify(value) === JSON.stringify(current.quietHours)}
                    onPress={() => save({ quietHours: value })}
                  />
                ))}
              </View>
              <Text variant="caption" color="muted" style={styles.label}>
                Suggestions and alerts per day, at most
              </Text>
              <View style={styles.chips}>
                {MAX_PER_DAY.map((n) => (
                  <Chip
                    key={n}
                    label={String(n)}
                    selected={current.maxPerDay === n}
                    onPress={() => save({ maxPerDay: n })}
                  />
                ))}
              </View>
              {update.error && (
                <Text variant="caption" color="danger">
                  Could not save. Please try again.
                </Text>
              )}
            </View>
          );
        }}
      </QueryState>
    </Section>
  );
}

const styles = StyleSheet.create({
  settings: { paddingBottom: spacing.md },
  label: { marginTop: spacing.md, marginBottom: spacing.xs },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
});
