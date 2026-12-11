import { MaterialCommunityIcons } from '@expo/vector-icons';
import { View } from 'react-native';

import { colors, radius } from '@/lib/theme';

import type { MciName } from './ui';

/** O backend guarda nomes de ícone (estilo Lucide). Aqui viram ícones Material Community. */
const ICONS: Record<string, MciName> = {
  sprout: 'sprout-outline',
  tractor: 'tractor-variant',
  crown: 'crown-outline',
  handshake: 'handshake-outline',
  trees: 'pine-tree',
  'shield-check': 'shield-check-outline',
  flame: 'fire',
  building: 'office-building-outline',
};

export const PLAN_ICON_CHOICES = Object.keys(ICONS);

export function PlanIcon({ name, size = 56, color = colors.primary }: { name: string | null; size?: number; color?: string }) {
  const icon = (name && ICONS[name]) || 'star-four-points-outline';
  return (
    <View
      style={{
        width: size,
        height: size,
        borderRadius: radius.md,
        backgroundColor: colors.surfaceAlt,
        alignItems: 'center',
        justifyContent: 'center',
      }}
    >
      <MaterialCommunityIcons name={icon} size={size * 0.55} color={color} />
    </View>
  );
}
