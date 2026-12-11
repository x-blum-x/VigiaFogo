import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { plansApi } from '@/api/endpoints';
import { useAuth } from '@/auth/AuthContext';
import { PlanIcon } from '@/components/PlanIcon';
import { Button, ErrorText, Header, Loading, Screen, TextField } from '@/components/ui';
import { limitsSummary, planPriceLabel } from '@/lib/format';
import { colors, radius, spacing } from '@/lib/theme';
import { useFocusData } from '@/lib/useAsync';

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Cadastro. Só é acessível depois de escolher um plano (?plan=<code>). */
export default function Register() {
  const { plan: planCode } = useLocalSearchParams<{ plan?: string }>();
  const { signUp } = useAuth();
  const { data: plans, loading: loadingPlans } = useFocusData(plansApi.list);
  const plan = useMemo(() => plans?.find((p) => p.code === planCode && !p.contact_only), [plans, planCode]);

  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirm, setConfirm] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  if (!planCode) return <Redirect href="/plans" />;
  if (loadingPlans && !plans) return <Loading />;

  async function submit() {
    if (!plan) return;
    if (!name.trim()) return setError('Informe seu nome.');
    if (!EMAIL_RE.test(email.trim())) return setError('Informe um e-mail válido.');
    if (password.length < 8) return setError('A senha deve ter pelo menos 8 caracteres.');
    if (password !== confirm) return setError('As senhas não conferem.');
    setLoading(true);
    setError(null);
    try {
      await signUp({ name, email, password, planCode: plan.code });
      router.replace('/home');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Não foi possível criar a conta.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Screen contentStyle={{ paddingHorizontal: spacing.xl }}>
      <Header title="" />
      <Text style={s.title}>Criar conta</Text>

      {plan ? (
        <View style={s.plan}>
          <PlanIcon name={plan.icon} size={44} />
          <View style={{ flex: 1 }}>
            <Text style={s.planName}>Plano {plan.name}</Text>
            <Text style={s.planInfo}>
              {planPriceLabel(plan)}
              {plan.trial_days ? ` · ${plan.trial_days} dias grátis` : ''}
            </Text>
            <Text style={s.planLimits}>{limitsSummary(plan.limits)}</Text>
          </View>
          <Pressable onPress={() => router.back()} hitSlop={8}>
            <Text style={s.change}>Trocar</Text>
          </Pressable>
        </View>
      ) : (
        <>
          <ErrorText message="Este plano não está disponível. Escolha outro." />
          <Button title="Ver planos" variant="outline" onPress={() => router.replace('/plans')} />
        </>
      )}

      <TextField icon="person-outline" placeholder="Nome completo" autoCapitalize="words" value={name} onChangeText={setName} />
      <TextField icon="mail-outline" placeholder="E-mail" keyboardType="email-address" autoComplete="email" value={email} onChangeText={setEmail} />
      <TextField icon="lock-closed-outline" placeholder="Senha (mín. 8 caracteres)" secure autoComplete="new-password" value={password} onChangeText={setPassword} />
      <TextField icon="lock-closed-outline" placeholder="Confirmar senha" secure value={confirm} onChangeText={setConfirm} onSubmitEditing={submit} />

      <ErrorText message={error} />
      <Button title="Cadastrar" onPress={submit} loading={loading} disabled={!plan} />
    </Screen>
  );
}

const s = StyleSheet.create({
  title: { color: colors.text, fontSize: 26, fontWeight: '700', textAlign: 'center', marginBottom: spacing.sm },
  plan: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    backgroundColor: colors.primarySoft,
    borderColor: colors.primary,
    borderWidth: 1,
    borderRadius: radius.lg,
    padding: spacing.md,
  },
  planName: { color: colors.text, fontSize: 16, fontWeight: '700' },
  planInfo: { color: colors.primary, fontSize: 13, fontWeight: '700' },
  planLimits: { color: colors.textMuted, fontSize: 12, marginTop: 2 },
  change: { color: colors.primary, fontWeight: '700' },
});
