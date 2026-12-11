# 0001: Arquitetura hexagonal

**Status:** aceita

## Contexto

O produto vai crescer em direções que ainda não estão definidas: leitura de câmeras (RTSP), IA de
detecção (GPU ou borda), alertas (SNS/SMS), telemetria (DynamoDB) e troca de SQLite por RDS. As
regras de negócio (limites de plano, quem vê o quê) precisam continuar as mesmas em todos esses
cenários.

## Decisão

Separar o código em **domínio** (entidades e regras puras), **aplicação** (casos de uso e portas, que
são interfaces) e **adaptadores** (HTTP, banco, segurança, stubs). As dependências apontam sempre
para dentro. A escolha de qual adaptador implementa cada porta acontece em um único lugar:
`config/container.py`.

## Consequências

- Os casos de uso são testados com implementações em memória das portas (`tests/unit/fakes.py`),
  sem banco e em milissegundos.
- Trocar banco, provedor de e-mail ou modelo de IA significa escrever um adaptador novo. Domínio e
  rotas ficam intactos.
- Há mais arquivos e algum código de mapeamento (entidade ↔ modelo ORM) do que num CRUD direto.
- A regra é verificada automaticamente: `tests/unit/test_architecture.py` falha se `domain` ou
  `application` importarem FastAPI, SQLAlchemy ou adaptadores.
