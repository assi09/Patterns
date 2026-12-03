import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import {
  useDailyTeamMetrics,
  useTeamMetrics,
  useTeamMetricsWeeks,
  useTeamReport,
} from '@/api/hooks';
import type { ISODate, SupervisedTeam, TeamMetricRow, TeamMetrics, TeamReport } from '@/api/types';
import {
  Empty,
  Grid,
  PageHead,
  Panel,
  PanelHead,
  PanelRow,
  Stepper,
  Toggle,
  WeekBars,
} from '@/components/dash';
import { Skeleton } from '@/components/Skeleton';
import { TeamPage } from '@/components/teamShell';
import { LevelsTable, ChangeChart, WeekdayChart } from '@/components/teamReport';
import { Text } from '@/components/Text';
import { addDays, dayTitle, localToday, stepWeek, trend, weekRange } from '@/lib/dashboard';
import { shortDate } from '@/lib/format';
import { isHovered } from '@/lib/platform';
import { useWide } from '@/lib/layout';
import { useRaised } from '@/lib/surface';
import { changeRows } from '@/lib/team';
import { datesText } from '@/lib/teamEvidence';
import {
  dailyChange,
  dailyDetail,
  dailyGroups,
  dailyValue,
  rowDetail,
  rowValue,
  teamMetricHref,
} from '@/lib/teamMetrics';
import { fonts, spacing, useColors, useScheme } from '@/theme';

type View_ = 'weekly' | 'daily';
const TREND_WEEKS = 8;

/** Every team metric: a finished week against each person's usual, or one day, today included. */
export default function MetricsScreen() {
  const [mode, setMode] = useState<View_>('weekly');
  return (
    <TeamPage>
      {(team) =>
        mode === 'weekly' ? (
          <Weekly team={team} mode={mode} onMode={setMode} />
        ) : (
          <Daily team={team} mode={mode} onMode={setMode} />
        )
      }
    </TeamPage>
  );
}

function ModeToggle({ mode, onMode }: { mode: View_; onMode: (mode: View_) => void }) {
  return (
    <Toggle
      label="Weekly or daily figures"
      value={mode}
      onChange={onMode}
      options={[
        { key: 'weekly', text: 'Weekly', icon: 'calendar-outline' },
        { key: 'daily', text: 'Daily', icon: 'today-outline' },
      ]}
    />
  );
}

function Kicker({ team }: { team: SupervisedTeam }) {
  return (
    <Text variant="label" color="muted">
      {team.name} · {team.members} {team.members === 1 ? 'person' : 'people'}
    </Text>
  );
}

// ---------------------------------------------------------------- weekly

function Weekly({
  team,
  mode,
  onMode,
}: {
  team: SupervisedTeam;
  mode: View_;
  onMode: (mode: View_) => void;
}) {
  const [week, setWeek] = useState<ISODate>();
  const [category, setCategory] = useState('');
  const wide = useWide();
  const [metric, setMetric] = useState<string>();
  const metrics = useTeamMetrics(team.id, week);
  const data = metrics.data;
  const weeks = data?.weeks ?? [];
  const current = data?.week.start;
  const index = current ? Math.max(0, weeks.indexOf(current)) : 0;
  const shown = weeks.slice(index, index + TREND_WEEKS);
  const history = useTeamMetricsWeeks(team.id, shown).map((q) => q.data);
  const report = useTeamReport(team.id, current);
  const back = stepWeek(weeks, current, -1);
  const forward = stepWeek(weeks, current, 1);
  const latest = current === weeks[0];

  const head = (
    <PageHead title="Metrics" kicker={<Kicker team={team} />}>
      <ModeToggle mode={mode} onMode={onMode} />
      {current ? (
        <Stepper
          label={weekRange(current)}
          detail={latest ? 'Latest week' : undefined}
          onBack={back ? () => setWeek(back) : undefined}
          onForward={forward ? () => setWeek(forward) : undefined}
          backLabel="Previous week"
          forwardLabel="Next week"
          jump={latest ? undefined : { text: 'Latest', onPress: () => setWeek(undefined) }}
        />
      ) : null}
    </PageHead>
  );
  if (!data) {
    return (
      <>
        {head}
        {metrics.error ? (
          <Panel>
            <Text color="muted">Team metrics could not be loaded. Pull to try again.</Text>
          </Panel>
        ) : (
          <Skeleton height={320} />
        )}
      </>
    );
  }
  if (data.state !== 'ready') {
    return (
      <>
        {head}
        <Panel>
          <Empty icon="hourglass-outline">{data.message ?? 'No figures for this week.'}</Empty>
        </Panel>
      </>
    );
  }

  const rows = data.categories.flatMap((c) => c.subgroups.flatMap((s) => s.metrics));
  const open = rows.find((r) => r.metric === metric) ?? rows.find((r) => r.state === 'figure');
  const categories = [
    { key: '', text: 'All' },
    ...data.categories.map((c) => ({ key: c.name, text: c.name })),
  ];
  const groups = category ? data.categories.filter((c) => c.name === category) : data.categories;
  return (
    <>
      {head}
      {open ? (
        <Panel>
          <PanelHead
            title={open.label}
            note={`Median change · each person against their own previous 28 days`}
            right={
              <Pressable
                accessibilityRole="link"
                onPress={() => router.push(teamMetricHref(team.id, data.week.start, open.metric))}
                style={(s) => [styles.link, isHovered(s) && { opacity: 0.7 }]}
              >
                <Text variant="caption" style={{ fontFamily: fonts.semibold }}>
                  Evidence
                </Text>
                <Ionicons name="arrow-forward" size={13} />
              </Pressable>
            }
          />
          <WeekBars
            points={trend(shown, history, open.metric)}
            selected={data.week.start}
            labelOf={shortDate}
            onSelect={(start) => setWeek(start)}
          />
          <Text variant="caption" color="faint">
            {data.membersWithData} of {data.roster} people had synced data in the week of{' '}
            {datesText(data.week)}. A figure shows only from {data.minimumMembers} people or more;
            dashed bars are weeks without one. A description, not a test.
          </Text>
        </Panel>
      ) : null}

      <View style={styles.filters}>
        <Toggle label="Category" value={category} onChange={setCategory} options={categories} />
      </View>
      {groups.map((group) => (
        <View key={group.name} style={styles.group}>
          <Text variant="label" color="muted" accessibilityRole="header">
            {group.name}
          </Text>
          <Grid min={wide ? 210 : 150}>
            {group.subgroups.flatMap((sub) =>
              sub.metrics.map((row) => (
                <MetricCell
                  key={row.metric}
                  row={row}
                  minimum={data.minimumMembers}
                  selected={row.metric === open?.metric}
                  onPress={() => setMetric(row.metric)}
                />
              )),
            )}
          </Grid>
        </View>
      ))}
      {report.data ? <ReportPanels team={team} report={report.data} data={data} /> : null}
    </>
  );
}

/** One metric in the grid: its change, how many it stands on; tap to chart it above. */
function MetricCell({
  row,
  minimum,
  selected,
  onPress,
}: {
  row: TeamMetricRow;
  minimum: number;
  selected: boolean;
  onPress: () => void;
}) {
  const colors = useColors();
  const raised = useRaised();
  const edge = useScheme() === 'dark' ? colors.border : 'transparent'; // dark mode has no shadow
  const figure = row.state === 'figure';
  // "-0.0 percentage points": the number large, its unit small after it.
  const [number, ...unit] = figure ? rowValue(row).split(' ') : [rowValue(row)];
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      accessibilityState={{ selected }}
      accessibilityLabel={`${row.label}: ${rowValue(row)}. ${rowDetail(row, minimum)}. Show its weeks`}
      style={(s) => [
        styles.cell,
        { backgroundColor: colors.surface },
        raised,
        { borderWidth: 2, borderColor: selected ? colors.accent : edge },
        !selected && isHovered(s) && { borderColor: colors.border },
      ]}
    >
      <Text variant="caption" color="muted" numberOfLines={1} style={{ fontFamily: fonts.medium }}>
        {row.label}
      </Text>
      <Text
        numberOfLines={1}
        style={[styles.cellValue, { color: figure ? colors.text : colors.faint }]}
      >
        {number}
        {unit.length ? (
          <Text style={[styles.cellUnit, { color: colors.muted }]}> {unit.join(' ')}</Text>
        ) : null}
      </Text>
      <Text variant="caption" color="faint" numberOfLines={1}>
        {figure ? `${row.contributors} people` : rowDetail(row, minimum)}
      </Text>
    </Pressable>
  );
}

/** The week's report beside the explorer: what counted as a change, by weekday, shared levels. */
function ReportPanels({
  team,
  report,
  data,
}: {
  team: SupervisedTeam;
  report: TeamReport;
  data: TeamMetrics;
}) {
  if (report.status !== 'ready') return null;
  const rows = changeRows(report);
  return (
    <>
      <View style={styles.group}>
        <Text variant="label" color="muted" accessibilityRole="header">
          The weekly report
        </Text>
        <Text color="muted">{report.headline}</Text>
      </View>
      <PanelRow weights={[1.4, 1]}>
        <Panel>
          <PanelHead
            title={report.weekly?.label ?? 'This week vs. the previous four weeks'}
            note={`${rows.filter((r) => r.status === 'changed').length} of ${rows.length} changed`}
          />
          <ChangeChart rows={rows} evidenceOf={{ teamId: team.id, week: report.week.start }} />
          <Text variant="caption" color="faint">
            Each person&apos;s week against their own four weeks before; only the median and which
            way most people moved reach you. A metric counts as changed only when the whole team
            moved clearly.
          </Text>
        </Panel>
        <Panel>
          <PanelHead title="By weekday" note="against each person's usual" />
          {report.weekdays.length ? (
            report.weekdays.map((section) => (
              <WeekdayChart
                key={section.evidenceId}
                section={section}
                evidence={report.evidence[section.evidenceId]}
              />
            ))
          ) : (
            <Empty icon="calendar-outline">No weekday pattern this week.</Empty>
          )}
        </Panel>
      </PanelRow>
      <Panel>
        <PanelHead
          title="Shared weekly levels"
          note="only people who chose to share, each against their own usual"
        />
        {report.levels.length ? (
          <LevelsTable levels={report.levels} />
        ) : (
          <Empty icon="eye-off-outline">
            No one shares their levels. Figures above come from {data.minimumMembers} or more people
            and never name anyone.
          </Empty>
        )}
      </Panel>
    </>
  );
}

// ---------------------------------------------------------------- daily

function Daily({
  team,
  mode,
  onMode,
}: {
  team: SupervisedTeam;
  mode: View_;
  onMode: (mode: View_) => void;
}) {
  const colors = useColors();
  const raised = useRaised();
  const wide = useWide();
  const [day, setDay] = useState<ISODate>(); // none: today, in the supervisor's timezone
  const query = useDailyTeamMetrics(team.id, day);
  const data = query.data;
  const head = (
    <PageHead title="Metrics" kicker={<Kicker team={team} />}>
      <ModeToggle mode={mode} onMode={onMode} />
      {data ? (
        <Stepper
          label={data.partial ? 'Today' : dayTitle(data.day, localToday())}
          detail={data.partial ? shortDate(data.day) : undefined}
          onBack={() => setDay(addDays(data.day, -1))}
          onForward={data.partial ? undefined : () => setDay(addDays(data.day, 1))}
          backLabel="Previous day"
          forwardLabel="Next day"
          jump={data.partial ? undefined : { text: 'Today', onPress: () => setDay(undefined) }}
        />
      ) : null}
    </PageHead>
  );
  if (!data) {
    return (
      <>
        {head}
        {query.error ? (
          <Panel>
            <Text color="muted">Daily figures could not be loaded. Pull to try again.</Text>
          </Panel>
        ) : (
          <Skeleton height={320} />
        )}
      </>
    );
  }
  // A day with nothing synced is one line, not a page of "Withheld".
  if (data.metrics.every((m) => m.evidence.n === 0)) {
    return (
      <>
        {head}
        <Panel>
          <Empty icon="cloud-offline-outline">
            {data.partial
              ? 'No readings have synced yet today. Figures appear once at least ' +
                `${data.minimumMembers} people's devices have synced.`
              : `No one in the team has readings for ${shortDate(data.day)}.`}
          </Empty>
        </Panel>
      </>
    );
  }
  return (
    <>
      {head}
      <View style={[styles.note, { backgroundColor: colors.track }]}>
        <Ionicons name="information-circle-outline" size={16} color={colors.muted} />
        <Text variant="caption" color="muted" style={{ flex: 1 }}>
          {data.partial
            ? 'Today is partial: figures change as devices sync, and activity totals are not finished until the day ends. '
            : ''}
          Each figure is the median of members&apos; readings that day, from at least{' '}
          {data.minimumMembers} people. Sleep is the night that ended that morning. Below it, the
          median change from each person&apos;s own usual ({datesText(data.usual)}). One day is
          noisy: a description, not a test.
        </Text>
      </View>
      {dailyGroups(data).map((group) => (
        <View key={group.name} style={styles.group}>
          <Text variant="label" color="muted" accessibilityRole="header">
            {group.name}
          </Text>
          <Grid min={wide ? 240 : 150}>
            {group.metrics.map((row) => {
              const shown = row.evidence.sufficient;
              const detail = dailyDetail(row, data.minimumMembers, data.partial);
              const change = row.evidence.n > 0 ? dailyChange(row, data.minimumMembers) : null;
              return (
                <View
                  key={row.metric}
                  accessible
                  accessibilityLabel={`${row.label}: ${dailyValue(row)}. ${detail}${change ? `. ${change}` : ''}`}
                  style={[styles.cell, { backgroundColor: colors.surface }, raised]}
                >
                  <Text
                    variant="caption"
                    color="muted"
                    numberOfLines={1}
                    style={{ fontFamily: fonts.medium }}
                  >
                    {row.label}
                  </Text>
                  <Text
                    numberOfLines={1}
                    style={[styles.cellValue, { color: shown ? colors.text : colors.faint }]}
                  >
                    {dailyValue(row)}
                  </Text>
                  <Text variant="caption" color="faint" numberOfLines={1}>
                    {detail}
                  </Text>
                  {change ? (
                    <Text variant="caption" color="muted" numberOfLines={2}>
                      {change}
                    </Text>
                  ) : null}
                </View>
              );
            })}
          </Grid>
        </View>
      ))}
    </>
  );
}

const styles = StyleSheet.create({
  link: { flexDirection: 'row', alignItems: 'center', gap: 4, paddingVertical: 4 },
  filters: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  group: { gap: spacing.sm },
  cell: {
    flex: 1,
    borderRadius: 16,
    borderWidth: 1,
    paddingHorizontal: 15,
    paddingVertical: 13,
    gap: 4,
  },
  cellUnit: { fontFamily: fonts.medium, fontSize: 14 },
  cellValue: { fontFamily: fonts.bold, fontSize: 22, lineHeight: 28, letterSpacing: -0.3 },
  note: {
    flexDirection: 'row',
    gap: spacing.sm,
    padding: 14,
    borderRadius: 16,
    alignItems: 'flex-start',
  },
});
