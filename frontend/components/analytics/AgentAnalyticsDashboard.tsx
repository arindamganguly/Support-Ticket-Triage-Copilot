"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  Clock,
  Download,
  Inbox,
  Info,
  Ticket,
  Timer,
  TrendingUp,
} from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import {
  ApiError,
  downloadAnalyticsCsvReport,
  fetchAgentAnalyticsOverview,
  fetchAgentCategoryDistribution,
  fetchAgentSlaPerformance,
  fetchAgentStatusDistribution,
  fetchAgentTicketTrends,
  fetchAgentUrgencyDistribution,
} from "@/lib/api";
import {
  AgentAnalyticsOverviewResponse,
  AnalyticsFilterState,
  CategoryDistributionResponse,
  SLAPerformanceResponse,
  StatusDistributionResponse,
  TicketTrendsResponse,
  UrgencyDistributionResponse,
} from "@/lib/types";
import { KpiCard } from "./AdminAnalyticsDashboard";
import {
  HorizontalBarItem,
  HorizontalDistributionCard,
  SlaOutcomesCard,
  TicketVolumeTrendChart,
} from "./AnalyticsCharts";
import { AnalyticsFilterBar } from "./AnalyticsFilterBar";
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

export function AgentAnalyticsDashboard() {
  const [filters, setFilters] = useState<AnalyticsFilterState>(
    createDefaultAnalyticsFilters
  );
  const [overview, setOverview] =
    useState<AgentAnalyticsOverviewResponse | null>(null);
  const [trends, setTrends] = useState<TicketTrendsResponse | null>(null);
  const [categories, setCategories] =
    useState<CategoryDistributionResponse | null>(null);
  const [urgencies, setUrgencies] =
    useState<UrgencyDistributionResponse | null>(null);
  const [statuses, setStatuses] = useState<StatusDistributionResponse | null>(
    null
  );
  const [slaPerf, setSlaPerf] = useState<SLAPerformanceResponse | null>(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [exporting, setExporting] = useState(false);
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
      const [ovRes, trendRes, catRes, urgRes, stRes, slaRes] =
        await Promise.all([
          fetchAgentAnalyticsOverview(filters),
          fetchAgentTicketTrends(filters),
          fetchAgentCategoryDistribution(filters),
          fetchAgentUrgencyDistribution(filters),
          fetchAgentStatusDistribution(filters),
          fetchAgentSlaPerformance(filters),
        ]);
      setOverview(ovRes);
      setTrends(trendRes);
      setCategories(catRes);
      setUrgencies(urgRes);
      setStatuses(stRes);
      setSlaPerf(slaRes);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to load your analytics."
      );
    } finally {
      setLoading(false);
    }
  }, [filters, dateValidationError]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  async function handleExportTickets() {
    if (dateValidationError || exporting) return;
    setExporting(true);
    setExportError(null);
    setExportMessage(null);
    try {
      const filename = await downloadAnalyticsCsvReport(
        "/api/v1/agent/reports/tickets.csv",
        filters,
        {
          includeAgent: false,
          fallbackFilename: "my-tickets-summary.csv",
        }
      );
      setExportMessage(`Exported ${filename} for your assigned tickets.`);
    } catch (err) {
      setExportError(
        err instanceof ApiError
          ? err.message
          : "Failed to export your ticket CSV report."
      );
    } finally {
      setExporting(false);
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

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4 rounded-lg border border-[#E4E7EC] bg-white px-5 py-4">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2.5 py-0.5 text-xs font-semibold text-[#1F4661]">
            <Ticket className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Assigned Tickets Scope</span>
          </span>
          <h1 className="mt-2 text-xl font-semibold tracking-tight text-[#17212B]">
            My Analytics &amp; Reports
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Performance and SLA insights derived exclusively from tickets assigned to your account.{" "}
            {overview && (
              <span className="font-medium text-[#17212B]">
                Selected range: {overview.period.start_date} to{" "}
                {overview.period.end_date} (UTC)
              </span>
            )}
          </p>
        </div>

        <button
          type="button"
          onClick={() => void handleExportTickets()}
          disabled={Boolean(dateValidationError) || exporting}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:cursor-not-allowed disabled:opacity-50"
        >
          <Download className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
          <span>{exporting ? "Exporting..." : "Export My Tickets CSV"}</span>
        </button>
      </div>

      <AnalyticsFilterBar
        filters={filters}
        onChange={setFilters}
        onRefresh={() => void loadAnalytics()}
        loading={loading}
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
          title="Unable to load your analytics"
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

      <section
        aria-label="Your key performance indicators"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3"
      >
        <KpiCard
          loading={loading && !overview}
          label="Assigned in Period"
          value={overview ? String(overview.tickets_assigned_in_period) : "—"}
          detail={
            overview
              ? `${overview.tickets_created} created in selected range`
              : "Tickets assigned to you in period"
          }
          tooltip="Permitted tickets whose assignment to your account occurred within the selected UTC date range."
          icon={<Ticket className="h-4 w-4 text-[#285779]" aria-hidden="true" />}
        />
        <KpiCard
          loading={loading && !overview}
          label="Currently Assigned"
          badge="Current snapshot"
          value={overview ? String(overview.currently_assigned_active) : "—"}
          detail={
            overview
              ? `Active workload (${overview.currently_assigned_total} total assigned)`
              : "Active non-terminal tickets"
          }
          tooltip="Live snapshot of non-terminal tickets currently assigned to your account."
          icon={<Inbox className="h-4 w-4 text-[#1F4661]" aria-hidden="true" />}
        />
        <KpiCard
          loading={loading && !overview}
          label="Resolved by You"
          value={overview ? String(overview.tickets_resolved) : "—"}
          detail="Latest qualifying resolution in period"
          tooltip="Permitted tickets currently in resolved or closed status whose latest qualifying resolution event was recorded by you."
          icon={<CheckCircle2 className="h-4 w-4 text-[#067647]" aria-hidden="true" />}
        />
        <KpiCard
          loading={loading && !overview}
          label="Avg First Response"
          value={
            overview
              ? formatDurationSeconds(overview.average_first_response_seconds)
              : "—"
          }
          detail={
            overview
              ? `Based on ${overview.first_response_eligible_count} attributed response${overview.first_response_eligible_count === 1 ? "" : "s"}`
              : "Wall-clock UTC elapsed time"
          }
          tooltip="Average elapsed time from creation to first response for tickets where your account is recorded as the responder."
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
              ? `Based on ${overview.resolution_eligible_count} resolved ticket${overview.resolution_eligible_count === 1 ? "" : "s"}`
              : "Wall-clock UTC elapsed time"
          }
          tooltip="Average elapsed UTC time from creation to latest qualifying resolution for tickets resolved by you."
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
          tooltip="Your assigned tickets meeting all applicable SLA targets divided by your tickets with a final measurable outcome."
          icon={<TrendingUp className="h-4 w-4 text-[#067647]" aria-hidden="true" />}
        />
      </section>

      <TicketVolumeTrendChart data={trends} loading={loading} />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <HorizontalDistributionCard
          title="My Ticket Status Distribution"
          subtitle="Current lifecycle status for your assigned tickets created in this period"
          items={statusItems}
          total={statuses?.total_tickets ?? 0}
          loading={loading}
          emptyTitle="No assigned tickets in this period"
          emptyDescription="No tickets assigned to your account match the selected dates and filters."
        />

        <SlaOutcomesCard data={slaPerf} loading={loading} />

        <HorizontalDistributionCard
          title="My Tickets by Category"
          subtitle="Sorted by volume descending"
          items={categoryItems}
          total={categories?.total_tickets ?? 0}
          loading={loading}
          emptyTitle="No categorized tickets in this period"
          emptyDescription="Adjust the date range or filters to inspect your assigned categories."
        />

        <HorizontalDistributionCard
          title="My Tickets by Urgency"
          subtitle="Distribution across priority tiers"
          items={urgencyItems}
          total={urgencies?.total_tickets ?? 0}
          loading={loading}
          emptyTitle="No urgency data in this period"
          emptyDescription="No assigned tickets match the selected dates and filters."
        />
      </div>

      <FeedbackQualitySection
        mode="agent"
        filters={filters}
        dateValidationError={dateValidationError}
      />

      {overview && overview.metric_notes.length > 0 && (
        <section
          aria-label="Metric definitions and attribution notes"
          className="rounded-lg border border-[#E4E7EC] bg-white p-4 text-xs text-[#667085]"
        >
          <p className="flex items-center gap-1.5 font-semibold text-[#17212B]">
            <Info className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
            <span>Metric Definitions &amp; Attribution Notes</span>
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
