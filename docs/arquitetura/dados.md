# Arquitetura de dados

Fonte da verdade: os modelos em
[`persistence/models.py`](../../backend/src/vigiafogo/adapters/outbound/persistence/models.py) e as
migrações em [`backend/migrations/versions/`](../../backend/migrations/versions/).

## Diagrama entidade-relacionamento

```mermaid
erDiagram
    users ||--o{ refresh_tokens : "tem sessões"
    users ||--o{ subscriptions : "assina"
    plans ||--o{ subscriptions : "é assinado em"
    users ||--o{ farms : "é titular de"
    farms ||--o{ cameras : "tem"
    users ||--o{ invitations : "envia"
    users ||--o{ collaborations : "titular"
    users ||--o{ collaborations : "colaborador"
    farms ||--o{ farm_access : "liberada para"
    users ||--o{ farm_access : "recebe"
    cameras ||--o{ camera_access : "liberada para"
    users ||--o{ camera_access : "recebe"

    users {
        uuid id PK
        string email UK
        string name
        string password_hash "argon2id"
        string status "active | disabled"
        bool is_admin
        datetime created_at
    }
    refresh_tokens {
        uuid id PK
        uuid user_id FK
        uuid family_id "sessão (rotação)"
        string token_hash UK "SHA-256"
        datetime expires_at
        datetime revoked_at "nulo = válido"
    }
    plans {
        uuid id PK
        string code UK "imutável"
        string name
        int price_cents
        string currency
        string billing_period
        int trial_days
        int max_farms "nulo = ilimitado"
        int max_cameras "nulo = ilimitado"
        int max_collaborators "nulo = ilimitado"
        json features
        bool is_public
        bool contact_only "consultivo"
        bool is_active "false = arquivado"
    }
    subscriptions {
        uuid id PK
        uuid user_id FK
        uuid plan_id FK "RESTRICT"
        string status "trialing | active | canceled"
        int price_cents "congelado"
        datetime trial_ends_at
    }
    farms {
        uuid id PK
        uuid owner_id FK
        string name
        float latitude
        float longitude
    }
    cameras {
        uuid id PK
        uuid farm_id FK
        string name
        string camera_type "fixed | ptz | thermal"
        string stream_url "sem credenciais"
        string status "active | inactive"
        float heading_degrees
        float field_of_view_degrees
        string username
        text encrypted_password "Fernet"
    }
    invitations {
        uuid id PK
        uuid owner_id FK
        string email
        string token_hash UK
        string status "pending | accepted | revoked"
        json farm_ids
        json camera_ids
        datetime expires_at
    }
    collaborations {
        uuid id PK
        uuid owner_id FK
        uuid collaborator_id FK
    }
    farm_access {
        uuid id PK
        uuid farm_id FK
        uuid user_id FK
        string role "viewer"
    }
    camera_access {
        uuid id PK
        uuid camera_id FK
        uuid user_id FK
    }
```

## Dicionário das tabelas

Convenções que valem para todas as tabelas:

- **IDs** são UUID gerados pela aplicação (não pelo banco), então a entidade existe com ID antes de ser gravada.
- **Datas** são gravadas em UTC com fuso. O tipo `UTCDateTime` devolve datetime com fuso inclusive
  no SQLite, que não guarda fuso.
- **Nenhum tipo exclusivo de um banco**: UUID, JSON, Float e Boolean são tipos portáveis do SQLAlchemy.
- **Chaves estrangeiras** estão ativas desde o início (no SQLite via `PRAGMA foreign_keys=ON`).

### `users`

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| `id` | UUID | não | PK |
| `email` | varchar(320) | não | Único, sempre minúsculo e sem espaços |
| `name` | varchar(200) | não | Nome de exibição |
| `password_hash` | varchar(255) | não | Hash argon2id (nunca a senha) |
| `status` | varchar(20) | não | `active` ou `disabled` (desativado não loga) |
| `is_admin` | boolean | não | Administrador da plataforma (edita planos) |
| `created_at` | timestamptz | não | |

### `refresh_tokens`

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| `id` | UUID | não | PK |
| `user_id` | UUID | não | FK `users`, `ON DELETE CASCADE` |
| `family_id` | UUID | não | Identifica a sessão (um login). Todas as rotações herdam a família. Indexado |
| `token_hash` | varchar(64) | não | SHA-256 do token entregue ao cliente. Único |
| `expires_at` | timestamptz | não | Validade (padrão 7 dias) |
| `created_at` | timestamptz | não | |
| `revoked_at` | timestamptz | sim | Preenchido ao rotacionar, sair ou detectar reuso |

### `plans`

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| `id` | UUID | não | PK |
| `code` | varchar(50) | não | Identificador estável e único (`standard`, `medium`...). Não muda depois de criado |
| `name` | varchar(100) | não | Nome comercial |
| `description` | text | não | Texto do card |
| `icon` | varchar(500) | sim | Nome de ícone ou URL |
| `price_cents` | integer | não | Preço em centavos (sem ponto flutuante) |
| `currency` | varchar(3) | não | ISO 4217 |
| `billing_period` | varchar(20) | não | `monthly` ou `yearly` |
| `trial_days` | integer | não | Dias de teste grátis (0–365) |
| `max_farms` / `max_cameras` / `max_collaborators` | integer | sim | Limites; **NULL = ilimitado** |
| `features` | JSON | não | Lista de textos do card |
| `is_public` | boolean | não | Aparece na vitrine |
| `is_highlighted` | boolean | não | Destaque visual ("Mais escolhido") |
| `contact_only` | boolean | não | Plano consultivo (ex.: Envolve): aparece na vitrine, mas não é contratável no cadastro |
| `is_active` | boolean | não | `false` = arquivado (não aceita novas assinaturas) |
| `sort_order` | integer | não | Ordem na vitrine |
| `created_at` / `updated_at` | timestamptz | não | |

### `subscriptions`

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| `id` | UUID | não | PK |
| `user_id` | UUID | não | FK `users`, `CASCADE`. Indexado |
| `plan_id` | UUID | não | FK `plans`, **`RESTRICT`**: plano com assinatura não pode ser apagado |
| `status` | varchar(20) | não | `trialing`, `active` ou `canceled` |
| `price_cents` / `currency` | integer / varchar(3) | não | **Preço congelado** no momento da contratação |
| `started_at` | timestamptz | não | |
| `trial_ends_at` | timestamptz | sim | Fim do teste grátis |
| `ended_at` | timestamptz | sim | Reservado para cancelamento |

A assinatura vigente de um usuário é a não cancelada mais recente. Ela é travada com
`SELECT … FOR UPDATE` sempre que um limite do plano é conferido.

### `farms`

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| `id` | UUID | não | PK |
| `owner_id` | UUID | não | FK `users` (titular), `CASCADE`. Indexado |
| `name` | varchar(120) | não | |
| `description` | text | não | |
| `latitude` / `longitude` | float | não | Graus decimais (WGS 84). PostGIS só quando houver consulta geográfica real |
| `created_at` / `updated_at` | timestamptz | não | |

### `cameras`

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| `id` | UUID | não | PK |
| `farm_id` | UUID | não | FK `farms`, `CASCADE`. Indexado |
| `name` | varchar(120) | não | |
| `camera_type` | varchar(20) | não | `fixed`, `ptz` ou `thermal` |
| `stream_url` | varchar(2000) | não | `rtsp`, `rtsps`, `http` ou `https`. **Credenciais na URL são recusadas** |
| `status` | varchar(20) | não | `active` (monitorar) ou `inactive` |
| `heading_degrees` | float | sim | Direção em graus a partir do norte, 0–360 |
| `field_of_view_degrees` | float | sim | Abertura da lente |
| `latitude` / `longitude` | float | sim | Posição própria, se diferente da sede |
| `username` | varchar(200) | sim | Usuário da câmera |
| `encrypted_password` | text | sim | Senha cifrada com Fernet (`CAMERA_CREDENTIALS_KEY`). Nunca sai pela API |
| `created_at` / `updated_at` | timestamptz | não | |

### `invitations`

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| `id` | UUID | não | PK |
| `owner_id` | UUID | não | FK `users` (quem convidou), `CASCADE` |
| `email` | varchar(320) | não | E-mail convidado. Indexado |
| `token_hash` | varchar(64) | não | SHA-256 do token do convite. Único |
| `status` | varchar(20) | não | `pending`, `accepted` ou `revoked` (expirado = `pending` com `expires_at` no passado) |
| `farm_ids` / `camera_ids` | JSON | não | Acessos a conceder no aceite |
| `expires_at` | timestamptz | não | Validade (7 dias) |
| `created_at` | timestamptz | não | |
| `accepted_at` | timestamptz | sim | |
| `accepted_by` | UUID | sim | FK `users`, `SET NULL` |

### `collaborations`

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| `id` | UUID | não | PK |
| `owner_id` | UUID | não | FK `users` (titular), `CASCADE` |
| `collaborator_id` | UUID | não | FK `users` (colaborador), `CASCADE` |
| `created_at` | timestamptz | não | |

Único por (`owner_id`, `collaborator_id`). É o que conta no limite `max_collaborators`, somado aos
convites pendentes.

### `farm_access` e `camera_access`

| Coluna | Tipo | Nulo | Descrição |
|---|---|---|---|
| `id` | UUID | não | PK |
| `farm_id` / `camera_id` | UUID | não | FK para o recurso, `CASCADE` |
| `user_id` | UUID | não | FK `users` (colaborador), `CASCADE` |
| `role` | varchar(20) | não | Só em `farm_access`. Hoje sempre `viewer` |
| `granted_at` | timestamptz | não | |

Únicos por (recurso, usuário): conceder duas vezes não duplica.

## Troca SQLite → PostgreSQL/RDS

A aplicação lê apenas `DATABASE_URL`. O mesmo conjunto de testes roda nos dois bancos (ver
[ADR 0003](../decisoes/0003-sqlite-para-postgresql-rds.md)). As migrações usam `render_as_batch`,
que permite `ALTER TABLE` no SQLite sem mudar nada no Postgres.
