"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import {
  fetchCurrentUser,
  logoutUser,
  registerUnauthorizedHandler,
  setCsrfToken,
} from "@/lib/api";
import { AuthStatus } from "@/lib/auth";
import { AuthUser } from "@/lib/types";

interface AuthContextValue {
  user: AuthUser | null;
  status: AuthStatus;
  setAuthenticatedUser: (user: AuthUser) => void;
  refreshSession: () => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");

  const refreshSession = useCallback(async () => {
    try {
      const data = await fetchCurrentUser();
      setUser(data.user);
      setStatus("authenticated");
    } catch {
      setCsrfToken(null);
      setUser(null);
      setStatus("unauthenticated");
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchCurrentUser()
      .then((data) => {
        if (active) {
          setUser(data.user);
          setStatus("authenticated");
        }
      })
      .catch(() => {
        if (active) {
          setCsrfToken(null);
          setUser(null);
          setStatus("unauthenticated");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    registerUnauthorizedHandler(() => {
      setCsrfToken(null);
      setUser(null);
      setStatus("unauthenticated");
      router.replace("/login");
    });
    return () => {
      registerUnauthorizedHandler(null);
    };
  }, [router]);

  const setAuthenticatedUser = useCallback((nextUser: AuthUser) => {
    setUser(nextUser);
    setStatus("authenticated");
  }, []);

  const logout = useCallback(async () => {
    try {
      await logoutUser();
    } catch {
      // Clear local session state even if network request fails.
    } finally {
      setCsrfToken(null);
      setUser(null);
      setStatus("unauthenticated");
      router.replace("/login");
    }
  }, [router]);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      status,
      setAuthenticatedUser,
      refreshSession,
      logout,
    }),
    [user, status, setAuthenticatedUser, refreshSession, logout]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used inside AuthProvider.");
  }
  return ctx;
}
