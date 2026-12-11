# Vigia Fogo

Plataforma de monitoramento de câmeras em fazendas para detecção precoce de incêndios.
O produtor escolhe um plano, cadastra fazendas e câmeras, convida colaboradores e controla quem vê o quê.
O repositório tem o **backend** (API em Python/FastAPI) e o **frontend** (app em Expo/React Native,
usado **pela web**, inclusive no navegador do celular).

| Parte | Pasta | Como roda localmente |
|---|---|---|
| Backend (API + PostgreSQL) | [`backend/`](backend/) | **Docker Compose** |
| Frontend (app web) | [`mobile/`](mobile/) | **Node.js direto na máquina** (sem Docker) |

## Pré-requisitos

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) com Docker Compose v2 (backend)
- [Node.js](https://nodejs.org/) 22 ou mais recente (frontend). No Windows: `winget install OpenJS.NodeJS.LTS`
- Git

## Rodando tudo localmente

### 1. Backend (Docker)

```bash
git clone https://github.com/x-blum-x/VigiaFogo.git
cd VigiaFogo
cp .env.example .env              # troque o JWT_SECRET por um valor aleatório
docker compose up --build -d      # sobe a API (porta 8000) e o PostgreSQL (porta 5432)
```

Na subida, a API aplica as migrações e cria os planos do catálogo (Standard, Medium, Premium e
Envolve) que ainda não existirem. Confira em http://localhost:8000/health:
`{"status": "ok", "database": "ok"}`.

Para criar os **usuários de demonstração** (só em desenvolvimento):

```bash
docker compose exec api python -m vigiafogo.cli seed-demo
```

| Perfil | E-mail | Senha | O que vê |
|---|---|---|---|
| Administrador | `admin@vigiafogo.dev` | `VigiaFogo@2026` | Área de **Administração → Planos** (editar preço, ícone, limites, destaques) |
| Produtor | `lucas@vigiafogo.dev` | `VigiaFogo@2026` | Plano Medium, "Fazenda Primavera" com 4 câmeras |

### 2. Frontend (Node, sem Docker)

Em outro terminal:

```bash
cd mobile
npm ci                                       # instala as dependências (primeira vez)
npx expo start --web --host lan --port 8081  # servidor web acessível pela rede
```

- **No computador:** http://localhost:8081
- **No celular:** conecte no **mesmo Wi-Fi** e abra `http://<IP-do-computador>:8081`.
  Para descobrir o IP no Windows, rode `ipconfig` e use o "Endereço IPv4" da placa Wi-Fi/Ethernet
  (ex.: `http://192.168.1.10:8081`).

O app descobre a API sozinho: usa o mesmo IP pelo qual a página foi aberta, na porta 8000. Para
apontar para outra API, crie `mobile/.env.local` com `EXPO_PUBLIC_API_URL=http://<ip>:8000`.

> **O celular não abre a página?** Normalmente é o Firewall do Windows. Na primeira execução,
> permita o **Node.js** em "Redes privadas", ou libere as portas 8081 (frontend) e 8000 (API) para a
> rede privada. Computador e celular precisam estar na mesma rede.

### Fluxo do app

1. Abertura → **Login**.
2. "Cadastre-se" → **Escolha do plano** (obrigatória) → **Criar conta** com o plano escolhido.
   O plano **Envolve** é consultivo: leva a "Falar com um especialista" e não abre cadastro.
3. **Início** (fazenda, câmeras ativas, atalhos), **Câmeras**, **Mapa**, **Alertas** e **Mais**
   (consumo do plano, fazendas, colaboradores, aceitar convite, sair).
4. **Administrador:** card "Administração da plataforma" na tela inicial → lista e edição de planos.

> **Dados de demonstração no app:** alertas, relatórios e o foco de incêndio no mapa são
> simulados (com aviso na tela) até a detecção por IA entrar no backend. Vídeo ao vivo, login social
> e "Esqueceu a senha?" ainda não existem. Na web, o mapa é esquemático; o mapa de satélite fica
> para um app nativo.

### Parar tudo

```bash
# frontend: Ctrl+C no terminal do expo
docker compose down        # para o backend (mantém os dados)
docker compose down -v     # para e APAGA o banco
```

## Comandos do dia a dia

| Ação | Comando |
|---|---|
| Subir o backend | `docker compose up --build -d` |
| Logs da API | `docker compose logs -f api` |
| Subir o frontend | `cd mobile && npx expo start --web --host lan --port 8081` |
| Usuários de demonstração | `docker compose exec api python -m vigiafogo.cli seed-demo` |
| Recriar/sincronizar planos do catálogo | `docker compose exec api python -m vigiafogo.cli seed-plans --sync` |
| Promover administrador | `docker compose exec api python -m vigiafogo.cli make-admin <email>` |
| Testes do backend (Postgres descartável) | `docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm api` |
| Typecheck do frontend | `cd mobile && npx tsc --noEmit` |
| Criar migração | `docker compose run --rm api alembic revision --autogenerate -m "descricao"` |
| Abrir o banco | `docker compose exec db psql -U vigiafogo` |

`seed-plans --sync` **reescreve** os planos do catálogo com os valores de
[`default_plans.py`](backend/src/vigiafogo/config/default_plans.py), desfazendo edições feitas
pelo admin nesses planos. Sem `--sync`, só cria os que faltam.

## API

- Swagger UI: http://localhost:8000/docs · ReDoc: http://localhost:8000/redoc
- Referência resumida: [docs/api.md](docs/api.md)

## Testes

```bash
# Backend — PostgreSQL descartável (o mesmo banco da produção)
docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm api

# Backend — SQLite
docker compose run --rm --no-deps -e DATABASE_URL=sqlite:////tmp/dev.db api pytest

# Frontend — checagem de tipos
cd mobile && npx tsc --noEmit
```

| Pasta | O que cobre |
|---|---|
| `backend/tests/unit` | Domínio e casos de uso com portas em memória, adaptadores de segurança e a regra da arquitetura hexagonal |
| `backend/tests/integration` | Repositórios contra o banco real, migrações reversíveis e sincronizadas, **concorrência no limite do plano (só Postgres)** |
| `backend/tests/api` | Fluxos HTTP ponta a ponta |

## CI (GitHub Actions)

Os workflows em [.github/workflows/](.github/workflows/) estão **configurados só para disparo manual**
(aba *Actions → Run workflow*). Nada roda sozinho em push ou PR.

| Workflow | O que faz |
|---|---|
| `ci.yml` | `ruff` + `pytest` do backend em matriz **SQLite × PostgreSQL** |
| `image.yml` | Build da imagem `prod` do backend + smoke test (`/health`, `/plans`). Não publica em registry |

## Publicando no GitHub

Repositório: **https://github.com/x-blum-x/VigiaFogo**

O token é um segredo. Nunca o coloque na URL do remoto (`https://<token>@github.com/...`), em
arquivos do projeto nem em commits, porque ele ficaria gravado em `.git/config`. Use uma das formas abaixo.

### Opção A: Git Credential Manager (padrão do Git para Windows)

```bash
git remote add origin https://github.com/x-blum-x/VigiaFogo.git
git push -u origin main
```

No primeiro `push`, o Windows abre uma janela de login do GitHub. Faça login pelo navegador **ou**
escolha "Token" e cole o token. Ele fica guardado no Gerenciador de Credenciais do Windows, não no
repositório.

### Opção B: GitHub CLI

```bash
gh auth login --with-token     # cole o token e tecle Enter, depois Ctrl+Z e Enter (Windows)
gh auth setup-git              # o git passa a usar a credencial do gh
git remote add origin https://github.com/x-blum-x/VigiaFogo.git
git push -u origin main
```

### Permissões do token

- **Token fine-grained:** acesso ao repositório `VigiaFogo` com *Contents: Read and write*. Para
  enviar os arquivos de `.github/workflows/`, também *Workflows: Read and write*.
- **Token clássico:** escopos `repo` e `workflow`.

Sem a permissão de workflows, o GitHub recusa o push que contém `.github/workflows/*.yml`.

### Antes do primeiro commit

O `.gitignore` já exclui `.env`, `node_modules/`, bancos SQLite e builds. Confira com
`git status` que nenhum segredo aparece antes de `git add`.

## Banco de dados: SQLite ↔ PostgreSQL/RDS

A aplicação lê só a variável `DATABASE_URL`, e o código é o mesmo para os dois bancos.

- **Docker (padrão)**: o `docker-compose.yml` aponta para o Postgres do compose.
- **Sem Docker**: se `DATABASE_URL` não for definida, o padrão é `sqlite:///./vigiafogo.db`.
- **RDS**: `DATABASE_URL=postgresql+psycopg://usuario:senha@<endpoint-rds>:5432/vigiafogo`,
  seguido de `alembic upgrade head`. Na nuvem, o segredo vem do Secrets Manager, não do `.env`.

## Mapa das pastas

```
VigiaFogo/
├── backend/                 API (Docker)
│   ├── src/vigiafogo/
│   │   ├── domain/          entidades e regras, sem framework
│   │   ├── application/     portas (interfaces) e casos de uso
│   │   ├── adapters/        HTTP (entrada), banco, segurança e stubs (saída)
│   │   ├── config/          configurações, catálogo de planos, dados de demonstração
│   │   └── main.py
│   ├── migrations/          Alembic
│   ├── tests/               unit, integration, api
│   └── Dockerfile           estágios base → dev → prod
├── mobile/                  app Expo/React Native (web, Node local)
│   └── src/
│       ├── app/             telas (Expo Router: (auth), (app)/(tabs), admin...)
│       ├── api/             cliente HTTP com renovação de sessão
│       ├── components/      componentes visuais
│       ├── lib/             tema, contexto de fazenda, utilitários
│       └── mocks/           dados de demonstração (alertas e relatórios)
├── docs/                    arquitetura, decisões (ADRs) e API
├── infra/                   infraestrutura como código (futuro)
├── .github/workflows/       CI manual
└── docker-compose.yml       só o backend
```

## Documentação

| Documento | Conteúdo |
|---|---|
| [docs/api.md](docs/api.md) | Endpoints, erros, regras de planos, câmeras e colaboradores |
| [docs/arquitetura/visao-geral.md](docs/arquitetura/visao-geral.md) | Arquitetura hexagonal |
| [docs/arquitetura/dados.md](docs/arquitetura/dados.md) | Diagrama ER e dicionário de dados |
| [docs/arquitetura/fluxo-de-acesso.md](docs/arquitetura/fluxo-de-acesso.md) | Quem vê o quê e fluxos de autenticação e convite |
| [docs/arquitetura/infra.md](docs/arquitetura/infra.md) | Ambiente local e arquitetura alvo na AWS |
| [docs/decisoes/](docs/decisoes/) | ADRs |
