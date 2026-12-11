# Registros de decisão (ADRs)

Cada arquivo registra uma decisão de arquitetura: o contexto, o que foi decidido e as consequências.
Uma decisão nunca é editada para mudar de ideia. Nesse caso, cria-se um novo ADR que substitui o anterior.

| # | Decisão | Status |
|---|---|---|
| [0001](0001-arquitetura-hexagonal.md) | Arquitetura hexagonal | Aceita |
| [0002](0002-jwt-proprio.md) | Autenticação com JWT próprio e refresh rotativo | Aceita |
| [0003](0003-sqlite-para-postgresql-rds.md) | SQLAlchemy portável: SQLite → PostgreSQL/RDS | Aceita |
| [0004](0004-dynamodb-para-telemetria.md) | DynamoDB para telemetria (futuro) | Proposta |
| [0005](0005-docker-compose-local.md) | Docker Compose como ambiente local padrão | Aceita |
| [0006](0006-credenciais-de-camera-cifradas.md) | Credenciais de câmera cifradas com Fernet | Aceita |
| [0007](0007-planos-editaveis-e-preco-congelado.md) | Planos editáveis por admin e preço congelado na assinatura | Aceita |
