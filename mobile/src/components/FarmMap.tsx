import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import MapView, { Marker, Polygon } from 'react-native-maps';

import { areaOutline, regionFor, type MapCamera, type Point } from '@/lib/geo';
import { colors } from '@/lib/theme';

export interface FarmMapProps {
  points: MapCamera[];
  fire?: Point | null;
}

/** Mapa de satélite (Android/iOS). No navegador é usado FarmMap.web.tsx. */
export function FarmMap({ points, fire }: FarmMapProps) {
  const outline = areaOutline(points);
  return (
    <MapView style={StyleSheet.absoluteFill} mapType="satellite" initialRegion={regionFor(outline.length ? outline : points)}>
      {outline.length > 2 && (
        <Polygon coordinates={outline} strokeColor="#39FF14" strokeWidth={3} fillColor="rgba(57,255,20,0.10)" />
      )}
      {points.map((p) => (
        <Marker
          key={p.camera.id}
          coordinate={p}
          title={p.camera.name}
          onCalloutPress={() => router.push({ pathname: '/camera/[id]', params: { id: p.camera.id } })}
        >
          <View style={s.camera}>
            <Ionicons name="videocam" size={18} color={colors.text} />
          </View>
        </Marker>
      ))}
      {fire && (
        <Marker coordinate={fire} title="Foco de incêndio (demonstração)">
          <View style={s.fire}>
            <Ionicons name="flame" size={26} color={colors.warning} />
          </View>
        </Marker>
      )}
    </MapView>
  );
}

const s = StyleSheet.create({
  camera: {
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
