"use client";

import { Calendar, RefreshCw, RotateCcw } from "lucide-react";
import {
  AnalyticsDatePreset,
  AnalyticsFilterState,
  AnalyticsGroupBy,
  STATUS_LABELS,
  TOPIC_LABELS,
  TicketStatus,
  TicketTopic,
  TicketUrgency,
  URGENCY_LABELS,
} from "@/lib/types";
import {
  MAX_CUSTOM_RANGE_DAYS,
  createDefaultAnalyticsFilters,
  getUtcDateRangeForPreset,
  validateDateRange,
} from "./analytics-utils";

export interface AgentFilterOption {
  id: string;
  name: string;
}

const PRESET_OPTIONS: Array<{
  id: Exclude<AnalyticsDatePreset, "custom">;
  label: string;
}> = [
  { id: "7d", label: "Last 7 days" },
  { id: "30d", label: "Last 30 days" },
  { id: "90d", label: "Last 90 days" },
];

export function AnalyticsFilterBar({
  filters,
  onChange,
  onRefresh,
  loading,
  showAgentFilter = false,
  agentOptions = [],
}: {
  filters: AnalyticsFilterState;
  onChange: (next: AnalyticsFilterState) => void;
  onRefresh: () => void;
  loading: boolean;
  showAgentFilter?: boolean;
  agentOptions?: AgentFilterOption[];
}) {
  const dateError = validateDateRange(filters.startDate, filters.endDate);

  function handlePresetClick(preset: Exclude<AnalyticsDatePreset, "custom">) {
    const { startDate, endDate } = getUtcDateRangeForPreset(preset);
    onChange({
      ...filters,
      preset,
      startDate,
      endDate,
    });
  }

  function handleReset() {
    onChange(createDefaultAnalyticsFilters());
  }

  return (
    <section
      aria-label="Analytics filters"
      className="rounded-lg border border-[#E4E7EC] bg-white p-4 sm:p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Date range presets">
          {PRESET_OPTIONS.map((item) => {
            const active = filters.preset === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => handlePresetClick(item.id)}
                className={`rounded-md border px-3 py-1.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-[#285779] ${
                  active
                    ? "border-[#285779] bg-[#285779] text-white"
                    : "border-[#E4E7EC] bg-white text-[#17212B] hover:bg-[#F2F4F7]"
                }`}
              >
                {item.label}
              </button>
            );
          })}
          <button
            type="button"
            onClick={() =>
              onChange({
                ...filters,
                preset: "custom",
              })
            }
            className={`inline-flex items-center gap-1.5 rounded-md border px-3 py-1.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-[#285779] ${
              filters.preset === "custom"
                ? "border-[#285779] bg-[#EEF4F8] text-[#1F4661]"
                : "border-[#E4E7EC] bg-white text-[#17212B] hover:bg-[#F2F4F7]"
            }`}
          >
            <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Custom range</span>
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleReset}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#475467] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Reset filters</span>
          </button>
          <button
            type="button"
            onClick={onRefresh}
            disabled={loading || Boolean(dateError)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-6">
        <label className="block text-xs">
          <span className="font-medium text-[#475467]">Start date (UTC)</span>
          <input
            type="date"
            value={filters.startDate}
            onChange={(e) =>
              onChange({
                ...filters,
                preset: "custom",
                startDate: e.target.value,
              })
            }
            className="mt-1 w-full rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
          />
        </label>

        <label className="block text-xs">
          <span className="font-medium text-[#475467]">End date (UTC)</span>
          <input
            type="date"
            value={filters.endDate}
            onChange={(e) =>
              onChange({
                ...filters,
                preset: "custom",
                endDate: e.target.value,
              })
            }
            className="mt-1 w-full rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
          />
        </label>

        <label className="block text-xs">
          <span className="font-medium text-[#475467]">Category</span>
          <select
            aria-label="Filter by category"
            value={filters.category}
            onChange={(e) =>
              onChange({
                ...filters,
                category: e.target.value as "all" | TicketTopic,
              })
            }
            className="mt-1 w-full rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
          >
            <option value="all">All categories</option>
            {(Object.keys(TOPIC_LABELS) as TicketTopic[]).map((key) => (
              <option key={key} value={key}>
                {TOPIC_LABELS[key]}
              </option>
            ))}
          </select>
        </label>

        <label className="block text-xs">
          <span className="font-medium text-[#475467]">Urgency</span>
          <select
            aria-label="Filter by urgency"
            value={filters.urgency}
            onChange={(e) =>
              onChange({
                ...filters,
                urgency: e.target.value as "all" | TicketUrgency,
              })
            }
            className="mt-1 w-full rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
          >
            <option value="all">All urgencies</option>
            {(Object.keys(URGENCY_LABELS) as TicketUrgency[]).map((key) => (
              <option key={key} value={key}>
                {URGENCY_LABELS[key]}
              </option>
            ))}
          </select>
        </label>

        <label className="block text-xs">
          <span className="font-medium text-[#475467]">Status</span>
          <select
            aria-label="Filter by status"
            value={filters.status}
            onChange={(e) =>
              onChange({
                ...filters,
                status: e.target.value as "all" | TicketStatus,
              })
            }
            className="mt-1 w-full rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
          >
            <option value="all">All statuses</option>
            {(Object.keys(STATUS_LABELS) as TicketStatus[]).map((key) => (
              <option key={key} value={key}>
                {STATUS_LABELS[key]}
              </option>
            ))}
          </select>
        </label>

        {showAgentFilter ? (
          <label className="block text-xs">
            <span className="font-medium text-[#475467]">Agent</span>
            <select
              aria-label="Filter by agent"
              value={filters.agentId}
              onChange={(e) =>
                onChange({
                  ...filters,
                  agentId: e.target.value,
                })
              }
              className="mt-1 w-full rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            >
              <option value="">All agents</option>
              {agentOptions.map((agent) => (
                <option key={agent.id} value={agent.id}>
                  {agent.name}
                </option>
              ))}
            </select>
          </label>
        ) : (
          <label className="block text-xs">
            <span className="font-medium text-[#475467]">Trend grouping</span>
            <select
              aria-label="Trend grouping"
              value={filters.groupBy}
              onChange={(e) =>
                onChange({
                  ...filters,
                  groupBy: e.target.value as "auto" | AnalyticsGroupBy,
                })
              }
              className="mt-1 w-full rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
            >
              <option value="auto">Auto</option>
              <option value="day">Daily</option>
              <option value="week">Weekly</option>
              <option value="month">Monthly</option>
            </select>
          </label>
        )}
      </div>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-[11px] text-[#667085]">
        <span>
          Dates use UTC start-inclusive to end-inclusive calendar boundaries (max{" "}
          {MAX_CUSTOM_RANGE_DAYS + 1} days).
        </span>
        {showAgentFilter && (
          <label className="inline-flex items-center gap-1.5">
            <span className="font-medium text-[#475467]">Trend grouping:</span>
            <select
              aria-label="Trend grouping"
              value={filters.groupBy}
              onChange={(e) =>
                onChange({
                  ...filters,
                  groupBy: e.target.value as "auto" | AnalyticsGroupBy,
                })
              }
              className="rounded border border-[#E4E7EC] bg-white px-2 py-0.5 text-[11px] font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
            >
              <option value="auto">Auto</option>
              <option value="day">Daily</option>
              <option value="week">Weekly</option>
              <option value="month">Monthly</option>
            </select>
          </label>
        )}
      </div>

      {dateError && (
        <p
          role="alert"
          className="mt-3 rounded-md border border-[#FECDCA] bg-[#FEF3F2] px-3 py-2 text-xs font-medium text-[#B42318]"
        >
          {dateError}
        </p>
      )}
    </section>
  );
}
