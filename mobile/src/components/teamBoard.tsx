import { Ionicons } from '@expo/vector-icons';
import { type ReactNode, useState } from 'react';
import { Pressable, StyleSheet, TextInput, View } from 'react-native';

import { ApiError } from '@/api/http';
import {
  useDecideTeamAction,
  useSetTeamImplementation,
  usePlanTeamChange,
  useTeamActions,
  useTeamAlerts,
  useTeamPlaybook,
  useTeamPulse,
} from '@/api/hooks';
import type { ChangeResult, TeamAction, TeamBriefing, TeamReport } from '@/api/types';
import { stateColor } from '@/components/teamDashboard';
import { ActionFollowupCard } from '@/components/wellbeing';
import { Text } from '@/components/Text';
import { Button } from '@/components/ui';
import { TILE_RADIUS } from '@/components/widgets';
import { metricLabel } from '@/lib/format';
import { useRaised } from '@/lib/surface';
import { changeRows, latestTeamWeek, majorityText, shortChange } from '@/lib/team';
import { fonts, radius, spacing, type as typeScale, useColors } from '@/theme';

/** One of the dashboard's numbered parts: "01 This week". */
export function Part({
  number,
  title,
  detail,
  action,
  children,
}: {
  number: string;
  title: string;
  detail?: string;
  action?: ReactNode;
  children: ReactNode;
}) {
  const colors = useColors();
  return (
    <View style={styles.part}>
      <View style={styles.partHead}>
        <Text variant="label" style={{ color: colors.accent }}>
          {number}
        </Text>
        <Text accessibilityRole="header" style={typeScale.title}>
          {title}
        </Text>
        {detail ? <Text color="muted">{detail}</Text> : null}
        {action ? <View style={styles.partAction}>{action}</View> : null}
      </View>
      {children}
    </View>
  );
}

/** Cards side by side when there is room, one under the other on a phone. */
export function Cards({ children, basis = 320 }: { children: ReactNode; basis?: number }) {
  const items = Array.isArray(children) ? children.filter(Boolean) : [children];
  return (
    <View style={styles.cards}>
      {items.map((child, index) => (
        <View key={index} style={{ flexGrow: 1, flexBasis: basis, minWidth: 0 }}>
          {child}
        </View>
      ))}
    </View>
  );
}

/** A plain surface for the dashboard's cards. */
export function Card({ title, children }: { title?: string; children: ReactNode }) {
  const colors = useColors();
  const raised = useRaised();
  return (
    <View style={[styles.card, { backgroundColor: colors.surface }, raised]}>
      {title ? (
        <Text variant="label" color="muted">
          {title}
        </Text>
      ) : null}
      {children}
    </View>
  );
}

/** The week's leading changes as big numbers, and how demanding the team said its days were. */
export function KeyTiles({ teamId, report }: { teamId: string; report?: TeamReport }) {
  const colors = useColors();
  const pulse = useTeamPulse(teamId);
  const found = (report?.status === 'ready' ? report.priorities : []).slice(0, 3);
  const weeks = pulse.data?.weeks ?? [];
  const last = weeks[weeks.length - 1];
  const before = weeks.slice(0, -1).filter((w) => w.mean !== null);
  const usual = before.length
    ? before.reduce((sum, w) => sum + (w.mean ?? 0), 0) / before.length
    : null;
  if (!found.length && !last) return null;
  let solid = false; // only the first concern gets the solid tile
  return (
    <View style={styles.tiles}>
      {found.map((f) => {
        const week = latestTeamWeek(report?.evidence[f.evidenceId]);
        const lead = f.kind === 'concern' && !solid;
        solid ||= lead;
        const tint = f.kind === 'improvement' ? `${colors.secondary}26` : colors.surface;
        const ink = lead ? colors.onAccent : colors.text;
        const figure = week ? shortChange(f.metric, week.median_change) : '—';
        const moved = week ? majorityText(week.most_moved, week.members, f.metric) : '';
        return (
          <View
            key={f.evidenceId}
            accessible
            accessibilityLabel={f.text}
            style={[
              styles.tile,
              { backgroundColor: lead ? colors.accent : tint, borderColor: colors.border },
            ]}
          >
            <Text variant="caption" style={{ color: ink, fontFamily: fonts.semibold }}>
              {f.label}
            </Text>
            <Text
              style={[typeScale.number, { color: ink }, figure.length > 8 && { fontSize: 22 }]}
              numberOfLines={1}
            >
              {figure}
            </Text>
            <Text variant="caption" style={{ color: lead ? colors.onAccent : colors.muted }}>
              {[moved, f.status === 'lasting' ? 'lasting' : 'new'].filter(Boolean).join(' · ')}
            </Text>
          </View>
        );
      })}
      {last ? (
        <View
          style={[styles.tile, { backgroundColor: colors.surface, borderColor: colors.border }]}
        >
          <Text variant="caption" style={{ fontFamily: fonts.semibold }}>
            How demanding
          </Text>
          <Text style={typeScale.number}>
            {last.mean !== null ? last.mean.toFixed(1) : '—'}
            <Text color="muted"> / 5</Text>
          </Text>
          <Text variant="caption" color="muted">
            {last.mean !== null
              ? `${last.respondents} answered${usual !== null ? ` · ${usual.toFixed(1)} before` : ''}`
              : `${last.respondents} of ${pulse.data?.minimum} answers needed`}
          </Text>
        </View>
      ) : null}
    </View>
  );
}

const AREA_METRICS: [string, string][] = [
  ['Sleep', 'sleep_minutes'],
  ['Activity', 'steps'],
  ['Recovery', 'recovery_score'],
  ['Load', 'strain'],
  ['Stress signs', 'stress_score'],
];

/**
 * For each area's main metric: which way most people moved from their own usual, or no clear
 * majority. Never how many went each way, which at 5 people can tell one member's direction.
 */
export function WhoMoved({
  report,
  onEvidence,
}: {
  report?: TeamReport;
  onEvidence?: (evidenceId: string) => void; // each area opens the record behind it
}) {
  const colors = useColors();
  if (report?.status !== 'ready') return null;
  const rows = changeRows(report);
  const areas = AREA_METRICS.map(([label, metric]) => ({
    label,
    row: rows.find((r) => r.metric === metric),
  })).filter((a) => a.row && a.row.members > 0);
  if (!areas.length) return null;
  return (
    <Card title="Which way most moved, by area">
      <Text variant="caption" color="muted">
        Against each person&apos;s own usual. &quot;Most&quot; means at least 3 in 5.
      </Text>
      <View style={styles.areas}>
        {areas.map(({ label, row }) => {
          const r = row!;
          const faded = r.status !== 'changed';
          const tint =
            r.moved === 'up' ? colors.secondary : r.moved === 'down' ? colors.accent : colors.muted;
          const icon = r.moved === 'up' ? 'arrow-up' : r.moved === 'down' ? 'arrow-down' : 'remove';
          return (
            <Pressable
              key={label}
              disabled={!onEvidence || !r.evidenceId}
              onPress={() => r.evidenceId && onEvidence?.(r.evidenceId)}
              style={[styles.area, { borderColor: colors.border }]}
              accessibilityRole={onEvidence && r.evidenceId ? 'link' : undefined}
              accessibilityLabel={`${label}: ${majorityText(r.moved, r.members, r.metric)}${onEvidence && r.evidenceId ? '. Open its evidence' : ''}`}
            >
              <View style={[styles.areaBody, { opacity: faded ? 0.5 : 1 }]}>
              <Ionicons name={icon} size={18} color={tint} />
              <Text variant="bodyStrong" style={styles.areaLabel}>
                {label}
              </Text>
              <Text variant="caption" color="muted">
                {r.moved ? `Most ${r.moved === 'up' ? 'higher' : 'lower'}` : 'No clear majority'}
              </Text>
              </View>
              {onEvidence && r.evidenceId ? (
                <Ionicons name="chevron-forward" size={14} color={colors.faint} />
              ) : null}
            </Pressable>
          );
        })}
      </View>
      <Text variant="caption" color="muted">
        Faded: not broad enough to count as a team change.{onEvidence ? ' Tap one for its evidence.' : ''}
      </Text>
    </Card>
  );
}

// What followed, without a judgement: a rebound after a dip can look like improvement, and no
// comparison shows how much the change itself contributed (backend `app.teams.outcome`).
const OUTCOME: Record<ChangeResult['outcome'], string> = {
  above: 'Above reference',
  below: 'Below reference',
  no_clear_difference: 'No clear difference',
  insufficient_data: 'Insufficient data',
};

function day(iso: string | null): string {
  if (!iso) return '';
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    timeZone: 'UTC',
  });
}

function today(): string {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

/** Alerts, decisions, coming events and changes, as five lanes (docs/teams.md). */
export function TeamBoard({
  teamId,
  briefing,
  planning,
}: {
  teamId: string;
  briefing?: TeamBriefing | null;
  planning: boolean;
}) {
  const colors = useColors();
  const alerts = useTeamAlerts(teamId);
  const actions = useTeamActions(teamId);
  const decide = useDecideTeamAction(teamId);
  const mark = useSetTeamImplementation(teamId);
  const [told, setTold] = useState<string | null>(null);
  const now = today();
  const all = actions.data ?? [];
  const open = (alerts.data ?? []).filter((a) => !a.resolvedAt);
  const waiting = all.filter((a) => a.status === 'proposed');
  const coming = (briefing?.items ?? []).filter((i) => i.kind === 'ahead');
  const trying = all.filter(
    (a) => a.status === 'approved' && a.kind === 'challenge' && (a.endsOn ?? '') >= now,
  );
  // Ended, measured or not: an untracked change still belongs in what happened.
  const ended = all
    .filter(
      (a) =>
        a.status === 'approved' && a.kind === 'challenge' && (a.result || (a.endsOn ?? now) < now),
    )
    .slice(0, 3);
  const closed = (alerts.data ?? []).filter((a) => a.resolvedAt).slice(0, 2);
  const lanes: LaneSpec[] = [
    {
      key: 'alerts',
      icon: 'alert-circle-outline',
      tint: colors.accent,
      title: 'Open alerts',
      empty: 'no open alerts',
      count: open.length,
      body: open.map((alert) => <Item key={alert.id} title={alert.label} detail={alert.text} />),
    },
    {
      key: 'waiting',
      icon: 'time-outline',
      tint: colors.text,
      title: 'Waiting for you',
      empty: 'nothing to approve',
      count: waiting.length,
      body: (
        <>
          {waiting.map((action) => (
            <Item
              key={action.id}
              kicker={`${suggestedBy(action)} · ${day(action.startsOn)} to ${day(action.endsOn)}`}
              title={action.title}
              detail={`${action.body} ${tracking(action)}`}
            >
              <View style={styles.buttons}>
                <Button
                  label="Approve"
                  disabled={decide.isPending}
                  onPress={() =>
                    decide.mutate(
                      { actionId: action.id, approve: true },
                      { onSuccess: (r) => setTold(`Sent to ${r.membersTold} people.`) },
                    )
                  }
                />
                <Button
                  label="Decline"
                  variant="secondary"
                  disabled={decide.isPending}
                  onPress={() => decide.mutate({ actionId: action.id, approve: false })}
                />
              </View>
            </Item>
          ))}
          {told ? (
            <Text variant="caption" color="muted">
              {told}
            </Text>
          ) : null}
          {decide.error ? <ErrorLine error={decide.error} /> : null}
        </>
      ),
    },
    {
      key: 'coming',
      icon: 'calendar-outline',
      tint: colors.warning,
      title: 'Coming up',
      empty: 'nothing coming up',
      count: coming.length,
      body: coming.map((item) => <Item key={item.text} title={item.text} plain />),
    },
    {
      key: 'trying',
      icon: 'arrow-forward',
      tint: colors.secondary,
      title: 'Trying',
      empty: 'no change running',
      count: trying.length,
      body: trying.map((action) => (
        <Running key={action.id} action={action} today={now}>
          {(action.startsOn ?? now) <= now ? <Tried action={action} mark={mark} /> : null}
          <ActionFollowupCard teamId={teamId} actionId={action.id} />
        </Running>
      )),
    },
    {
      key: 'went',
      icon: 'checkmark-circle-outline',
      tint: stateColor('improvement', colors),
      title: 'How it went',
      empty: 'no ended change yet',
      count: ended.length + closed.length,
      body: (
        <>
          {ended.map((action) => (
            <Item
              key={action.id}
              title={action.title}
              detail={
                action.result
                  ? `${action.result.text} ${action.result.caveats.join(' ')}`
                  : tracking(action)
              }
              badge={action.result ? OUTCOME[action.result.outcome] : 'Not measured'}
            >
              <Tried action={action} mark={mark} />
              <ActionFollowupCard teamId={teamId} actionId={action.id} />
            </Item>
          ))}
          {mark.error ? <ErrorLine error={mark.error} /> : null}
          {closed.map((alert) => (
            <Item
              key={alert.id}
              title={`${alert.label} alert closed`}
              detail={alert.text}
              badge={alert.kind === 'concern' ? 'Back to usual' : 'Ended'}
            />
          ))}
        </>
      ),
    },
  ];
  // A lane with nothing in it is one word in a quiet line, not an empty box.
  const full = lanes.filter((lane) => lane.count > 0);
  const empty = lanes.filter((lane) => lane.count === 0);
  return (
    <View style={styles.part}>
      {planning ? <PlanChange teamId={teamId} /> : null}
      {full.length ? (
        <View style={styles.lanes}>
          {full.map((lane) => (
            <Lane key={lane.key} icon={lane.icon} tint={lane.tint} title={lane.title} count={lane.count}>
              {lane.body}
            </Lane>
          ))}
        </View>
      ) : null}
      {empty.length ? (
        <View style={styles.clear} accessible accessibilityLabel={`Also: ${empty.map((l) => l.empty).join(', ')}`}>
          {empty.map((lane) => (
            <View key={lane.key} style={[styles.clearItem, { backgroundColor: colors.track }]}>
              <Ionicons name={lane.icon} size={14} color={colors.muted} />
              <Text variant="caption" color="muted">
                {lane.title} · {lane.empty}
              </Text>
            </View>
          ))}
        </View>
      ) : null}
    </View>
  );
}

interface LaneSpec {
  key: string;
  icon: keyof typeof Ionicons.glyphMap;
  tint: string;
  title: string;
  empty: string; // what an empty lane says, in the quiet line
  count: number;
  body: ReactNode;
}

function suggestedBy(action: TeamAction): string {
  if (action.source === 'assistant') return 'Suggested in chat — awaiting your confirmation';
  return 'Suggested by your team agent';
}

/** The original single-metric tracking, separate from the fixed five-metric follow-up. */
function tracking(action: TeamAction): string {
  if (!action.metric) return 'No single-metric tracking. Open the five-metric follow-up for its dates and availability.';
  const label = metricLabel(action.metric).toLowerCase();
  if (action.comparison === 'observation_only' && action.observeStartsOn) {
    return `Single-metric observation on ${label}, ${day(action.observeStartsOn)} to ${day(action.observeEndsOn ?? action.observeStartsOn)}.`;
  }
  return `Single-metric tracking on ${label}.`;
}

const STARTED: Record<NonNullable<TeamAction['source']>, string> = {
  agent: 'Suggested and approved',
  supervisor: 'Started by you',
  assistant: 'Suggested in chat, confirmed by you',
};

const TRIED: Record<'tried' | 'not_tried', string> = {
  tried: 'You reported the team tried it.',
  not_tried: 'You reported the team did not try it.',
};

/** Did the team try it? Asked apart from approval; unanswered is unknown, never assumed. */
function Tried({
  action,
  mark,
}: {
  action: TeamAction;
  mark: ReturnType<typeof useSetTeamImplementation>;
}) {
  if (action.implementation) {
    return (
      <View style={styles.buttons}>
        <Text variant="caption" color="muted" style={{ flex: 1 }}>
          {TRIED[action.implementation]}
        </Text>
        <Button
          label="Undo"
          variant="secondary"
          disabled={mark.isPending}
          onPress={() => mark.mutate({ actionId: action.id, tried: null })}
        />
      </View>
    );
  }
  return (
    <View style={{ gap: spacing.xs }}>
      <Text variant="caption" color="muted">
        Did the team try it? Not answered yet: unknown.
      </Text>
      <View style={styles.buttons}>
        <Button
          label="Yes"
          variant="secondary"
          disabled={mark.isPending}
          onPress={() => mark.mutate({ actionId: action.id, tried: true })}
        />
        <Button
          label="No"
          variant="secondary"
          disabled={mark.isPending}
          onPress={() => mark.mutate({ actionId: action.id, tried: false })}
        />
      </View>
    </View>
  );
}

function Running({
  action,
  today: now,
  children,
}: {
  action: TeamAction;
  today: string;
  children?: ReactNode;
}) {
  const colors = useColors();
  const start = Date.parse(`${action.startsOn}T00:00:00Z`);
  const end = Date.parse(`${action.endsOn}T00:00:00Z`);
  const total = Math.round((end - start) / 86_400_000) + 1;
  const done = Math.round((Date.parse(`${now}T00:00:00Z`) - start) / 86_400_000) + 1;
  const started = done >= 1;
  return (
    <Item
      title={action.title}
      detail={`${STARTED[action.source ?? 'agent']} · ${tracking(action)}`}
    >
      <View style={[styles.progress, { backgroundColor: colors.track }]}>
        <View
          style={{
            width: `${started ? Math.min(100, (done / total) * 100) : 0}%`,
            height: '100%',
            backgroundColor: colors.secondary,
          }}
        />
      </View>
      <Text variant="caption" color="muted">
        {started ? `Day ${Math.min(done, total)} of ${total}` : `Starts ${day(action.startsOn)}`}
      </Text>
      {children}
    </Item>
  );
}

function Lane({
  icon,
  tint,
  title,
  count,
  children,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  tint: string;
  title: string;
  count: number;
  children: ReactNode;
}) {
  const colors = useColors();
  const raised = useRaised();
  return (
    <View style={[styles.lane, { backgroundColor: colors.surface }, raised]}>
      <View style={styles.laneHead}>
        <View style={[styles.laneIcon, { backgroundColor: `${tint}22` }]}>
          <Ionicons name={icon} size={15} color={tint} />
        </View>
        <Text variant="bodyStrong" style={{ flex: 1 }}>
          {title}
        </Text>
        <Text variant="caption" color="muted">
          {count}
        </Text>
      </View>
      {children}
    </View>
  );
}

function Item({
  kicker,
  title,
  detail,
  badge,
  plain = false,
  children,
}: {
  kicker?: string;
  title: string;
  detail?: string;
  badge?: string;
  plain?: boolean; // a whole sentence rather than a name
  children?: ReactNode;
}) {
  const colors = useColors();
  return (
    <View style={[styles.item, { backgroundColor: colors.background }]}>
      {kicker ? (
        <Text variant="caption" color="muted">
          {kicker}
        </Text>
      ) : null}
      <Text variant={plain ? 'body' : 'bodyStrong'}>{title}</Text>
      {detail ? (
        <Text variant="caption" color="muted">
          {detail}
        </Text>
      ) : null}
      {badge ? (
        <View style={[styles.badge, { backgroundColor: colors.track }]}>
          <Text variant="caption" style={{ fontFamily: fonts.semibold }}>
            {badge}
          </Text>
        </View>
      ) : null}
      {children}
    </View>
  );
}

const ALL_METRICS = [
  'sleep_minutes',
  'bedtime_hour',
  'steps',
  'active_zone_minutes',
  'resting_hr',
  'hrv_ms',
  'recovery_score',
  'strain',
  'stress_score',
];

/** Start a change for the whole team: one from the playbook, or the supervisor's own. */
export function PlanChange({ teamId }: { teamId: string }) {
  const colors = useColors();
  const plays = useTeamPlaybook(teamId);
  const plan = usePlanTeamChange(teamId);
  const [chosen, setChosen] = useState<string | null>(null);
  const [metric, setMetric] = useState<string | null>(null);
  const [starts, setStarts] = useState('');
  const [title, setTitle] = useState('');
  const [body, setBody] = useState('');
  const [told, setTold] = useState<string | null>(null);
  const play = plays.data?.find((p) => p.id === chosen);
  const own = chosen === 'custom';
  const metrics = own ? ALL_METRICS : (play?.metrics ?? []);
  const measured = metric && metrics.includes(metric) ? metric : (metrics[0] ?? null);
  const parsed = new Date(`${starts}T00:00:00Z`);
  const validDate =
    !starts || (!Number.isNaN(parsed.getTime()) && parsed.toISOString().slice(0, 10) === starts);
  const ready = Boolean(chosen) && validDate && (!own || (title.trim() && body.trim() && measured));
  const input = [
    styles.input,
    { backgroundColor: colors.surface, borderColor: colors.border, color: colors.text },
  ];
  const pick = (id: string) => {
    setChosen(id);
    setMetric(null);
    setTold(null);
  };
  const submit = () => {
    if (!ready || !chosen || plan.isPending) return;
    plan.mutate(
      {
        play: chosen,
        metric: measured ?? undefined,
        startsOn: starts || undefined,
        ...(own && { title: title.trim(), body: body.trim() }),
      },
      {
        onSuccess: (r) => {
          setTold(
            `${r.action.title} starts ${day(r.action.startsOn)}. Sent to ${r.membersTold} people.`,
          );
          setChosen(null);
          setStarts('');
          setTitle('');
          setBody('');
        },
      },
    );
  };
  return (
    <Card title="Plan a change for the whole team">
      <Text color="muted">
        It starts as you set it, and every member is told. Once it ends you see how the team went
        during it.
      </Text>
      <View style={styles.choices}>
        {[
          ...(plays.data ?? []).map((p) => ({ id: p.id, title: p.title })),
          { id: 'custom', title: 'Your own' },
        ].map((p) => (
          <Chip key={p.id} label={p.title} on={chosen === p.id} onPress={() => pick(p.id)} />
        ))}
      </View>
      {play ? <Text>{play.body}</Text> : null}
      {own ? (
        <>
          <TextInput
            value={title}
            onChangeText={setTitle}
            maxLength={80}
            placeholder="Name, e.g. Fridays end at 4"
            placeholderTextColor={colors.faint}
            accessibilityLabel="Name of the change"
            style={input}
          />
          <TextInput
            value={body}
            onChangeText={setBody}
            maxLength={400}
            placeholder="What it is, for the whole team"
            placeholderTextColor={colors.faint}
            accessibilityLabel="What the change is"
            style={input}
          />
        </>
      ) : null}
      {chosen ? (
        <>
          <Text variant="caption" color="muted">
            Measured on
          </Text>
          <View style={styles.choices}>
            {metrics.map((m) => (
              <Chip
                key={m}
                label={metricLabel(m)}
                on={measured === m}
                onPress={() => setMetric(m)}
              />
            ))}
          </View>
          <View style={styles.row}>
            <TextInput
              value={starts}
              onChangeText={setStarts}
              maxLength={10}
              placeholder="Starts · YYYY-MM-DD (tomorrow if empty)"
              placeholderTextColor={colors.faint}
              accessibilityLabel="Start date, YYYY-MM-DD"
              style={[input, { flex: 1 }]}
            />
            <Button
              label="Start for the team"
              disabled={!ready || plan.isPending}
              onPress={submit}
            />
          </View>
          {!validDate ? <Text color="danger">Enter a valid date as YYYY-MM-DD.</Text> : null}
        </>
      ) : null}
      {told ? <Text color="muted">{told}</Text> : null}
      {plan.error ? <ErrorLine error={plan.error} /> : null}
    </Card>
  );
}

function Chip({ label, on, onPress }: { label: string; on: boolean; onPress: () => void }) {
  const colors = useColors();
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityState={{ selected: on }}
      onPress={onPress}
      style={[
        styles.chip,
        on
          ? { backgroundColor: colors.text, borderColor: colors.text }
          : { backgroundColor: colors.surface, borderColor: colors.border },
      ]}
    >
      <Text
        variant="caption"
        style={{ color: on ? colors.background : colors.text, fontFamily: fonts.semibold }}
      >
        {label}
      </Text>
    </Pressable>
  );
}

function ErrorLine({ error }: { error: Error }) {
  const message = error instanceof ApiError ? error.message : 'Something went wrong. Try again.';
  return (
    <Text variant="caption" color="danger">
      {message}
    </Text>
  );
}

const styles = StyleSheet.create({
  part: { gap: spacing.md },
  partHead: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'baseline', gap: spacing.md },
  partAction: { marginLeft: 'auto' },
  cards: { flexDirection: 'row', flexWrap: 'wrap', gap: 16 },
  card: { borderRadius: TILE_RADIUS, padding: spacing.lg, gap: spacing.md },
  tiles: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  tile: {
    flexGrow: 1,
    flexBasis: 140,
    minHeight: 120,
    borderRadius: 18,
    borderWidth: 1,
    padding: spacing.md,
    justifyContent: 'space-between',
    gap: spacing.xs,
  },
  areas: { gap: spacing.xs },
  area: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    borderBottomWidth: StyleSheet.hairlineWidth,
    paddingVertical: spacing.xs,
  },
  areaBody: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  areaLabel: { flex: 1 },
  lanes: { flexDirection: 'row', flexWrap: 'wrap', gap: 16 },
  lane: {
    flexGrow: 1,
    flexBasis: 300,
    minWidth: 0,
    borderRadius: TILE_RADIUS,
    padding: spacing.md,
    gap: spacing.sm,
  },
  clear: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  clearItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: radius.pill,
  },
  laneHead: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm, padding: 4 },
  laneIcon: {
    width: 26,
    height: 26,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  item: { borderRadius: 14, padding: spacing.md, gap: 6 },
  badge: {
    alignSelf: 'flex-start',
    borderRadius: radius.pill,
    paddingHorizontal: 8,
    paddingVertical: 3,
  },
  buttons: { flexDirection: 'row', gap: spacing.sm, flexWrap: 'wrap' },
  progress: { height: 5, borderRadius: 3, overflow: 'hidden' },
  choices: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  chip: {
    minHeight: 40,
    justifyContent: 'center',
    borderRadius: 999,
    borderWidth: 1,
    paddingHorizontal: 14,
  },
  row: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  input: {
    borderWidth: 1,
    borderRadius: radius.md,
    paddingHorizontal: 14,
    paddingVertical: 11,
    fontFamily: fonts.regular,
    fontSize: 15,
    minWidth: 200,
  },
});
