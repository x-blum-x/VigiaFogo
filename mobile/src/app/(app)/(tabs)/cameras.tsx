import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { router } from 'expo-router';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { camerasApi } from '@/api/endpoints';
import { Button, EmptyState, ErrorText, Header, Loading, Screen } from '@/components/ui';
import { useFarm } from '@/lib/FarmContext';
import { splitCameraName } from '@/lib/format';
import { colors, radius, spacing } from '@/lib/theme';
import { useFocusData } from '@/lib/useAsync';

export default function Cameras() {
  const { farm } = useFarm();
  const { data: cameras, loading, error } = useFocusData(
    () => (farm ? camerasApi.list(farm.id) : Promise.resolve([])),
    [farm?.id],
  );
  const isOwner = farm?.access === 'owner';

  return (
    <Screen>
      <Header title="Câmeras" back={false} />
      {farm && <Text style={s.farm}>{farm.name}</Text>}
      {isOwner && <Button title="Adicionar câmera" icon="add" onPress={() => router.push('/camera/new')} />}
      <ErrorText message={error} />

      {loading && !cameras ? (
        <Loading />
      ) : !farm ? (
        <EmptyState icon="leaf-outline" title="Nenhuma fazenda" text="Cadastre uma fazenda na tela inicial para adicionar câmeras." />
      ) : cameras?.length === 0 ? (
        <EmptyState
          icon="videocam-outline"
          title="Nenhuma câmera"
          text={isOwner ? 'Adicione a primeira câmera desta fazenda.' : 'Nenhuma câmera foi liberada para você nesta fazenda.'}
        />
      ) : (
        <View style={s.list}>
          {cameras?.map((camera, index) => {
            const { title, place } = splitCameraName(camera.name);
            const active = camera.status === 'active';
            return (
              <Pressable
                key={camera.id}
                style={({ pressed }) => [s.item, index > 0 && s.divider, pressed && { opacity: 0.75 }]}
                onPress={() => router.push({ pathname: '/camera/[id]', params: { id: camera.id } })}
              >
                <LinearGradient colors={['#6FA7D8', '#3F6E3A', '#2E4A22']} style={s.thumb}>
                  <Ionicons name={camera.camera_type === 'thermal' ? 'thermometer-outline' : 'videocam'} size={22} color="rgba(255,255,255,0.85)" />
                </LinearGradient>
                <View style={{ flex: 1 }}>
                  <Text style={s.name}>{title}</Text>
                  <Text style={s.place}>{place ?? 'Sem local'}</Text>
                </View>
                <View style={s.status}>
                  <View style={[s.statusDot, { backgroundColor: active ? colors.success : colors.textFaint }]} />
                  <Text style={[s.statusText, { color: active ? colors.success : colors.textMuted }]}>
                    {active ? 'Ativa' : 'Inativa'}
                  </Text>
                </View>
                <Ionicons name="ellipsis-vertical" size={18} color={colors.textMuted} />
              </Pressable>
            );
          })}
        </View>
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  farm: { color: colors.textMuted, marginTop: -spacing.sm },
  list: { backgroundColor: colors.surface, borderRadius: radius.lg, paddingHorizontal: spacing.md },
  item: { flexDirection: 'row', alignItems: 'center', gap: spacing.md, paddingVertical: spacing.md },
  divider: { borderTopWidth: StyleSheet.hairlineWidth, borderTopColor: colors.border },
  thumb: { width: 64, height: 46, borderRadius: radius.sm, alignItems: 'center', justifyContent: 'center' },
  name: { color: colors.text, fontSize: 16, fontWeight: '600' },
  place: { color: colors.textMuted, fontSize: 14 },
  status: { flexDirection: 'row', alignItems: 'center', gap: 5 },
  statusDot: { width: 8, height: 8, borderRadius: 4 },
  statusText: { fontSize: 13, fontWeight: '600' },
});
