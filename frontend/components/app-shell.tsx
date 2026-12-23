"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  Clock,
  History,
  Inbox,
  LogOut,
  Menu,
  Shield,
  Ticket,
  TrendingUp,
  User,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "@/components/auth/AuthProvider";
import { NotificationBell } from "@/components/notifications/NotificationBell";
import { BrandMark } from "@/components/ui/brand-mark";
import { fetchHealth } from "@/lib/api";
import { HealthResponse } from "@/lib/types";

const PUBLIC_PATHS = new Set([
  "/",
  "/login",
  "/register",
  "/verify-email",
  "/privacy",
  "/terms",
]);

function getPageTitle(pathname: string): string {
  if (pathname === "/dashboard") return "Agent Workspace";
  if (pathname === "/agent/my-tickets") return "My Tickets";
  if (pathname === "/agent/analytics") return "My Analytics & Reports";
  if (pathname === "/history") return "Ticket History";
  if (pathname.startsWith("/history/")) return "Ticket Detail";
  if (pathname === "/evaluation") return "Evaluation";
  if (pathname === "/notifications") return "Notifications";
  if (pathname === "/admin") return "Admin Dashboard";
  if (pathname === "/admin/analytics") return "Analytics & Reports";
  if (pathname === "/admin/users") return "User Management";
  if (pathname === "/admin/knowledge-base") return "Knowledge Base";
  if (pathname === "/knowledge") return "Knowledge Base";
  if (pathname === "/admin/tickets") return "Ticket Management";
  if (pathname === "/admin/agents") return "Agent Workload";
  if (pathname === "/admin/sla-settings") return "SLA Policy Settings";
  return "Workspace";
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname() || "/";
  const router = useRouter();
  const { status, user, logout } = useAuth();
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthOffline, setHealthOffline] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const isPublicFeedbackRoute = pathname.startsWith("/feedback/");
  const isPublicRoute = PUBLIC_PATHS.has(pathname) || isPublicFeedbackRoute;
  const isAuthenticated =
    status === "authenticated" && user !== null && user.is_verified && user.is_active;
  const isAdmin = user?.role === "admin";
  const workspaceHome = isAdmin ? "/admin" : "/dashboard";

  useEffect(() => {
    if (isPublicFeedbackRoute) return;
    let active = true;
    fetchHealth()
      .then((res) => {
        if (active) {
          setHealth(res);
          setHealthOffline(false);
        }
      })
      .catch(() => {
        if (active) setHealthOffline(true);
      });
    return () => {
      active = false;
    };
  }, [isPublicFeedbackRoute]);

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!mobileMenuOpen) return;
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setMobileMenuOpen(false);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [mobileMenuOpen]);

  async function handleLogout() {
    if (loggingOut) return;
    setLoggingOut(true);
    try {
      await logout();
      router.replace("/login");
    } finally {
      setLoggingOut(false);
    }
  }

  const healthLabel = healthOffline
    ? "API Offline"
    : !health
      ? "Checking API"
      : health.provider_configured
        ? "LLM Connected"
        : "Demo Fallback";

  const healthBadgeClass = healthOffline
    ? "border-[#FECDCA] bg-[#FEF3F2] text-[#B42318]"
    : !health
      ? "border-[#E4E7EC] bg-[#F7F8FA] text-[#667085]"
      : health.provider_configured
        ? "border-[#ABEFC6] bg-[#ECFDF3] text-[#067647]"
        : "border-[#FEDF89] bg-[#FFFAEB] text-[#B54708]";

  if (isPublicFeedbackRoute) {
    return <div className="min-h-screen bg-[#F7F8FA]">{children}</div>;
  }

  if (isPublicRoute || !isAuthenticated) {
    return (
      <div className="flex min-h-screen flex-col bg-[#F7F8FA] print:bg-white">
        <header className="sticky top-0 z-30 border-b border-[#E4E7EC] bg-white print:hidden">
          <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
            <Link
              href="/"
              className="flex items-center gap-2.5 rounded-md focus:outline-none focus:ring-2 focus:ring-[#285779]"
            >
              <BrandMark className="h-8 w-8 shrink-0" />
              <div className="leading-tight">
                <span className="block text-sm font-semibold tracking-tight text-[#17212B]">
                  Support Ticket Triage Copilot
                </span>
                <span className="hidden text-xs text-[#667085] sm:block">
                  Ticket operations workspace
                </span>
              </div>
            </Link>

            <nav
              aria-label="Public navigation"
              className="hidden items-center gap-6 md:flex"
            >
              <Link
                href="/#workflow"
                className="text-sm font-medium text-[#667085] hover:text-[#17212B] focus:outline-none focus:ring-2 focus:ring-[#285779] rounded-md px-1 py-0.5"
              >
                Workflow
              </Link>
              <Link
                href="/#capabilities"
                className="text-sm font-medium text-[#667085] hover:text-[#17212B] focus:outline-none focus:ring-2 focus:ring-[#285779] rounded-md px-1 py-0.5"
              >
                Capabilities
              </Link>
              <Link
                href="/privacy"
                className="text-sm font-medium text-[#667085] hover:text-[#17212B] focus:outline-none focus:ring-2 focus:ring-[#285779] rounded-md px-1 py-0.5"
              >
                Privacy
              </Link>
              <Link
                href="/terms"
                className="text-sm font-medium text-[#667085] hover:text-[#17212B] focus:outline-none focus:ring-2 focus:ring-[#285779] rounded-md px-1 py-0.5"
              >
                Terms
              </Link>
            </nav>

            <div className="flex items-center gap-2.5">
              {isAuthenticated ? (
                <>
                  <Link
                    href={workspaceHome}
                    className="inline-flex items-center rounded-md bg-[#285779] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-1"
                  >
                    Open workspace
                  </Link>
                  <button
                    type="button"
                    onClick={handleLogout}
                    disabled={loggingOut}
                    className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-2 text-xs font-medium text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-50"
                  >
                    <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Sign out</span>
                  </button>
                </>
              ) : (
                <>
                  <Link
                    href="/login"
                    className="inline-flex items-center rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                  >
                    Sign in
                  </Link>
                  <Link
                    href="/register"
                    className="inline-flex items-center rounded-md bg-[#285779] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-1"
                  >
                    Create account
                  </Link>
                </>
              )}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
          {children}
        </main>

        <footer className="border-t border-[#E4E7EC] bg-white print:hidden">
          <div className="mx-auto flex max-w-6xl flex-col gap-3 px-4 py-5 text-xs text-[#667085] sm:flex-row sm:items-center sm:justify-between sm:px-6 lg:px-8">
            <div className="space-y-0.5">
              <p className="font-medium text-[#17212B]">
                Support Ticket Triage Copilot
              </p>
              <p>
                Assistive workflow: support agents review suggested replies
                before sending.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-4">
              <Link
                href="/privacy"
                className="font-medium text-[#667085] hover:text-[#17212B] hover:underline"
              >
                Privacy Policy
              </Link>
              <Link
                href="/terms"
                className="font-medium text-[#667085] hover:text-[#17212B] hover:underline"
              >
                Terms and Conditions
              </Link>
              <span
                className={`inline-flex items-center gap-1.5 rounded border px-2 py-0.5 text-[11px] font-medium ${healthBadgeClass}`}
              >
                <Activity className="h-3 w-3" aria-hidden="true" />
                <span>{healthLabel}</span>
              </span>
            </div>
          </div>
        </footer>
      </div>
    );
  }

  const adminNavItems = [
    { href: "/admin", label: "Admin Dashboard", icon: Shield },
    { href: "/admin/analytics", label: "Analytics", icon: TrendingUp },
    { href: "/admin/tickets", label: "Ticket Management", icon: Ticket },
    { href: "/admin/knowledge-base", label: "Knowledge Base", icon: BookOpen },
    { href: "/admin/agents", label: "Agent Workload", icon: Activity },
    { href: "/admin/sla-settings", label: "SLA Settings", icon: Clock },
    { href: "/admin/users", label: "User Management", icon: Users },
  ];

  const agentNavItems = [
    { href: "/dashboard", label: "Agent Workspace", icon: Inbox },
    { href: "/agent/my-tickets", label: "My Tickets", icon: Ticket },
    ...(!isAdmin
      ? [{ href: "/agent/analytics", label: "Analytics", icon: TrendingUp }]
      : []),
    { href: "/knowledge", label: "Knowledge Base", icon: BookOpen },
    {
      href: "/history",
      label: isAdmin ? "My Ticket History" : "Ticket History",
      icon: History,
    },
    { href: "/notifications", label: "Notifications", icon: Bell },
    { href: "/evaluation", label: "Evaluation", icon: BarChart3 },
  ];

  function isNavActive(href: string): boolean {
    if (href === "/admin") return pathname === "/admin";
    if (href === "/dashboard") return pathname === "/dashboard";
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-white">
      <div>
        <div className="flex h-14 items-center justify-between border-b border-[#E4E7EC] px-4">
          <Link
            href="/"
            className="flex items-center gap-2.5 rounded-md focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            <BrandMark className="h-7 w-7 shrink-0" />
            <span className="text-sm font-semibold tracking-tight text-[#17212B]">
              Triage Copilot
            </span>
          </Link>
          <button
            type="button"
            onClick={() => setMobileMenuOpen(false)}
            aria-label="Close navigation menu"
            className="inline-flex h-8 w-8 items-center justify-center rounded-md text-[#667085] hover:bg-[#F2F4F7] lg:hidden"
          >
            <X className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>

        <nav
          aria-label="Workspace navigation"
          className="space-y-5 px-3 py-4"
        >
          {isAdmin && (
            <div>
              <p className="px-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#667085]">
                Administration
              </p>
              <ul className="mt-1.5 space-y-1">
                {adminNavItems.map((item) => {
                  const Icon = item.icon;
                  const active = isNavActive(item.href);
                  return (
                    <li key={item.href}>
                      <Link
                        href={item.href}
                        className={`flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[#285779] ${
                          active
                            ? "border border-[#C5D7E5] bg-[#EEF4F8] text-[#1F4661]"
                            : "border border-transparent text-[#475467] hover:bg-[#F7F8FA] hover:text-[#17212B]"
                        }`}
                      >
                        <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                        <span>{item.label}</span>
                      </Link>
                    </li>
                  );
                })}
              </ul>
            </div>
          )}

          <div>
            <p className="px-2.5 text-[11px] font-semibold uppercase tracking-wider text-[#667085]">
              {isAdmin ? "Support Workspace" : "Workspace"}
            </p>
            <ul className="mt-1.5 space-y-1">
              {agentNavItems.map((item) => {
                const Icon = item.icon;
                const active = isNavActive(item.href);
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      className={`flex items-center gap-2.5 rounded-md px-2.5 py-2 text-sm font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[#285779] ${
                        active
                          ? "border border-[#C5D7E5] bg-[#EEF4F8] text-[#1F4661]"
                          : "border border-transparent text-[#475467] hover:bg-[#F7F8FA] hover:text-[#17212B]"
                      }`}
                    >
                      <Icon className="h-4 w-4 shrink-0" aria-hidden="true" />
                      <span>{item.label}</span>
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        </nav>
      </div>

      <div className="space-y-3 border-t border-[#E4E7EC] p-4">
        <div
          className={`inline-flex w-full items-center gap-2 rounded-md border px-2.5 py-1.5 text-xs font-medium ${healthBadgeClass}`}
          title={
            health?.provider_configured
              ? `Connected to ${health.llm_provider} (${health.llm_model})`
              : "No LLM API key configured. Using deterministic demo fallback."
          }
        >
          <Activity className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
          <span className="truncate">{healthLabel}</span>
        </div>

        <div className="flex items-center justify-between text-xs text-[#667085]">
          <Link href="/privacy" className="hover:text-[#17212B] hover:underline">
            Privacy
          </Link>
          <Link href="/terms" className="hover:text-[#17212B] hover:underline">
            Terms
          </Link>
        </div>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[#F7F8FA]">
      <aside className="hidden w-64 shrink-0 border-r border-[#E4E7EC] bg-white lg:block">
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-[#17212B]/40"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 max-w-[85vw] border-r border-[#E4E7EC] bg-white shadow-lg">
            {sidebarContent}
          </aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 items-center justify-between gap-3 border-b border-[#E4E7EC] bg-white px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              aria-label="Open navigation menu"
              className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[#E4E7EC] bg-white text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] lg:hidden"
            >
              <Menu className="h-4 w-4" aria-hidden="true" />
            </button>
            <span className="text-sm font-semibold text-[#17212B]">
              {getPageTitle(pathname)}
            </span>
          </div>

          <div className="flex items-center gap-2.5">
            <NotificationBell />
            <div
              className="flex items-center gap-2 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-2.5 py-1.5 text-xs"
              title={user.email}
            >
              <User className="h-3.5 w-3.5 text-[#667085]" aria-hidden="true" />
              <span className="hidden max-w-[140px] truncate font-medium text-[#17212B] sm:inline">
                {user.name}
              </span>
              <span
                className={
                  user.role === "admin"
                    ? "rounded border border-[#C5D7E5] bg-[#EEF4F8] px-1.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-[#1F4661]"
                    : "rounded border border-[#E4E7EC] bg-white px-1.5 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-[#475467]"
                }
              >
                {user.role === "admin" ? "Admin" : "Agent"}
              </span>
            </div>

            <button
              type="button"
              onClick={handleLogout}
              disabled={loggingOut}
              className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-medium text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-50"
            >
              <LogOut className="h-3.5 w-3.5" aria-hidden="true" />
              <span className="hidden sm:inline">
                {loggingOut ? "Signing out..." : "Sign out"}
              </span>
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
          {children}
        </main>
      </div>
    </div>
  );
}
