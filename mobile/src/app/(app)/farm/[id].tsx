import { router, useLocalSearchParams } from 'expo-router';

import { farmsApi } from '@/api/endpoints';
import { FarmForm } from '@/components/FarmForm';
import { Button, ErrorText, Header, Loading, Screen } from '@/components/ui';
import { confirmAction } from '@/lib/confirm';
import { useFarm } from '@/lib/FarmContext';
import { useFocusData } from '@/lib/useAsync';

export default function EditFarm() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { reload } = useFarm();
  const { data: farm, error, loading } = useFocusData(() => farmsApi.get(id), [id]);

  if (loading && !farm) return <Loading />;

  async function remove() {
    if (!farm) return;
    const ok = await confirmAction('Excluir fazenda', `Excluir "${farm.name}" e TODAS as câmeras dela?`, 'Excluir');
    if (!ok) return;
    await farmsApi.remove(farm.id);
    await reload();
    router.replace('/home');
  }

  return (
    <Screen>
      <Header title="Dados da Fazenda" />
      <ErrorText message={error} />
      {farm && (
        <>
          <FarmForm
            initial={farm}
            submitLabel="Salvar alterações"
            onSubmit={async (values) => {
              await farmsApi.update(farm.id, values);
              await reload();
              router.back();
            }}
          />
          <Button title="Excluir fazenda" variant="danger" icon="trash-outline" onPress={remove} />
        </>
      )}
    </Screen>
  );
}
