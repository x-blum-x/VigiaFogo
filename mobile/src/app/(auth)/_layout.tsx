import { Redirect, Stack } from 'expo-router';

import { useAuth } from '@/auth/AuthContext';
import { colors } from '@/lib/theme';

/** Telas públicas: login, escolha de plano e cadastro. Logado → vai para o app. */
export default function AuthLayout() {
  const { status } = useAuth();
  if (status === 'signedIn') return <Redirect href="/home" />;
  return <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: colors.background } }} />;
}
