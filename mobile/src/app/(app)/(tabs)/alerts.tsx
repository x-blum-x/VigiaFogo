import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useMemo, useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { camerasApi } from '@/api/endpoints';
import { Badge, DemoBanner, EmptyState, Header, Screen } from '@/components/ui';
import { useFarm } from '@/lib/FarmContext';
import { relativeTime } from '@/lib/format';
import { colors, radius, spacing } from '@/lib/theme';
import { useFocusData } from '@/lib/useAsync';
import { demoAlerts, type AlertStatus } from '@/mocks/alerts';

type Filter = 'all' | 'open' | 'resolved';
const FILTERS: { key: Filter; label: string }[] = [
  { key: 'all', label: 'Todos' },
  { key: 'open', label: 'Ativos' },
  { key: 'resolved', label: 'Resolvidos' },
];
const STATUS: Record<AlertStatus, { label: string; tone: 'danger' | 'warning' | 'muted' }> = {
  active: { label: 'Ativo', tone: 'danger' },
  analyzing: { label: 'Em análise', tone: 'warning' },
  resolved: { label: 'Resolvido', tone: 'muted' },
};

export default function Alerts() {
  const { farm } = useFarm();
  const [filter, setFilter] = useState<Filter>('open');
  const { data: cameras } = useFocusData(() => (farm ? camerasApi.list(farm.id) : Promise.resolve([])), [farm?.id]);
  const alerts = useMemo(() => demoAlerts(cameras ?? []), [cameras]);
  const visible = alerts.filter((a) =>
    filter === 'all' ? true : filter === 'resolved' ? a.status === 'resolved' : a.status !== 'resolved',
  );

  return (
    <Screen>
      <Header title="Alertas" back={false} />
      <DemoBanner text="Demonstração: a detecção por IA ainda não está no backend. Os alertas usam as câmeras reais da fazenda." />

      <View style={s.segment}>
        {FILTERS.map((f) => (
          <Pressable key={f.key} style={[s.segmentItem, filter === f.key && s.segmentActive]} onPress={() => setFilter(f.key)}>
            <Text style={[s.segmentText, filter === f.key && s.segmentTextActive]}>{f.label}</Text>
          </Pressable>
        ))}
      </View>

      {visible.length === 0 ? (
        <EmptyState icon="shield-checkmark-outline" title="Tudo tranquilo" text="Nenhum alerta nesta categoria." />
      ) : (
        <View style={{ gap: spacing.sm }}>
          {visible.map((alert) => (
            <Pressable
              key={alert.id}
              style={({ pressed }) => [s.item, pressed && { opacity: 0.8 }]}
              onPress={() => router.push({ pathname: '/camera/[id]', params: { id: alert.cameraId } })}
            >
              <View style={s.icon}>
                <Ionicons name={alert.kind === 'fire' ? 'flame' : 'cloud'} size={24} color={alert.kind === 'fire' ? colors.primary : colors.textMuted} />
              </View>
              <View style={{ flex: 1, gap: 2 }}>
                <Text style={s.title}>{alert.kind === 'fire' ? 'Foco de incêndio' : 'Fumaça detectada'}</Text>
                <Text style={s.sub}>{alert.cameraLabel}</Text>
              </View>
              <View style={{ alignItems: 'flex-end', gap: 6 }}>
                <Text style={s.time}>{relativeTime(alert.at)}</Text>
                <Badge label={STATUS[alert.status].label} tone={STATUS[alert.status].tone} />
              </View>
            </Pressable>
          ))}
        </View>
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  segment: { flexDirection: 'row', backgroundColor: colors.surface, borderRadius: radius.pill, padding: 4 },
  segmentItem: { flex: 1, paddingVertical: spacing.sm, borderRadius: radius.pill, alignItems: 'center' },
  segmentActive: { backgroundColor: colors.primary },
  segmentText: { color: colors.text, fontWeight: '600' },
  segmentTextActive: { color: '#1A0D00' },
  item: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.md },
  icon: { width: 44, height: 44, borderRadius: 22, backgroundColor: colors.surfaceAlt, alignItems: 'center', justifyContent: 'center' },
  title: { color: colors.text, fontSize: 15, fontWeight: '700' },
  sub: { color: colors.textMuted, fontSize: 13 },
  time: { color: colors.textMuted, fontSize: 13 },
});
