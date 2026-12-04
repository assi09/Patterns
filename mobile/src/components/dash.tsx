// The supervisor dashboard's building blocks: panels, stat tiles, chips, small charts, a toggle
// and a date stepper. One gap (GAP) and one corner radius everywhere, so cards line up and no row
// leaves an awkward hole. Colors come only from the theme (the landing page's palette).
import { Ionicons } from '@expo/vector-icons';
import { Fragment, type ReactNode, useContext, useState } from 'react';
import {
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  View,
  type StyleProp,
  type ViewStyle,
} from 'react-native';
import Svg, { Circle, Line, Path } from 'react-native-svg';

import { Text } from '@/components/Text';
import type { Cell, TrendPoint } from '@/lib/dashboard';
import { canHover, isHovered } from '@/lib/platform';
import { useWide } from '@/lib/layout';
import { FillContext, useRaised } from '@/lib/surface';
import { fonts, spacing, type as typeScale, useColors, useScheme, type Colors } from '@/theme';

export const GAP = 16;
export const PANEL_RADIUS = 22;

type Tone = 'plain' | 'dark' | 'soft' | 'sunken';

function toneColors(tone: Tone, colors: Colors) {
  switch (tone) {
    case 'dark':
      return { bg: colors.text, ink: colors.background, muted: `${colors.background}B3` };
    case 'soft':
      return { bg: colors.accentSoft, ink: colors.text, muted: colors.muted };
    case 'sunken':
      return { bg: colors.track, ink: colors.text, muted: colors.muted };
    default:
      return { bg: colors.surface, ink: colors.text, muted: colors.muted };
  }
}

/** A raised card: soft shadow in light mode, a hairline in dark. Fills its row's height. */
export function Panel({
  children,
  tone = 'plain',
  style,
  padded = true,
}: {
  children: ReactNode;
  tone?: Tone;
  style?: StyleProp<ViewStyle>;
  padded?: boolean;
}) {
  const colors = useColors();
  const raised = useRaised();
  const fill = useContext(FillContext);
  const { bg } = toneColors(tone, colors);
  return (
    <View
      style={[
        styles.panel,
        padded && styles.padded,
        { backgroundColor: bg },
        tone === 'plain' ? raised : fill && { flexGrow: 1 },
        style,
      ]}
    >
      {children}
    </View>
  );
}

/** The same surface for a component that takes a style (a list Section, say). */
export function usePanelStyle(): StyleProp<ViewStyle> {
  const colors = useColors();
  const raised = useRaised();
  return [
    styles.panel,
    styles.padded,
    styles.asSection,
    { backgroundColor: colors.surface },
    raised,
  ];
}

/** A panel's top line: its title, a quiet note after it, and something on the right. */
export function PanelHead({
  title,
  note,
  right,
  dark = false,
}: {
  title: string;
  note?: string;
  right?: ReactNode;
  dark?: boolean;
}) {
  const colors = useColors();
  return (
    <View style={styles.head}>
      <View style={styles.headText}>
        <Text
          accessibilityRole="header"
          numberOfLines={1}
          style={[styles.headTitle, { color: dark ? colors.background : colors.text }]}
        >
          {title}
        </Text>
        {note ? (
          <Text
            variant="caption"
            numberOfLines={1}
            style={{ color: dark ? `${colors.background}99` : colors.faint, flexShrink: 1 }}
          >
            {note}
          </Text>
        ) : null}
      </View>
      {right}
    </View>
  );
}

/**
 * Panels side by side with equal heights on a wide screen (each child's `flex` from `weights`),
 * one under the other on a phone. Always the same gap.
 */
export function PanelRow({ children, weights }: { children: ReactNode[]; weights?: number[] }) {
  const wide = useWide();
  const items = children.filter(Boolean);
  if (!wide) return <View style={styles.stack}>{items}</View>;
  return (
    <FillContext.Provider value>
      <View style={styles.row}>
        {items.map((child, i) => (
          <View key={i} style={{ flex: weights?.[i] ?? 1, minWidth: 0 }}>
            {child}
          </View>
        ))}
      </View>
    </FillContext.Provider>
  );
}

/** A column of panels inside a PanelRow cell; the last one stretches to the row's height. */
export function PanelColumn({ children }: { children: ReactNode[] }) {
  const items = children.filter(Boolean);
  return (
    <View style={[styles.stack, { flexGrow: 1 }]}>
      {items.map((child, i) => (
        <FillContext.Provider key={i} value={i === items.length - 1}>
          <View style={i === items.length - 1 ? { flexGrow: 1 } : undefined}>{child}</View>
        </FillContext.Provider>
      ))}
    </View>
  );
}

/** Stat tiles: one row on a wide screen, a swipeable strip on a phone. */
export function TileStrip({ children }: { children: ReactNode[] }) {
  const wide = useWide();
  if (wide) {
    return (
      <View style={styles.row}>
        {children.map((child, i) => (
          <View key={i} style={{ flex: 1, minWidth: 0 }}>
            <FillContext.Provider value>{child}</FillContext.Provider>
          </View>
        ))}
      </View>
    );
  }
  return (
    <ScrollView
      horizontal
      showsHorizontalScrollIndicator={false}
      contentContainerStyle={styles.strip}
      snapToInterval={196 + GAP}
      decelerationRate="fast"
      style={styles.stripOuter}
    >
      {children.map((child, i) => (
        <View key={i} style={{ width: 196 }}>
          {child}
        </View>
      ))}
    </ScrollView>
  );
}

/**
 * Cells in even columns that fill the width: as many of at least `min` wide as fit, so a last row
 * never has one cell stretched across it.
 */
export function Grid({
  children,
  min = 200,
  gap = 12,
}: {
  children: ReactNode[];
  min?: number;
  gap?: number;
}) {
  const [width, setWidth] = useState(0);
  const columns = Math.max(1, Math.floor((width + gap) / (min + gap)));
  const cell = width ? (width - gap * (columns - 1)) / columns : undefined;
  return (
    <View
      onLayout={(e) => setWidth(e.nativeEvent.layout.width)}
      style={{ flexDirection: 'row', flexWrap: 'wrap', gap }}
    >
      {children.map((child, i) => (
        <View key={i} style={cell ? { width: cell } : { width: '100%' }}>
          {child}
        </View>
      ))}
    </View>
  );
}

/** A change written as a small pill: an arrow and the figure, or a word when there is none. */
export function DeltaChip({
  text,
  direction,
  emphasis = false,
  onDark = false,
}: {
  text: string;
  direction?: 'up' | 'down' | null;
  emphasis?: boolean; // a change the report counted: accent; otherwise neutral
  onDark?: boolean;
}) {
  const colors = useColors();
  const bg = emphasis ? colors.accentSoft : onDark ? `${colors.background}1F` : colors.track;
  const ink = emphasis ? colors.accent : onDark ? colors.background : colors.muted;
  const icon = direction === 'up' ? 'arrow-up' : direction === 'down' ? 'arrow-down' : null;
  return (
    <View style={[styles.chip, { backgroundColor: bg }]}>
      {icon ? <Ionicons name={icon} size={11} color={ink} /> : null}
      <Text style={[styles.chipText, { color: ink }]}>{text}</Text>
    </View>
  );
}

/** A stat tile: label, a big figure with its unit, a chip, a small trend and a footer link. */
export function StatTile({
  label,
  value,
  unit,
  chip,
  note,
  footer,
  trend,
  dark = false,
  onPress,
  accessibilityLabel,
}: {
  label: string;
  value: string;
  unit?: string;
  chip?: ReactNode;
  /** A quiet line under the chip, e.g. what the figure is compared with. */
  note?: string;
  footer?: string;
  trend?: TrendPoint[];
  dark?: boolean;
  onPress?: () => void;
  accessibilityLabel?: string;
}) {
  const colors = useColors();
  const tone = toneColors(dark ? 'dark' : 'plain', colors);
  const [hover, setHover] = useState(false);
  const [lineWidth, setLineWidth] = useState(0);
  const hasTrend = !!trend && trend.some((p) => p.value !== null);
  return (
    <Pressable
      onPress={onPress}
      disabled={!onPress}
      accessibilityRole={onPress ? 'button' : undefined}
      accessibilityLabel={accessibilityLabel}
      onHoverIn={() => setHover(true)}
      onHoverOut={() => setHover(false)}
      style={{ flex: 1 }}
    >
      <Panel tone={dark ? 'dark' : 'plain'} style={[styles.tile, hover && styles.lift]}>
        <Text style={[styles.tileLabel, { color: tone.muted }]} numberOfLines={1}>
          {label}
        </Text>
        <View style={styles.tileFigure}>
          <Text
            style={[styles.tileValue, { color: tone.ink }]}
            numberOfLines={1}
            adjustsFontSizeToFit
          >
            {value}
          </Text>
          {unit ? (
            <Text style={[styles.tileUnit, { color: tone.muted }]} numberOfLines={1}>
              {unit}
            </Text>
          ) : null}
        </View>
        <View style={styles.tileChip}>{chip}</View>
        {note ? (
          <Text variant="caption" style={{ color: tone.muted }} numberOfLines={1}>
            {note}
          </Text>
        ) : null}
        {/* The weeks before as a line the tile's width; the same height when there is none. */}
        <View style={styles.tileLine} onLayout={(e) => setLineWidth(e.nativeEvent.layout.width)}>
          {hasTrend && lineWidth > 0 ? (
            <Sparkline
              points={trend!}
              color={dark ? colors.background : colors.accent}
              width={lineWidth}
              height={36}
            />
          ) : null}
        </View>
        {footer ? (
          <View
            style={[
              styles.tileFoot,
              { borderTopColor: dark ? `${colors.background}26` : colors.border },
            ]}
          >
            <Text variant="caption" style={{ color: tone.muted, flexShrink: 1 }} numberOfLines={1}>
              {footer}
            </Text>
            {onPress ? <EvidenceLink color={tone.ink} /> : null}
          </View>
        ) : null}
      </Panel>
    </Pressable>
  );
}

/** "Evidence →": every figure opens the record it was computed from. */
export function EvidenceLink({ color, onPress }: { color?: string; onPress?: () => void }) {
  const colors = useColors();
  const ink = color ?? colors.text;
  const body = (
    <View style={styles.evidenceLink}>
      <Text variant="caption" style={{ color: ink, fontFamily: fonts.semibold }}>
        Evidence
      </Text>
      <Ionicons name="arrow-forward" size={12} color={ink} />
    </View>
  );
  if (!onPress) return body; // inside something that already opens it
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="link"
      accessibilityLabel="Open its evidence"
      hitSlop={8}
      style={(state) => [isHovered(state) && { opacity: 0.7 }]}
    >
      {body}
    </Pressable>
  );
}

/** A small line of a metric's weekly figures, with the latest point marked. Gaps stay gaps. */
export function Sparkline({
  points,
  color,
  width = 72,
  height = 32,
}: {
  points: TrendPoint[];
  color: string;
  width?: number;
  height?: number;
}) {
  const values = points.map((p) => p.value).filter((v): v is number => v !== null);
  if (values.length === 0) return null;
  const min = Math.min(0, ...values);
  const max = Math.max(0, ...values);
  const span = max - min || 1;
  const step = points.length > 1 ? (width - 6) / (points.length - 1) : 0;
  const y = (v: number) => 3 + (height - 6) * (1 - (v - min) / span);
  let d = '';
  let pen = false;
  points.forEach((p, i) => {
    if (p.value === null) {
      pen = false;
      return;
    }
    d += `${pen ? 'L' : 'M'}${(3 + i * step).toFixed(1)},${y(p.value).toFixed(1)} `;
    pen = true;
  });
  const last = [...points].reverse().find((p) => p.value !== null);
  const lastIndex = last ? points.lastIndexOf(last) : -1;
  return (
    <Svg width={width} height={height}>
      <Line
        x1={0}
        x2={width}
        y1={y(0)}
        y2={y(0)}
        stroke={color}
        strokeOpacity={0.25}
        strokeDasharray="2 3"
      />
      <Path d={d} stroke={color} strokeWidth={2} fill="none" strokeLinejoin="round" />
      {last ? <Circle cx={3 + lastIndex * step} cy={y(last.value!)} r={3} fill={color} /> : null}
    </Svg>
  );
}

/**
 * Weeks against each person's usual, as lollipops from a dashed "usual" line: up above it, down
 * below it. The chosen week is solid and labelled; a week without a figure is a hollow ring on the
 * line, so a gap reads as missing data, never as "no change".
 */
export function UsualChart({
  points,
  selected,
  labelOf,
  onSelect,
  height = 168,
}: {
  points: TrendPoint[];
  selected?: string;
  labelOf: (week: string) => string;
  onSelect?: (week: string) => void;
  height?: number;
}) {
  const colors = useColors();
  const [width, setWidth] = useState(0);
  const values = points.map((p) => p.value).filter((v): v is number => v !== null);
  const extent = Math.max(...values.map(Math.abs), 1e-9);
  const left = 44; // room for the "usual" label
  const top = 26;
  const bottom = 26;
  const half = (height - top - bottom) / 2;
  const zero = top + half;
  const slot = points.length ? (width - left) / points.length : 0;
  const x = (i: number) => left + slot * i + slot / 2;
  const y = (v: number) => zero - (v / extent) * (half - 6);
  const narrow = slot < 56; // too little room for every date and a value label
  return (
    <View onLayout={(e) => setWidth(e.nativeEvent.layout.width)} style={{ height }}>
      {width > 0 ? (
        <Svg width={width} height={height}>
          <Line
            x1={left - 6}
            x2={width}
            y1={zero}
            y2={zero}
            stroke={colors.faint}
            strokeWidth={1}
            strokeDasharray="4 4"
          />
          {points.map((p, i) => {
            const on = p.week === selected;
            if (p.value === null) {
              return (
                <Circle
                  key={p.week}
                  cx={x(i)}
                  cy={zero}
                  r={4}
                  fill={colors.surface}
                  stroke={colors.border}
                  strokeWidth={1.5}
                />
              );
            }
            const tip = y(p.value);
            return (
              <Fragment key={p.week}>
                <Line
                  x1={x(i)}
                  x2={x(i)}
                  y1={zero}
                  y2={tip}
                  stroke={on ? colors.accent : colors.faint}
                  strokeWidth={on ? 3 : 2}
                  strokeLinecap="round"
                />
                <Circle
                  cx={x(i)}
                  cy={tip}
                  r={on ? 7 : 5}
                  fill={on ? colors.accent : colors.surface}
                  stroke={on ? colors.surface : colors.faint}
                  strokeWidth={on ? 3 : 2}
                />
              </Fragment>
            );
          })}
        </Svg>
      ) : null}
      <View style={[styles.usualLabel, { top: zero - 9 }]} pointerEvents="none">
        <Text variant="caption" color="faint" style={{ fontSize: 11 }}>
          Usual
        </Text>
      </View>
      {/* Labels and touch targets as views, so they read and click like the rest of the app. */}
      <View style={[StyleSheet.absoluteFill, styles.barsOverlay, { left }]}>
        {points.map((p, i) => {
          const on = p.week === selected;
          const above = p.value !== null && p.value < 0; // a value label sits on the free side
          // Narrow: every other week from the newest, and the value only in the big figure.
          const named = on || !narrow || (points.length - 1 - i) % 2 === 0;
          const valued = on && !narrow;
          return (
            <Pressable
              key={p.week}
              onPress={onSelect ? () => onSelect(p.week) : undefined}
              disabled={!onSelect}
              accessibilityRole={onSelect ? 'button' : undefined}
              accessibilityLabel={`${labelOf(p.week)}: ${p.value === null ? 'no figure' : (p.text ?? String(p.value))}`}
              style={(state) => [styles.barSlot, isHovered(state) && !on && { opacity: 0.75 }]}
            >
              <Text
                variant="caption"
                style={[
                  styles.barValue,
                  { color: valued && above ? colors.accent : 'transparent' },
                ]}
              >
                {p.text ?? ''}
              </Text>
              <View style={{ flex: 1 }} />
              <Text
                variant="caption"
                style={[
                  styles.barValue,
                  { color: valued && !above && p.value !== null ? colors.accent : 'transparent' },
                ]}
              >
                {p.text ?? ''}
              </Text>
              <Text
                variant="caption"
                style={{
                  color: on ? colors.text : named ? colors.faint : 'transparent',
                  fontFamily: on ? fonts.semibold : fonts.medium,
                  fontSize: 11,
                  width: 72, // wider than a narrow slot: its neighbours' labels are blank there
                  flexShrink: 0,
                  textAlign: 'center',
                }}
              >
                {labelOf(p.week)}
              </Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

/** Which metrics changed in which weeks: a grid of small cells, newest week on the right. */
export function Heatmap({
  rows,
  columns,
  selected,
  onSelect,
  labelWidth = 132,
}: {
  labelWidth?: number;
  rows: { label: string; cells: Cell[] }[];
  columns: { key: string; label: string }[];
  selected?: string;
  onSelect?: (key: string) => void;
}) {
  const colors = useColors();
  const fill = (cell: Cell) =>
    cell === 'changed'
      ? { backgroundColor: colors.accent }
      : cell === 'steady'
        ? { backgroundColor: colors.track }
        : cell === 'short'
          ? { backgroundColor: 'transparent', borderWidth: 1, borderColor: colors.border }
          : {
              backgroundColor: 'transparent',
              borderWidth: 1,
              borderStyle: 'dashed' as const,
              borderColor: colors.border,
            };
  return (
    <View style={styles.heat}>
      <View style={styles.heatRow}>
        <View style={[styles.heatLabel, { width: labelWidth }]} />
        {columns.map((c) => (
          <Pressable
            key={c.key}
            onPress={onSelect ? () => onSelect(c.key) : undefined}
            disabled={!onSelect}
            style={styles.heatCol}
            accessibilityRole={onSelect ? 'button' : undefined}
            accessibilityLabel={`Week of ${c.label}`}
          >
            <Text
              variant="caption"
              numberOfLines={1}
              style={{
                color: c.key === selected ? colors.text : colors.faint,
                fontFamily: c.key === selected ? fonts.semibold : fonts.medium,
                fontSize: 11,
              }}
            >
              {c.label}
            </Text>
          </Pressable>
        ))}
      </View>
      {rows.map((row) => (
        <View key={row.label} style={[styles.heatRow, styles.heatData]}>
          <Text
            variant="caption"
            color="muted"
            numberOfLines={1}
            style={[styles.heatLabel, { width: labelWidth }]}
          >
            {row.label}
          </Text>
          {row.cells.map((cell, i) => (
            <View key={i} style={[styles.heatCol, styles.heatCellCol]}>
              <View
                style={[
                  styles.heatCell,
                  fill(cell),
                  columns[i]?.key === selected &&
                    cell !== 'changed' && { borderColor: colors.faint, borderWidth: 1 },
                ]}
              />
            </View>
          ))}
        </View>
      ))}
      <View style={styles.legend}>
        {(
          [
            ['changed', 'Changed for the team'],
            ['steady', 'Steady'],
            ['short', 'Too few people'],
            ['none', 'No report'],
          ] as [Cell, string][]
        )
          .filter(([cell]) => cell !== 'none' || rows.some((r) => r.cells.includes('none')))
          .map(([cell, label]) => (
            <View key={cell} style={styles.legendItem}>
              <View style={[styles.legendSwatch, fill(cell)]} />
              <Text variant="caption" color="muted">
                {label}
              </Text>
            </View>
          ))}
      </View>
    </View>
  );
}

/** A ring for "how many of the team had data", with the figure inside. */
export function CoverageRing({
  share,
  label,
  size = 116,
  onDark = false,
}: {
  share: number;
  label: string;
  size?: number;
  onDark?: boolean;
}) {
  const colors = useColors();
  const stroke = 10;
  const r = (size - stroke) / 2;
  const c = 2 * Math.PI * r;
  const track = onDark ? `${colors.background}26` : colors.track;
  return (
    <View style={{ width: size, height: size, alignItems: 'center', justifyContent: 'center' }}>
      <Svg width={size} height={size} style={StyleSheet.absoluteFill}>
        <Circle cx={size / 2} cy={size / 2} r={r} stroke={track} strokeWidth={stroke} fill="none" />
        <Circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          stroke={colors.accent}
          strokeWidth={stroke}
          fill="none"
          strokeLinecap="round"
          strokeDasharray={`${c * share} ${c}`}
          transform={`rotate(-90 ${size / 2} ${size / 2})`}
        />
      </Svg>
      <Text style={[styles.ringValue, { color: onDark ? colors.background : colors.text }]}>
        {label}
      </Text>
    </View>
  );
}

/** Two or three options in a pill, the chosen one raised: Weekly | Daily. */
export function Toggle<T extends string>({
  options,
  value,
  onChange,
  label,
}: {
  options: { key: T; text: string; icon?: keyof typeof Ionicons.glyphMap }[];
  value: T;
  onChange: (value: T) => void;
  label: string;
}) {
  const colors = useColors();
  const scheme = useScheme();
  return (
    <View
      accessibilityRole="tablist"
      accessibilityLabel={label}
      style={[styles.toggle, { backgroundColor: colors.track }]}
    >
      {options.map((option) => {
        const on = option.key === value;
        return (
          <Pressable
            key={option.key}
            accessibilityRole="tab"
            accessibilityState={{ selected: on }}
            aria-selected={on}
            onPress={() => !on && onChange(option.key)}
            style={(state) => [
              styles.toggleOption,
              on && [
                { backgroundColor: colors.surface },
                scheme === 'light' ? styles.toggleShadow : null,
              ],
              !on && isHovered(state) && { opacity: 0.7 },
            ]}
          >
            {option.icon ? (
              <Ionicons name={option.icon} size={14} color={on ? colors.text : colors.muted} />
            ) : null}
            <Text
              variant="caption"
              style={{
                color: on ? colors.text : colors.muted,
                fontFamily: on ? fonts.semibold : fonts.medium,
              }}
            >
              {option.text}
            </Text>
          </Pressable>
        );
      })}
    </View>
  );
}

/** ‹ label › for weeks or days; an end with nothing beyond it is dimmed, never hidden. */
export function Stepper({
  label,
  detail,
  onBack,
  onForward,
  backLabel,
  forwardLabel,
  jump,
}: {
  label: string;
  detail?: string;
  onBack?: () => void;
  onForward?: () => void;
  backLabel: string;
  forwardLabel: string;
  jump?: { text: string; onPress: () => void }; // e.g. "Latest" or "Today"
}) {
  const colors = useColors();
  const arrow = (icon: 'chevron-back' | 'chevron-forward', onPress?: () => void, a11y?: string) => (
    <Pressable
      onPress={onPress}
      disabled={!onPress}
      accessibilityRole="button"
      accessibilityLabel={a11y}
      accessibilityState={{ disabled: !onPress }}
      hitSlop={6}
      style={(state) => [
        styles.stepArrow,
        { opacity: onPress ? 1 : 0.3 },
        onPress && isHovered(state) && { backgroundColor: colors.track },
      ]}
    >
      <Ionicons name={icon} size={16} color={colors.text} />
    </Pressable>
  );
  return (
    <View style={styles.stepperWrap}>
      <View
        style={[styles.stepper, { backgroundColor: colors.surface, borderColor: colors.border }]}
      >
        {arrow('chevron-back', onBack, backLabel)}
        <View style={styles.stepMid}>
          <Ionicons name="calendar-clear-outline" size={14} color={colors.muted} />
          <Text variant="bodyStrong" numberOfLines={1} style={styles.stepLabel}>
            {label}
          </Text>
          {detail ? (
            <Text variant="caption" color="faint" numberOfLines={1}>
              {detail}
            </Text>
          ) : null}
        </View>
        {arrow('chevron-forward', onForward, forwardLabel)}
      </View>
      {jump ? (
        <Pressable
          onPress={jump.onPress}
          accessibilityRole="button"
          style={(state) => [
            styles.jump,
            { borderColor: colors.border },
            isHovered(state) && { backgroundColor: colors.track },
          ]}
        >
          <Text variant="caption" style={{ fontFamily: fonts.semibold }}>
            {jump.text}
          </Text>
        </Pressable>
      ) : null}
    </View>
  );
}

/** A page's title row: big title on the left, controls on the right (under it on a phone). */
export function PageHead({
  title,
  kicker,
  children,
}: {
  title: string;
  kicker?: ReactNode;
  children?: ReactNode;
}) {
  const wide = useWide();
  return (
    <View style={[styles.pageHead, wide && styles.pageHeadWide]}>
      <View style={{ gap: 2, flexShrink: 1 }}>
        {kicker}
        <Text variant="display" accessibilityRole="header">
          {title}
        </Text>
      </View>
      {children ? (
        <View style={[styles.pageControls, wide && styles.pageControlsWide]}>{children}</View>
      ) : null}
    </View>
  );
}

/** A quiet line inside a panel when there is nothing to show yet. */
export function Empty({
  icon,
  children,
}: {
  icon: keyof typeof Ionicons.glyphMap;
  children: ReactNode;
}) {
  const colors = useColors();
  return (
    <View style={styles.empty}>
      <View style={[styles.emptyIcon, { backgroundColor: colors.track }]}>
        <Ionicons name={icon} size={16} color={colors.muted} />
      </View>
      <Text color="muted" style={{ flex: 1 }}>
        {children}
      </Text>
    </View>
  );
}

export const hoverable = canHover();

const styles = StyleSheet.create({
  panel: { borderRadius: PANEL_RADIUS, minWidth: 0 },
  padded: { padding: 20, gap: spacing.md },
  asSection: { marginTop: 0, gap: spacing.sm },
  lift: Platform.select({
    web: { boxShadow: '0 2px 4px rgba(31,25,21,0.06), 0 12px 32px rgba(31,25,21,0.10)' },
    default: {},
  }) as ViewStyle,
  head: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, minHeight: 28 },
  headText: { flex: 1, flexDirection: 'row', alignItems: 'baseline', gap: spacing.sm, minWidth: 0 },
  headTitle: {
    fontFamily: fonts.semibold,
    fontSize: 16,
    lineHeight: 22,
    letterSpacing: -0.2,
    flexShrink: 0,
  },
  row: { flexDirection: 'row', gap: GAP, alignItems: 'stretch' },
  stack: { gap: GAP },
  strip: { gap: GAP, paddingHorizontal: 20, paddingVertical: 4 },
  stripOuter: { marginHorizontal: -20 },
  chip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 3,
    alignSelf: 'flex-start',
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 999,
  },
  chipText: {
    fontFamily: fonts.semibold,
    fontSize: 12,
    lineHeight: 16,
    fontVariant: ['tabular-nums'],
  },
  tile: { gap: 10, padding: 18 },
  tileLabel: { fontFamily: fonts.medium, fontSize: 13, lineHeight: 17 },
  tileLine: { height: 36 },
  tileFigure: { flexDirection: 'row', alignItems: 'baseline', gap: 5, minWidth: 0 },
  tileValue: { ...typeScale.number, fontSize: 30, lineHeight: 34 },
  tileUnit: { fontFamily: fonts.medium, fontSize: 14 },
  tileChip: { minHeight: 22 },
  tileFoot: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    borderTopWidth: StyleSheet.hairlineWidth,
    paddingTop: 10,
    marginTop: 'auto',
  },
  barsOverlay: { flexDirection: 'row' },
  barSlot: { flex: 1, alignItems: 'center', paddingBottom: 2 },
  evidenceLink: { flexDirection: 'row', alignItems: 'center', gap: 3, flexShrink: 0 },
  usualLabel: { position: 'absolute', left: 0 },
  barValue: { fontFamily: fonts.semibold, fontSize: 12, height: 18 },
  heat: { gap: 6, flexGrow: 1 },
  heatData: { flexGrow: 1, alignItems: 'stretch', minHeight: 22, maxHeight: 40 },
  heatCellCol: { alignItems: 'stretch', justifyContent: 'center' },
  heatRow: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  heatLabel: { width: 132, alignSelf: 'center' },
  heatCol: { flex: 1, alignItems: 'center', minWidth: 0 },
  heatCell: { flexGrow: 1, minHeight: 20, borderRadius: 7 },
  legend: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: spacing.lg,
    paddingTop: spacing.sm,
    marginTop: 'auto',
  },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  legendSwatch: { width: 14, height: 14, borderRadius: 4 },
  ringValue: {
    fontFamily: fonts.bold,
    fontSize: 22,
    letterSpacing: -0.4,
    fontVariant: ['tabular-nums'],
  },
  toggle: { flexDirection: 'row', borderRadius: 999, padding: 3, alignSelf: 'flex-start' },
  toggleOption: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 14,
    paddingVertical: 7,
    borderRadius: 999,
  },
  toggleShadow: Platform.select({
    web: { boxShadow: '0 1px 3px rgba(31,25,21,0.12)' },
    default: {
      shadowColor: '#1F1915',
      shadowOpacity: 0.1,
      shadowRadius: 3,
      shadowOffset: { width: 0, height: 1 },
      elevation: 1,
    },
  }) as ViewStyle,
  stepperWrap: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  stepper: {
    flexDirection: 'row',
    alignItems: 'center',
    borderRadius: 999,
    borderWidth: StyleSheet.hairlineWidth,
    padding: 3,
  },
  stepArrow: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
  },
  stepMid: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 8 },
  stepLabel: { fontVariant: ['tabular-nums'] },
  jump: {
    paddingHorizontal: 12,
    paddingVertical: 8,
    borderRadius: 999,
    borderWidth: StyleSheet.hairlineWidth,
  },
  pageHead: { gap: spacing.md },
  pageHeadWide: { flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'space-between' },
  pageControls: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: spacing.sm },
  pageControlsWide: { justifyContent: 'flex-end' },
  empty: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    paddingVertical: spacing.xs,
  },
  emptyIcon: {
    width: 32,
    height: 32,
    borderRadius: 16,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
