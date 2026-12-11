import type { Plan, PlanLimits } from '@/api/types';

export function formatMoney(cents: number, currency = 'BRL'): string {
  return new Intl.NumberFormat('pt-BR', { style: 'currency', currency, minimumFractionDigits: 0 }).format(cents / 100);
}

export function planPriceLabel(plan: Pick<Plan, 'price_cents' | 'currency' | 'billing_period' | 'contact_only'>): string {
  if (plan.contact_only) return 'Sob consulta';
  const period = plan.billing_period === 'yearly' ? '/ano' : '/mês';
  return `${formatMoney(plan.price_cents, plan.currency)}${period}`;
}

export function limitLabel(value: number | null, singular: string, plural: string): string {
  if (value === null) return `${plural} ilimitad${plural.endsWith('as') ? 'as' : 'os'}`;
  return `Até ${value} ${value === 1 ? singular : plural}`;
}

export function limitsSummary(limits: PlanLimits): string {
  return [
    limitLabel(limits.max_farms, 'fazenda', 'fazendas'),
    limitLabel(limits.max_cameras, 'câmera', 'câmeras'),
    limitLabel(limits.max_collaborators, 'colaborador', 'colaboradores'),
  ].join(' · ');
}

export function relativeTime(date: Date, now = new Date()): string {
  const minutes = Math.round((now.getTime() - date.getTime()) / 60000);
  if (minutes < 1) return 'agora';
  if (minutes < 60) return `Há ${minutes} min`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `Há ${hours} h`;
  const time = date.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  return hours < 48 ? `Ontem, ${time}` : date.toLocaleDateString('pt-BR');
}

export const cameraTypeLabel = { fixed: 'Fixa', ptz: 'PTZ (motorizada)', thermal: 'Térmica' } as const;

/** "Câmera 03 - Talhão Norte" → { title: "Câmera 03", place: "Talhão Norte" } */
export function splitCameraName(name: string): { title: string; place: string | null } {
  const [title, ...rest] = name.split(' - ');
  return { title: title.trim(), place: rest.length ? rest.join(' - ').trim() : null };
}

export function firstName(name: string | undefined): string {
  return (name ?? '').trim().split(/\s+/)[0] || 'produtor';
}
