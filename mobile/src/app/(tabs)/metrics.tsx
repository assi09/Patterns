import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, View } from 'react-native';

import {
  useDailyTeamMetrics,
  useTeamMetric,
  useTeamMetrics,
  useTeamReports,
  useTeamMetricsWeeks,
  useTeamReport,
} from '@/api/hooks';
import type {
  DailyTeamMetric,
  Evidence,
  ISODate,
  SupervisedTeam,
  TeamMetricRow,
  TeamMetrics,
  TeamReport,
} from '@/api/types';
import {
  Empty,
  Grid,
  PageHead,
  Panel,
  PanelHead,
  PanelRow,
  Stepper,
  Toggle,
  UsualChart,
  DeltaChip,
  EvidenceLink,
} from '@/components/dash';
import { Skeleton } from '@/components/Skeleton';
import { TeamPage } from '@/components/teamShell';
import { LevelsTable, ChangeChart, WeekdayChart } from '@/components/teamReport';
import { Text } from '@/components/Text';
import { Button } from '@/components/ui';
import {
  type TrendPoint,
  addDays,
  dayTitle,
  localToday,
  stepWeek,
  trend,
  weekRange,
} from '@/lib/dashboard';
import { shortDate } from '@/lib/format';
import { isHovered } from '@/lib/platform';
import { useWide } from '@/lib/layout';
import { useRaised } from '@/lib/surface';
import { changeRows, movedLabel } from '@/lib/team';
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
  // Only a week that has a report: the explorer's newest week may not have one yet.
  const made = useTeamReports(team.id).data;
  const report = useTeamReport(
    team.id,
    made?.some((r) => r.week.start === current) ? current : undefined,
  );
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
          {back ? (
            <View style={{ alignSelf: 'flex-start' }}>
              <Button
                label={`See ${weekRange(back)}`}
                icon="arrow-back"
                variant="secondary"
                onPress={() => setWeek(back)}
              />
            </View>
          ) : null}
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
        <Focus
          team={team}
          data={data}
          row={open}
          points={padWeeks(trend(shown, history, open.metric))}
          onWeek={setWeek}
        />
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
                  onEvidence={() =>
                    router.push(teamMetricHref(team.id, data.week.start, row.metric))
                  }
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

/** A unit short enough for a card; the full sentence stays in the evidence. */
function shortUnit(unit: string): string {
  return unit === 'percentage points' ? 'pts' : unit;
}

/** The chart's weeks, always eight: earlier weeks the explorer has nothing for are gaps. */
function padWeeks(points: TrendPoint[]): TrendPoint[] {
  const out = [...points];
  while (out.length && out.length < TREND_WEEKS) {
    out.unshift({ week: addDays(out[0].week, -7), value: null });
  }
  return out;
}

/**
 * The chosen metric: its figure and who it stands on at the left, and the weeks against each
 * person's usual at the right (one under the other on a phone).
 */
function Focus({
  team,
  data,
  row,
  points,
  onWeek,
}: {
  team: SupervisedTeam;
  data: TeamMetrics;
  row: TeamMetricRow;
  points: TrendPoint[];
  onWeek: (week: ISODate) => void;
}) {
  const colors = useColors();
  const wide = useWide();
  const record = useTeamMetric(team.id, data.week.start, row.metric).data;
  const figure = row.state === 'figure' && row.change ? row.change.text : null;
  const [number, ...unit] = figure ? figure.split(' ') : [rowValue(row)];
  const moved = record?.change ? movedLabel(record.mostMoved, row.metric) : null;
  const evidence = (
    <Pressable
      accessibilityRole="link"
      onPress={() => router.push(teamMetricHref(team.id, data.week.start, row.metric))}
      style={(s) => [
        styles.evidence,
        { borderColor: colors.border },
        isHovered(s) && { backgroundColor: colors.track },
      ]}
    >
      <Text variant="caption" style={{ fontFamily: fonts.semibold }}>
        Evidence
      </Text>
      <Ionicons name="arrow-forward" size={13} color={colors.text} />
    </Pressable>
  );
  const summary = (
    <View style={[styles.summary, wide && styles.summaryWide]}>
      <Text variant="caption" color="muted" style={{ fontFamily: fonts.semibold }}>
        {row.label}
      </Text>
      <Text style={[styles.focusValue, { color: figure ? colors.text : colors.faint }]}>
        {number}
        {unit.length ? (
          <Text style={[styles.focusUnit, { color: colors.muted }]}>
            {' '}
            {shortUnit(unit.join(' '))}
          </Text>
        ) : null}
      </Text>
      <Text variant="caption" color="muted">
        against each person&apos;s own {datesText(data.baseline)}, the 28 days before
      </Text>
      {row.usual ? (
        <Text variant="caption" color="muted">
          usual {row.usual.text}
        </Text>
      ) : null}
      <View style={styles.facts}>
        {moved ? <DeltaChip text={moved} direction={record?.mostMoved} /> : null}
        <DeltaChip
          text={
            record?.coverage
              ? `${record.coverage.contributors} of ${record.coverage.roster} people`
              : `${row.contributors} people`
          }
        />
      </View>
      <View style={{ flex: 1 }} />
      {evidence}
    </View>
  );
  return (
    <Panel>
      <View style={[styles.focus, wide && styles.focusWide]}>
        {summary}
        <View style={{ flex: 1, minWidth: 0, gap: 6 }}>
          <Text variant="caption" color="faint">
            Week by week · the dashed line is each person&apos;s usual
          </Text>
          <UsualChart
            points={points}
            selected={data.week.start}
            labelOf={shortDate}
            onSelect={onWeek}
          />
        </View>
      </View>
      <Text variant="caption" color="faint">
        {data.membersWithData} of {data.roster} people had synced data in the week of{' '}
        {datesText(data.week)}. A figure shows only from {data.minimumMembers} people or more;
        hollow rings are weeks without one. A description, not a test.
      </Text>
    </Panel>
  );
}

/** One metric in the grid: its change, how many it stands on; tap to chart it above. */
function MetricCell({
  row,
  minimum,
  selected,
  onPress,
  onEvidence,
}: {
  row: TeamMetricRow;
  minimum: number;
  selected: boolean;
  onPress: () => void;
  onEvidence: () => void;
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
          <Text style={[styles.cellUnit, { color: colors.muted }]}>
            {' '}
            {shortUnit(unit.join(' '))}
          </Text>
        ) : null}
      </Text>
      {figure && row.usual ? (
        <Text variant="caption" color="muted" numberOfLines={1}>
          usual {row.usual.text}
        </Text>
      ) : null}
      <View style={styles.cellFoot}>
        <Text variant="caption" color="faint" numberOfLines={1} style={{ flexShrink: 1 }}>
          {figure ? `${row.contributors} people` : rowDetail(row, minimum)}
        </Text>
        <EvidenceLink onPress={onEvidence} />
      </View>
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
  const [proof, setProof] = useState<string>(); // the metric whose evidence is open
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
              : `No figures for ${shortDate(data.day)}: none of the members who agreed to ` +
                'daily figures has readings that day.'}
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
                  <View style={{ flex: 1 }} />
                  <View style={styles.cellFoot}>
                    <View />
                    <EvidenceLink
                      color={proof === row.metric ? colors.accent : undefined}
                      onPress={() => setProof(proof === row.metric ? undefined : row.metric)}
                    />
                  </View>
                </View>
              );
            })}
          </Grid>
          {group.metrics
            .filter((row) => row.metric === proof)
            .map((row) => (
              <DailyEvidence
                key={row.metric}
                row={row}
                minimum={data.minimumMembers}
                onClose={() => setProof(undefined)}
              />
            ))}
        </View>
      ))}
    </>
  );
}

/**
 * A daily figure's computations, opened under its card: the day's median and the median change
 * from each person's usual, each with how many people it stands on and the record behind it.
 */
function DailyEvidence({
  row,
  minimum,
  onClose,
}: {
  row: DailyTeamMetric;
  minimum: number;
  onClose: () => void;
}) {
  const colors = useColors();
  const wide = useWide();
  const day = row.evidence.windows[0];
  const usual = row.change?.windows[1];
  const parts: { title: string; figure: string; how: string; evidence: Evidence }[] = [
    {
      title: 'That day',
      figure: dailyValue(row),
      how: `The middle of members' own readings on ${day ? shortDate(day.start) : 'that day'}.`,
      evidence: row.evidence,
    },
  ];
  if (row.change) {
    parts.push({
      title: "Against each person's usual",
      figure: dailyChange(row, minimum),
      how:
        "Each person's reading minus their own average" +
        (usual ? ` from ${shortDate(usual.start)} to ${shortDate(usual.end)}` : '') +
        ', then the middle of those changes.',
      evidence: row.change,
    });
  }
  return (
    <Panel>
      <PanelHead
        title={`Evidence · ${row.label}`}
        note="How each figure was computed"
        right={
          <Pressable
            onPress={onClose}
            accessibilityRole="button"
            accessibilityLabel="Close the evidence"
            hitSlop={8}
          >
            <Ionicons name="close" size={18} color={colors.text} />
          </Pressable>
        }
      />
      <View style={[{ gap: spacing.md }, wide && { flexDirection: 'row' }]}>
        {parts.map(({ title, figure, how, evidence }) => (
          <View
            key={evidence.id}
            style={[
              styles.proof,
              { backgroundColor: colors.background, borderColor: colors.border },
              wide && { flex: 1 },
            ]}
          >
            <Text variant="label" color="muted">
              {title}
            </Text>
            <Text style={styles.proofFigure}>{figure}</Text>
            <Text variant="caption" color="muted">
              {how}
            </Text>
            <View style={styles.facts}>
              <DeltaChip
                text={`${evidence.n} ${evidence.n === 1 ? 'person' : 'people'} · at least ${minimum}`}
              />
              <DeltaChip text={evidence.sufficient ? 'Shown' : 'Withheld: too few'} />
            </View>
            <Text variant="caption" color="faint" selectable>
              Record {evidence.id} · {evidence.tool.replace(/_/g, ' ')}
            </Text>
          </View>
        ))}
      </View>
      <Text variant="caption" color="faint">
        Computed by Patterns from members&apos; synced data; never anyone&apos;s own figure. One day
        is noisy: a description, not a test.
      </Text>
    </Panel>
  );
}

const styles = StyleSheet.create({
  proof: { borderRadius: 16, padding: 16, gap: 6, borderWidth: StyleSheet.hairlineWidth },
  proofFigure: { fontFamily: fonts.bold, fontSize: 22, lineHeight: 28 },
  focus: { gap: spacing.lg },
  focusWide: { flexDirection: 'row', gap: 28 },
  summary: { gap: 6 },
  summaryWide: { width: 240 },
  focusValue: { fontFamily: fonts.bold, fontSize: 40, lineHeight: 46, letterSpacing: -1 },
  focusUnit: { fontFamily: fonts.medium, fontSize: 16, letterSpacing: 0 },
  facts: { flexDirection: 'row', flexWrap: 'wrap', gap: 6, paddingTop: 4 },
  evidence: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    alignSelf: 'flex-start',
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: 999,
    borderWidth: StyleSheet.hairlineWidth,
    marginTop: spacing.sm,
  },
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
  cellFoot: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    gap: 8,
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
