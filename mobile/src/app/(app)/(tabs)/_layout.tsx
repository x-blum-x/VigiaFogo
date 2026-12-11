import { Ionicons } from '@expo/vector-icons';
import { Tabs } from 'expo-router';

import type { IconName } from '@/components/ui';
import { colors } from '@/lib/theme';

const TABS: { name: string; title: string; icon: IconName; iconActive: IconName }[] = [
  { name: 'home', title: 'Início', icon: 'home-outline', iconActive: 'home' },
  { name: 'cameras', title: 'Câmeras', icon: 'videocam-outline', iconActive: 'videocam' },
  { name: 'map', title: 'Mapa', icon: 'map-outline', iconActive: 'map' },
  { name: 'alerts', title: 'Alertas', icon: 'notifications-outline', iconActive: 'notifications' },
  { name: 'more', title: 'Mais', icon: 'menu-outline', iconActive: 'menu' },
];

export default function TabLayout() {
  return (
    <Tabs
      screenOptions={{
        headerShown: false,
        tabBarActiveTintColor: colors.primary,
        tabBarInactiveTintColor: colors.textMuted,
        tabBarStyle: { backgroundColor: colors.background, borderTopColor: colors.border },
        tabBarLabelStyle: { fontSize: 11, fontWeight: '600' },
        sceneStyle: { backgroundColor: colors.background },
      }}
    >
      {TABS.map((tab) => (
        <Tabs.Screen
          key={tab.name}
          name={tab.name}
          options={{
            title: tab.title,
            tabBarIcon: ({ color, focused, size }) => (
              <Ionicons name={focused ? tab.iconActive : tab.icon} size={size} color={String(color)} />
            ),
          }}
        />
      ))}
    </Tabs>
  );
}
