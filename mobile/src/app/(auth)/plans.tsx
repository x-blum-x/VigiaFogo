import { router } from 'expo-router';
import * as Linking from 'expo-linking';
import { StyleSheet, Text, View } from 'react-native';

import { plansApi } from '@/api/endpoints';
import type { Plan } from '@/api/types';
import { PlanCard } from '@/components/PlanCard';
import { Button, ErrorText, Header, Loading, Logo, Screen } from '@/components/ui';
import { SALES_CONTACT_URL } from '@/lib/config';
import { colors, spacing } from '@/lib/theme';
import { useFocusData } from '@/lib/useAsync';

/**
 * Etapa obrigatória antes do cadastro: o produtor escolhe o plano.
 * Planos consultivos (contact_only, ex.: Envolve) levam ao especialista em vez do cadastro.
 */
export default function Plans() {
  const { data: plans, error, loading, reload } = useFocusData(plansApi.list);

  function choose(plan: Plan) {
    if (plan.contact_only) {
      void Linking.openURL(SALES_CONTACT_URL);
      return;
    }
    router.push({ pathname: '/register', params: { plan: plan.code } });
  }

  return (
    <Screen>
      <Header title="" />
      <Logo />
      <View style={{ gap: spacing.sm }}>
        <Text style={s.title}>Escolha o plano ideal para a sua propriedade</Text>
        <Text style={s.subtitle}>
          Soluções em monitoramento e detecção de incêndios, com IA e suporte especializado.
        </Text>
      </View>

      {loading && !plans && <Loading />}
      <ErrorText message={error} />
      {error && <Button title="Tentar novamente" variant="outline" onPress={reload} />}

      <View style={{ gap: spacing.lg, marginTop: spacing.sm }}>
        {plans?.map((plan) => <PlanCard key={plan.id} plan={plan} onPress={() => choose(plan)} />)}
      </View>

      {plans?.some((p) => p.limits.max_cameras === null && !p.contact_only) && (
        <Text style={s.footnote}>* Sujeito à política de uso justo e à capacidade de processamento contratada.</Text>
      )}

      <Button title="Falar com um especialista" icon="chatbubbles-outline" onPress={() => void Linking.openURL(SALES_CONTACT_URL)} />
    </Screen>
  );
}

const s = StyleSheet.create({
  title: { color: colors.text, fontSize: 28, fontWeight: '800', textAlign: 'center', lineHeight: 34 },
  subtitle: { color: colors.textMuted, fontSize: 16, textAlign: 'center', lineHeight: 22 },
  footnote: { color: colors.textFaint, fontSize: 12 },
});
