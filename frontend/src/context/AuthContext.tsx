import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { mealvoteApi } from '../services/mealvoteApi';
import { authTokens } from '../lib/authTokens';
import type { UserProfile } from '../types/api';

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  signIn(email: string, password: string): Promise<void>;
  signUp(payload: { full_name: string; email: string; password: string; password_confirm: string }): Promise<void>;
  signOut(): Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const expire = () => setUser(null);
    window.addEventListener('mealvote:session-expired', expire);
    if (!authTokens.getAccess()) {
      setLoading(false);
      return () => window.removeEventListener('mealvote:session-expired', expire);
    }
    mealvoteApi.profile()
      .then(setUser)
      .catch(() => {
        authTokens.clear();
        setUser(null);
      })
      .finally(() => setLoading(false));
    return () => window.removeEventListener('mealvote:session-expired', expire);
  }, []);

  const value = useMemo<AuthContextValue>(() => ({
    user,
    loading,
    async signIn(email, password) {
      const tokens = await mealvoteApi.login(email, password);
      authTokens.set(tokens.access, tokens.refresh);
      setUser(tokens.user);
    },
    async signUp(payload) {
      await mealvoteApi.register(payload);
    },
    async signOut() {
      const refresh = authTokens.getRefresh();
      try {
        if (refresh) await mealvoteApi.logout(refresh);
      } catch {
        // The local session is cleared even if the token has already expired server-side.
      } finally {
        authTokens.clear();
        setUser(null);
      }
    },
  }), [user, loading]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error('useAuth must be used inside AuthProvider.');
  return value;
}
