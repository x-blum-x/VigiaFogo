import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';

import { session } from '@/api/client';
import { authApi } from '@/api/endpoints';
import type { User } from '@/api/types';

type Status = 'loading' | 'signedOut' | 'signedIn';

interface AuthValue {
  status: Status;
  user: User | null;
  signIn: (email: string, password: string) => Promise<void>;
  signUp: (data: { name: string; email: string; password: string; planCode: string }) => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<Status>('loading');
  const [user, setUser] = useState<User | null>(null);

  const reset = useCallback(async () => {
    await session.clear();
    setUser(null);
    setStatus('signedOut');
  }, []);

  useEffect(() => {
    session.onExpired(() => void reset());
    (async () => {
      try {
        if (await session.load()) {
          setUser(await authApi.me());
          setStatus('signedIn');
          return;
        }
      } catch {
        await session.clear();
      }
      setStatus('signedOut');
    })();
  }, [reset]);

  const signIn = useCallback(async (email: string, password: string) => {
    await session.save(await authApi.login(email.trim(), password));
    setUser(await authApi.me());
    setStatus('signedIn');
  }, []);

  const signUp = useCallback(
    async ({ name, email, password, planCode }: { name: string; email: string; password: string; planCode: string }) => {
      await authApi.register({ name: name.trim(), email: email.trim(), password, plan_code: planCode });
      await signIn(email, password);
    },
    [signIn],
  );

  const signOut = useCallback(async () => {
    const refresh = await session.refreshToken();
    if (refresh) await authApi.logout(refresh).catch(() => undefined);
    await reset();
  }, [reset]);

  const value = useMemo(() => ({ status, user, signIn, signUp, signOut }), [status, user, signIn, signUp, signOut]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth fora do AuthProvider');
  return value;
}
