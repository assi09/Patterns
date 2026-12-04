// How a card lifts off the cream background: a soft shadow in light mode, a hairline in dark
// mode (where shadows do not show). One definition, so every card on a page reads the same.
import { createContext, useContext } from 'react';
import { Platform, StyleSheet, type ViewStyle } from 'react-native';

import { useColors, useScheme } from '@/theme';

const LIGHT: ViewStyle = Platform.select({
  web: { boxShadow: '0 1px 2px rgba(31,25,21,0.05), 0 6px 24px rgba(31,25,21,0.06)' },
  default: {
    shadowColor: '#1F1915',
    shadowOpacity: 0.06,
    shadowRadius: 16,
    shadowOffset: { width: 0, height: 4 },
    elevation: 2,
  },
}) as ViewStyle;

/** True inside a dashboard row: a card there grows to the row's height, so rows stay even. */
export const FillContext = createContext(false);

export function useRaised(): ViewStyle {
  const scheme = useScheme();
  const colors = useColors();
  const fill: ViewStyle = useContext(FillContext) ? { flexGrow: 1 } : {};
  return scheme === 'light'
    ? { ...LIGHT, borderWidth: 0, ...fill }
    : { borderWidth: StyleSheet.hairlineWidth, borderColor: colors.border, ...fill };
}
