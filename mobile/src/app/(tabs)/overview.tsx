import { router } from 'expo-router';
import { type ReactElement, useState } from 'react';
import { StyleSheet, View } from 'react-native';

import {
  useMakeTeamReport,
  useTeamAlerts,
  useTeamCalendar,
  useTeamObserved,
  useTeamPulse,
  useTeamReports,
  useTeamReportsWeeks,
  useTeamSurveys,
} from '@/api/hooks';
import type { SupervisedTeam, TeamReport } from '@/api/types';
import {
  CoverageRing,
  DeltaChip,
  Empty,
  EvidenceLink,
  Heatmap,
  PageHead,
  Panel,
  PanelColumn,
  PanelHead,
  PanelRow,
  StatTile,
  Stepper,
  TileStrip,
  usePanelStyle,
} from '@/components/dash';
import { Skeleton } from '@/components/Skeleton';
import { MeetingLoad } from '@/components/teamCalendar';
import { WhoMoved } from '@/components/teamBoard';
import { BriefingCard } from '@/components/teamBrief';
import { AgentFindingsCard } from '@/components/teamInvestigation';
import { FindingsCard } from '@/components/teamEvidence';
import { ErrorLine, TeamPage } from '@/components/teamShell';
import { Text } from '@/components/Text';
import { Button } from '@/components/ui';
import {
  FIXED_FIVE,
  changeGrid,
  coverage,
  reportTrend,
  stepWeek,
  weekRange,
} from '@/lib/dashboard';
import { shortDate } from '@/lib/format';
import { shownInvestigation } from '@/lib/investigation';
import { useWide } from '@/lib/layout';
import {
  briefingItems,
  buildingHistory,
  changeRows,
  movedLabel,
  shortChange,
  teamStatus,
  usualNote,
} from '@/lib/team';
import { comparedWith, teamEvidenceHref } from '@/lib/teamEvidence';
import { fonts, useColors } from '@/theme';

const TREND_WEEKS = 8;

/** The supervisor's dashboard: one week of the team at a glance (docs/teams.md). */
export default function OverviewScreen() {
  return <TeamPage>{(team) => <Overview team={team} />}</TeamPage>;
}

function Overview({ team }: { team: SupervisedTeam }) {
  const reports = useTeamReports(team.id);
  const weeks = (reports.data ?? []).map((r) => r.week.start);
  const [chosen, setChosen] = useState<string>();
  const week = chosen && weeks.includes(chosen) ? chosen : weeks[0];
  const index = week ? weeks.indexOf(week) : 0;
  const shown = weeks.slice(index, index + TREND_WEEKS); // the chosen week and the ones before
  const loaded = useTeamReportsWeeks(team.id, shown);
  const report = loaded[0]?.data;
  const series = loaded.map((q) => q.data);
  const latest = week === weeks[0];
  // A phone has room for five weeks of the grid; a wide screen for all eight.
  const wide = useWide();
  const grid = wide ? shown : shown.slice(0, 5);
  const investigation = shownInvestigation(report);

  const back = stepWeek(weeks, week, -1);
  const forward = stepWeek(weeks, week, 1);
  const head = (
    <PageHead
      title="Overview"
      kicker={
        <Text variant="label" color="muted">
          {team.name} · {team.members} {team.members === 1 ? 'person' : 'people'}
        </Text>
      }
    >
      {week ? (
        <Stepper
          label={weekRange(week)}
          detail={latest ? 'Latest week' : undefined}
          onBack={back ? () => setChosen(back) : undefined}
          onForward={forward ? () => setChosen(forward) : undefined}
          backLabel="Previous week"
          forwardLabel="Next week"
          jump={latest ? undefined : { text: 'Latest', onPress: () => setChosen(undefined) }}
        />
      ) : null}
    </PageHead>
  );

  if (team.paused) {
    return (
      <>
        {head}
        <Panel>
          <PanelHead title="Figures paused" />
          <Text color="muted">{team.paused}</Text>
        </Panel>
      </>
    );
  }
  if (reports.isPending) {
    return (
      <>
        {head}
        <Skeleton height={160} />
      </>
    );
  }
  if (!weeks.length)
    return (
      <>
        {head}
        <NoReport team={team} />
      </>
    );

  return (
    <>
      {head}
      {report && report.status === 'ready' && comparedWith(report) ? (
        <Text variant="caption" color="muted">
          {comparedWith(report)}
        </Text>
      ) : null}
      <Tiles team={team} report={report} series={series} weeks={shown} />
      <PanelRow weights={[1.7, 1]}>
        <PanelColumn>
          <Briefing team={team} report={report} latest={latest} />
          {investigation ? <AgentFindingsCard investigation={investigation} /> : null}
        </PanelColumn>
        <Coverage team={team} report={report} latest={latest} />
      </PanelRow>
      <PanelRow weights={[1.7, 1]}>
        <Panel>
          <PanelHead
            title="What changed, week by week"
            note={`${grid.length} weeks · tap a week to open it`}
          />
          <Heatmap
            rows={changeGrid(grid, series)}
            labelWidth={wide ? 132 : 104}
            columns={[...grid].reverse().map((start) => ({ key: start, label: shortDate(start) }))}
            selected={week}
            onSelect={(start) => setChosen(start)}
          />
        </Panel>
        <Side team={team} report={report} />
      </PanelRow>
      <Lower team={team} report={report} />
    </>
  );
}

/** The five fixed metrics: the week's median change, the trend before it and whether it counted. */
function Tiles({
  team,
  report,
  series,
  weeks,
}: {
  team: SupervisedTeam;
  report?: TeamReport;
  series: (TeamReport | undefined)[];
  weeks: string[];
}) {
  if (!report) return <Skeleton height={168} />;
  const rows = report.status === 'ready' ? changeRows(report) : [];
  let dark = false; // the first metric that changed for the team stands out
  return (
    <TileStrip>
      {FIXED_FIVE.map(({ metric, label }) => {
        const row = rows.find((r) => r.metric === metric);
        const counted = row && row.status !== 'not_enough_data' && row.median !== null;
        const changed = row?.status === 'changed';
        const solid = changed && !dark;
        dark ||= solid;
        const chip = !row ? (
          <DeltaChip text="No figure" onDark={solid} />
        ) : row.status === 'not_enough_data' ? (
          <DeltaChip text="Too few people" onDark={solid} />
        ) : changed ? (
          <DeltaChip
            text="Changed for the team"
            direction={row.moved}
            emphasis={!solid}
            onDark={solid}
          />
        ) : (
          // Steady for the team, and which way most people moved, as the report says it.
          <View style={styles.chips}>
            <DeltaChip text="Steady" onDark={solid} />
            {row.moved ? (
              <DeltaChip text={movedLabel(row.moved, metric)} direction={row.moved} />
            ) : null}
          </View>
        );
        // "+12 min" reads as a big "+12" and a small "min".
        const [figure, ...rest] = counted ? shortChange(metric, row.median!).split(' ') : ['—'];
        return (
          <StatTile
            key={metric}
            label={label}
            value={figure}
            unit={rest.join(' ') || undefined}
            chip={chip}
            note={counted ? usualNote(row) : undefined}
            trend={reportTrend(weeks, series, metric)}
            dark={solid}
            footer={row?.evidenceId ? `${row.members} people` : 'vs. own usual'}
            onPress={
              row?.evidenceId
                ? () => router.push(teamEvidenceHref(team.id, report.week.start, row.evidenceId!))
                : undefined
            }
            accessibilityLabel={
              row ? `${label}: ${row.text}. Open its evidence` : `${label}: no figure`
            }
          />
        );
      })}
    </TileStrip>
  );
}

function Briefing({
  team,
  report,
  latest,
}: {
  team: SupervisedTeam;
  report?: TeamReport;
  latest: boolean;
}) {
  const alerts = useTeamAlerts(team.id);
  const observed = useTeamObserved(team.id);
  // Open alerts are about now: an earlier week's briefing is that week's report alone.
  const open = latest ? alerts.data : [];
  return (
    <BriefingCard
      status={teamStatus(open, report)}
      items={briefingItems(open, report)}
      briefing={report?.briefing}
      observed={latest && buildingHistory(report) ? observed.data?.figures.map((f) => f.text) : []}
    />
  );
}

/** How much of the team the week's figures stand on, and how demanding the team said it was. */
function Coverage({
  team,
  report,
  latest,
}: {
  team: SupervisedTeam;
  report?: TeamReport;
  latest: boolean;
}) {
  const colors = useColors();
  const pulse = useTeamPulse(team.id);
  const { counted, total, share } = coverage(report, team.members);
  const weeks = pulse.data?.weeks ?? [];
  const last = latest ? weeks[weeks.length - 1] : weeks.find((w) => w.start === report?.week.start);
  return (
    <Panel tone="dark">
      <PanelHead title="Who the figures stand on" dark />
      <View style={styles.coverage}>
        <CoverageRing share={share} label={`${counted}/${total}`} onDark />
        <View style={{ flex: 1, gap: 6 }}>
          <Text style={{ color: colors.background, fontSize: 15, lineHeight: 21 }}>
            {counted} of {total} people had enough synced data this week.
          </Text>
          <Text variant="caption" style={{ color: `${colors.background}99` }}>
            Every figure needs at least {team.minimumMembers}. People who stopped syncing are not
            named; you get a count by email after 3 days.
          </Text>
        </View>
      </View>
      {last ? (
        <View style={[styles.pulse, { borderTopColor: `${colors.background}26` }]}>
          <Text variant="caption" style={{ color: `${colors.background}99` }}>
            How demanding the days felt
          </Text>
          <View style={styles.pulseRow}>
            <Text style={[styles.pulseValue, { color: colors.background }]}>
              {last.mean !== null ? last.mean.toFixed(1) : '—'}
            </Text>
            <Text variant="caption" style={{ color: `${colors.background}99` }}>
              {last.mean !== null
                ? `/ 5 · ${last.respondents} answered`
                : `${last.respondents} of ${pulse.data?.minimum} answers needed`}
            </Text>
          </View>
        </View>
      ) : null}
    </Panel>
  );
}

/** Which way most moved by area, and meeting load, beside the heatmap. */
function Side({ team, report }: { team: SupervisedTeam; report?: TeamReport }) {
  const calendar = useTeamCalendar(team.id);
  const card = usePanelStyle();
  const moved = report?.status === 'ready' && changeRows(report).some((r) => r.members > 0);
  const parts = [
    moved ? (
      <WhoMoved
        key="moved"
        report={report}
        onEvidence={(id) => router.push(teamEvidenceHref(team.id, report!.week.start, id))}
      />
    ) : null,
    calendar.data ? <MeetingLoad key="meetings" teamId={team.id} style={card} /> : null,
  ].filter(Boolean) as ReactElement[];
  if (!parts.length) {
    return (
      <Panel>
        <PanelHead title="Which way most moved" />
        <Empty icon="swap-vertical-outline">Not enough people with data this week.</Empty>
      </Panel>
    );
  }
  return <PanelColumn>{parts}</PanelColumn>;
}

/** The week's findings with their evidence, and the team's reported well-being. */
function Lower({ team, report }: { team: SupervisedTeam; report?: TeamReport }) {
  const findings = report?.status === 'ready' ? (report.findings ?? []) : [];
  const wellbeing = <Wellbeing teamId={team.id} week={report?.week.start} />;
  if (!findings.length) return wellbeing;
  return (
    <PanelRow weights={[1.7, 1]}>
      <FindingsCard teamId={team.id} week={report!.week.start} findings={findings} />
      {wellbeing}
    </PanelRow>
  );
}

/**
 * The voluntary WHO-5 (docs/who5.md): the team's mean score out of 100 from at least 5 answers,
 * never anyone's own, with the computation one tap away.
 */
function Wellbeing({ teamId, week }: { teamId: string; week?: string }) {
  const colors = useColors();
  const [open, setOpen] = useState(false);
  const query = useTeamSurveys(teamId, week);
  const result = query.data?.who5;
  if (!result) return null;
  const { evidence } = result;
  const score = evidence.sufficient ? Number(evidence.stats.mean_score) : null;
  return (
    <Panel>
      <PanelHead
        title="Reported well-being"
        note="WHO-5, voluntary"
        right={<EvidenceLink onPress={() => setOpen(!open)} />}
      />
      {evidence.n === 0 ? (
        <Empty icon="chatbubble-ellipses-outline">
          No answers yet for {shortDate(result.collection.start)} –{' '}
          {shortDate(result.collection.end)}. The mean shows from{' '}
          {String(evidence.stats.minimum_members ?? 5)} answers.
        </Empty>
      ) : (
        <>
          <View style={styles.who5}>
            <Text
              style={[styles.who5Value, { color: score === null ? colors.faint : colors.text }]}
            >
              {score === null ? '—' : Math.round(score)}
              <Text style={[styles.who5Unit, { color: colors.muted }]}> / 100</Text>
            </Text>
            <DeltaChip
              text={
                evidence.sufficient
                  ? `${evidence.n} answered`
                  : `${evidence.n} answered · ${String(evidence.stats.minimum_members ?? 5)} needed`
              }
            />
          </View>
          {score !== null ? (
            <View style={[styles.who5Track, { backgroundColor: colors.track }]}>
              <View
                style={[styles.who5Fill, { width: `${score}%`, backgroundColor: colors.secondary }]}
              />
            </View>
          ) : null}
          <Text variant="caption" color="muted">
            Collected {shortDate(result.collection.start)} – {shortDate(result.collection.end)}
            {result.partial ? ', still open' : ''}. Each answer looks back two weeks; the team mean
            only, never anyone&apos;s own.
          </Text>
        </>
      )}
      {open ? (
        <View
          style={[styles.proof, { backgroundColor: colors.background, borderColor: colors.border }]}
        >
          <Text variant="caption" color="muted">
            The mean of the team&apos;s WHO-5 scores (0 to 100) answered in this round, shown only
            from {String(evidence.stats.minimum_members ?? 5)} current members who answered. You
            never see anyone&apos;s own answers.
          </Text>
          <View style={styles.chips}>
            <DeltaChip text={`${evidence.n} answered`} />
            <DeltaChip text={evidence.sufficient ? 'Shown' : 'Withheld: too few'} />
          </View>
          <Text variant="caption" color="faint" selectable>
            Record {evidence.id} · {evidence.tool.replace(/_/g, ' ')}
          </Text>
        </View>
      ) : null}
    </Panel>
  );
}

function NoReport({ team }: { team: SupervisedTeam }) {
  const make = useMakeTeamReport();
  return (
    <Panel>
      <PanelHead title="No weekly report yet" />
      <Text color="muted">
        Reports are made each Monday for the week before.{' '}
        {team.members >= team.minimumMembers
          ? `${team.members} people have joined.`
          : `${team.members} of the ${team.minimumMembers} people needed have joined.`}
      </Text>
      <View style={{ alignSelf: 'flex-start' }}>
        <Button
          label="Make last week's report"
          disabled={make.isPending}
          onPress={() => make.mutate(team.id)}
        />
      </View>
      {make.error ? <ErrorLine error={make.error} /> : null}
    </Panel>
  );
}

const styles = StyleSheet.create({
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  proof: { borderRadius: 16, padding: 14, gap: 8, borderWidth: StyleSheet.hairlineWidth },
  coverage: { flexDirection: 'row', alignItems: 'center', gap: 18 },
  pulse: { borderTopWidth: StyleSheet.hairlineWidth, paddingTop: 12, gap: 4, marginTop: 'auto' },
  pulseRow: { flexDirection: 'row', alignItems: 'baseline', gap: 8 },
  who5: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  who5Value: { fontFamily: fonts.bold, fontSize: 34, lineHeight: 40, letterSpacing: -0.8 },
  who5Unit: { fontFamily: fonts.medium, fontSize: 15, letterSpacing: 0 },
  who5Track: { height: 8, borderRadius: 4, overflow: 'hidden' },
  who5Fill: { height: 8, borderRadius: 4 },
  pulseValue: { fontFamily: fonts.bold, fontSize: 28, lineHeight: 32, letterSpacing: -0.5 },
});
