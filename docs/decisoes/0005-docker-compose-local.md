# 0005: Docker Compose como ambiente local padrão

**Status:** aceita

## Contexto

O plano inicial previa rodar local com Python + SQLite e testar contra Postgres só no fim. Isso
deixaria diferenças entre os bancos escondidas até a migração para o RDS.

## Decisão

- `docker compose up` sobe API + PostgreSQL 16. A API aplica migrações e carrega os planos na subida.
- Um único Dockerfile com estágios `base → dev → prod`. A imagem `prod` é a que vai para o ECS.
- Os testes rodam num Postgres **separado e descartável** (`db-test`, dados em memória).
- `.gitattributes` força LF em `*.sh`, porque um entrypoint com CRLF, comum no Windows, quebra o container.

## Consequências

- O ambiente local fica igual ao de produção no que importa (banco e imagem).
- Exige Docker Desktop. A execução sem Docker continua possível, como opção secundária.
- Uma lição registrada: antes da separação, os testes limpavam o banco de desenvolvimento.
