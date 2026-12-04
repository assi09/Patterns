import Svg, { Path } from 'react-native-svg';

import geometry from '../../assets/brand/geometry.json';
import { useColors } from '@/theme';

/** The approved wordmark as outlines: identical spacing on web and native, without a font load. */
export function BrandLogo({ height = 32, onPhoto = false }: { height?: number; onPhoto?: boolean }) {
  const colors = useColors();
  return (
    <Svg
      width={(height * geometry.width) / geometry.height}
      height={height}
      viewBox={`0 0 ${geometry.width} ${geometry.height}`}
      accessibilityRole="image"
      accessibilityLabel="Patterns"
    >
      <Path d={geometry.mark} fill={onPhoto ? '#FF7A4D' : colors.accent} fillRule="evenodd" />
      <Path d={geometry.letters} fill={onPhoto ? '#FFFFFF' : colors.text} fillRule="evenodd" />
    </Svg>
  );
}
