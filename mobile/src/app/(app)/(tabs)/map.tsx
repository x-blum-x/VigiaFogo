import { useMemo } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { camerasApi } from '@/api/endpoints';
import { FarmMap } from '@/components/FarmMap';
import { EmptyState, Header, Loading, Screen } from '@/components/ui';
import { useFarm } from '@/lib/FarmContext';
import { cameraPoints } from '@/lib/geo';
import { colors, radius, spacing } from '@/lib/theme';
import { useFocusData } from '@/lib/useAsync';
import { demoAlerts } from '@/mocks/alerts';

export default function MapScreen() {
  const { farm } = useFarm();
  const { data: cameras, loading } = useFocusData(
    () => (farm ? camerasApi.list(farm.id) : Promise.resolve([])),
    [farm?.id],
  );

  const points = useMemo(() => (farm && cameras ? cameraPoints(farm, cameras) : []), [farm, cameras]);
  const fire = useMemo(() => {
    const alert = demoAlerts(cameras ?? []).find((a) => a.status === 'active');
    const at = points.find((p) => p.camera.id === alert?.cameraId);
    // Foco simulado um pouco à frente da câmera que o "detectou".
    return at ? { latitude: at.latitude + 0.0012, longitude: at.longitude - 0.0008 } : null;
  }, [cameras, points]);

  return (
    <Screen scroll={false} contentStyle={{ gap: spacing.md }}>
      <View style={{ paddingHorizontal: spacing.lg }}>
        <Header title={farm ? `Mapa · ${farm.name}` : 'Mapa da Fazenda'} back={false} />
      </View>
      {loading && !cameras ? (
        <Loading />
      ) : !farm || points.length === 0 ? (
        <EmptyState icon="map-outline" title="Nada para mostrar" text="Cadastre câmeras com localização para vê-las no mapa." />
      ) : (
        <View style={s.map}>
          <FarmMap points={points} fire={fire} />
          <View style={s.legend}>
            <Text style={s.legendText}>
              {points.length} câmera(s){fire ? ' · 🔥 foco simulado (demonstração)' : ''}
            </Text>
          </View>
        </View>
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  map: { flex: 1, overflow: 'hidden' },
  legend: {
    position: 'absolute',
    left: spacing.md,
    bottom: spacing.md,
    backgroundColor: 'rgba(0,0,0,0.7)',
    borderRadius: radius.md,
    paddingHorizontal: spacing.md,
    paddingVertical: spacing.sm,
  },
  legendText: { color: colors.text, fontSize: 12, fontWeight: '600' },
});
