import { Ionicons } from '@expo/vector-icons';
import { StyleSheet, Text, View } from 'react-native';

import { Button, Card, DemoBanner, Header, Screen } from '@/components/ui';
import { colors, radius, spacing } from '@/lib/theme';
import { demoReportSummary, demoWeeklyOccurrences } from '@/mocks/alerts';

const CHART_HEIGHT = 120;

export default function Reports() {
  const max = Math.max(...demoWeeklyOccurrences.map((d) => d.value), 1);
  return (
    <Screen>
      <Header title="Relatórios" />
      <DemoBanner text="Demonstração: os relatórios dependem dos alertas, que ainda não estão no backend." />

      <Card style={{ paddingVertical: spacing.md }}>
        <Text style={s.muted}>Período</Text>
        <Text style={s.period}>Últimos 7 dias</Text>
      </Card>

      <View style={s.stats}>
        {[
          { label: 'Ocorrências', value: demoReportSummary.occurrences, icon: 'flame' as const, color: colors.primary },
          { label: 'Em análise', value: demoReportSummary.analyzing, icon: 'warning-outline' as const, color: colors.warning },
          { label: 'Resolvidas', value: demoReportSummary.resolved, icon: 'checkmark' as const, color: colors.success },
        ].map((item) => (
          <View key={item.label} style={s.stat}>
            <Ionicons name={item.icon} size={26} color={item.color} />
            <Text style={s.statValue}>{item.value}</Text>
            <Text style={s.statLabel}>{item.label}</Text>
          </View>
        ))}
      </View>

      <Card>
        <Text style={s.chartTitle}>Evolução de ocorrências</Text>
        <View style={s.chart} accessibilityLabel="Gráfico de ocorrências por dia">
          {demoWeeklyOccurrences.map((d) => (
            <View key={d.day} style={s.col}>
              <Text style={s.value}>{d.value}</Text>
              <View style={[s.bar, { height: (d.value / max) * CHART_HEIGHT }]} />
              <Text style={s.day}>{d.day}</Text>
            </View>
          ))}
        </View>
      </Card>

      <Button title="Gerar relatório (PDF)" icon="document-text-outline" variant="outline" disabled />
    </Screen>
  );
}

const s = StyleSheet.create({
  muted: { color: colors.textMuted, fontSize: 13 },
  period: { color: colors.text, fontSize: 16, fontWeight: '600' },
  stats: { flexDirection: 'row', gap: spacing.md },
  stat: { flex: 1, backgroundColor: colors.surface, borderRadius: radius.lg, alignItems: 'center', padding: spacing.md, gap: 2 },
  statValue: { color: colors.text, fontSize: 20, fontWeight: '800' },
  statLabel: { color: colors.text, fontSize: 12 },
  chartTitle: { color: colors.text, fontSize: 17, fontWeight: '700' },
  chart: { flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'space-between', height: CHART_HEIGHT + 44 },
  col: { alignItems: 'center', gap: 4, flex: 1 },
  value: { color: colors.textMuted, fontSize: 11 },
  bar: { width: 14, borderRadius: 7, backgroundColor: colors.primary, minHeight: 4 },
  day: { color: colors.textMuted, fontSize: 11 },
});
