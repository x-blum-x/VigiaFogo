# Infraestrutura

## Estado atual

Tudo roda **localmente**. O backend roda em Docker Compose, e o frontend roda com Node direto na máquina,
servido para a rede local (navegador do computador ou do celular, pelo IP):

| Serviço | Imagem | Papel |
|---|---|---|
| frontend (`mobile/`) | — (Node local, `expo start --web`) | App web na porta 8081; chama a API no mesmo IP, porta 8000 |
| `api` | `backend/Dockerfile` (estágio `dev`) | FastAPI com reload; na subida aplica migrações e carrega os planos |
| `db` | `postgres:16-alpine` | Banco de desenvolvimento (volume `pgdata`) |
| `db-test` | `postgres:16-alpine` | Banco descartável dos testes, em memória (`docker-compose.test.yml`) |

O estágio `prod` do mesmo Dockerfile gera a imagem que vai para a nuvem: sem reload, sem root e
só com as dependências de runtime.

## Arquitetura alvo na AWS

Desenho de referência (definido na whiteboard do projeto). Nada disso existe ainda; a pasta
[`infra/`](../../infra/) vai receber a infraestrutura como código.

```mermaid
flowchart TB
    subgraph usuarios["Usuários"]
        WEB["Navegador / app"]
    end

    subgraph fazenda["Fazenda"]
        CAMS["Câmeras IP<br/>(RTSP)"]
        EDGE["Mini PC na borda<br/>lê streams, pré-filtra"]
        CAMS --> EDGE
    end

    subgraph aws["AWS"]
        CF["CloudFront"]
        S3["S3<br/>front-end estático<br/>+ imagens de alertas"]
        ALB["Application Load Balancer"]
        ECS["ECS Fargate<br/>API (imagem prod)"]
        RDS[("RDS PostgreSQL<br/>usuários, planos,<br/>fazendas, câmeras, acessos")]
        DDB[("DynamoDB<br/>telemetria e detecções")]
        SQS["SQS<br/>fila de quadros/eventos"]
        GPU["Worker de IA<br/>(GPU)"]
        SNS["SNS<br/>alertas (e-mail, SMS, push)"]
        SM["Secrets Manager<br/>JWT_SECRET, CAMERA_CREDENTIALS_KEY,<br/>credenciais do RDS"]
    end

    WEB --> CF
    CF --> S3
    CF --> ALB --> ECS
    ECS --> RDS
    ECS --> DDB
    ECS -.-> SM
    EDGE -- "quadros suspeitos" --> SQS
    SQS --> GPU
    GPU -- "detecção confirmada" --> DDB
    GPU --> SNS
    SNS --> WEB
```

### O que cada peça faz e o que substitui hoje

| Peça | Função | Hoje (local) |
|---|---|---|
| **S3 + CloudFront** | Hospeda o front-end e serve imagens dos alertas com cache e HTTPS | Ainda não existe front-end |
| **ALB + ECS Fargate** | Roda a imagem `prod` da API com escala horizontal | Container `api` do Compose |
| **RDS PostgreSQL** | Dados relacionais (todo o modelo de [dados.md](dados.md)) | Container `db` (Postgres 16) |
| **Secrets Manager** | Segredos injetados como variáveis de ambiente na task do ECS | Arquivo `.env` |
| **DynamoDB** | Telemetria de alto volume (status das câmeras, detecções) | Não existe ([ADR 0004](../decisoes/0004-dynamodb-para-telemetria.md)) |
| **SQS** | Desacopla a borda (mini PC) do processamento de IA, absorvendo picos | Não existe |
| **Worker de IA (GPU)** | Confirma se há fogo ou fumaça nos quadros | Porta `Detector` prevista, sem implementação |
| **Mini PC na fazenda** | Lê RTSP localmente (câmeras ficam na rede da fazenda) e envia só o necessário | Porta `VideoSource` prevista |
| **SNS** | Distribui alertas e convites | Stub `LoggingInvitationNotifier` (só log) |

### Borda: GPU na nuvem ou mini PC

As câmeras normalmente estão numa rede privada da fazenda, sem IP público. Por isso, algum
componente local precisa ler o RTSP. Há duas opções:

| Opção | Vantagem | Custo |
|---|---|---|
| Mini PC só **captura** e envia quadros para a GPU na nuvem | Modelo centralizado, fácil de atualizar | Mais banda de upload (internet rural é limitada) |
| Mini PC com acelerador **detecta** localmente e envia só eventos | Pouca banda; continua detectando se a internet cair | Hardware em cada fazenda; atualização de modelo distribuída |

A decisão fica para a fase de IA. A API não muda em nenhum dos dois casos.

## Caminho para a nuvem

1. Publicar a imagem `prod` no ECR.
2. Criar o RDS e apontar `DATABASE_URL` para ele. Rodar `alembic upgrade head`: o entrypoint já faz
   isso, mas em produção o ideal é uma task de migração separada.
3. Colocar `JWT_SECRET` e `CAMERA_CREDENTIALS_KEY` no Secrets Manager. Com
   `ENVIRONMENT=production`, a API **se recusa a subir** se eles estiverem ausentes ou fracos.
4. Criar o serviço ECS atrás do ALB, usando `GET /health` como health check (responde 503 se o
   banco cair).

> `CAMERA_CREDENTIALS_KEY` não pode ser trocada sem recifrar as senhas das câmeras. Sem
> isso, as senhas já gravadas ficam ilegíveis.
