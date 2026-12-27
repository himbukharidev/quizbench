import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import { ApiError, api } from '../lib/api';
import {
  clearStoredAuth,
  loadAuth,
  saveAuth,
  setApiToken,
  setUnauthorizedHandler,
} from '../lib/storage';
import type { AuthResponse, User } from '../lib/types';

interface AuthState {
  status: 'loading' | 'authenticated' | 'anonymous';
  user: User | null;
}

interface AuthContextValue extends AuthState {
  login: (username: string, password: string) => Promise<void>;
  register: (input: { username: string; password: string; displayName?: string }) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>(() => {
    const stored = loadAuth();
    if (stored) {
      setApiToken(stored.token);
      return { status: 'loading', user: stored.user };
    }
    return { status: 'anonymous', user: null };
  });

  const clearSession = useCallback(() => {
    setApiToken(null);
    clearStoredAuth();
    setState({ status: 'anonymous', user: null });
  }, []);

  const applyAuth = useCallback((response: AuthResponse) => {
    setApiToken(response.token);
    saveAuth({ token: response.token, user: response.user });
    setState({ status: 'authenticated', user: response.user });
  }, []);

  const login = useCallback(
    async (username: string, password: string) => {
      const response = await api.login({ username, password });
      applyAuth(response);
    },
    [applyAuth],
  );

  const register = useCallback(
    async (input: { username: string; password: string; displayName?: string }) => {
      const response = await api.register(input);
      applyAuth(response);
    },
    [applyAuth],
  );

  const logout = useCallback(() => {
    clearSession();
  }, [clearSession]);

  useEffect(() => {
    setUnauthorizedHandler(clearSession);
    return () => setUnauthorizedHandler(null);
  }, [clearSession]);

  useEffect(() => {
    const stored = loadAuth();
    if (!stored) return;
    let cancelled = false;
    api
      .me()
      .then((user) => {
        if (cancelled) return;
        saveAuth({ token: stored.token, user });
        setState({ status: 'authenticated', user });
      })
      .catch((error: unknown) => {
        if (cancelled) return;
        if (error instanceof ApiError && error.status === 401) {
          clearSession();
          return;
        }
        setState({ status: 'authenticated', user: stored.user });
      });
    return () => {
      cancelled = true;
    };
  }, [clearSession]);

  const value = useMemo<AuthContextValue>(
    () => ({ ...state, login, register, logout }),
    [state, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const context = useContext(AuthContext);
  if (!context) throw new Error('useAuth must be used inside AuthProvider');
  return context;
}
