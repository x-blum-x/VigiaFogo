# 0006: Credenciais de câmera cifradas com Fernet

**Status:** aceita

## Contexto

Câmeras IP exigem usuário e senha para abrir o stream. Diferente da senha de login, essa senha
precisa ser **recuperável**, porque o sistema vai usá-la para se conectar. Por isso não pode ser
guardada como hash.

## Decisão

- Cifrar a senha com **Fernet** (AES-128-CBC + HMAC-SHA256, da biblioteca `cryptography`) usando a
  chave `CAMERA_CREDENTIALS_KEY`.
- A API **nunca** devolve a senha. O titular vê só `has_credentials` e `username`; o colaborador
  não vê nenhum dos dois.
- URLs com credenciais embutidas (`rtsp://user:pass@host`) são recusadas, para que a senha não
  acabe gravada em texto aberto.
- Em dev, se a chave estiver vazia, ela é derivada do `JWT_SECRET`. Em produção, a chave é obrigatória.

## Consequências

- Um vazamento do banco sozinho não expõe as senhas das câmeras.
- Trocar a chave exige recifrar as senhas. Rotação de chave (por exemplo, `MultiFernet`) fica como evolução.
- Em produção, o ideal futuro é o KMS gerenciar a chave.
