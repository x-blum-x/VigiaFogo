/**
 * DADOS DE DEMONSTRAÇÃO.
 *
 * O backend ainda não tem detecção por IA nem alertas (entram com as portas VideoSource,
 * Detector e AlertNotifier). Até lá, as telas de Alertas, Relatórios e o destaque da Home
 * usam estes dados gerados a partir das câmeras REAIS da fazenda, e mostram um aviso.
 */
import type { Camera } from '@/api/types';
import { splitCameraName } from '@/lib/format';

export type AlertKind = 'fire' | 'smoke';
export type AlertStatus = 'active' | 'analyzing' | 'resolved';

export interface DemoAlert {
  id: string;
  kind: AlertKind;
  status: AlertStatus;
  cameraId: string;
  cameraLabel: string;
  confidence: number;
  at: Date;
}

const minutesAgo = (m: number) => new Date(Date.now() - m * 60_000);

export function demoAlerts(cameras: Camera[]): DemoAlert[] {
  if (cameras.length === 0) return [];
  const pick = (i: number) => cameras[i % cameras.length];
  const label = (c: Camera) => {
    const { title, place } = splitCameraName(c.name);
    return place ? `${place} – ${title}` : title;
  };
  const items: Omit<DemoAlert, 'cameraLabel' | 'cameraId'>[] = [
    { id: 'demo-1', kind: 'fire', status: 'active', confidence: 0.92, at: minutesAgo(3) },
    { id: 'demo-2', kind: 'smoke', status: 'analyzing', confidence: 0.71, at: minutesAgo(27) },
    { id: 'demo-3', kind: 'fire', status: 'resolved', confidence: 0.88, at: minutesAgo(60 * 21) },
  ];
  const cameraOrder = [2, 1, 3];
  return items.map((item, i) => {
    const camera = pick(cameraOrder[i]);
    return { ...item, cameraId: camera.id, cameraLabel: label(camera) };
  });
}

/** Ocorrências por dia nos últimos 7 dias (do mais antigo para hoje). */
export const demoWeeklyOccurrences = [
  { day: 'Sex', value: 1 },
  { day: 'Sáb', value: 1 },
  { day: 'Dom', value: 2 },
  { day: 'Seg', value: 3 },
  { day: 'Ter', value: 2 },
  { day: 'Qua', value: 2 },
  { day: 'Hoje', value: 4 },
];

export const demoReportSummary = { occurrences: 4, analyzing: 2, resolved: 2 };
