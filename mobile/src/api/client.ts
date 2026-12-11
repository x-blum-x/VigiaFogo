import { tokenStorage } from '@/auth/storage';
import { API_URL } from '@/lib/config';

import type { TokenPair } from './types';

const ACCESS_KEY = 'vf.access';
const REFRESH_KEY = 'vf.refresh';

/** Erro no formato da API: {"error": {"code", "message"}} ou validação do FastAPI. */
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

let accessToken: string | null = null;
let refreshing: Promise<boolean> | null = null;
let onSessionExpired: (() => void) | null = null;

export const session = {
  async load() {
    accessToken = await tokenStorage.get(ACCESS_KEY);
    return Boolean(accessToken || (await tokenStorage.get(REFRESH_KEY)));
  },
  async save(pair: TokenPair) {
    accessToken = pair.access_token;
    await tokenStorage.set(ACCESS_KEY, pair.access_token);
    await tokenStorage.set(REFRESH_KEY, pair.refresh_token);
  },
  async clear() {
    accessToken = null;
    await tokenStorage.remove(ACCESS_KEY);
    await tokenStorage.remove(REFRESH_KEY);
  },
  refreshToken: () => tokenStorage.get(REFRESH_KEY),
  onExpired(callback: () => void) {
    onSessionExpired = callback;
  },
};

async function parseError(response: Response): Promise<ApiError> {
  let body: any = null;
  try {
    body = await response.json();
  } catch {
    /* sem corpo */
  }
  if (body?.error) return new ApiError(response.status, body.error.code, body.error.message);
  if (Array.isArray(body?.detail)) {
    // Erro de validação do FastAPI: mostra o primeiro campo.
    const first = body.detail[0];
    const field = first?.loc?.slice(-1)[0];
    return new ApiError(response.status, 'validation_error', `${field ?? 'Campo'}: ${first?.msg}`);
  }
  return new ApiError(response.status, 'http_error', `Erro ${response.status}`);
}

/** Troca o refresh token por um novo par (rotação). Uma só renovação por vez. */
async function refreshSession(): Promise<boolean> {
  if (!refreshing) {
    refreshing = (async () => {
      const refresh = await session.refreshToken();
      if (!refresh) return false;
      const response = await fetch(`${API_URL}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refresh }),
      });
      if (!response.ok) {
        await session.clear();
        return false;
      }
      await session.save(await response.json());
      return true;
    })().finally(() => {
      refreshing = null;
    });
  }
  return refreshing;
}

interface RequestOptions {
  method?: string;
  body?: unknown;
  auth?: boolean;
}

export async function api<T>(path: string, { method = 'GET', body, auth = true }: RequestOptions = {}): Promise<T> {
  const doFetch = () =>
    fetch(`${API_URL}${path}`, {
      method,
      headers: {
        ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
        ...(auth && accessToken ? { Authorization: `Bearer ${accessToken}` } : {}),
      },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });

  let response: Response;
  try {
    response = await doFetch();
  } catch {
    throw new ApiError(0, 'network_error', `Não foi possível conectar à API (${API_URL}).`);
  }

  if (response.status === 401 && auth) {
    if (await refreshSession()) {
      response = await doFetch();
    } else {
      onSessionExpired?.();
    }
  }

  if (!response.ok) throw await parseError(response);
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}
