import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, View } from 'react-native';

import { Text } from '@/components/Text';
import { Tile } from '@/components/widgets';
import type { TeamInvestigation } from '@/api/types';
import { investigationFootnote } from '@/lib/investigation';
import { fonts, radius, spacing, useColors } from '@/theme';

/** What stood out in the week: findings picked by fixed rules from the report's evidence, with a
 * summary the agent may word. Kept apart from the briefing, which code fills from the fixed
 * metrics. */
export function WeekFindingsCard({ investigation }: { investigation: TeamInvestigation }) {
  const colors = useColors();
  const day = new Date(investigation.madeAt).toLocaleDateString('en-US', {
    weekday: 'long',
    month: 'short',
    day: 'numeric',
  });
  return (
    <Tile>
      <View style={styles.from}>
        <View style={[styles.badge, { backgroundColor: colors.accentSoft }]}>
          <Ionicons name="search" size={14} color={colors.accent} />
        </View>
        <Text
          variant="caption"
          color="muted"
          accessibilityRole="header"
          style={{ fontFamily: fonts.semibold }}
        >
          What stood out · {day}
        </Text>
      </View>
      <Text style={{ fontSize: 16, lineHeight: 24 }}>{investigation.summary}</Text>
      {investigation.findings.map((finding, index) => (
        <View key={`${index}-${finding.text}`} style={styles.item}>
          <Text variant="bodyStrong" color="accent" style={styles.number}>
            {index + 1}
          </Text>
          <View style={{ flex: 1, gap: 4, alignItems: 'flex-start' }}>
            {finding.kind === 'action' ? (
              <View style={[styles.label, { borderColor: colors.border }]}>
                <Text variant="caption" color="muted" style={{ fontSize: 11 }}>
                  Suggestion
                </Text>
              </View>
            ) : null}
            <Text>{finding.text}</Text>
          </View>
        </View>
      ))}
      <Text variant="caption" color="faint">
        {investigationFootnote(investigation.lookedAt, investigation.writtenBy)}
      </Text>
    </Tile>
  );
}

const styles = StyleSheet.create({
  from: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  badge: {
    width: 26,
    height: 26,
    borderRadius: 13,
    alignItems: 'center',
    justifyContent: 'center',
  },
  item: { flexDirection: 'row', gap: spacing.md, alignItems: 'flex-start' },
  number: { width: 16, fontSize: 16 },
  label: {
    borderWidth: StyleSheet.hairlineWidth,
    borderRadius: radius.pill,
    paddingHorizontal: spacing.xs + 2,
    paddingVertical: 1,
  },
});
