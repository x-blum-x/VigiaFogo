import Constants from 'expo-constants';
import { Platform } from 'react-native';

/**
 * URL da API.
 * 1. EXPO_PUBLIC_API_URL, se definida (ex.: http://192.168.1.10:8000).
 * 2. No navegador: mesmo host pelo qual a página foi aberta, porta 8000. Assim, abrindo
 *    http://192.168.1.10:8081 no celular, a API usada é http://192.168.1.10:8000.
 * 3. No app nativo (Expo Go): IP da máquina que serve o bundle, porta 8000.
 */
function resolveApiUrl(): string {
  const fromEnv = process.env.EXPO_PUBLIC_API_URL;
  if (fromEnv) return fromEnv.replace(/\/$/, '');

  if (Platform.OS === 'web' && typeof window !== 'undefined' && window.location?.hostname) {
    return `${window.location.protocol}//${window.location.hostname}:8000`;
  }

  if (Platform.OS !== 'web') {
    const hostUri = Constants.expoConfig?.hostUri; // ex.: "192.168.1.10:8081"
    const host = hostUri?.split(':')[0];
    if (host) return `http://${host}:8000`;
  }
  return 'http://localhost:8000';
}

export const API_URL = resolveApiUrl();

/** Contato comercial para o plano consultivo ("Falar com um especialista"). */
export const SALES_CONTACT_URL =
  process.env.EXPO_PUBLIC_SALES_CONTACT_URL ??
  'mailto:contato@vigiafogo.dev?subject=Quero%20conhecer%20o%20plano%20Envolve';
