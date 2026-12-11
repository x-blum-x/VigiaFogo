import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { router, type Href } from 'expo-router';
import { useMemo } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { camerasApi } from '@/api/endpoints';
import { useAuth } from '@/auth/AuthContext';
import { FarmPicker } from '@/components/FarmPicker';
import { Button, Card, EmptyState, ErrorText, Loading, Screen, type IconName } from '@/components/ui';
import { useFarm } from '@/lib/FarmContext';
import { firstName } from '@/lib/format';
import { colors, radius, spacing } from '@/lib/theme';
import { useFocusData } from '@/lib/useAsync';
import { demoAlerts } from '@/mocks/alerts';

const SHORTCUTS: { label: string; icon: IconName; href: Href }[] = [
  { label: 'Câmeras', icon: 'videocam-outline', href: '/cameras' },
  { label: 'Mapa', icon: 'map-outline', href: '/map' },
  { label: 'Alertas', icon: 'warning-outline', href: '/alerts' },
  { label: 'Relatórios', icon: 'document-text-outline', href: '/reports' },
  { label: 'Histórico', icon: 'time-outline', href: '/alerts' },
  { label: 'Configurações', icon: 'settings-outline', href: '/more' },
];

export default function Home() {
  const { user } = useAuth();
  const { farm, farms, loading, error } = useFarm();
  const { data: cameras } = useFocusData(() => (farm ? camerasApi.list(farm.id) : Promise.resolve([])), [farm?.id]);

  const activeCameras = cameras?.filter((c) => c.status === 'active').length ?? 0;
  const activeAlert = useMemo(() => demoAlerts(cameras ?? []).find((a) => a.status === 'active'), [cameras]);

  return (
    <Screen>
      <View style={s.top}>
        <Text style={s.hello}>Olá, {firstName(user?.name)}! 👋</Text>
        <Pressable onPress={() => router.push('/alerts')} accessibilityLabel="Alertas" hitSlop={10}>
          <Ionicons name="notifications-outline" size={26} color={colors.text} />
          {activeAlert && <View style={s.dot} />}
        </Pressable>
      </View>

      {user?.is_admin && (
        <Pressable style={s.admin} onPress={() => router.push('/admin/plans')}>
          <Ionicons name="shield-checkmark" size={22} color={colors.purple} />
          <View style={{ flex: 1 }}>
            <Text style={s.adminTitle}>Administração da plataforma</Text>
            <Text style={s.adminSub}>Gerenciar planos e preços</Text>
          </View>
          <Ionicons name="chevron-forward" size={20} color={colors.textMuted} />
        </Pressable>
      )}

      {loading && farms.length === 0 ? (
        <Loading />
      ) : error ? (
        <ErrorText message={error} />
      ) : !farm ? (
        <Card>
          <EmptyState
            icon="leaf-outline"
            title="Cadastre sua primeira fazenda"
            text="Informe o nome e a localização da propriedade para começar a adicionar câmeras."
            action={<Button title="Cadastrar fazenda" icon="add" onPress={() => router.push('/farm/new')} style={{ alignSelf: 'stretch' }} />}
          />
        </Card>
      ) : (
        <>
          <FarmPicker />

          <View style={s.stats}>
            <View style={[s.stat, { backgroundColor: 'rgba(52,199,89,0.12)' }]}>
              <View style={[s.statIcon, { borderColor: colors.success }]}>
                <Ionicons name="videocam-outline" size={20} color={colors.success} />
              </View>
              <View>
                <Text style={[s.statValue, { color: colors.success }]}>{activeCameras}</Text>
                <Text style={s.statLabel}>Câmeras ativas</Text>
              </View>
            </View>
            <View style={[s.stat, { backgroundColor: 'rgba(255,59,48,0.12)' }]}>
              <View style={[s.statIcon, { backgroundColor: colors.dangerSoft, borderColor: colors.danger }]}>
                <Ionicons name="flame" size={20} color={colors.primary} />
              </View>
              <View>
                <Text style={s.statValue}>{activeAlert ? 1 : 0}</Text>
                <Text style={s.statLabel}>Alerta ativo*</Text>
              </View>
            </View>
          </View>

          {activeAlert && (
            <Pressable onPress={() => router.push('/alerts')}>
              <LinearGradient colors={['#4A4038', '#2A1A12', '#1A0A04']} style={s.hero}>
                <View style={s.heroIcon}>
                  <Ionicons name="flame" size={30} color={colors.primary} />
                </View>
                <View style={{ flex: 1 }}>
                  <Text style={s.heroTitle}>Foco de incêndio detectado</Text>
                  <Text style={s.heroSub}>{activeAlert.cameraLabel} · demonstração*</Text>
                </View>
                <Ionicons name="chevron-forward" size={22} color={colors.text} />
              </LinearGradient>
            </Pressable>
          )}

          <View style={s.grid}>
            {SHORTCUTS.map((item) => (
              <Pressable key={item.label} style={({ pressed }) => [s.tile, pressed && { opacity: 0.75 }]} onPress={() => router.push(item.href)}>
                <Ionicons name={item.icon} size={28} color={colors.primary} />
                <Text style={s.tileLabel}>{item.label}</Text>
              </Pressable>
            ))}
          </View>

          <Text style={s.footnote}>* Alertas são dados de demonstração até a detecção por IA entrar no backend.</Text>
        </>
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  top: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between' },
  hello: { color: colors.text, fontSize: 24, fontWeight: '800' },
  dot: { position: 'absolute', top: 0, right: 0, width: 9, height: 9, borderRadius: 5, backgroundColor: colors.danger },
  admin: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.md,
    borderColor: colors.purple,
    borderWidth: 1,
    borderRadius: radius.lg,
    padding: spacing.md,
    backgroundColor: 'rgba(142,91,208,0.12)',
  },
  adminTitle: { color: colors.text, fontWeight: '700', fontSize: 15 },
  adminSub: { color: colors.textMuted, fontSize: 13 },
  stats: { flexDirection: 'row', gap: spacing.md },
  stat: { flex: 1, flexDirection: 'row', alignItems: 'center', gap: spacing.md, borderRadius: radius.lg, padding: spacing.md },
  statIcon: { width: 40, height: 40, borderRadius: 20, borderWidth: 1.5, alignItems: 'center', justifyContent: 'center' },
  statValue: { color: colors.text, fontSize: 22, fontWeight: '800' },
  statLabel: { color: colors.text, fontSize: 12 },
  hero: { borderRadius: radius.lg, padding: spacing.lg, minHeight: 104, flexDirection: 'row', alignItems: 'flex-end', gap: spacing.md },
  heroIcon: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.dangerSoft, alignItems: 'center', justifyContent: 'center' },
  heroTitle: { color: colors.text, fontSize: 19, fontWeight: '800' },
  heroSub: { color: colors.textMuted, fontSize: 12, marginTop: 2 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.md },
  tile: {
    width: '31%',
    flexGrow: 1,
    aspectRatio: 1.15,
    backgroundColor: colors.surface,
    borderRadius: radius.lg,
    alignItems: 'center',
    justifyContent: 'center',
    gap: spacing.sm,
  },
  tileLabel: { color: colors.text, fontSize: 13, fontWeight: '600' },
  footnote: { color: colors.textFaint, fontSize: 11 },
});
