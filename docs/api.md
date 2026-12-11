# API

A documentação interativa completa fica em http://localhost:8000/docs. Este arquivo resume
os endpoints e as convenções.

## Convenções

- Autenticação: header `Authorization: Bearer <access_token>`.
- Erros de regra de negócio seguem um formato único:

```json
{ "error": { "code": "email_already_registered", "message": "Este e-mail já está cadastrado." } }
```

| HTTP | Quando |
|---|---|
| 401 | Credenciais ou token inválidos (`invalid_credentials`, `invalid_token`) |
| 403 | Autenticado, mas sem permissão (ex.: rota de administrador) |
| 404 | Recurso não existe **ou** o usuário não tem acesso a ele |
| 409 | Conflito (ex.: `email_already_registered`) |
| 422 | Dados inválidos (`validation_error`, `weak_password` ou validação do corpo) |

## Endpoints

| Método | Rota | Auth | Descrição |
|---|---|---|---|
| GET  | `/health` | — | Status da API e do banco (503 se o banco estiver fora) |
| POST | `/auth/register` | — | Cadastra usuário `{email, name, password, plan_code?}` → 201; já cria a assinatura |
| POST | `/auth/login` | — | `{email, password}` → par de tokens |
| POST | `/auth/refresh` | — | `{refresh_token}` → novo par de tokens (rotação) |
| POST | `/auth/logout` | — | `{refresh_token}` → 204; encerra a sessão |
| GET  | `/users/me` | Bearer | Dados do usuário autenticado |
| GET  | `/users/me/subscription` | Bearer | Assinatura atual com o plano |
| GET  | `/users/me/usage` | Bearer | Fazendas e câmeras usadas × limite do plano |
| GET  | `/farms` | Bearer | Fazendas de quem pergunta, com `camera_count` |
| POST | `/farms` | Bearer | Cria fazenda `{name, latitude, longitude, description?}` (confere limite do plano) |
| GET  | `/farms/{id}` | Bearer | Detalhe da fazenda |
| PATCH | `/farms/{id}` | Titular | Atualização parcial |
| DELETE | `/farms/{id}` | Titular | Remove a fazenda **e todas as câmeras dela** |
| GET  | `/farms/{id}/cameras` | Bearer | Câmeras da fazenda |
| POST | `/farms/{id}/cameras` | Titular | Cria câmera (confere limite do plano) |
| GET  | `/cameras/{id}` | Bearer | Detalhe da câmera |
| PATCH | `/cameras/{id}` | Titular | Atualização parcial; `credentials: null` remove usuário/senha |
| DELETE | `/cameras/{id}` | Titular | Remove a câmera |
| POST | `/collaborators/invitations` | Titular | Convida `{email, farm_ids?, camera_ids?}` (confere limite do plano) |
| GET  | `/collaborators/invitations` | Titular | Convites pendentes e válidos |
| DELETE | `/collaborators/invitations/{id}` | Titular | Cancela convite |
| POST | `/invitations/accept` | Convidado | `{token}`; precisa estar logado com o e-mail do convite |
| GET  | `/collaborators` | Titular | Colaboradores com os acessos concedidos |
| GET  | `/collaborators/{user_id}` | Titular | Um colaborador |
| DELETE | `/collaborators/{user_id}` | Titular | Remove colaborador e revoga todos os acessos |
| PUT / DELETE | `/collaborators/{user_id}/farms/{farm_id}` | Titular | Concede/revoga a fazenda inteira |
| PUT / DELETE | `/collaborators/{user_id}/cameras/{camera_id}` | Titular | Concede/revoga uma câmera |
| GET  | `/plans` | — | Vitrine: planos ativos e públicos, na ordem de exibição |
| GET  | `/plans/{id}` | — | Um plano ativo (inclusive privado, via link direto) |
| GET  | `/admin/plans` | Admin | Todos os planos, inclusive privados e arquivados |
| GET  | `/admin/plans/{id}` | Admin | Um plano, inclusive arquivado |
| POST | `/admin/plans` | Admin | Cria plano |
| PATCH | `/admin/plans/{id}` | Admin | Atualização parcial (só os campos enviados) |
| POST | `/admin/plans/{id}/archive` | Admin | Arquiva: sai da vitrine e não aceita novas assinaturas |
| POST | `/admin/plans/{id}/restore` | Admin | Reativa um plano arquivado |

## Planos

| Campo | Tipo | Observação |
|---|---|---|
| `code` | texto | Identificador estável (`a-z`, `0-9`, `-`). **Não pode ser alterado.** |
| `name` | texto | Até 100 caracteres |
| `description` | texto | Até 1000 caracteres |
| `icon` | texto ou null | Nome de ícone (ex.: Lucide `flame`) ou URL; o front decide como renderizar |
| `price_cents` | inteiro | Preço em centavos. A resposta também traz `price` formatado (`"99.00"`) |
| `currency` | texto | ISO 4217, padrão `BRL` |
| `billing_period` | `monthly` \| `yearly` | Ciclo de cobrança |
| `trial_days` | inteiro | 0–365. Com teste, a assinatura nasce como `trialing` |
| `max_farms`, `max_cameras`, `max_collaborators` | inteiro ou null | **null = ilimitado** |
| `features` | lista de texto | Até 20 itens exibidos no card do plano |
| `is_public` | booleano | `false` = fora da vitrine, mas contratável por link/código |
| `is_highlighted` | booleano | Destaque visual ("mais escolhido") |
| `contact_only` | booleano | Plano consultivo: aparece na vitrine, mas o cadastro com ele é recusado (`plan_unavailable`); o app leva ao especialista |
| `sort_order` | inteiro | Ordem na vitrine |

Regras:

- **Preço congelado**: a assinatura guarda o preço da contratação. Mudar `price_cents` só afeta
  novas assinaturas.
- **Limites vivos**: mudar um limite vale na hora para todos os assinantes do plano.
- **Excluir = arquivar**: planos não são apagados (há assinaturas ligadas a eles). O plano padrão
  do cadastro (`DEFAULT_PLAN_CODE`, padrão `standard`) não pode ser arquivado.
- No `PATCH`, campo não enviado não muda; `null` só é aceito em `icon` e nos limites.

## Fazendas e câmeras

- Recurso de outro usuário responde **404**, como se não existisse.
- **Limites**: `max_farms` conta as fazendas do titular; `max_cameras` conta as câmeras somando
  todas as fazendas dele. Ao passar do limite: **403** com `plan_limit_reached`. Se o plano for
  reduzido abaixo do uso atual, nada é apagado, só novos cadastros ficam bloqueados.
- **Câmera**: `camera_type` (`fixed`, `ptz`, `thermal`), `stream_url` (`rtsp`, `rtsps`, `http`,
  `https`, **sem usuário/senha na URL**), `status` (`active`/`inactive`), `heading_degrees`
  (0–360, a partir do norte), `field_of_view_degrees`, posição própria opcional
  (`latitude`/`longitude`).
- **Credenciais da câmera**: enviadas em `credentials: {username, password}`. A senha é cifrada
  (Fernet, chave `CAMERA_CREDENTIALS_KEY`) e **nunca** volta na API; a resposta traz só
  `has_credentials` e `username`.

## Colaboradores e acesso

Quem pode ver o quê (da regra mais ampla para a mais específica):

| Vínculo com a fazenda | `access` | Vê a fazenda | Vê câmeras | Altera |
|---|---|---|---|---|
| Titular | `owner` | sim | todas | sim |
| Colaborador com acesso à fazenda | `full` | sim | todas, inclusive as criadas depois | não (403) |
| Colaborador com acesso só a câmeras | `partial` | sim | só as liberadas | não (403) |
| Nenhum | — | não (404) | não (404) | não (404) |

- **Convite**: o titular convida por e-mail, opcionalmente já com fazendas/câmeras a liberar. O
  convite vale 7 dias, é de uso único e só pode ser aceito por quem estiver logado com o mesmo
  e-mail (quem não tem conta se cadastra antes). Fora de produção, a resposta traz
  `dev_accept_token` porque ainda não há envio de e-mail (o stub só registra no log).
- **Limite**: `max_collaborators` conta colaboradores ativos **mais convites pendentes**.
- **Colaborador não vê** `has_credentials`/`username` das câmeras (vêm `null`).
- Um colaborador pode ser titular das próprias fazendas ao mesmo tempo; `GET /farms` lista
  primeiro as próprias, depois as compartilhadas.

## Tokens

- **Access token**: JWT HS256, válido por 15 minutos (`ACCESS_TOKEN_TTL_MINUTES`).
- **Refresh token**: string aleatória opaca, válida por 7 dias (`REFRESH_TOKEN_TTL_DAYS`).
  No banco fica só o hash SHA-256.
- **Rotação**: cada `/auth/refresh` invalida o refresh usado e devolve um novo. Se um refresh
  já usado for apresentado de novo, a sessão inteira daquele login é revogada (detecção de roubo)
  e o usuário precisa entrar de novo. Outras sessões do mesmo usuário não são afetadas.
- **Senhas**: argon2id, de 8 a 128 caracteres. O login responde igual (e com tempo parecido)
  para e-mail inexistente e senha errada.
