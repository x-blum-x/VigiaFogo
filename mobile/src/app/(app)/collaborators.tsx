import * as Clipboard from 'expo-clipboard';
import { useState } from 'react';
import { Pressable, StyleSheet, Text, View } from 'react-native';

import { collaboratorsApi } from '@/api/endpoints';
import { Button, Card, EmptyState, ErrorText, Header, ListRow, Screen, TextField } from '@/components/ui';
import { confirmAction } from '@/lib/confirm';
import { useFarm } from '@/lib/FarmContext';
import { colors, radius, spacing } from '@/lib/theme';
import { useFocusData } from '@/lib/useAsync';

/** Usuários e Permissões: convidar colaboradores e ver/remover os atuais. */
export default function Collaborators() {
  const { farms, farm } = useFarm();
  const ownFarms = farms.filter((f) => f.access === 'owner');
  const { data, error, reload } = useFocusData(async () => {
    const [collaborators, invitations] = await Promise.all([collaboratorsApi.list(), collaboratorsApi.invitations()]);
    return { collaborators, invitations };
  });

  const [email, setEmail] = useState('');
  const [farmIds, setFarmIds] = useState<string[]>(farm?.access === 'owner' ? [farm.id] : []);
  const [token, setToken] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [sending, setSending] = useState(false);

  const farmName = (id: string) => farms.find((f) => f.id === id)?.name ?? 'Fazenda';

  async function invite() {
    setSending(true);
    setFormError(null);
    try {
      const created = await collaboratorsApi.invite({ email: email.trim(), farm_ids: farmIds });
      setToken(created.dev_accept_token ?? null);
      setEmail('');
      await reload();
    } catch (e) {
      setFormError(e instanceof Error ? e.message : 'Erro ao convidar');
    } finally {
      setSending(false);
    }
  }

  return (
    <Screen>
      <Header title="Usuários e Permissões" />
      <ErrorText message={error} />

      {ownFarms.length > 0 && (
        <Card>
          <Text style={s.section}>Convidar colaborador</Text>
          <TextField icon="mail-outline" placeholder="E-mail do colaborador" keyboardType="email-address" value={email} onChangeText={setEmail} />
          <Text style={s.label}>Liberar fazendas inteiras</Text>
          <View style={s.chips}>
            {ownFarms.map((f) => {
              const on = farmIds.includes(f.id);
              return (
                <Pressable
                  key={f.id}
                  onPress={() => setFarmIds((ids) => (on ? ids.filter((x) => x !== f.id) : [...ids, f.id]))}
                  style={[s.chip, on && s.chipOn]}
                >
                  <Text style={[s.chipText, on && { color: '#1A0D00' }]}>{f.name}</Text>
                </Pressable>
              );
            })}
          </View>
          <Text style={s.hint}>O colaborador só visualiza. Convites pendentes contam no limite do plano.</Text>
          <ErrorText message={formError} />
          <Button title="Enviar convite" icon="send-outline" onPress={invite} loading={sending} disabled={!email.trim()} />
          {token && (
            <View style={s.token}>
              <Text style={s.tokenTitle}>Token do convite (ambiente de desenvolvimento)</Text>
              <Text style={s.tokenText} selectable>
                {token}
              </Text>
              <Button title="Copiar token" variant="outline" icon="copy-outline" onPress={() => void Clipboard.setStringAsync(token)} />
              <Text style={s.hint}>Sem envio de e-mail ainda: o convidado cola este token em “Aceitar convite”.</Text>
            </View>
          )}
        </Card>
      )}

      <Text style={s.section}>Colaboradores</Text>
      {data?.collaborators.length === 0 ? (
        <EmptyState icon="people-outline" title="Nenhum colaborador" text="Convide pessoas da equipe para acompanhar as câmeras." />
      ) : (
        <Card style={{ paddingVertical: spacing.xs }}>
          {data?.collaborators.map((c) => (
            <ListRow
              key={c.id}
              icon="person-circle-outline"
              title={c.name}
              subtitle={[
                c.email,
                c.farm_ids.length ? c.farm_ids.map(farmName).join(', ') : null,
                c.camera_ids.length ? `${c.camera_ids.length} câmera(s)` : null,
              ]
                .filter(Boolean)
                .join(' · ')}
              right={
                <Pressable
                  hitSlop={8}
                  onPress={async () => {
                    if (await confirmAction('Remover colaborador', `Remover ${c.name} e todos os acessos?`, 'Remover')) {
                      await collaboratorsApi.remove(c.id);
                      await reload();
                    }
                  }}
                >
                  <Text style={s.remove}>Remover</Text>
                </Pressable>
              }
            />
          ))}
        </Card>
      )}

      {!!data?.invitations.length && (
        <>
          <Text style={s.section}>Convites pendentes</Text>
          <Card style={{ paddingVertical: spacing.xs }}>
            {data.invitations.map((i) => (
              <ListRow
                key={i.id}
                icon="hourglass-outline"
                title={i.email}
                subtitle={`Expira em ${new Date(i.expires_at).toLocaleDateString('pt-BR')}`}
                right={
                  <Pressable
                    hitSlop={8}
                    onPress={async () => {
                      await collaboratorsApi.revokeInvitation(i.id);
                      await reload();
                    }}
                  >
                    <Text style={s.remove}>Cancelar</Text>
                  </Pressable>
                }
              />
            ))}
          </Card>
        </>
      )}
    </Screen>
  );
}

const s = StyleSheet.create({
  section: { color: colors.text, fontSize: 17, fontWeight: '700' },
  label: { color: colors.textMuted, fontSize: 13, fontWeight: '600' },
  hint: { color: colors.textFaint, fontSize: 12 },
  chips: { flexDirection: 'row', flexWrap: 'wrap', gap: spacing.sm },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: spacing.md, paddingVertical: 6 },
  chipOn: { backgroundColor: colors.primary, borderColor: colors.primary },
  chipText: { color: colors.text, fontWeight: '600', fontSize: 13 },
  token: { gap: spacing.sm, backgroundColor: colors.surfaceAlt, borderRadius: radius.md, padding: spacing.md },
  tokenTitle: { color: colors.warning, fontWeight: '700', fontSize: 13 },
  tokenText: { color: colors.text, fontFamily: 'monospace', fontSize: 13 },
  remove: { color: colors.danger, fontWeight: '700' },
});
