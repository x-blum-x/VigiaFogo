/** Tema escuro do VigiaFogo (protótipo: preto + laranja "fogo"). */
export const colors = {
  background: '#0B0B0C',
  surface: '#161618',
  surfaceAlt: '#1E1E21',
  border: '#2A2A2E',
  text: '#F5F5F5',
  textMuted: '#A1A1A6',
  textFaint: '#6E6E73',
  primary: '#FF7A00',
  primaryDark: '#E05A00',
  primarySoft: 'rgba(255, 122, 0, 0.14)',
  success: '#34C759',
  successSoft: 'rgba(52, 199, 89, 0.14)',
  warning: '#FFC400',
  warningSoft: 'rgba(255, 196, 0, 0.16)',
  danger: '#FF3B30',
  dangerSoft: 'rgba(255, 59, 48, 0.16)',
  purple: '#8E5BD0',
  map: '#1F3A1C',
} as const;

export const radius = { sm: 8, md: 12, lg: 16, xl: 22, pill: 999 } as const;
export const spacing = { xs: 4, sm: 8, md: 12, lg: 16, xl: 24, xxl: 32 } as const;
