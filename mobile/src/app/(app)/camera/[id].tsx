import { Ionicons } from '@expo/vector-icons';
import { LinearGradient } from 'expo-linear-gradient';
import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { StyleSheet, Text, View } from 'react-native';

import { camerasApi } from '@/api/endpoints';
import { Badge, Button, Card, DemoBanner, ErrorText, Header, Loading, Screen } from '@/components/ui';
import { confirmAction } from '@/lib/confirm';
import { useFarm } from '@/lib/FarmContext';
import { cameraTypeLabel, splitCameraName } from '@/lib/format';
import { colors, radius, spacing } from '@/lib/theme';
import { useFocusData } from '@/lib/useAsync';

function Info({ label, value }: { label: string; value: string }) {
  return (
    <View style={s.info}>
      <Text style={s.infoLabel}>{label}</Text>
      <Text style={s.infoValue}>{value}</Text>
    </View>
  );
}

export default function CameraDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { reload: reloadFarms } = useFarm();
  const { data: camera, error, loading, setData } = useFocusData(() => camerasApi.get(id), [id]);
  const [busy, setBusy] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  if (loading && !camera) return <Loading />;
  if (!camera)
    return (
      <Screen>
        <Header title="Câmera" />
        <ErrorText message={error ?? 'Câmera não encontrada.'} />
      </Screen>
    );

  const { title, place } = splitCameraName(camera.name);
  const isOwner = camera.access === 'owner';

  async function toggleStatus() {
    if (!camera) return;
    setBusy(true);
    try {
      setData(await camerasApi.update(camera.id, { status: camera.status === 'active' ? 'inactive' : 'active' }));
      setActionError(null);
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Erro');
    } finally {
      setBusy(false);
    }
  }

  async function remove() {
    if (!camera || !(await confirmAction('Remover câmera', `Remover "${camera.name}"? Esta ação não pode ser desfeita.`, 'Remover'))) return;
    setBusy(true);
    try {
      await camerasApi.remove(camera.id);
      await reloadFarms();
      router.back();
    } catch (e) {
      setActionError(e instanceof Error ? e.message : 'Erro');
      setBusy(false);
    }
  }

  return (
    <Screen>
      <Header title={place ? `${title} – ${place}` : title} />

      <LinearGradient colors={['#9CC3E6', '#7A9A6B', '#3D5C2E']} style={s.video}>
        <View style={s.live}>
          <View style={s.liveDot} />
          <Text style={s.liveText}>{camera.status === 'active' ? 'MONITORANDO' : 'INATIVA'}</Text>
        </View>
        <Ionicons name="videocam-off-outline" size={40} color="rgba(255,255,255,0.8)" />
        <Text style={s.videoText}>Pré-visualização do vídeo chega com a leitura de câmeras (RTSP).</Text>
      </LinearGradient>

      <Card style={s.ai}>
        <View style={s.aiIcon}>
          <Ionicons name="flame" size={26} color={colors.primary} />
        </View>
        <View style={{ flex: 1 }}>
          <Text style={s.aiTitle}>Detecção de IA</Text>
          <Text style={s.aiText}>Aguardando integração do detector.</Text>
        </View>
      </Card>
      <DemoBanner text="Vídeo ao vivo e IA ainda não estão implementados no backend." />

      <Card>
        <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' }}>
          <Text style={s.section}>Detalhes</Text>
          {!isOwner && <Badge label={camera.access === 'full' ? 'Colaborador' : 'Acesso parcial'} tone="primary" />}
        </View>
        <Info label="Tipo" value={cameraTypeLabel[camera.camera_type]} />
        <Info label="Status" value={camera.status === 'active' ? 'Ativa' : 'Inativa'} />
        <Info label="Direção" value={camera.heading_degrees != null ? `${camera.heading_degrees}° (a partir do norte)` : '—'} />
        <Info label="Campo de visão" value={camera.field_of_view_degrees != null ? `${camera.field_of_view_degrees}°` : '—'} />
        <Info
          label="Posição"
          value={camera.latitude != null ? `${camera.latitude.toFixed(5)}, ${camera.longitude?.toFixed(5)}` : 'Sede da fazenda'}
        />
        <Info label="Stream" value={camera.stream_url} />
        {isOwner && <Info label="Credenciais" value={camera.has_credentials ? `Usuário ${camera.username} (senha cifrada)` : 'Não informadas'} />}
      </Card>

      <ErrorText message={actionError} />
      {isOwner ? (
        <>
          <Button title="Gerar alerta" icon="notifications-outline" variant="outline" disabled />
          <Button
            title={camera.status === 'active' ? 'Desativar monitoramento' : 'Ativar monitoramento'}
            variant="outline"
            onPress={toggleStatus}
            loading={busy}
          />
          <Button title="Remover câmera" variant="danger" icon="trash-outline" onPress={remove} disabled={busy} />
        </>
      ) : (
        <Text style={s.readonly}>Você tem acesso somente de leitura a esta câmera.</Text>
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  video: { height: 200, borderRadius: radius.lg, alignItems: 'center', justifyContent: 'center', gap: spacing.sm, padding: spacing.lg },
  live: {
    position: 'absolute',
    top: spacing.md,
    left: spacing.md,
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    backgroundColor: 'rgba(0,0,0,0.6)',
    borderRadius: radius.sm,
    paddingHorizontal: 8,
    paddingVertical: 4,
  },
  liveDot: { width: 8, height: 8, borderRadius: 4, backgroundColor: colors.danger },
  liveText: { color: colors.text, fontSize: 11, fontWeight: '800' },
  videoText: { color: colors.text, textAlign: 'center', fontSize: 13, fontWeight: '600' },
  ai: { flexDirection: 'row', alignItems: 'center' },
  aiIcon: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.primarySoft, alignItems: 'center', justifyContent: 'center' },
  aiTitle: { color: colors.text, fontSize: 16, fontWeight: '700' },
  aiText: { color: colors.textMuted, fontSize: 14 },
  section: { color: colors.text, fontSize: 17, fontWeight: '700' },
  info: { flexDirection: 'row', justifyContent: 'space-between', gap: spacing.lg },
  infoLabel: { color: colors.textMuted, fontSize: 14 },
  infoValue: { color: colors.text, fontSize: 14, fontWeight: '600', flexShrink: 1, textAlign: 'right' },
  readonly: { color: colors.textMuted, textAlign: 'center' },
});
