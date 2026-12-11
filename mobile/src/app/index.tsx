import { LinearGradient } from 'expo-linear-gradient';
import { Redirect } from 'expo-router';
import { useEffect, useRef, useState } from 'react';
import { Animated, StyleSheet, Text, View } from 'react-native';

import { useAuth } from '@/auth/AuthContext';
import { Logo } from '@/components/ui';
import { colors } from '@/lib/theme';

const MIN_SPLASH_MS = 1400;

/** Abertura: marca + barra de carregamento enquanto a sessão salva é verificada. */
export default function Splash() {
  const { status } = useAuth();
  const [minElapsed, setMinElapsed] = useState(false);
  const progress = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    Animated.timing(progress, { toValue: 1, duration: MIN_SPLASH_MS, useNativeDriver: false }).start();
    const timer = setTimeout(() => setMinElapsed(true), MIN_SPLASH_MS);
    return () => clearTimeout(timer);
  }, [progress]);

  if (minElapsed && status === 'signedIn') return <Redirect href="/home" />;
  if (minElapsed && status === 'signedOut') return <Redirect href="/login" />;

  return (
    <View style={s.container}>
      <LinearGradient
        colors={['transparent', 'rgba(120, 30, 0, 0.55)', 'rgba(255, 110, 0, 0.55)', 'rgba(20, 5, 0, 0.95)']}
        locations={[0.35, 0.65, 0.8, 1]}
        style={StyleSheet.absoluteFill}
      />
      <View style={s.center}>
        <Logo size="lg" />
      </View>
      <View style={s.footer}>
        <View style={s.track}>
          <Animated.View
            style={[s.bar, { width: progress.interpolate({ inputRange: [0, 1], outputRange: ['8%', '100%'] }) }]}
          />
        </View>
        <Text style={s.loading}>Carregando...</Text>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  container: { flex: 1, backgroundColor: colors.background },
  center: { flex: 1, alignItems: 'center', justifyContent: 'center', paddingBottom: 120 },
  footer: { alignItems: 'center', gap: 14, paddingBottom: 56 },
  track: { width: 120, height: 4, borderRadius: 2, backgroundColor: 'rgba(255,255,255,0.15)', overflow: 'hidden' },
  bar: { height: 4, borderRadius: 2, backgroundColor: colors.primary },
  loading: { color: colors.text, fontSize: 14 },
});
