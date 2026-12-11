# Visão geral da arquitetura

O backend segue **arquitetura hexagonal** (portas e adaptadores). A regra central é que as
dependências apontam sempre para dentro: o domínio não conhece banco, HTTP nem bibliotecas de
infraestrutura. O teste [`test_architecture.py`](../../backend/tests/unit/test_architecture.py)
quebra o build se essa regra for violada.

```mermaid
flowchart LR
    subgraph inbound["Adaptadores de entrada"]
        HTTP["HTTP / FastAPI<br/>rotas, schemas, auth"]
        CLI["CLI<br/>seed-plans, make-admin"]
    end

    subgraph core["Núcleo (sem framework)"]
        UC["application/use_cases<br/>casos de uso + regras de acesso"]
        PORTS["application/ports<br/>interfaces"]
        DOM["domain<br/>entidades, regras, erros"]
        UC --> PORTS
        UC --> DOM
        PORTS --> DOM
    end

    subgraph outbound["Adaptadores de saída"]
        DB["persistence<br/>SQLAlchemy + Alembic"]
        SEC["security<br/>argon2, JWT, Fernet"]
        STUB["stubs<br/>notificador de convites"]
    end

    CONFIG["config/container.py<br/>monta tudo"]

    HTTP --> UC
    CLI --> UC
    DB -. implementa .-> PORTS
    SEC -. implementa .-> PORTS
    STUB -. implementa .-> PORTS
    CONFIG --> HTTP
    CONFIG --> DB
    CONFIG --> SEC
    CONFIG --> STUB
```

## Camadas

| Camada | Pasta | O que tem | Pode importar |
|---|---|---|---|
| Domínio | `domain/` | Entidades (`User`, `Plan`, `Farm`, `Camera`, `Invitation`...), validações, erros de negócio | só a biblioteca padrão |
| Aplicação | `application/ports/` | Interfaces: repositórios, Unit of Work, hasher, tokens, cifra, relógio, notificador | domínio |
| Aplicação | `application/use_cases/` | Um caso de uso por ação (`CreateFarm`, `AcceptInvitation`...); regras de acesso em `access.py` | domínio, portas |
| Entrada | `adapters/inbound/http/` | Rotas FastAPI, schemas Pydantic, extração do usuário do token, tradução de erros para HTTP | aplicação, domínio |
| Saída | `adapters/outbound/` | Implementações das portas: SQLAlchemy, argon2, PyJWT, Fernet, stubs | aplicação, domínio |
| Montagem | `config/` | Leitura do `.env` e `container.py`, **único lugar** que escolhe qual adaptador implementa cada porta | tudo |

## Como uma requisição atravessa as camadas

Exemplo: `POST /farms/{id}/cameras`.

1. **Rota** ([`farms.py`](../../backend/src/vigiafogo/adapters/inbound/http/routes/farms.py)) valida o
   formato do corpo (Pydantic) e resolve o usuário a partir do token.
2. **Caso de uso** `CreateCamera` cria a entidade `Camera` (o domínio valida URL, ângulos e
   coordenadas), cifra a senha pela porta `SecretCipher` e abre uma Unit of Work.
3. Dentro da transação: a política de acesso confirma que a fazenda é do titular, a assinatura é
   travada (`SELECT … FOR UPDATE`) e o limite `max_cameras` do plano é conferido.
4. O **repositório** SQLAlchemy grava; o `commit` fecha a transação.
5. Erros de negócio sobem como exceções do domínio (`PlanLimitReached`, `FarmNotFound`...) e
   [`errors.py`](../../backend/src/vigiafogo/adapters/inbound/http/errors.py) traduz para HTTP
   (403, 404...) no formato `{"error": {"code", "message"}}`.

## Pontos de extensão já previstos

| Necessidade futura | Onde entra | O que muda |
|---|---|---|
| Envio real de convites (e-mail/SMS) | porta `InvitationNotifier` | novo adaptador (SES/SNS) no `container.py` |
| Leitura de câmeras (RTSP) | nova porta `VideoSource` | adaptador no mini PC / worker |
| Detecção de fogo por IA | nova porta `Detector` | adaptador com o modelo (GPU) |
| Alertas | nova porta `AlertNotifier` | SNS/SQS |
| Telemetria de câmeras | novo repositório | DynamoDB (ver [ADR 0004](../decisoes/0004-dynamodb-para-telemetria.md)) |
| Papel de colaborador com edição | coluna `farm_access.role` já existe | regra em `access.py` |

Nenhum desses itens exige mudar o domínio nem as rotas existentes.
