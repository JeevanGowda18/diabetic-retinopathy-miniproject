import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { authApi, getToken, setToken } from "@/api/client";

export type Role = "admin" | "doctor" | "staff";

export type CurrentUser = {
  id: number;
  name: string;
  email: string | null;
  role: Role;
  is_active: boolean;
  createdAt?: string;
  lastLoginAt?: string | null;
};

type AuthContextValue = {
  user: CurrentUser | null;
  token: string | null;
  loading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<CurrentUser>;
  logout: () => Promise<void>;
  refresh: () => Promise<void>;
  hasRole: (...roles: Role[]) => boolean;
};

const AuthContext = createContext<AuthContextValue | null>(null);

const STORAGE_USER_KEY = "drv_cached_user";

function decodeJwtPayload(token: string): CurrentUser | null {
  try {
    const parts = token.split(".");
    if (parts.length !== 3) return null;
    const payload = parts[1];
    // Base64url decode
    const decoded = atob(payload.replace(/-/g, "+").replace(/_/g, "/"));
    const parsed = JSON.parse(decoded);
    return {
      id: Number(parsed.sub) || 0,
      name: parsed.name || "User",
      email: parsed.email || null,
      role: (parsed.role as Role) || "staff",
      is_active: true,
    };
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [token, setTokenState] = useState<string | null>(() => getToken());
  const [loading, setLoading] = useState<boolean>(!!getToken());

  const refresh = useCallback(async () => {
    const current = getToken();
    if (!current) {
      setUser(null);
      setTokenState(null);
      setLoading(false);
      return;
    }
    try {
      const res = await authApi.me();
      const u = res.data.data as CurrentUser;
      setUser(u);
      setTokenState(current);
      // Cache user info for offline use
      try {
        localStorage.setItem(STORAGE_USER_KEY, JSON.stringify(u));
      } catch {
        /* ignore */
      }
    } catch {
      // Backend unavailable - try to use cached user data
      try {
        const cached = localStorage.getItem(STORAGE_USER_KEY);
        if (cached) {
          const u = JSON.parse(cached) as CurrentUser;
          setUser(u);
          setTokenState(current);
        } else {
          // Fall back to decoding the JWT payload
          const decoded = decodeJwtPayload(current);
          if (decoded) {
            setUser(decoded);
            setTokenState(current);
          }
        }
      } catch {
        setToken(null);
        setUser(null);
        setTokenState(null);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const res = await authApi.login(email.trim(), password);
    const data = res.data.data;
    setToken(data.token);
    setTokenState(data.token);
    const u = data.user as CurrentUser;
    setUser(u);
    setLoading(false);
    // Cache user info for offline use
    try {
      localStorage.setItem(STORAGE_USER_KEY, JSON.stringify(u));
    } catch {
      /* ignore */
    }
    return u;
  }, []);

  const logout = useCallback(async () => {
    try {
      await authApi.logout();
    } catch {
      /* the token is stateless; clearing it locally is enough */
    }
    setToken(null);
    setTokenState(null);
    setUser(null);
    try {
      localStorage.removeItem(STORAGE_USER_KEY);
    } catch {
      /* ignore */
    }
  }, []);

  const hasRole = useCallback(
    (...roles: Role[]) => !!user && roles.includes(user.role),
    [user],
  );

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      loading,
      isAuthenticated: !!token && !!user,
      login,
      logout,
      refresh,
      hasRole,
    }),
    [user, token, loading, login, logout, refresh, hasRole],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
