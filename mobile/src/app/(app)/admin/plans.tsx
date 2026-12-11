import { Ionicons } from '@expo/vector-icons';
import { Redirect, router } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { adminPlansApi } from '@/api/endpoints';
import { useAuth } from '@/auth/AuthContext';
import { PlanIcon } from '@/components/PlanIcon';
import { Badge, Button, ErrorText, Header, Loading, Screen } from '@/components/ui';
import { limitsSummary, planPriceLabel } from '@/lib/format';
import { colors, radius, spacing } from '@/lib/theme';
import { useFocusData } from '@/lib/useAsync';

/** Administração: todos os planos, inclusive privados e arquivados. */
export default function AdminPlans() {
  const { user } = useAuth();
  const { data: plans, error, loading } = useFocusData(adminPlansApi.list);
  if (!user?.is_admin) return <Redirect href="/home" />;

  return (
    <Screen>
      <Header title="Planos" />
      <Text style={s.muted}>Edições valem na hora para a vitrine. O preço de quem já assina não muda.</Text>
      <Button title="Novo plano" icon="add" onPress={() => router.push({ pathname: '/admin/plan/[id]', params: { id: 'new' } })} />
      <ErrorText message={error} />
      {loading && !plans ? (
        <Loading />
      ) : (
        plans?.map((plan) => (
          <Pressable
            key={plan.id}
            onPress={() => router.push({ pathname: '/admin/plan/[id]', params: { id: plan.id } })}
            style={({ pressed }) => [s.item, !plan.is_active && { opacity: 0.55 }, pressed && { opacity: 0.75 }]}
          >
            <PlanIcon name={plan.icon} size={48} />
            <View style={{ flex: 1, gap: 4 }}>
              <Text style={s.name}>
                {plan.name} <Text style={s.code}>({plan.code})</Text>
              </Text>
              <Text style={s.price}>{planPriceLabel(plan)}</Text>
              <Text style={s.muted}>{limitsSummary(plan.limits)}</Text>
              <View style={s.badges}>
                <Badge label={plan.is_active ? 'Ativo' : 'Arquivado'} tone={plan.is_active ? 'success' : 'muted'} />
                {!plan.is_public && <Badge label="Privado" />}
                {plan.is_highlighted && <Badge label="Destaque" tone="primary" />}
                {plan.contact_only && <Badge label="Sob consulta" tone="warning" />}
              </View>
            </View>
            <Ionicons name="chevron-forward" size={20} color={colors.textMuted} />
          </Pressable>
        ))
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  muted: { color: colors.textMuted, fontSize: 13 },
  item: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.md },
  name: { color: colors.text, fontSize: 17, fontWeight: '700' },
  code: { color: colors.textFaint, fontSize: 13, fontWeight: '400' },
  price: { color: colors.primary, fontWeight: '700' },
  badges: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
});
