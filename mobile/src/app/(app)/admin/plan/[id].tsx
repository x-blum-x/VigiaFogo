import { Redirect, router, useLocalSearchParams } from 'expo-router';
import { useEffect, useState } from 'react';
import { Pressable, StyleSheet, Switch, Text, View } from 'react-native';

import { adminPlansApi, type PlanInput } from '@/api/endpoints';
import type { AdminPlan } from '@/api/types';
import { useAuth } from '@/auth/AuthContext';
import { PLAN_ICON_CHOICES, PlanIcon } from '@/components/PlanIcon';
import { PlanCard } from '@/components/PlanCard';
import { Button, Card, ErrorText, Header, Loading, Screen, TextField } from '@/components/ui';
import { confirmAction } from '@/lib/confirm';
import { colors, radius, spacing } from '@/lib/theme';

const toText = (n: number | null) => (n === null ? '' : String(n));
const toLimit = (v: string) => (v.trim() === '' ? null : Number(v));

interface Form {
  code: string;
  name: string;
  description: string;
  icon: string;
  price: string; // em reais
  trial_days: string;
  max_farms: string;
  max_cameras: string;
  max_collaborators: string;
  features: string; // um por linha
  is_public: boolean;
  is_highlighted: boolean;
  contact_only: boolean;
  sort_order: string;
}

const EMPTY: Form = {
  code: '',
  name: '',
  description: '',
  icon: 'sprout',
  price: '0',
  trial_days: '0',
  max_farms: '',
  max_cameras: '',
  max_collaborators: '',
  features: '',
  is_public: true,
  is_highlighted: false,
  contact_only: false,
  sort_order: '50',
};

function fromPlan(p: AdminPlan): Form {
  return {
    code: p.code,
    name: p.name,
    description: p.description,
    icon: p.icon ?? 'sprout',
    price: (p.price_cents / 100).toFixed(2),
    trial_days: String(p.trial_days),
    max_farms: toText(p.limits.max_farms),
    max_cameras: toText(p.limits.max_cameras),
    max_collaborators: toText(p.limits.max_collaborators),
    features: p.features.join('\n'),
    is_public: p.is_public,
    is_highlighted: p.is_highlighted,
    contact_only: p.contact_only,
    sort_order: String(p.sort_order),
  };
}

function toInput(f: Form): PlanInput {
  return {
    name: f.name.trim(),
    description: f.description.trim(),
    icon: f.icon,
    price_cents: Math.round(Number(f.price.replace(',', '.')) * 100),
    trial_days: Number(f.trial_days || 0),
    max_farms: toLimit(f.max_farms),
    max_cameras: toLimit(f.max_cameras),
    max_collaborators: toLimit(f.max_collaborators),
    features: f.features.split('\n').map((x) => x.trim()).filter(Boolean),
    is_public: f.is_public,
    is_highlighted: f.is_highlighted,
    contact_only: f.contact_only,
    sort_order: Number(f.sort_order || 0),
  };
}

function Toggle({ label, hint, value, onChange }: { label: string; hint: string; value: boolean; onChange: (v: boolean) => void }) {
  return (
    <View style={s.toggle}>
      <View style={{ flex: 1 }}>
        <Text style={s.toggleLabel}>{label}</Text>
        <Text style={s.hint}>{hint}</Text>
      </View>
      <Switch value={value} onValueChange={onChange} trackColor={{ true: colors.primary, false: colors.border }} />
    </View>
  );
}

/** Criação (id = "new") e edição de plano pelo administrador, com pré-visualização do card. */
export default function AdminPlanForm() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const isNew = id === 'new';
  const { user } = useAuth();
  const [plan, setPlan] = useState<AdminPlan | null>(null);
  const [form, setForm] = useState<Form>(EMPTY);
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (isNew) return;
    adminPlansApi
      .get(id)
      .then((p) => {
        setPlan(p);
        setForm(fromPlan(p));
      })
      .catch((e) => setError(e instanceof Error ? e.message : 'Erro'))
      .finally(() => setLoading(false));
  }, [id, isNew]);

  if (!user?.is_admin) return <Redirect href="/home" />;
  if (loading) return <Loading />;

  const set = <K extends keyof Form>(key: K) => (value: Form[K]) => setForm((f) => ({ ...f, [key]: value }));
  const input = toInput(form);
  const invalidNumber = [input.price_cents, input.trial_days, input.max_farms, input.max_cameras, input.max_collaborators, input.sort_order].some(
    (n) => n !== null && n !== undefined && Number.isNaN(n),
  );

  async function save() {
    if (invalidNumber) return setError('Preço, dias de teste, limites e ordem devem ser números.');
    setSaving(true);
    setError(null);
    try {
      if (isNew) await adminPlansApi.create({ ...input, code: form.code.trim().toLowerCase() });
      else await adminPlansApi.update(id, input);
      router.back();
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erro ao salvar');
    } finally {
      setSaving(false);
    }
  }

  async function toggleArchive() {
    if (!plan) return;
    if (plan.is_active && !(await confirmAction('Arquivar plano', 'O plano sai da vitrine e não aceita novas assinaturas. Assinantes atuais continuam.', 'Arquivar'))) return;
    try {
      const updated = plan.is_active ? await adminPlansApi.archive(plan.id) : await adminPlansApi.restore(plan.id);
      setPlan(updated);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Erro');
    }
  }

  const preview = {
    ...(plan ?? ({} as AdminPlan)),
    id: plan?.id ?? 'preview',
    code: form.code,
    name: input.name || 'Nome do plano',
    description: input.description || 'Descrição do plano',
    icon: form.icon,
    price_cents: Number.isNaN(input.price_cents) ? 0 : input.price_cents!,
    currency: 'BRL',
    billing_period: plan?.billing_period ?? 'monthly',
    trial_days: Number.isNaN(input.trial_days) ? 0 : input.trial_days!,
    features: input.features ?? [],
    is_highlighted: form.is_highlighted,
    contact_only: form.contact_only,
  } as AdminPlan;

  return (
    <Screen>
      <Header title={isNew ? 'Novo plano' : `Editar ${plan?.name ?? ''}`} />

      <Text style={s.label}>Pré-visualização na vitrine</Text>
      <PlanCard plan={preview} onPress={() => undefined} />

      <Card>
        {isNew ? (
          <TextField label="Código (fixo, não muda depois)" placeholder="enterprise" value={form.code} onChangeText={set('code')} />
        ) : (
          <Text style={s.hint}>Código: {plan?.code} (não pode ser alterado)</Text>
        )}
        <TextField label="Nome" value={form.name} onChangeText={set('name')} autoCapitalize="words" />
        <TextField label="Descrição" value={form.description} onChangeText={set('description')} autoCapitalize="sentences" multiline />

        <Text style={s.label}>Ícone</Text>
        <View style={s.icons}>
          {PLAN_ICON_CHOICES.map((name) => (
            <Pressable key={name} onPress={() => set('icon')(name)} style={[s.iconOption, form.icon === name && s.iconOn]} accessibilityLabel={`Ícone ${name}`}>
              <PlanIcon name={name} size={44} />
            </Pressable>
          ))}
        </View>

        <View style={s.row}>
          <View style={s.flex}>
            <TextField label="Preço mensal (R$)" value={form.price} onChangeText={set('price')} keyboardType="decimal-pad" />
          </View>
          <View style={s.flex}>
            <TextField label="Dias de teste" value={form.trial_days} onChangeText={set('trial_days')} keyboardType="number-pad" />
          </View>
        </View>

        <Text style={s.label}>Limites (vazio = ilimitado)</Text>
        <View style={s.row}>
          <View style={s.flex}>
            <TextField label="Fazendas" placeholder="∞" value={form.max_farms} onChangeText={set('max_farms')} keyboardType="number-pad" />
          </View>
          <View style={s.flex}>
            <TextField label="Câmeras" placeholder="∞" value={form.max_cameras} onChangeText={set('max_cameras')} keyboardType="number-pad" />
          </View>
          <View style={s.flex}>
            <TextField label="Colaborad." placeholder="∞" value={form.max_collaborators} onChangeText={set('max_collaborators')} keyboardType="number-pad" />
          </View>
        </View>

        <TextField label="Destaques do card (um por linha)" value={form.features} onChangeText={set('features')} multiline autoCapitalize="sentences" style={{ minHeight: 90, textAlignVertical: 'top' }} />
        <TextField label="Ordem na vitrine" value={form.sort_order} onChangeText={set('sort_order')} keyboardType="number-pad" />

        <Toggle label="Público" hint="Aparece na vitrine de planos" value={form.is_public} onChange={set('is_public')} />
        <Toggle label="Mais escolhido" hint="Borda laranja e selo de destaque" value={form.is_highlighted} onChange={set('is_highlighted')} />
        <Toggle label="Sob consulta" hint="Não contratável no app; leva ao especialista" value={form.contact_only} onChange={set('contact_only')} />
      </Card>

      <ErrorText message={error} />
      <Button title={isNew ? 'Criar plano' : 'Salvar alterações'} onPress={save} loading={saving} disabled={!form.name.trim() || (isNew && !form.code.trim())} />
      {plan && (
        <Button
          title={plan.is_active ? 'Arquivar plano' : 'Restaurar plano'}
          variant={plan.is_active ? 'danger' : 'outline'}
          icon={plan.is_active ? 'archive-outline' : 'refresh'}
          onPress={toggleArchive}
        />
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  flex: { flex: 1 },
  row: { flexDirection: 'row', gap: spacing.sm },
  label: { color: colors.textMuted, fontSize: 13, fontWeight: '600' },
  hint: { color: colors.textFaint, fontSize: 12 },
  icons: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  iconOption: { borderRadius: radius.md, borderWidth: 2, borderColor: 'transparent' },
  iconOn: { borderColor: colors.primary },
  toggle: { flexDirection: 'row', alignItems: 'center', gap: spacing.md },
  toggleLabel: { color: colors.text, fontSize: 15, fontWeight: '600' },
});
