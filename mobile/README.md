# VigiaFogo: app (Expo / React Native, uso via web)

Instruções completas no [README principal](../README.md#2-frontend-node-sem-docker).

```bash
npm ci
npx expo start --web --host lan --port 8081   # abra http://<IP-do-computador>:8081
npx tsc --noEmit                               # checagem de tipos
```

- O backend precisa estar rodando (Docker, porta 8000). A URL da API é descoberta pelo IP da
  página. Para fixar outra, use `EXPO_PUBLIC_API_URL` em `.env.local`.
- Rotas em `src/app` (Expo Router): `(auth)` com login, escolha de plano e cadastro, e `(app)` com
  as abas, a câmera, a fazenda, os colaboradores e `admin/`.
- `src/mocks/`: alertas e relatórios de demonstração, até a IA entrar no backend.
- Expo SDK 58. Antes de mexer em APIs do Expo, leia o `AGENTS.md` desta pasta.
