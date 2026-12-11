import { router } from 'expo-router';
import { Text } from 'react-native';

import { farmsApi } from '@/api/endpoints';
import { FarmForm } from '@/components/FarmForm';
import { Header, Screen, styles } from '@/components/ui';
import { useFarm } from '@/lib/FarmContext';

export default function NewFarm() {
  const { reload, select } = useFarm();
  return (
    <Screen>
      <Header title="Nova fazenda" />
      <Text style={styles.muted}>A quantidade de fazendas depende do seu plano.</Text>
      <FarmForm
        submitLabel="Cadastrar fazenda"
        onSubmit={async (values) => {
          const farm = await farmsApi.create(values);
          await reload();
          select(farm.id);
          router.back();
        }}
      />
    </Screen>
  );
}
