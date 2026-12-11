import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { useState } from 'react';
import { Pressable, StyleSheet, View, type LayoutChangeEvent } from 'react-native';

import { areaOutline, type MapCamera, type Point } from '@/lib/geo';
import { colors } from '@/lib/theme';

import type { FarmMapProps } from './FarmMap';

/**
 * Versão web: react-native-maps não roda no navegador. Desenha a área e as câmeras em
 * posição relativa sobre um fundo "satélite" estilizado (sem tiles reais).
 */
export function FarmMap({ points, fire }: FarmMapProps) {
  const [size, setSize] = useState({ width: 0, height: 0 });
  const outline = areaOutline(points);
  const all: Point[] = [...outline, ...points, ...(fire ? [fire] : [])];
  const lats = all.map((p) => p.latitude);
  const lons = all.map((p) => p.longitude);
  const [minLat, maxLat, minLon, maxLon] = [Math.min(...lats), Math.max(...lats), Math.min(...lons), Math.max(...lons)];
  const pad = 40;

  const project = (p: Point) => ({
    left: pad + ((p.longitude - minLon) / (maxLon - minLon || 1)) * (size.width - 2 * pad),
    top: pad + ((maxLat - p.latitude) / (maxLat - minLat || 1)) * (size.height - 2 * pad),
  });

  const polygon = outline.map(project).map((p) => `${p.left},${p.top}`).join(' ');

  return (
    <View style={s.container} onLayout={(e: LayoutChangeEvent) => setSize(e.nativeEvent.layout)}>
      {size.width > 0 && (
        <>
          {/* SVG nativo do navegador: react-native-web renderiza elementos DOM. */}
          <svg width={size.width} height={size.height} style={{ position: 'absolute' }}>
            <defs>
              <pattern id="fields" width="60" height="60" patternUnits="userSpaceOnUse" patternTransform="rotate(18)">
                <rect width="60" height="60" fill="#2B4A24" />
                <rect width="30" height="60" fill="#33572A" />
                <rect y="40" width="60" height="6" fill="#4A5A2E" />
              </pattern>
            </defs>
            <rect width="100%" height="100%" fill="url(#fields)" />
            {outline.length > 2 && (
              <polygon points={polygon} fill="rgba(57,255,20,0.10)" stroke="#39FF14" strokeWidth={3} />
            )}
          </svg>
          {points.map((p: MapCamera) => {
            const pos = project(p);
            return (
              <Pressable
                key={p.camera.id}
                accessibilityLabel={p.camera.name}
                onPress={() => router.push({ pathname: '/camera/[id]', params: { id: p.camera.id } })}
                style={[s.camera, { left: pos.left - 19, top: pos.top - 19 }]}
              >
                <Ionicons name="videocam" size={18} color={colors.text} />
              </Pressable>
            );
          })}
          {fire && (
            <View style={[s.fire, { left: project(fire).left - 27, top: project(fire).top - 27 }]}>
              <Ionicons name="flame" size={26} color={colors.warning} />
            </View>
          )}
        </>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  container: { position: 'absolute', top: 0, right: 0, bottom: 0, left: 0, backgroundColor: colors.map, overflow: 'hidden' },
  camera: {
    position: 'absolute',
    width: 38,
    height: 38,
    borderRadius: 19,
    backgroundColor: '#1F2A1C',
    borderWidth: 2.5,
    borderColor: '#39FF14',
    alignItems: 'center',
    justifyContent: 'center',
  },
  fire: {
    position: 'absolute',
    width: 54,
    height: 54,
    borderRadius: 27,
    backgroundColor: 'rgba(255,59,48,0.85)',
    borderWidth: 6,
    borderColor: 'rgba(255,59,48,0.35)',
    alignItems: 'center',
    justifyContent: 'center',
  },
});
