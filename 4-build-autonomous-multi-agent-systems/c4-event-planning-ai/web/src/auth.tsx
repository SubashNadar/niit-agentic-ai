import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { api } from "./api";
import type { Me } from "./types";

const TOKEN_KEY = "planpulse.token";

// Storage can be blocked (private mode, disabled cookies). The app still works for the session without it.
function readToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

function writeToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    else localStorage.removeItem(TOKEN_KEY);
  } catch {
    // Ignore: the in-memory state still holds the token for this tab.
  }
}

interface AuthState {
  token: string | null;
  me: Me | null;
  ready: boolean;
  signIn: (token: string) => void;
  signOut: () => void;
  refresh: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(readToken);
  const [me, setMe] = useState<Me | null>(null);
  const [ready, setReady] = useState(false);

  const refresh = useCallback(async () => {
    if (!token) {
      setMe(null);
      return;
    }
    try {
      setMe(await api.me(token));
    } catch {
      // Token expired or was revoked: drop it so the user signs in again.
      writeToken(null);
      setToken(null);
      setMe(null);
    }
  }, [token]);

  useEffect(() => {
    let cancelled = false;
    refresh().finally(() => {
      if (!cancelled) setReady(true);
    });
    return () => {
      cancelled = true;
    };
  }, [refresh]);

  const value = useMemo<AuthState>(
    () => ({
      token,
      me,
      ready,
      signIn: (next) => {
        writeToken(next);
        setToken(next);
      },
      signOut: () => {
        writeToken(null);
        setToken(null);
        setMe(null);
      },
      refresh,
    }),
    [token, me, ready, refresh],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used inside AuthProvider");
  return value;
}
