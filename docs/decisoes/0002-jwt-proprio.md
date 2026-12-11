# 0002: Autenticação com JWT próprio e refresh rotativo

**Status:** aceita

## Contexto

É preciso autenticar titulares e colaboradores. As opções eram um provedor gerenciado (Cognito,
Auth0) ou uma implementação própria. Nesta fase o projeto roda localmente e o modelo de usuários
está ligado a planos e acessos.

## Decisão

- **Access token**: JWT HS256 de 15 minutos, com `sub`, `iss`, `type=access`, `exp` e `jti`.
  `alg: none` e tokens de outro tipo são recusados.
- **Refresh token**: string aleatória opaca (256 bits) de 7 dias. No banco fica só o SHA-256.
- **Rotação com detecção de reuso**: cada refresh revoga o anterior e emite um novo na mesma
  *família*. Se um token já usado reaparecer, a família inteira é revogada.
- **Senhas**: argon2id, com rehash automático quando os parâmetros mudam.
- **Login**: a resposta e o tempo são os mesmos para e-mail inexistente e para senha errada.
- **Segredo**: em produção, a API não sobe se o `JWT_SECRET` for o padrão ou tiver menos de 32 caracteres.

## Consequências

- Nenhuma dependência externa nem custo por usuário. Tudo é testável localmente.
- O projeto passa a ser responsável pela segurança dessa parte. Recuperação de senha, MFA e login
  social não existem e precisariam ser construídos.
- Migrar para Cognito no futuro é viável: as rotas usam a porta `AccessTokenService`, e só o
  adaptador e o fluxo de login mudariam.
