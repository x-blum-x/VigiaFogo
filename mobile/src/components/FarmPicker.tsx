import { Ionicons } from '@expo/vector-icons';
import { useState } from 'react';
import { Modal, Pressable, StyleSheet, Text, View } from 'react-native';

import type { AccessLevel } from '@/api/types';
import { useFarm } from '@/lib/FarmContext';
import { colors, radius, spacing } from '@/lib/theme';

const ACCESS_LABEL: Record<AccessLevel, string> = {
  owner: 'Titular',
  full: 'Colaborador',
  partial: 'Acesso parcial',
};

/** Seletor de fazenda do topo (Home). Mostra o nível de acesso em fazendas compartilhadas. */
export function FarmPicker() {
  const { farms, farm, select } = useFarm();
  const [open, setOpen] = useState(false);
  if (!farm) return null;

  return (
    <>
      <Pressable style={s.trigger} onPress={() => setOpen(true)} accessibilityRole="button" accessibilityLabel="Trocar fazenda">
        <Text style={s.triggerText} numberOfLines={1}>
          {farm.name}
        </Text>
        {farm.access !== 'owner' && <Text style={s.access}>{ACCESS_LABEL[farm.access]}</Text>}
        <Ionicons name="chevron-down" size={18} color={colors.text} />
      </Pressable>

      <Modal visible={open} transparent animationType="fade" onRequestClose={() => setOpen(false)}>
        <Pressable style={s.backdrop} onPress={() => setOpen(false)}>
          <View style={s.sheet}>
            <Text style={s.sheetTitle}>Suas fazendas</Text>
            {farms.map((f) => (
              <Pressable
                key={f.id}
                style={s.option}
                onPress={() => {
                  select(f.id);
                  setOpen(false);
                }}
              >
                <View style={{ flex: 1 }}>
                  <Text style={s.optionText}>{f.name}</Text>
                  <Text style={s.optionSub}>
                    {ACCESS_LABEL[f.access]} · {f.camera_count} câmera(s)
                  </Text>
                </View>
                {f.id === farm.id && <Ionicons name="checkmark" size={20} color={colors.primary} />}
              </Pressable>
            ))}
          </View>
        </Pressable>
      </Modal>
    </>
  );
}

const s = StyleSheet.create({
  trigger: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: spacing.sm,
    backgroundColor: colors.surface,
    borderRadius: radius.md,
    paddingHorizontal: spacing.lg,
    minHeight: 46,
  },
  triggerText: { flex: 1, color: colors.text, fontSize: 16, fontWeight: '600' },
  access: { color: colors.primary, fontSize: 12, fontWeight: '700' },
  backdrop: { flex: 1, backgroundColor: 'rgba(0,0,0,0.6)', justifyContent: 'flex-end' },
  sheet: {
    backgroundColor: colors.surface,
    borderTopLeftRadius: radius.xl,
    borderTopRightRadius: radius.xl,
    padding: spacing.xl,
    gap: spacing.sm,
  },
  sheetTitle: { color: colors.text, fontSize: 18, fontWeight: '700', marginBottom: spacing.sm },
  option: { flexDirection: 'row', alignItems: 'center', paddingVertical: spacing.md },
  optionText: { color: colors.text, fontSize: 16, fontWeight: '600' },
  optionSub: { color: colors.textMuted, fontSize: 13 },
});
