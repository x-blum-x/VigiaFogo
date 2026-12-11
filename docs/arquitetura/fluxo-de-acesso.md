# Fluxo de acesso

## Papéis

| Papel | Como se obtém | O que faz |
|---|---|---|
| **Administrador da plataforma** | `python -m vigiafogo.cli make-admin <email>` | Cria, edita, arquiva e restaura planos |
| **Titular** | Qualquer usuário cadastrado (recebe uma assinatura no cadastro) | Gerencia as próprias fazendas, câmeras e colaboradores |
| **Colaborador** | Aceitando o convite de um titular | Só **vê** o que o titular liberou |

Uma mesma pessoa pode ter os três papéis: ser titular das próprias fazendas e colaboradora nas
fazendas de outra pessoa.

## Quem pode ver o quê

A regra é avaliada da mais ampla para a mais específica
([`access.py`](../../backend/src/vigiafogo/application/use_cases/access.py)):

| Vínculo com a fazenda | `access` | Vê a fazenda | Vê câmeras | Altera fazenda/câmera |
|---|---|---|---|---|
| Titular | `owner` | sim | todas | sim |
| Colaborador com acesso à fazenda | `full` | sim | todas, inclusive as criadas depois | não → **403** |
| Colaborador com acesso só a câmeras | `partial` | sim | só as liberadas | não → **403** |
| Nenhum vínculo | — | não → **404** | não → **404** | não → **404** |

- **403 × 404**: quem consegue ver o recurso mas não pode alterá-lo recebe 403. Quem não tem vínculo
  recebe 404, como se o recurso não existisse, para não revelar que ele existe.
- **Credenciais**: o colaborador não vê `username` nem `has_credentials` das câmeras.
- **Limites do plano**: são conferidos nos casos de uso, nunca nas rotas.

## Cadastro e login

```mermaid
sequenceDiagram
    actor U as Usuário
    participant API
    participant DB as Banco

    U->>API: POST /auth/register {email, name, password, plan_code?}
    API->>DB: plano existe e está ativo?
    API->>API: argon2id(senha)
    API->>DB: INSERT users + subscriptions (mesma transação, preço congelado)
    API-->>U: 201 usuário

    U->>API: POST /auth/login {email, password}
    API->>DB: busca usuário por e-mail
    API->>API: verifica argon2 (gasta o mesmo tempo se o e-mail não existe)
    API->>DB: INSERT refresh_tokens (hash, nova família)
    API-->>U: access_token (JWT 15 min) + refresh_token (opaco 7 dias)
```

## Renovação de sessão (rotação de refresh token)

```mermaid
sequenceDiagram
    actor U as Cliente
    participant API
    participant DB as Banco

    U->>API: POST /auth/refresh {refresh_token: R1}
    API->>DB: busca por SHA-256(R1)
    alt R1 válido
        API->>DB: revoga R1, grava R2 na mesma família
        API-->>U: novo access_token + R2
    else R1 já usado (possível roubo)
        API->>DB: revoga a família inteira
        API-->>U: 401: precisa fazer login de novo
    else expirado ou inexistente
        API-->>U: 401
    end
```

## Convite de colaborador

```mermaid
sequenceDiagram
    actor T as Titular
    actor C as Convidado
    participant API
    participant DB as Banco
    participant N as Notificador (stub)

    T->>API: POST /collaborators/invitations {email, farm_ids, camera_ids}
    API->>DB: recursos são do titular? já é colaborador? convite pendente?
    API->>DB: SELECT assinatura FOR UPDATE, confere max_collaborators
    API->>DB: INSERT invitations (hash do token, expira em 7 dias)
    API->>N: envia token ao e-mail (hoje: só log)
    API-->>T: 201 (fora de produção inclui dev_accept_token)

    Note over C: se não tem conta: POST /auth/register e depois login
    C->>API: POST /invitations/accept {token}
    API->>DB: busca por SHA-256(token): pendente e não expirado?
    API->>API: e-mail do convite == e-mail logado? (senão 403)
    API->>DB: INSERT collaborations + farm_access/camera_access
    API->>DB: convite → accepted (uso único)
    API-->>C: 200
```

## Consulta de câmera por um colaborador

```mermaid
sequenceDiagram
    actor C as Colaborador
    participant API
    participant DB as Banco

    C->>API: GET /cameras/{id} (Bearer)
    API->>API: valida JWT, carrega usuário
    API->>DB: câmera e fazenda existem?
    alt é o titular da fazenda
        API-->>C: 200 (access=owner, com credenciais)
    else tem farm_access na fazenda
        API-->>C: 200 (access=full, sem credenciais)
    else tem camera_access nesta câmera
        API-->>C: 200 (access=partial, sem credenciais)
    else nenhum vínculo
        API-->>C: 404
    end
```

## Revogação

| Ação do titular | Efeito |
|---|---|
| `DELETE /collaborators/{id}/farms/{farm}` | Perde a fazenda inteira. Se ainda tiver câmeras liberadas nela, vira `partial` |
| `DELETE /collaborators/{id}/cameras/{cam}` | Perde só aquela câmera |
| `DELETE /collaborators/{id}` | Revoga todos os acessos às fazendas daquele titular e libera a vaga no plano |
| Apagar fazenda ou câmera | Os acessos ligados a ela somem junto |
| `DELETE /collaborators/invitations/{id}` | Convite deixa de valer e libera a vaga no plano |

O access token JWT continua válido até expirar (15 min), mas cada requisição consulta os acessos no
banco. Por isso, uma revogação vale na próxima chamada.
