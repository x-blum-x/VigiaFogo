# 0004: DynamoDB para telemetria (futuro)

**Status:** proposta (ainda não implementada)

## Contexto

Quando a leitura de câmeras e a IA entrarem, o sistema vai gerar dados de alto volume e com acesso
previsível: batimentos das câmeras (online/offline), quadros analisados, detecções e alertas. Esses
dados crescem com o número de câmeras × tempo e quase sempre são consultados por câmera e período.

## Decisão proposta

- Manter no **RDS** os dados relacionais e de baixo volume: usuários, planos, fazendas, câmeras e acessos.
- Usar **DynamoDB** para telemetria e detecções, com chave de partição `camera_id`, chave de
  ordenação `timestamp` e TTL para expirar dados antigos.
- O acesso continua decidido pelo RDS: a API confere se o usuário vê a câmera antes de consultar a
  telemetria dela no DynamoDB.

## Consequências

- O RDS não incha com séries temporais, e o DynamoDB escala sem administração.
- Passam a existir duas fontes de dados. Relatórios que cruzam as duas precisam ser montados na
  aplicação ou num pipeline analítico.
- Entra como um novo repositório atrás de uma porta, sem mudar o domínio ([ADR 0001](0001-arquitetura-hexagonal.md)).
