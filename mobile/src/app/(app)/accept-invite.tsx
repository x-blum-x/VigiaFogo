import { router } from 'expo-router';
import { useState } from 'react';
import { Text } from 'react-native';

import { collaboratorsApi } from '@/api/endpoints';
import { Button, ErrorText, Header, Screen, TextField, styles } from '@/components/ui';
import { notify } from '@/lib/confirm';
import { useFarm } from '@/lib/FarmContext';

export default function AcceptInvite() {
  const { reload } = useFarm();
  const [token, setToken] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  async function accept() {
    setLoading(true);
    setError(null);
    try {
      await collaboratorsApi.accept(token.trim());
      await reload();
      notify('Convite aceito', 'As fazendas compartilhadas já aparecem no seletor da tela inicial.');
      router.replace('/home');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Não foi possível aceitar');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Screen>
      <Header title="Aceitar convite" />
      <Text style={styles.muted}>
        Cole o código recebido do titular da fazenda. Você precisa estar logado com o mesmo e-mail do convite.
      </Text>
      <TextField icon="key-outline" placeholder="Código do convite" value={token} onChangeText={setToken} />
      <ErrorText message={error} />
      <Button title="Aceitar" onPress={accept} loading={loading} disabled={!token.trim()} />
    </Screen>
  );
}
