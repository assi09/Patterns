import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';

import { useDailyTeamMetrics, useTeamMetrics } from '@/api/hooks';
import type { ISODate } from '@/api/types';
import { QueryState, Screen } from '@/components/Screen';
import { DailyTeamMetricsView, TeamMetricsView } from '@/components/teamMetrics';
import { Button } from '@/components/ui';

/**
 * Every team metric of one finished week, beyond the briefing's few, or of one date, today
 * included (app.teams.explorer).
 */
export default function TeamMetricsScreen() {
  const { team, week } = useLocalSearchParams<{ team: string; week?: string }>();
  const [category, setCategory] = useState<string | undefined>();
  const [daily, setDaily] = useState(false);
  const [typedDay, setTypedDay] = useState('');
  const [day, setDay] = useState<ISODate>(); // none: today, in the supervisor's timezone
  const dailyMetrics = useDailyTeamMetrics(daily ? team : undefined, day);
  const metrics = useTeamMetrics(daily ? undefined : team, week || undefined);
  if (daily)
    return (
      <Screen refreshing={dailyMetrics.isRefetching} onRefresh={dailyMetrics.refetch}>
        <Button label="Weekly figures" variant="secondary" onPress={() => setDaily(false)} />
        <QueryState query={dailyMetrics}>
          {() => <DailyTeamMetricsView
              data={dailyMetrics.data!}
              onDay={setDay}
              typedDay={typedDay}
              onTypedDay={setTypedDay}
            />}
        </QueryState>
      </Screen>
    );
  return (
    <Screen refreshing={metrics.isRefetching} onRefresh={metrics.refetch}>
      <Button
        label="Daily figures, including today"
        variant="secondary"
        onPress={() => setDaily(true)}
      />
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
