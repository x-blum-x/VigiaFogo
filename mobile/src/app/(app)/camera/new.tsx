import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { camerasApi } from '@/api/endpoints';
import type { CameraType } from '@/api/types';
import { Button, ErrorText, Header, Screen, TextField } from '@/components/ui';
import { useFarm } from '@/lib/FarmContext';
import { cameraTypeLabel } from '@/lib/format';
import { colors, radius, spacing } from '@/lib/theme';

const parseNumber = (v: string) => (v.trim() === '' ? null : Number(v.replace(',', '.')));

export default function NewCamera() {
  const { farm, reload } = useFarm();
  const [name, setName] = useState('');
  const [place, setPlace] = useState('');
  const [type, setType] = useState<CameraType>('fixed');
  const [url, setUrl] = useState('');
  const [heading, setHeading] = useState('');
  const [lat, setLat] = useState('');
  const [lon, setLon] = useState('');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function save() {
    if (!farm) return;
    const numbers = [heading, lat, lon].map(parseNumber);
    if (numbers.some((n) => n !== null && Number.isNaN(n))) return setError('Direção e coordenadas devem ser números.');
    if (username && !password) return setError('Informe a senha da câmera ou deixe o usuário em branco.');
    setLoading(true);
    setError(null);
    try {
      await camerasApi.create(farm.id, {
        name: place.trim() ? `${name.trim()} - ${place.trim()}` : name.trim(),
        camera_type: type,
        stream_url: url.trim(),
        heading_degrees: numbers[0],
        latitude: numbers[1],
        longitude: numbers[2],
        credentials: username ? { username, password } : null,
      });
      await reload();
      router.back();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erro ao salvar');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Screen>
      <Header title="Adicionar câmera" />
      {farm && <Text style={s.muted}>Fazenda: {farm.name}</Text>}
      <TextField label="Nome" placeholder="Câmera 05" value={name} onChangeText={setName} autoCapitalize="sentences" />
      <TextField label="Local (opcional)" placeholder="Talhão Sul" value={place} onChangeText={setPlace} autoCapitalize="sentences" />

      <Text style={s.label}>Tipo</Text>
      <View style={s.types}>
        {(Object.keys(cameraTypeLabel) as CameraType[]).map((t) => (
          <Pressable key={t} onPress={() => setType(t)} style={[s.type, type === t && s.typeActive]}>
            <Text style={[s.typeText, type === t && { color: '#1A0D00' }]}>{cameraTypeLabel[t]}</Text>
          </Pressable>
        ))}
      </View>

      <TextField label="URL do stream" placeholder="rtsp://192.168.0.20:554/stream1" value={url} onChangeText={setUrl} keyboardType="url" />
      <TextField label="Direção (graus a partir do norte)" placeholder="90" value={heading} onChangeText={setHeading} keyboardType="numeric" />
      <View style={{ flexDirection: 'row', gap: spacing.md }}>
        <View style={{ flex: 1 }}>
          <TextField label="Latitude" placeholder="-15.46" value={lat} onChangeText={setLat} keyboardType="numbers-and-punctuation" />
        </View>
        <View style={{ flex: 1 }}>
          <TextField label="Longitude" placeholder="-55.75" value={lon} onChangeText={setLon} keyboardType="numbers-and-punctuation" />
        </View>
      </View>

      <Text style={s.label}>Credenciais da câmera (opcional)</Text>
      <TextField icon="person-outline" placeholder="Usuário" value={username} onChangeText={setUsername} />
      <TextField icon="lock-closed-outline" placeholder="Senha (guardada cifrada)" secure value={password} onChangeText={setPassword} />

      <ErrorText message={error} />
      <Button title="Salvar câmera" onPress={save} loading={loading} disabled={!name.trim() || !url.trim()} />
    </Screen>
  );
}

const s = StyleSheet.create({
  muted: { color: colors.textMuted },
  label: { color: colors.textMuted, fontSize: 13, fontWeight: '600' },
  types: { flexDirection: 'row', gap: spacing.sm },
  type: { flex: 1, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, paddingVertical: spacing.md, alignItems: 'center' },
  typeActive: { backgroundColor: colors.primary, borderColor: colors.primary },
  typeText: { color: colors.text, fontWeight: '600', fontSize: 13 },
});
