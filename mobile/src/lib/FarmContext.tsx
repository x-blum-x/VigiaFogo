import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { farmsApi } from '@/api/endpoints';
import type { Farm } from '@/api/types';

interface FarmValue {
  farms: Farm[];
  farm: Farm | null;
  loading: boolean;
  error: string | null;
  select: (farmId: string) => void;
  reload: () => Promise<void>;
}

const FarmContext = createContext<FarmValue | null>(null);

/** Fazendas visíveis para o usuário e a fazenda selecionada no topo do app. */
export function FarmProvider({ children }: { children: ReactNode }) {
  const [farms, setFarms] = useState<Farm[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const reload = useCallback(async () => {
    setLoading(true);
    try {
      const list = await farmsApi.list();
      setFarms(list);
      setSelectedId((current) => (current && list.some((f) => f.id === current) ? current : list[0]?.id ?? null));
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erro ao carregar fazendas');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void reload();
  }, [reload]);

  const value = useMemo(
    () => ({
      farms,
      farm: farms.find((f) => f.id === selectedId) ?? null,
      loading,
      error,
      select: setSelectedId,
      reload,
    }),
    [farms, selectedId, loading, error, reload],
  );
  return <FarmContext.Provider value={value}>{children}</FarmContext.Provider>;
}

export function useFarm(): FarmValue {
  const value = useContext(FarmContext);
  if (!value) throw new Error('useFarm fora do FarmProvider');
  return value;
}
