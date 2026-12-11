import { Ionicons } from '@expo/vector-icons';
import { Link, router } from 'expo-router';
import { useState } from 'react';
import { Alert, Platform, Pressable, StyleSheet, Text, View } from 'react-native';

import { useAuth } from '@/auth/AuthContext';
import { Button, ErrorText, Logo, Screen, TextField } from '@/components/ui';
import { colors, radius, spacing } from '@/lib/theme';

function comingSoon(feature: string) {
  const message = `${feature} ainda não está disponível.`;
  if (Platform.OS === 'web') window.alert(message);
  else Alert.alert('Em breve', message);
}

export default function Login() {
  const { signIn } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit() {
    if (!email || !password) return setError('Informe e-mail e senha.');
    setLoading(true);
    setError(null);
    try {
      await signIn(email, password);
      router.replace('/home');
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Não foi possível entrar.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <Screen contentStyle={s.content}>
      <View style={s.logo}>
        <Logo />
      </View>
      <Text style={s.title}>Acesse sua conta</Text>

      <TextField icon="mail-outline" placeholder="E-mail" keyboardType="email-address" autoComplete="email" value={email} onChangeText={setEmail} />
      <TextField icon="lock-closed-outline" placeholder="Senha" secure autoComplete="password" value={password} onChangeText={setPassword} onSubmitEditing={submit} />
      <Pressable style={s.forgot} onPress={() => comingSoon('A recuperação de senha')}>
        <Text style={s.link}>Esqueceu a senha?</Text>
      </Pressable>

      <ErrorText message={error} />
      <Button title="Entrar" onPress={submit} loading={loading} />

      <Text style={s.divider}>Ou continue com</Text>
      <View style={s.social}>
        <Pressable style={s.socialButton} onPress={() => comingSoon('O login com Google')} accessibilityLabel="Entrar com Google">
          <Ionicons name="logo-google" size={22} color={colors.text} />
        </Pressable>
        <Pressable style={s.socialButton} onPress={() => comingSoon('O login com Apple')} accessibilityLabel="Entrar com Apple">
          <Ionicons name="logo-apple" size={24} color={colors.text} />
        </Pressable>
      </View>

      <Text style={s.footer}>
        Não tem uma conta?{' '}
        <Link href="/plans" style={s.link}>
          Cadastre-se
        </Link>
      </Text>
    </Screen>
  );
}

const s = StyleSheet.create({
  content: { paddingHorizontal: spacing.xl, paddingTop: spacing.xxl, gap: spacing.md },
  logo: { marginBottom: spacing.sm },
  title: { color: colors.text, fontSize: 22, fontWeight: '700', textAlign: 'center', marginBottom: spacing.sm },
  forgot: { alignSelf: 'flex-end' },
  link: { color: colors.primary, fontWeight: '700' },
  divider: { color: colors.textMuted, textAlign: 'center', fontSize: 13, marginTop: spacing.sm },
  social: { flexDirection: 'row', gap: spacing.md, justifyContent: 'center' },
  socialButton: {
    width: 96,
    height: 48,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    alignItems: 'center',
    justifyContent: 'center',
  },
  footer: { color: colors.textMuted, textAlign: 'center', marginTop: spacing.md },
});
