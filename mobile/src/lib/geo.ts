import type { Camera, Farm } from '@/api/types';

export interface Point {
  latitude: number;
  longitude: number;
}

export interface MapCamera extends Point {
  camera: Camera;
}

/** Câmeras com posição; as sem coordenada ficam na sede da fazenda. */
export function cameraPoints(farm: Farm, cameras: Camera[]): MapCamera[] {
  return cameras.map((camera) => ({
    camera,
    latitude: camera.latitude ?? farm.latitude,
    longitude: camera.longitude ?? farm.longitude,
  }));
}

/** Contorno aproximado da área monitorada: envoltória convexa das câmeras com uma margem. */
export function areaOutline(points: Point[], marginDeg = 0.0025): Point[] {
  if (points.length === 0) return [];
  const center = {
    latitude: points.reduce((s, p) => s + p.latitude, 0) / points.length,
    longitude: points.reduce((s, p) => s + p.longitude, 0) / points.length,
  };
  if (points.length < 3) {
    const d = marginDeg * 2;
    return [
      { latitude: center.latitude + d, longitude: center.longitude - d },
      { latitude: center.latitude + d, longitude: center.longitude + d },
      { latitude: center.latitude - d, longitude: center.longitude + d },
      { latitude: center.latitude - d, longitude: center.longitude - d },
    ];
  }
  const hull = convexHull(points);
  return hull.map((p) => {
    const dLat = p.latitude - center.latitude;
    const dLon = p.longitude - center.longitude;
    const len = Math.hypot(dLat, dLon) || 1;
    return { latitude: p.latitude + (dLat / len) * marginDeg, longitude: p.longitude + (dLon / len) * marginDeg };
  });
}

function convexHull(points: Point[]): Point[] {
  const pts = [...points].sort((a, b) => a.longitude - b.longitude || a.latitude - b.latitude);
  const cross = (o: Point, a: Point, b: Point) =>
    (a.longitude - o.longitude) * (b.latitude - o.latitude) - (a.latitude - o.latitude) * (b.longitude - o.longitude);
  const lower: Point[] = [];
  for (const p of pts) {
    while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], p) <= 0) lower.pop();
    lower.push(p);
  }
  const upper: Point[] = [];
  for (const p of pts.reverse()) {
    while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], p) <= 0) upper.pop();
    upper.push(p);
  }
  return lower.slice(0, -1).concat(upper.slice(0, -1));
}

export function regionFor(points: Point[]) {
  const lats = points.map((p) => p.latitude);
  const lons = points.map((p) => p.longitude);
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const minLon = Math.min(...lons);
  const maxLon = Math.max(...lons);
  return {
    latitude: (minLat + maxLat) / 2,
    longitude: (minLon + maxLon) / 2,
    latitudeDelta: Math.max(maxLat - minLat, 0.004) * 1.6,
    longitudeDelta: Math.max(maxLon - minLon, 0.004) * 1.6,
  };
}
