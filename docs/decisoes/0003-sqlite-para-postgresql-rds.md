# 0003: SQLAlchemy portável: SQLite → PostgreSQL/RDS

**Status:** aceita

## Contexto

O alvo de produção é o RDS PostgreSQL, mas o projeto precisa rodar com o mínimo de infraestrutura
possível. Usar SQL específico de um banco tornaria a migração para o RDS cara.

## Decisão

- SQLAlchemy 2 com migrações Alembic. A aplicação lê só `DATABASE_URL`.
- Só tipos portáveis: UUID gerado na aplicação, datas em UTC (tipo `UTCDateTime`), JSON, Float.
- Chaves estrangeiras ativas no SQLite (`PRAGMA foreign_keys=ON`).
- `render_as_batch=True` nas migrações, para o SQLite suportar `ALTER TABLE`.
- Coordenadas como dois `float`. PostGIS só quando houver consulta geográfica real.
- **A mesma suíte de testes roda nos dois bancos.**

## Consequências

- Rodar contra o Postgres revelou um bug que o SQLite escondia: a ordem de `INSERT` entre usuário
  e assinatura violava a chave estrangeira. Isso justifica testar nos dois bancos.
- Funcionalidades exclusivas do Postgres (`SELECT … FOR UPDATE`, índices parciais, PostGIS) só podem
  ser usadas se degradarem bem no SQLite. `FOR UPDATE` é ignorado no SQLite, que serve só para dev.
- Com a adoção do Docker Compose ([ADR 0005](0005-docker-compose-local.md)), o ambiente local já
  usa Postgres. O SQLite ficou como opção sem Docker.
