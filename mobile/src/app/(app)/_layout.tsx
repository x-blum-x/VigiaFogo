import { Redirect, Stack } from 'expo-router';

import { useAuth } from '@/auth/AuthContext';
import { Loading } from '@/components/ui';
import { FarmProvider } from '@/lib/FarmContext';
import { colors } from '@/lib/theme';

/** Área autenticada. Sem sessão → login. */
export default function AppLayout() {
  const { status } = useAuth();
  if (status === 'loading') return <Loading />;
  if (status === 'signedOut') return <Redirect href="/login" />;
  return (
    <FarmProvider>
      <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.background } }} />
    </FarmProvider>
  );
}
