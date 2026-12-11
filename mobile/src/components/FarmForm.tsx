import { useState } from 'react';
import { View } from 'react-native';

import type { Farm } from '@/api/types';
import { spacing } from '@/lib/theme';

import { Button, ErrorText, TextField } from './ui';

export interface FarmValues {
  name: string;
  description: string;
  latitude: number;
  longitude: number;
}

export function FarmForm({
  initial,
  submitLabel,
  onSubmit,
}: {
  initial?: Farm;
  submitLabel: string;
  onSubmit: (values: FarmValues) => Promise<void>;
}) {
  const [name, setName] = useState(initial?.name ?? '');
  const [description, setDescription] = useState(initial?.description ?? '');
  const [lat, setLat] = useState(initial ? String(initial.latitude) : '');
  const [lon, setLon] = useState(initial ? String(initial.longitude) : '');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function submit() {
    const latitude = Number(lat.replace(',', '.'));
    const longitude = Number(lon.replace(',', '.'));
    if (!name.trim()) return setError('Informe o nome da fazenda.');
    if (!lat || !lon || Number.isNaN(latitude) || Number.isNaN(longitude))
      return setError('Informe latitude e longitude (ex.: -15.46 e -55.75).');
    setLoading(true);
    setError(null);
    try {
      await onSubmit({ name: name.trim(), description: description.trim(), latitude, longitude });
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erro ao salvar');
      setLoading(false);
    }
  }

  return (
    <View style={{ gap: spacing.lg }}>
      <TextField label="Nome" placeholder="Fazenda Primavera" value={name} onChangeText={setName} autoCapitalize="words" />
      <TextField label="Descrição (opcional)" placeholder="Município, área, observações" value={description} onChangeText={setDescription} autoCapitalize="sentences" multiline />
      <View style={{ flexDirection: 'row', gap: spacing.md }}>
        <View style={{ flex: 1 }}>
          <TextField label="Latitude da sede" placeholder="-15.4605" value={lat} onChangeText={setLat} keyboardType="numbers-and-punctuation" />
        </View>
        <View style={{ flex: 1 }}>
          <TextField label="Longitude da sede" placeholder="-55.7496" value={lon} onChangeText={setLon} keyboardType="numbers-and-punctuation" />
        </View>
      </View>
      <ErrorText message={error} />
      <Button title={submitLabel} onPress={submit} loading={loading} />
    </View>
  );
}
