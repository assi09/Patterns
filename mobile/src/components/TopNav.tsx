// The tabs on a wide screen: the brand on the left, the main tabs as pills in the middle and the
// inbox and settings as round buttons on the right. Phones keep the bottom tab bar.
import { Ionicons } from '@expo/vector-icons';
import type { BottomTabBarProps } from 'expo-router/js-tabs';
import { Pressable, StyleSheet, View } from 'react-native';

import { Text } from '@/components/Text';
import { WIDE_CONTENT } from '@/lib/layout';
import { isHovered } from '@/lib/platform';
import { fonts, spacing, useColors } from '@/theme';

/** Tabs shown as round icon buttons at the right rather than as pills. */
const CORNER = new Set(['reminders', 'settings']);

export function TopNav({ state, descriptors, emitter, navigateToTab }: BottomTabBarProps) {
  const colors = useColors();
  // A tab with `href: null` stays in the navigator with `hidden` set (expo-router's TabsClient).
  const visible = state.routes
    .map((route, index) => ({ route, index, options: descriptors[route.key].options }))
    .filter(({ options }) => !(options as { hidden?: boolean }).hidden);
  const pills = visible.filter(({ route }) => !CORNER.has(route.name));
  const corner = pills.length ? visible.filter(({ route }) => CORNER.has(route.name)) : [];
  const main = pills.length ? pills : visible;

  // As the default tab bar does: tell the listeners, then switch unless one prevented it.
  const open = (key: string, focused: boolean) => {
    const event = emitter.emit({ type: 'tabPress', target: key, canPreventDefault: true });
    if (!focused && !event.defaultPrevented) navigateToTab(key);
  };

  return (
    <View
      style={[styles.bar, { backgroundColor: colors.background, borderBottomColor: colors.border }]}
    >
      <View style={styles.inner}>
        <View style={styles.brand}>
          <View style={[styles.mark, { backgroundColor: colors.accent }]}>
            <Ionicons name="pulse" size={16} color={colors.onAccent} />
          </View>
          <Text variant="headline">Patterns</Text>
        </View>
        <View
          accessibilityRole="tablist"
          style={[styles.pills, { backgroundColor: colors.surface, borderColor: colors.border }]}
        >
          {main.map(({ route, index, options }) => {
            const focused = state.index === index;
            const title = typeof options.title === 'string' ? options.title : route.name;
            const badge = options.tabBarBadge;
            return (
              <Pressable
                key={route.key}
                accessibilityRole="tab"
                accessibilityState={{ selected: focused }}
                aria-selected={focused}
                onPress={() => open(route.key, focused)}
                style={(s) => [
                  styles.pill,
                  focused && { backgroundColor: colors.text },
                  !focused && isHovered(s) && { backgroundColor: colors.track },
                ]}
              >
                <Text
                  variant="caption"
                  style={{
                    color: focused ? colors.background : colors.muted,
                    fontFamily: focused ? fonts.semibold : fonts.medium,
                    fontSize: 14,
                  }}
                >
                  {title}
                </Text>
                {badge !== undefined ? (
                  <View style={[styles.count, { backgroundColor: colors.accent }]}>
                    <Text style={[styles.countText, { color: colors.onAccent }]}>
                      {String(badge)}
                    </Text>
                  </View>
                ) : null}
              </Pressable>
            );
          })}
        </View>
        <View style={styles.corner}>
          {corner.map(({ route, index, options }) => {
            const focused = state.index === index;
            const title = typeof options.title === 'string' ? options.title : route.name;
            const badge = options.tabBarBadge;
            const icon = route.name === 'settings' ? 'settings-outline' : 'notifications-outline';
            return (
              <Pressable
                key={route.key}
                accessibilityRole="tab"
                accessibilityLabel={title}
                accessibilityState={{ selected: focused }}
                onPress={() => open(route.key, focused)}
                style={(s) => [
                  styles.round,
                  { borderColor: colors.border, backgroundColor: colors.surface },
                  focused && { backgroundColor: colors.text, borderColor: colors.text },
                  !focused && isHovered(s) && { backgroundColor: colors.track },
                ]}
              >
                <Ionicons name={icon} size={18} color={focused ? colors.background : colors.text} />
                {badge !== undefined ? (
                  <View
                    style={[
                      styles.dot,
                      { backgroundColor: colors.accent, borderColor: colors.background },
                    ]}
                  >
                    <Text style={[styles.countText, { color: colors.onAccent }]}>
                      {String(badge)}
                    </Text>
                  </View>
                ) : null}
              </Pressable>
            );
          })}
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  bar: { borderBottomWidth: StyleSheet.hairlineWidth },
  inner: {
    width: '100%',
    maxWidth: WIDE_CONTENT,
    alignSelf: 'center',
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.md,
  },
  brand: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: spacing.sm },
  mark: { width: 30, height: 30, borderRadius: 10, alignItems: 'center', justifyContent: 'center' },
  pills: {
    flexDirection: 'row',
    gap: 2,
    padding: 4,
    borderRadius: 999,
    borderWidth: StyleSheet.hairlineWidth,
  },
  pill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingHorizontal: 18,
    paddingVertical: 8,
    borderRadius: 999,
  },
  count: {
    minWidth: 18,
    height: 18,
    borderRadius: 9,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 5,
  },
  countText: { fontFamily: fonts.bold, fontSize: 10, lineHeight: 12 },
  corner: { flex: 1, flexDirection: 'row', justifyContent: 'flex-end', gap: spacing.sm },
  round: {
    width: 40,
    height: 40,
    borderRadius: 20,
    borderWidth: StyleSheet.hairlineWidth,
    alignItems: 'center',
    justifyContent: 'center',
  },
  dot: {
    position: 'absolute',
    top: -3,
    right: -3,
    minWidth: 18,
    height: 18,
    borderRadius: 9,
    borderWidth: 2,
    alignItems: 'center',
    justifyContent: 'center',
    paddingHorizontal: 4,
  },
});
