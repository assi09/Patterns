import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { TextInput, View } from 'react-native';
import { Text } from '@/components/Text';
import { Button } from '@/components/ui';
import { spacing, useColors } from '@/theme';

import { useDailyTeamMetrics, useTeamMetrics } from '@/api/hooks';
import { QueryState, Screen } from '@/components/Screen';
import { TeamMetricsView } from '@/components/teamMetrics';

/** Every team metric of one finished week, beyond the briefing's few (app.teams.explorer). */
export default function TeamMetricsScreen() {
  const { team, week } = useLocalSearchParams<{ team: string; week?: string }>();
  const [category, setCategory] = useState<string | undefined>();
  const [daily, setDaily] = useState(false);
  const [dateInput, setDateInput] = useState('');
  const [day, setDay] = useState<string>();
  const colors = useColors();
  const dailyMetrics = useDailyTeamMetrics(daily ? team : undefined, day);
  const metrics = useTeamMetrics(daily ? undefined : team, week || undefined);
  if (daily)
    return (
      <Screen refreshing={dailyMetrics.isRefetching} onRefresh={dailyMetrics.refetch}>
        <View style={{ gap: spacing.sm }}>
          <Button label="View weekly metrics" variant="secondary" onPress={() => setDaily(false)} />
          <Text variant="title">Daily team metrics</Text>
          <TextInput
            accessibilityLabel="Calendar date in YYYY-MM-DD format"
            placeholder="YYYY-MM-DD"
            placeholderTextColor={colors.muted}
            value={dateInput}
            onChangeText={setDateInput}
            style={{
              color: colors.text,
              borderColor: colors.border,
              borderWidth: 1,
              padding: spacing.sm,
            }}
          />
          <Button
            label="View date"
            disabled={!/^\d{4}-\d{2}-\d{2}$/.test(dateInput)}
            onPress={() => setDay(dateInput)}
          />
          <Button
            label="Today"
            variant="secondary"
            onPress={() => {
              setDateInput('');
              setDay(undefined);
            }}
          />
          <QueryState query={dailyMetrics}>
            {() => {
              const result = dailyMetrics.data!;
              return (
                <View style={{ gap: spacing.sm }}>
                  <Text>
                    {result.day} ·{' '}
                    {result.partial
                      ? 'Partial day. Figures may change as devices sync.'
                      : 'Synced readings for this day.'}
                  </Text>
                  <Text>
                    Median across at least {result.minimumMembers} contributing members per metric.
                  </Text>
                  {result.metrics.map(({ metric, label, unit, evidence }) => (
                    <View key={metric}>
                      <Text>{label}</Text>
                      <Text color="muted">
                        {evidence.sufficient
                          ? `${evidence.stats.median} ${unit} · ${evidence.n} contributors · ${evidence.id}`
                          : 'Insufficient synced readings'}
                      </Text>
                    </View>
                  ))}
                </View>
              );
            }}
          </QueryState>
        </View>
      </Screen>
    );
  return (
    <Screen refreshing={metrics.isRefetching} onRefresh={metrics.refetch}>
      <Button label="View daily metrics" variant="secondary" onPress={() => setDaily(true)} />
      <QueryState query={metrics}>
        {() => (
          <TeamMetricsView
            data={metrics.data!}
            category={category}
            onCategory={setCategory}
            onWeek={(start) => router.setParams({ week: start })}
          />
        )}
      </QueryState>
    </Screen>
  );
}
