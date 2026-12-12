"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  AlertOctagon,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Clock,
  Inbox,
  Loader2,
  RefreshCw,
  Shield,
  Ticket,
  UserCheck,
  Users,
  UserX,
} from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import { AgentWorkloadTable } from "@/components/workload/AgentWorkloadTable";
import {
  ApiError,
  fetchAdminOverview,
  fetchAdminSlaSummary,
  fetchTicketStatusCounts,
} from "@/lib/api";
import {
  AdminOverviewResponse,
  AdminSLASummaryResponse,
  TicketStatusCountsResponse,
} from "@/lib/types";

export function AdminOverview() {
  const [overview, setOverview] = useState<AdminOverviewResponse | null>(null);
  const [statusCounts, setStatusCounts] =
    useState<TicketStatusCountsResponse | null>(null);
  const [slaSummary, setSlaSummary] = useState<AdminSLASummaryResponse | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [overviewData, countsData, slaData] = await Promise.all([
        fetchAdminOverview(),
        fetchTicketStatusCounts(),
        fetchAdminSlaSummary(),
      ]);
      setOverview(overviewData);
      setStatusCounts(countsData);
      setSlaSummary(slaData);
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
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[#E4E7EC] bg-white px-5 py-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2.5 py-0.5 text-xs font-semibold text-[#1F4661]">
            <Shield className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Administration</span>
          </span>
          <h1 className="mt-2 text-xl font-semibold tracking-tight text-[#17212B]">
            Admin Dashboard
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Platform user counts, role access controls, and organization-wide
            triaged ticket oversight sourced directly from PostgreSQL.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadOverview()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-50"
        >
          <RefreshCw
            className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
            aria-hidden="true"
          />
          <span>Refresh</span>
        </button>
      </div>

      {error && (
        <InlineAlert
          variant="error"
          title="Unable to load overview"
          message={error}
          action={
            <button
              type="button"
              onClick={() => void loadOverview()}
              className="rounded-md border border-[#FECDCA] bg-white px-3 py-1 text-xs font-semibold text-[#B42318] hover:bg-[#FEF3F2]"
            >
              Retry
            </button>
          }
        />
      )}

      {loading && !overview ? (
        <div className="flex min-h-[200px] items-center justify-center rounded-lg border border-[#E4E7EC] bg-white p-8">
          <div className="text-center">
            <Loader2
              className="mx-auto h-6 w-6 animate-spin text-[#285779]"
              aria-hidden="true"
            />
            <p className="mt-2 text-sm text-[#667085]">
              Loading platform overview...
            </p>
          </div>
        </div>
      ) : overview ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
          <StatCard
            label="Total Users"
            value={overview.total_users}
            detail={`${overview.admin_count} Admin, ${overview.agent_count} Agent`}
            icon={<Users className="h-4 w-4 text-[#285779]" aria-hidden="true" />}
          />
          <StatCard
            label="Active Accounts"
            value={overview.active_users}
            detail="Permitted to sign in"
            icon={
              <UserCheck
                className="h-4 w-4 text-[#067647]"
                aria-hidden="true"
              />
            }
          />
          <StatCard
            label="Disabled Accounts"
            value={overview.disabled_users}
            detail="Blocked from sign-in and API access"
            icon={<UserX className="h-4 w-4 text-[#B54708]" aria-hidden="true" />}
          />
          <StatCard
            label="Administrators"
            value={overview.admin_count}
            detail="User role and oversight access"
            icon={<Shield className="h-4 w-4 text-[#285779]" aria-hidden="true" />}
          />
          <StatCard
            label="Support Agents"
            value={overview.agent_count}
            detail="Workspace triage and own ticket history"
            icon={
              <CheckCircle2
                className="h-4 w-4 text-[#285779]"
                aria-hidden="true"
              />
            }
          />
          <StatCard
            label="Total Triaged Tickets"
            value={overview.total_tickets}
            detail="Across all agent workspaces"
            icon={
              <Ticket className="h-4 w-4 text-[#17212B]" aria-hidden="true" />
            }
          />
        </div>
      ) : null}

      {statusCounts && (
        <section
          aria-labelledby="admin-status-breakdown-heading"
          className="rounded-lg border border-[#E4E7EC] bg-white p-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2
                id="admin-status-breakdown-heading"
                className="text-sm font-semibold text-[#17212B]"
              >
                Ticket Lifecycle Status Breakdown
              </h2>
              <p className="mt-0.5 text-xs text-[#667085]">
                Real counts across all {statusCounts.total} organization ticket
                {statusCounts.total === 1 ? "" : "s"}.
              </p>
            </div>
            <Link
              href="/admin/tickets"
              className="text-xs font-semibold text-[#285779] hover:text-[#1F4661] hover:underline"
            >
              Open Ticket Management
            </Link>
          </div>

          <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
            {[
              { key: "open", label: "Open", count: statusCounts.open },
              {
                key: "in_progress",
                label: "In Progress",
                count: statusCounts.in_progress,
              },
              {
                key: "waiting_for_customer",
                label: "Waiting for Customer",
                count: statusCounts.waiting_for_customer,
              },
              {
                key: "resolved",
                label: "Resolved",
                count: statusCounts.resolved,
              },
              { key: "closed", label: "Closed", count: statusCounts.closed },
            ].map((item) => (
              <Link
                key={item.key}
                href={`/admin/tickets?status=${item.key}`}
                className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-3.5 py-3 transition-colors hover:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]"
              >
                <p className="text-[11px] font-semibold uppercase tracking-wide text-[#667085]">
                  {item.label}
                </p>
                <p className="mt-1 text-xl font-semibold tabular-nums text-[#17212B]">
                  {item.count}
                </p>
              </Link>
            ))}
          </div>
        </section>
      )}

      {slaSummary && (
        <section
          aria-labelledby="admin-sla-summary-heading"
          className="rounded-lg border border-[#E4E7EC] bg-white p-5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2
                id="admin-sla-summary-heading"
                className="text-sm font-semibold text-[#17212B]"
              >
                SLA Compliance Overview
              </h2>
              <p className="mt-0.5 text-xs text-[#667085]">
                Live SLA counts computed from PostgreSQL across{" "}
                {slaSummary.active_evaluated_tickets} non-closed active ticket
                {slaSummary.active_evaluated_tickets === 1 ? "" : "s"}.
              </p>
            </div>
            <Link
              href="/admin/sla-settings"
              className="text-xs font-semibold text-[#285779] hover:text-[#1F4661] hover:underline"
            >
              Configure SLA Policies
            </Link>
          </div>

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-md border border-[#FEDF89] bg-[#FFFAEB] px-4 py-3">
              <div className="flex items-center justify-between text-xs font-semibold text-[#B54708]">
                <span>At Risk (Active)</span>
                <AlertTriangle className="h-4 w-4" aria-hidden="true" />
              </div>
              <p className="mt-1.5 text-2xl font-semibold tabular-nums text-[#17212B]">
                {slaSummary.at_risk_tickets}
              </p>
              <p className="mt-0.5 text-[11px] text-[#667085]">
                Active tickets approaching SLA deadline
              </p>
            </div>

            <div className="rounded-md border border-[#FECDCA] bg-[#FEF3F2] px-4 py-3">
              <div className="flex items-center justify-between text-xs font-semibold text-[#B42318]">
                <span>First Response Breaches</span>
                <AlertOctagon className="h-4 w-4" aria-hidden="true" />
              </div>
              <p className="mt-1.5 text-2xl font-semibold tabular-nums text-[#17212B]">
                {slaSummary.first_response_breaches}
              </p>
              <p className="mt-0.5 text-[11px] text-[#667085]">
                Missed initial customer response target
              </p>
            </div>

            <div className="rounded-md border border-[#FECDCA] bg-[#FEF3F2] px-4 py-3">
              <div className="flex items-center justify-between text-xs font-semibold text-[#B42318]">
                <span>Resolution Breaches</span>
                <Clock className="h-4 w-4" aria-hidden="true" />
              </div>
              <p className="mt-1.5 text-2xl font-semibold tabular-nums text-[#17212B]">
                {slaSummary.resolution_breaches}
              </p>
              <p className="mt-0.5 text-[11px] text-[#667085]">
                Exceeded full resolution target
              </p>
            </div>

            <div className="rounded-md border border-[#ABEFC6] bg-[#ECFDF3] px-4 py-3">
              <div className="flex items-center justify-between text-xs font-semibold text-[#067647]">
                <span>Meeting Both SLAs</span>
                <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              </div>
              <p className="mt-1.5 text-2xl font-semibold tabular-nums text-[#17212B]">
                {slaSummary.meeting_both_slas}
              </p>
              <p className="mt-0.5 text-[11px] text-[#667085]">
                On track or met on response and resolution
              </p>
            </div>
          </div>
        </section>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <Link
          href="/admin/users"
          className="group rounded-lg border border-[#E4E7EC] bg-white p-5 transition-colors hover:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          <div className="flex items-center justify-between">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[#C5D7E5] bg-[#EEF4F8] text-[#285779]">
              <Users className="h-5 w-5" aria-hidden="true" />
            </span>
            <ArrowRight
              className="h-4 w-4 text-[#667085] transition-transform group-hover:translate-x-0.5 group-hover:text-[#285779]"
              aria-hidden="true"
            />
          </div>
          <h2 className="mt-3 text-base font-semibold text-[#17212B]">
            User &amp; Role Management
          </h2>
          <p className="mt-1 text-sm text-[#667085]">
            Inspect user accounts, promote or demote roles, and enable or
            disable access.
          </p>
        </Link>

        <Link
          href="/admin/tickets"
          className="group rounded-lg border border-[#E4E7EC] bg-white p-5 transition-colors hover:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          <div className="flex items-center justify-between">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[#C5D7E5] bg-[#EEF4F8] text-[#285779]">
              <Ticket className="h-5 w-5" aria-hidden="true" />
            </span>
            <ArrowRight
              className="h-4 w-4 text-[#667085] transition-transform group-hover:translate-x-0.5 group-hover:text-[#285779]"
              aria-hidden="true"
            />
          </div>
          <h2 className="mt-3 text-base font-semibold text-[#17212B]">
            Ticket Management
          </h2>
          <p className="mt-1 text-sm text-[#667085]">
            Review unassigned and assigned support tickets, assign owners, and
            inspect ticket details.
          </p>
        </Link>

        <Link
          href="/admin/agents"
          className="group rounded-lg border border-[#E4E7EC] bg-white p-5 transition-colors hover:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          <div className="flex items-center justify-between">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-md border border-[#E4E7EC] bg-[#F7F8FA] text-[#17212B]">
              <Inbox className="h-5 w-5" aria-hidden="true" />
            </span>
            <ArrowRight
              className="h-4 w-4 text-[#667085] transition-transform group-hover:translate-x-0.5 group-hover:text-[#285779]"
              aria-hidden="true"
            />
          </div>
          <h2 className="mt-3 text-base font-semibold text-[#17212B]">
            Agent Workload
          </h2>
          <p className="mt-1 text-sm text-[#667085]">
            View real database-calculated assigned ticket counts per active
            Agent.
          </p>
        </Link>
      </div>

      <AgentWorkloadTable compact />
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
    <div className="rounded-lg border border-[#E4E7EC] bg-white p-5">
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
          {label}
        </span>
        <span className="inline-flex h-8 w-8 items-center justify-center rounded-md border border-[#E4E7EC] bg-[#F7F8FA]">
          {icon}
        </span>
      </div>
      <p className="mt-2 text-2xl font-semibold tabular-nums text-[#17212B]">
        {value}
      </p>
      <p className="mt-1 text-xs text-[#667085]">{detail}</p>
    </div>
  );
}
