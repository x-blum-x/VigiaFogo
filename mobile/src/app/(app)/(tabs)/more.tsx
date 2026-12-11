import { router } from 'expo-router';
import { Alert, Platform, StyleSheet, Text, View } from 'react-native';

import { authApi } from '@/api/endpoints';
import { useAuth } from '@/auth/AuthContext';
import { PlanIcon } from '@/components/PlanIcon';
import { Badge, Button, Card, Header, ListRow, Screen } from '@/components/ui';
import { useFarm } from '@/lib/FarmContext';
import { planPriceLabel } from '@/lib/format';
import { colors, spacing } from '@/lib/theme';
import { useFocusData } from '@/lib/useAsync';

function soon(feature: string) {
  const msg = `${feature} chega numa próxima versão.`;
  if (Platform.OS === 'web') window.alert(msg);
  else Alert.alert('Em breve', msg);
}

function UsageLine({ label, used, limit }: { label: string; used: number; limit: number | null }) {
  const pct = limit ? Math.min(used / limit, 1) : 0.08;
  return (
    <View style={{ gap: 4 }}>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between' }}>
        <Text style={s.usageLabel}>{label}</Text>
        <Text style={s.usageValue}>
          {used} / {limit ?? '∞'}
        </Text>
      </View>
      <View style={s.track}>
        <View style={[s.bar, { width: `${pct * 100}%`, backgroundColor: limit && used >= limit ? colors.danger : colors.primary }]} />
      </View>
    </View>
  );
}

export default function More() {
  const { user, signOut } = useAuth();
  const { farm } = useFarm();
  const { data } = useFocusData(async () => {
    const [subscription, usage] = await Promise.all([authApi.subscription(), authApi.usage()]);
    return { subscription, usage };
  });
  const isOwner = !farm || farm.access === 'owner';

  return (
    <Screen>
      <Header title="Configurações" back={false} />

      <Card>
        <Text style={s.name}>{user?.name}</Text>
        <Text style={s.email}>{user?.email}</Text>
        {user?.is_admin && <Badge label="Administrador da plataforma" tone="primary" />}
      </Card>

      {data && (
        <Card>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: spacing.md }}>
            <PlanIcon name={data.subscription.plan.icon} size={44} />
            <View style={{ flex: 1 }}>
              <Text style={s.name}>Plano {data.subscription.plan.name}</Text>
              <Text style={s.email}>
                {planPriceLabel({ ...data.subscription.plan, price_cents: data.subscription.price_cents })}
                {data.subscription.status === 'trialing' && data.subscription.trial_ends_at
                  ? ` · teste até ${new Date(data.subscription.trial_ends_at).toLocaleDateString('pt-BR')}`
                  : ''}
              </Text>
            </View>
          </View>
          <UsageLine label="Fazendas" {...data.usage.farms} />
          <UsageLine label="Câmeras" {...data.usage.cameras} />
          <UsageLine label="Colaboradores" {...data.usage.collaborators} />
        </Card>
      )}

      <Card style={{ paddingVertical: spacing.xs }}>
        {farm && isOwner && <ListRow icon="business-outline" title="Dados da Fazenda" onPress={() => router.push({ pathname: '/farm/[id]', params: { id: farm.id } })} />}
        <ListRow icon="add-circle-outline" title="Nova fazenda" onPress={() => router.push('/farm/new')} />
        <ListRow icon="people-outline" title="Usuários e Permissões" onPress={() => router.push('/collaborators')} />
        <ListRow icon="mail-open-outline" title="Aceitar convite" subtitle="Entrar como colaborador em outra fazenda" onPress={() => router.push('/accept-invite')} />
        <ListRow icon="notifications-outline" title="Notificações" onPress={() => soon('Configurar notificações')} />
        <ListRow icon="link-outline" title="Integrações" subtitle="WhatsApp, SMS" onPress={() => soon('Integrações')} />
        <ListRow icon="moon-outline" title="Aparência" subtitle="Tema escuro" onPress={() => soon('Tema claro')} />
        <ListRow icon="help-circle-outline" title="Ajuda e Suporte" onPress={() => soon('A central de ajuda')} />
        {user?.is_admin && <ListRow icon="shield-checkmark-outline" title="Administração: Planos" onPress={() => router.push('/admin/plans')} />}
      </Card>

      <Button title="Sair" variant="danger" icon="log-out-outline" onPress={() => void signOut().then(() => router.replace('/login'))} />
    </Screen>
  );
}

const s = StyleSheet.create({
  name: { color: colors.text, fontSize: 17, fontWeight: '700' },
  email: { color: colors.textMuted, fontSize: 14 },
  usageLabel: { color: colors.textMuted, fontSize: 13 },
  usageValue: { color: colors.text, fontSize: 13, fontWeight: '700' },
  track: { height: 6, borderRadius: 3, backgroundColor: colors.surfaceAlt, overflow: 'hidden' },
  bar: { height: 6, borderRadius: 3 },
});
