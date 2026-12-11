import { Ionicons } from '@expo/vector-icons';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import type { Plan } from '@/api/types';
import { planPriceLabel } from '@/lib/format';
import { colors, radius, spacing } from '@/lib/theme';

import { PlanIcon } from './PlanIcon';

/** Card de plano do protótipo "Escolha o plano ideal". */
export function PlanCard({ plan, onPress, selected }: { plan: Plan; onPress: () => void; selected?: boolean }) {
  const borderColor = selected || plan.is_highlighted ? colors.primary : plan.contact_only ? colors.purple : colors.border;
  return (
    <Pressable
      accessibilityRole="button"
      accessibilityLabel={`Plano ${plan.name}. ${plan.description}`}
      onPress={onPress}
      style={({ pressed }) => [
        s.card,
        { borderColor, borderWidth: plan.is_highlighted || selected ? 2 : 1.5 },
        pressed && { opacity: 0.85 },
      ]}
    >
      {plan.is_highlighted && (
        <View style={s.ribbon}>
          <Text style={s.ribbonText}>Mais escolhido</Text>
        </View>
      )}
      <View style={s.top}>
        <PlanIcon name={plan.icon} />
        <View style={s.separator} />
        <View style={{ flex: 1, gap: 2 }}>
          <Text style={s.name}>{plan.name}</Text>
          <Text style={s.description}>{plan.description}</Text>
          <Text style={s.price}>
            {planPriceLabel(plan)}
            {plan.trial_days > 0 ? `  ·  ${plan.trial_days} dias grátis` : ''}
          </Text>
        </View>
        <Ionicons name="chevron-forward" size={24} color={colors.text} />
      </View>
      <View style={s.features}>
        {plan.features.map((feature) => (
          <View key={feature} style={s.feature}>
            <Ionicons name="checkmark-circle-outline" size={16} color={colors.primary} />
            <Text style={s.featureText}>{feature}</Text>
          </View>
        ))}
      </View>
    </Pressable>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.lg, gap: spacing.md },
  ribbon: {
    position: 'absolute',
    top: -12,
    right: spacing.lg,
    backgroundColor: colors.primary,
    borderRadius: radius.pill,
    paddingHorizontal: spacing.md,
    paddingVertical: 3,
    zIndex: 1,
  },
  ribbonText: { color: '#1A0D00', fontWeight: '700', fontSize: 12 },
  top: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  separator: { width: 1, alignSelf: 'stretch', backgroundColor: colors.border },
  name: { color: colors.text, fontSize: 22, fontWeight: '800' },
  description: { color: colors.textMuted, fontSize: 14, lineHeight: 19 },
  price: { color: colors.primary, fontSize: 13, fontWeight: '700', marginTop: 2 },
  features: { flexDirection: 'row', flexWrap: 'wrap', columnGap: spacing.lg, rowGap: spacing.xs },
  feature: { flexDirection: 'row', alignItems: 'center', gap: 5 },
  featureText: { color: colors.text, fontSize: 13 },
});
