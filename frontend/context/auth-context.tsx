"use client";

import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { SESSION_EXPIRED_EVENT } from "@/lib/api";
import { clearToken, setToken } from "@/lib/auth-token";
import {
  requestLogout,
  requestToken,
  restoreSession,
  type Credentials,
  type User,
} from "@/services/auth";

type AuthState = {
  user: User | null;
  /** True until we know whether the refresh cookie still works. */
  loading: boolean;
  login: (credentials: Credentials) => Promise<User>;
  logout: () => void;
  setUser: (user: User) => void;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    async function restore() {
      const found = await restoreSession();
      if (!active) return;
      setUser(found);
      setLoading(false);
    }
    void restore();

    const signOut = () => setUser(null);
    window.addEventListener(SESSION_EXPIRED_EVENT, signOut);
    return () => {
      active = false;
      window.removeEventListener(SESSION_EXPIRED_EVENT, signOut);
    };
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      user,
      loading,
      setUser,
      login: async (credentials) => {
        const result = await requestToken(credentials);
        setToken(result.access_token);
        setUser(result.user);
        return result.user;
      },
      logout: () => {
        clearToken();
        setUser(null);
        requestLogout().catch(() => {
          // Offline: the cookie stays until it expires, but this tab is signed out.
        });
      },
    }),
    [user, loading],
  );

  return <AuthContext value={value}>{children}</AuthContext>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside AuthProvider.");
  return context;
}
