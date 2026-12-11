# 0007: Planos editáveis por admin e preço congelado na assinatura

**Status:** aceita

## Contexto

Os planos (Standard, Médium, Premium) precisam ser ajustados sem deploy: preço, limites, textos e
ícone. Ao mesmo tempo, quem já assinou não pode ter o preço alterado sem aviso.

## Decisão

- Planos ficam no banco e são editados por **administradores da plataforma** via `/admin/plans`.
- `code` é imutável: é a identidade usada pela carga inicial e pelo cadastro (`plan_code`).
- A **carga inicial** só cria os planos que não existem. Nunca sobrescreve edições.
- **Preço congelado**: a assinatura guarda `price_cents` e `currency` da contratação.
- **Limites vivos**: limites são lidos do plano vigente. Reduzir um limite não apaga nada, só bloqueia
  novos cadastros.
- **Arquivar em vez de apagar**: a FK `subscriptions.plan_id` é `RESTRICT`. O plano padrão do
  cadastro não pode ser arquivado.
- Preço em **centavos inteiros**, nunca ponto flutuante.

## Consequências

- O negócio ajusta planos sem envolver desenvolvimento.
- Mudar um limite afeta todos os assinantes imediatamente, o que é intencional mas precisa de
  comunicação.
- Ainda não existe troca de plano pelo usuário (upgrade/downgrade) nem cobrança. Os dois entram
  numa fase de pagamentos.
