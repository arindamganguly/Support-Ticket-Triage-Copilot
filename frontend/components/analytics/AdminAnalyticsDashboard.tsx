"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  Clock,
  Download,
  Inbox,
  Info,
  Shield,
  Ticket,
  Timer,
  TrendingUp,
} from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import {
  ApiError,
  downloadAnalyticsCsvReport,
  fetchAdminAgentPerformance,
  fetchAdminAnalyticsOverview,
  fetchAdminCategoryDistribution,
  fetchAdminSlaPerformance,
  fetchAdminStatusDistribution,
  fetchAdminTicketTrends,
  fetchAdminUrgencyDistribution,
} from "@/lib/api";
import {
  AdminAnalyticsOverviewResponse,
  AgentPerformanceResponse,
  AnalyticsFilterState,
  CategoryDistributionResponse,
  SLAPerformanceResponse,
  StatusDistributionResponse,
  TicketTrendsResponse,
  UrgencyDistributionResponse,
} from "@/lib/types";
import { AgentPerformanceTable } from "./AgentPerformanceTable";
import {
  HorizontalBarItem,
  HorizontalDistributionCard,
  SlaOutcomesCard,
  TicketVolumeTrendChart,
} from "./AnalyticsCharts";
import { AgentFilterOption, AnalyticsFilterBar } from "./AnalyticsFilterBar";
import { AIGovernanceSection } from "./AIGovernanceSection";
import { FeedbackQualitySection } from "./FeedbackQualitySection";
import {
  createDefaultAnalyticsFilters,
  formatComplianceRate,
  formatDurationSeconds,
  validateDateRange,
} from "./analytics-utils";

const STATUS_BAR_COLORS: Record<string, string> = {
  open: "bg-[#285779]",
  in_progress: "bg-[#3B6E94]",
  waiting_for_customer: "bg-[#B54708]",
  resolved: "bg-[#067647]",
  closed: "bg-[#667085]",
};

const URGENCY_BAR_COLORS: Record<string, string> = {
  critical: "bg-[#B42318]",
  high: "bg-[#B54708]",
  medium: "bg-[#285779]",
  low: "bg-[#667085]",
  unspecified: "bg-[#98A2B3]",
};

export function AdminAnalyticsDashboard() {
  const [filters, setFilters] = useState<AnalyticsFilterState>(
    createDefaultAnalyticsFilters
  );
  const [overview, setOverview] = useState<AdminAnalyticsOverviewResponse | null>(
    null
  );
  const [trends, setTrends] = useState<TicketTrendsResponse | null>(null);
  const [categories, setCategories] =
    useState<CategoryDistributionResponse | null>(null);
  const [urgencies, setUrgencies] =
    useState<UrgencyDistributionResponse | null>(null);
  const [statuses, setStatuses] = useState<StatusDistributionResponse | null>(
    null
  );
  const [agentPerf, setAgentPerf] = useState<AgentPerformanceResponse | null>(
    null
  );
  const [slaPerf, setSlaPerf] = useState<SLAPerformanceResponse | null>(null);
  const [knownAgents, setKnownAgents] = useState<AgentFilterOption[]>([]);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exportingKey, setExportingKey] = useState<string | null>(null);
  const [exportMessage, setExportMessage] = useState<string | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  const dateValidationError = useMemo(
    () => validateDateRange(filters.startDate, filters.endDate),
    [filters.startDate, filters.endDate]
  );

  const loadAnalytics = useCallback(async () => {
    if (dateValidationError) {
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const [
        ovRes,
        trendRes,
        catRes,
        urgRes,
        stRes,
        agentRes,
        slaRes,
      ] = await Promise.all([
        fetchAdminAnalyticsOverview(filters),
        fetchAdminTicketTrends(filters),
        fetchAdminCategoryDistribution(filters),
        fetchAdminUrgencyDistribution(filters),
        fetchAdminStatusDistribution(filters),
        fetchAdminAgentPerformance(filters),
        fetchAdminSlaPerformance(filters),
      ]);
      setOverview(ovRes);
      setTrends(trendRes);
      setCategories(catRes);
      setUrgencies(urgRes);
      setStatuses(stRes);
      setAgentPerf(agentRes);
      setSlaPerf(slaRes);

      if (!filters.agentId) {
        setKnownAgents(
          agentRes.items.map((item) => ({ id: item.agent_id, name: item.name }))
        );
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to load organization analytics."
      );
    } finally {
      setLoading(false);
    }
  }, [filters, dateValidationError]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  async function handleExport(
    key: string,
    path:
      | "/api/v1/admin/reports/tickets.csv"
      | "/api/v1/admin/reports/distributions.csv"
      | "/api/v1/admin/reports/agents.csv"
      | "/api/v1/admin/reports/sla.csv",
    fallbackFilename: string
  ) {
    if (dateValidationError || exportingKey) return;
    setExportingKey(key);
    setExportError(null);
    setExportMessage(null);
    try {
      const filename = await downloadAnalyticsCsvReport(path, filters, {
        includeAgent: true,
        fallbackFilename,
      });
      setExportMessage(`Exported ${filename} matching your active filters.`);
    } catch (err) {
      setExportError(
        err instanceof ApiError
          ? err.message
          : "Failed to export CSV report. Please try again."
      );
    } finally {
      setExportingKey(null);
    }
  }

  const categoryItems: HorizontalBarItem[] = useMemo(
    () =>
      (categories?.items ?? []).map((item) => ({
        key: item.category,
        label: item.label,
        count: item.count,
        percentage: item.percentage,
        barColorClass: "bg-[#285779]",
      })),
    [categories]
  );

  const urgencyItems: HorizontalBarItem[] = useMemo(
    () =>
      (urgencies?.items ?? []).map((item) => ({
        key: item.urgency,
        label: item.label,
        count: item.count,
        percentage: item.percentage,
        barColorClass: URGENCY_BAR_COLORS[item.urgency] ?? "bg-[#285779]",
      })),
    [urgencies]
  );

  const statusItems: HorizontalBarItem[] = useMemo(
    () =>
      (statuses?.items ?? []).map((item) => ({
        key: item.status,
        label: item.label,
        count: item.count,
        percentage: item.percentage,
        barColorClass: STATUS_BAR_COLORS[item.status] ?? "bg-[#285779]",
      })),
    [statuses]
  );

  const agentWorkloadItems: HorizontalBarItem[] = useMemo(
    () =>
      (agentPerf?.items ?? [])
        .slice()
        .sort((a, b) => b.active_workload - a.active_workload)
        .map((item) => ({
          key: item.agent_id,
          label: item.name,
          count: item.active_workload,
          badgeText: `${item.tickets_assigned_in_period} assigned in period`,
          barColorClass: "bg-[#1F4661]",
        })),
    [agentPerf]
  );

  const totalActiveWorkload = useMemo(
    () =>
      (agentPerf?.items ?? []).reduce(
        (sum, item) => sum + item.active_workload,
        0
      ),
    [agentPerf]
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 rounded-lg border border-[#E4E7EC] bg-white px-5 py-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2.5 py-0.5 text-xs font-semibold text-[#1F4661]">
            <Shield className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Organization Analytics</span>
          </span>
          <h1 className="mt-2 text-xl font-semibold tracking-tight text-[#17212B]">
            Analytics &amp; Reports
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Operational metrics, SLA compliance, and agent performance calculated directly from persisted ticket records.{" "}
            {overview && (
              <span className="font-medium text-[#17212B]">
                Selected range: {overview.period.start_date} to{" "}
                {overview.period.end_date} (UTC)
              </span>
            )}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <ExportButton
            label="Tickets CSV"
            loading={exportingKey === "tickets"}
            disabled={Boolean(dateValidationError) || Boolean(exportingKey)}
            onClick={() =>
              void handleExport(
                "tickets",
                "/api/v1/admin/reports/tickets.csv",
                "ticket-summary.csv"
              )
            }
          />
          <ExportButton
            label="Distributions CSV"
            loading={exportingKey === "distributions"}
            disabled={Boolean(dateValidationError) || Boolean(exportingKey)}
            onClick={() =>
              void handleExport(
                "distributions",
                "/api/v1/admin/reports/distributions.csv",
                "category-urgency-distribution.csv"
              )
            }
          />
          <ExportButton
            label="Agents CSV"
            loading={exportingKey === "agents"}
            disabled={Boolean(dateValidationError) || Boolean(exportingKey)}
            onClick={() =>
              void handleExport(
                "agents",
                "/api/v1/admin/reports/agents.csv",
                "agent-workload-performance.csv"
              )
            }
          />
          <ExportButton
            label="SLA CSV"
            loading={exportingKey === "sla"}
            disabled={Boolean(dateValidationError) || Boolean(exportingKey)}
            onClick={() =>
              void handleExport(
                "sla",
                "/api/v1/admin/reports/sla.csv",
                "sla-performance.csv"
              )
            }
          />
        </div>
      </div>

      <AnalyticsFilterBar
        filters={filters}
        onChange={setFilters}
        onRefresh={() => void loadAnalytics()}
        loading={loading}
        showAgentFilter
        agentOptions={knownAgents}
      />

      {exportMessage && (
        <InlineAlert
          variant="success"
          message={exportMessage}
          action={
            <button
              type="button"
              onClick={() => setExportMessage(null)}
              className="text-xs font-semibold text-[#067647] hover:underline"
            >
              Dismiss
            </button>
          }
        />
      )}

      {exportError && (
        <InlineAlert
          variant="error"
          title="Export failed"
          message={exportError}
          action={
            <button
              type="button"
              onClick={() => setExportError(null)}
              className="text-xs font-semibold text-[#B42318] hover:underline"
            >
              Dismiss
            </button>
          }
        />
      )}

      {error && (
        <InlineAlert
          variant="error"
          title="Unable to load analytics"
          message={error}
          action={
            <button
              type="button"
              onClick={() => void loadAnalytics()}
              className="rounded-md border border-[#FECDCA] bg-white px-3 py-1 text-xs font-semibold text-[#B42318] hover:bg-[#FEF3F2]"
            >
              Retry
            </button>
          }
        />
      )}

      <section aria-label="Key performance indicators" className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <KpiCard
          loading={loading && !overview}
          label="Tickets Created"
          value={overview ? String(overview.tickets_created) : "—"}
          detail={
            overview
              ? `${overview.period.start_date} to ${overview.period.end_date} (UTC)`
              : "Tickets created in period"
          }
          tooltip="Count of tickets whose created_at falls within the selected UTC period."
          icon={<Ticket className="h-4 w-4 text-[#285779]" aria-hidden="true" />}
        />
        <KpiCard
          loading={loading && !overview}
          label="Tickets Resolved"
          value={overview ? String(overview.tickets_resolved) : "—"}
          detail="Latest qualifying resolution in period"
          tooltip="Tickets currently in resolved or closed status whose latest qualifying resolution timestamp falls in the selected period."
          icon={<CheckCircle2 className="h-4 w-4 text-[#067647]" aria-hidden="true" />}
        />
        <KpiCard
          loading={loading && !overview}
          label="Currently Open"
          badge="Current snapshot"
          value={overview ? String(overview.currently_open) : "—"}
          detail="Non-terminal tickets across all dates"
          tooltip="Live snapshot of tickets in Open, In Progress, or Waiting for Customer status matching attribute filters."
          icon={<Inbox className="h-4 w-4 text-[#1F4661]" aria-hidden="true" />}
        />
        <KpiCard
          loading={loading && !overview}
          label="Avg First Response Time"
          value={
            overview
              ? formatDurationSeconds(overview.average_first_response_seconds)
              : "—"
          }
          detail={
            overview
              ? `Based on ${overview.first_response_eligible_count} eligible ticket${overview.first_response_eligible_count === 1 ? "" : "s"} (UTC)`
              : "Wall-clock UTC elapsed time"
          }
          tooltip="Average elapsed wall-clock UTC time from ticket creation to recorded first response, excluding tickets without a valid first response."
          icon={<Clock className="h-4 w-4 text-[#285779]" aria-hidden="true" />}
        />
        <KpiCard
          loading={loading && !overview}
          label="Avg Resolution Time"
          value={
            overview
              ? formatDurationSeconds(overview.average_resolution_seconds)
              : "—"
          }
          detail={
            overview
              ? `Based on ${overview.resolution_eligible_count} resolved ticket${overview.resolution_eligible_count === 1 ? "" : "s"} (UTC)`
              : "Wall-clock UTC elapsed time"
          }
          tooltip="Average elapsed wall-clock UTC time from creation to latest qualifying resolution for tickets resolved in the selected period."
          icon={<Timer className="h-4 w-4 text-[#285779]" aria-hidden="true" />}
        />
        <KpiCard
          loading={loading && !overview}
          label="SLA Compliance Rate"
          value={
            overview
              ? formatComplianceRate(overview.sla_compliance_rate)
              : "—"
          }
          detail={
            overview
              ? `${overview.sla_met_count} met / ${overview.sla_eligible_count} measurable (${overview.sla_not_measurable_count} pending/N/A)`
              : "Eligible tickets meeting SLA"
          }
          tooltip="Eligible tickets meeting all applicable SLA targets divided by tickets with a final measurable outcome (met or breached)."
          icon={<TrendingUp className="h-4 w-4 text-[#067647]" aria-hidden="true" />}
        />
      </section>

      <TicketVolumeTrendChart data={trends} loading={loading} />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <HorizontalDistributionCard
          title="Ticket Status Distribution"
          subtitle="Current lifecycle status for tickets created in the selected period"
          items={statusItems}
          total={statuses?.total_tickets ?? 0}
          loading={loading}
          emptyTitle="No tickets in this period"
          emptyDescription="No tickets match your selected date range and filters."
        />

        <HorizontalDistributionCard
          title="Tickets by Category"
          subtitle="Sorted by volume descending (missing values shown as Uncategorized)"
          items={categoryItems}
          total={categories?.total_tickets ?? 0}
          loading={loading}
          emptyTitle="No categorized tickets in this period"
          emptyDescription="Adjust the selected dates or filters to view category breakdown."
        />

        <HorizontalDistributionCard
          title="Tickets by Urgency"
          subtitle="Distribution across priority tiers (unknown values shown as Unspecified)"
          items={urgencyItems}
          total={urgencies?.total_tickets ?? 0}
          loading={loading}
          emptyTitle="No urgency data in this period"
          emptyDescription="No tickets match your selected date range and filters."
        />

        <HorizontalDistributionCard
          title="Active Agent Workload Distribution"
          subtitle="Current snapshot of non-terminal assigned tickets per agent"
          items={agentWorkloadItems}
          total={totalActiveWorkload}
          loading={loading}
          emptyTitle="No active agent workload"
          emptyDescription="No verified active agents currently have assigned open tickets."
          unitLabel="active"
        />
      </div>

      <SlaOutcomesCard data={slaPerf} loading={loading} />

      <AgentPerformanceTable items={agentPerf?.items ?? []} loading={loading} />

      <FeedbackQualitySection
        mode="admin"
        filters={filters}
        dateValidationError={dateValidationError}
      />

      <AIGovernanceSection
        filters={filters}
        dateValidationError={dateValidationError}
      />

      {overview && overview.metric_notes.length > 0 && (
        <section
          aria-label="Metric definitions and calculation basis"
          className="rounded-lg border border-[#E4E7EC] bg-white p-4 text-xs text-[#667085]"
        >
          <p className="flex items-center gap-1.5 font-semibold text-[#17212B]">
            <Info className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
            <span>Metric Definitions &amp; Data Basis</span>
          </p>
          <ul className="mt-2 list-disc space-y-1 pl-5">
            {overview.metric_notes.map((note) => (
              <li key={note}>{note}</li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function ExportButton({
  label,
  loading,
  disabled,
  onClick,
}: {
  label: string;
  loading: boolean;
  disabled: boolean;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      disabled={disabled}
      className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:cursor-not-allowed disabled:opacity-50"
    >
      <Download className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
      <span>{loading ? "Exporting..." : label}</span>
    </button>
  );
}

export function KpiCard({
  label,
  value,
  detail,
  tooltip,
  badge,
  icon,
  loading,
}: {
  label: string;
  value: string;
  detail: string;
  tooltip: string;
  badge?: string;
  icon: React.ReactNode;
  loading: boolean;
}) {
  return (
    <div className="rounded-lg border border-[#E4E7EC] bg-white p-5">
      <div className="flex items-start justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
            {label}
          </span>
          <span title={tooltip} aria-label={tooltip} className="cursor-help text-[#667085]">
            <Info className="h-3.5 w-3.5" aria-hidden="true" />
          </span>
          {badge && (
            <span className="rounded border border-[#C5D7E5] bg-[#EEF4F8] px-1.5 py-0.5 text-[10px] font-semibold text-[#1F4661]">
              {badge}
            </span>
          )}
        </div>
        <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-md border border-[#E4E7EC] bg-[#F7F8FA]">
          {icon}
        </span>
      </div>
      {loading ? (
        <div className="mt-3 h-7 w-20 animate-pulse rounded bg-[#E4E7EC]" />
      ) : (
        <p className="mt-2 text-2xl font-semibold tabular-nums text-[#17212B]">
          {value}
        </p>
      )}
      <p className="mt-1 text-xs text-[#667085]">{detail}</p>
    </div>
  );
}
