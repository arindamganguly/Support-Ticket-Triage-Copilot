"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  History,
  Inbox,
  LogIn,
  LogOut,
  User,
  UserPlus,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { fetchHealth } from "@/lib/api";
import { HealthResponse } from "@/lib/types";

export function AppHeader() {
  const pathname = usePathname();
  const { user, status, logout } = useAuth();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [offline, setOffline] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  useEffect(() => {
    let active = true;
    fetchHealth()
      .then((data) => {
        if (active) {
          setHealth(data);
          setOffline(false);
        }
      })
      .catch(() => {
        if (active) {
          setHealth(null);
          setOffline(true);
        }
      });
    return () => {
      active = false;
    };
  }, [pathname]);

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    try {
      await logout();
    } finally {
      setLoggingOut(false);
    }
  }

  const isAdmin = user?.role === "admin";
  const navItems = isAdmin
    ? [
        { href: "/admin", label: "Admin Dashboard", icon: BarChart3 },
        { href: "/admin/users", label: "Users", icon: User },
        { href: "/admin/tickets", label: "All Tickets", icon: History },
        { href: "/", label: "Triage Workspace", icon: Inbox },
      ]
    : [
        { href: "/", label: "Triage Workspace", icon: Inbox },
        { href: "/history", label: "Ticket History", icon: History },
        { href: "/evaluation", label: "Evaluation", icon: BarChart3 },
      ];

  const isAuthenticated = status === "authenticated" && user !== null;

  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-4 sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
        <div className="flex items-start justify-between gap-4">
          <div>
            <Link
              href={isAuthenticated ? "/" : "/login"}
              className="inline-flex items-center gap-2 text-lg font-semibold tracking-tight text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2 rounded"
            >
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-blue-600 text-sm font-bold text-white">
                ST
              </span>
              <span>Support Ticket Triage Copilot</span>
            </Link>
            <p className="mt-0.5 text-xs text-slate-500">
              AI-assisted classification, priority scoring, and response
              drafting for support agents
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center justify-between gap-2.5 sm:justify-end">
          {isAuthenticated ? (
            <>
              <nav
                aria-label="Primary navigation"
                className="flex flex-wrap items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-1"
              >
                {navItems.map((item) => {
                  const Icon = item.icon;
                  const isActive =
                    item.href === "/"
                      ? pathname === "/"
                      : pathname.startsWith(item.href);
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      className={`inline-flex items-center gap-1.5 rounded-md px-3 py-1.5 text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-1 ${
                        isActive
                          ? "bg-white text-slate-900 shadow-xs"
                          : "text-slate-600 hover:text-slate-900"
                      }`}
                    >
                      <Icon className="h-4 w-4" aria-hidden="true" />
                      <span>{item.label}</span>
                    </Link>
                  );
                })}
              </nav>

              <div
                className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
                title={`${user.email} (${user.role})`}
              >
                <User className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
                <span className="max-w-[140px] truncate">{user.name}</span>
                <span
                  className={
                    user.role === "admin"
                      ? "rounded-full bg-indigo-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-indigo-700"
                      : "rounded-full bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-700"
                  }
                >
                  {user.role === "admin" ? "Admin" : "Agent"}
                </span>
              </div>

              <button
                type="button"
                onClick={handleLogout}
                disabled={loggingOut}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-1 disabled:opacity-60"
              >
                <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                <span>{loggingOut ? "Signing out…" : "Logout"}</span>
              </button>
            </>
          ) : status === "unauthenticated" ? (
            <nav
              aria-label="Authentication navigation"
              className="flex items-center gap-2"
            >
              <Link
                href="/login"
                className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-blue-600 ${
                  pathname === "/login"
                    ? "border-blue-200 bg-blue-50 text-blue-700"
                    : "border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
                }`}
              >
                <LogIn className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Sign in</span>
              </Link>
              <Link
                href="/register"
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-blue-600 ${
                  pathname === "/register"
                    ? "bg-blue-700 text-white"
                    : "bg-blue-600 text-white hover:bg-blue-700"
                }`}
              >
                <UserPlus className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Register</span>
              </Link>
            </nav>
          ) : null}

          <div
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
            title={
              offline
                ? "Cannot connect to FastAPI backend"
                : health?.provider_configured
                  ? `Connected to ${health.llm_provider} (${health.llm_model})`
                  : "No LLM API key configured — using deterministic demo fallback"
            }
          >
            <Activity
              className={`h-3.5 w-3.5 ${
                offline
                  ? "text-rose-600"
                  : health?.provider_configured
                    ? "text-emerald-600"
                    : "text-amber-600"
              }`}
              aria-hidden="true"
            />
            {offline ? (
              <span className="text-rose-700">API Offline</span>
            ) : health ? (
              health.provider_configured ? (
                <span className="text-emerald-800">
                  {health.llm_provider} Live
                </span>
              ) : (
                <span className="text-amber-800">Demo Fallback Mode</span>
              )
            ) : (
              <span className="text-slate-500">Checking API…</span>
            )}
          </div>
        </div>
      </div>
    </header>
  );
}
