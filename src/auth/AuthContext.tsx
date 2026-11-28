import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { api, getToken, onUnauthorized, setToken } from "../api/client";
import type { User } from "../types";

type AuthState = {
  user: User | null;
  /** True while a stored token is being checked on start-up. */
  restoring: boolean;
  /** Set when the session ended because the API rejected the token. */
  sessionExpired: boolean;
  login: (email: string, password: string) => Promise<User>;
  logout: () => void;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [restoring, setRestoring] = useState(Boolean(getToken()));
  const [sessionExpired, setSessionExpired] = useState(false);

  useEffect(() => {
    const unsubscribe = onUnauthorized(() => {
      setUser((current) => {
        if (current) {
          setSessionExpired(true);
        }
        return null;
      });
    });
    return () => {
      unsubscribe();
    };
  }, []);

  useEffect(() => {
    if (!getToken()) {
      return;
    }
    api
      .me()
      .then(setUser)
      .catch(() => setToken(null))
      .finally(() => setRestoring(false));
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const token = await api.login(email, password);
    setToken(token.access_token);
    const me = await api.me();
    setSessionExpired(false);
    setUser(me);
    return me;
  }, []);

  const logout = useCallback(() => {
    setToken(null);
    setSessionExpired(false);
    setUser(null);
  }, []);

  const value = useMemo(
    () => ({ user, restoring, sessionExpired, login, logout }),
    [user, restoring, sessionExpired, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used inside <AuthProvider>");
  }
  return context;
}
