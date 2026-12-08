"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  Inbox,
  Loader2,
  RefreshCw,
  Shield,
  Ticket,
  UserCheck,
  Users,
  UserX,
} from "lucide-react";
import { ApiError, fetchAdminOverview } from "@/lib/api";
import { AdminOverviewResponse } from "@/lib/types";

export function AdminOverview() {
  const [overview, setOverview] = useState<AdminOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchAdminOverview();
      setOverview(data);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to load admin overview metrics."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-xs">
        <div>
          <div className="flex items-center gap-2">
            <span className="inline-flex items-center gap-1 rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
              <Shield className="h-3.5 w-3.5" aria-hidden="true" />
              Admin Control Center
            </span>
          </div>
          <h1 className="mt-2 text-xl font-bold tracking-tight text-slate-900">
            Admin Dashboard
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Manage support user roles, account access status, and platform-wide
            triaged tickets.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadOverview()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600 disabled:opacity-50"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          <span>Refresh</span>
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          <div className="flex items-center gap-2">
            <AlertCircle className="h-4 w-4 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={() => void loadOverview()}
            className="rounded-lg border border-red-300 bg-white px-3 py-1 text-xs font-semibold text-red-700 hover:bg-red-100"
          >
            Retry
          </button>
        </div>
      )}

      {loading && !overview ? (
        <div className="flex min-h-[200px] items-center justify-center rounded-xl border border-slate-200 bg-white p-8 shadow-xs">
          <div className="text-center">
            <Loader2
              className="mx-auto h-6 w-6 animate-spin text-blue-600"
              aria-hidden="true"
            />
            <p className="mt-2 text-sm text-slate-600">
              Loading platform overview…
            </p>
          </div>
        </div>
      ) : overview ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <StatCard
            label="Total Users"
            value={overview.total_users}
            detail={`${overview.admin_count} Admin • ${overview.agent_count} Agent`}
            icon={<Users className="h-4 w-4 text-blue-600" aria-hidden="true" />}
          />
          <StatCard
            label="Active Accounts"
            value={overview.active_users}
            detail="Permitted to sign in"
            icon={
              <UserCheck
                className="h-4 w-4 text-emerald-600"
                aria-hidden="true"
              />
            }
          />
          <StatCard
            label="Disabled Accounts"
            value={overview.disabled_users}
            detail="Blocked from sign in & API access"
            icon={<UserX className="h-4 w-4 text-amber-600" aria-hidden="true" />}
          />
          <StatCard
            label="Administrators"
            value={overview.admin_count}
            detail="Full platform & user management"
            icon={<Shield className="h-4 w-4 text-indigo-600" aria-hidden="true" />}
          />
          <StatCard
            label="Support Agents"
            value={overview.agent_count}
            detail="Triage & personal ticket history"
            icon={
              <CheckCircle2
                className="h-4 w-4 text-sky-600"
                aria-hidden="true"
              />
            }
          />
          <StatCard
            label="Total Triaged Tickets"
            value={overview.total_tickets}
            detail="Across all agent workspaces"
            icon={
              <Ticket className="h-4 w-4 text-slate-700" aria-hidden="true" />
            }
          />
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Link
          href="/admin/users"
          className="group rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-blue-300 hover:shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
        >
          <div className="flex items-center justify-between">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-50 text-indigo-600">
              <Users className="h-5 w-5" aria-hidden="true" />
            </span>
            <ArrowRight
              className="h-4 w-4 text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-blue-600"
              aria-hidden="true"
            />
          </div>
          <h2 className="mt-3 text-base font-semibold text-slate-900">
            User & Role Management
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            View registered accounts, promote or demote roles, and enable or
            disable access.
          </p>
        </Link>

        <Link
          href="/admin/tickets"
          className="group rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-blue-300 hover:shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
        >
          <div className="flex items-center justify-between">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-blue-50 text-blue-600">
              <Ticket className="h-5 w-5" aria-hidden="true" />
            </span>
            <ArrowRight
              className="h-4 w-4 text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-blue-600"
              aria-hidden="true"
            />
          </div>
          <h2 className="mt-3 text-base font-semibold text-slate-900">
            All Tickets Oversight
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Browse every triaged support ticket across the organization and
            inspect full details.
          </p>
        </Link>

        <Link
          href="/"
          className="group rounded-xl border border-slate-200 bg-white p-5 shadow-xs transition hover:border-blue-300 hover:shadow-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
        >
          <div className="flex items-center justify-between">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-lg bg-slate-100 text-slate-700">
              <Inbox className="h-5 w-5" aria-hidden="true" />
            </span>
            <ArrowRight
              className="h-4 w-4 text-slate-400 transition group-hover:translate-x-0.5 group-hover:text-blue-600"
              aria-hidden="true"
            />
          </div>
          <h2 className="mt-3 text-base font-semibold text-slate-900">
            Triage Workspace
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Open the live ticket classification and reply drafting workspace.
          </p>
        </Link>
      </div>
    </div>
  );
}

function StatCard({
  label,
  value,
  detail,
  icon,
}: {
  label: string;
  value: number;
  detail: string;
  icon: React.ReactNode;
}) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
          {label}
        </span>
        <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-slate-50">
          {icon}
        </span>
      </div>
      <p className="mt-2 text-2xl font-bold text-slate-900">{value}</p>
      <p className="mt-1 text-xs text-slate-600">{detail}</p>
    </div>
  );
}
