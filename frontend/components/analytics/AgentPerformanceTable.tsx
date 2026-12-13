"use client";

import { useMemo, useState } from "react";
import { ArrowDownUp, Users } from "lucide-react";
import { AgentPerformanceItem } from "@/lib/types";
import {
  formatComplianceRate,
  formatDurationSeconds,
} from "./analytics-utils";
import { AnalyticsChartSkeleton, ChartEmptyState } from "./AnalyticsCharts";

type SortField =
  | "name"
  | "active_workload"
  | "tickets_assigned_in_period"
  | "tickets_resolved_in_period"
  | "average_first_response_seconds"
  | "average_resolution_seconds"
  | "sla_compliance_rate";

export function AgentPerformanceTable({
  items,
  loading,
}: {
  items: AgentPerformanceItem[];
  loading: boolean;
}) {
  const [sortField, setSortField] = useState<SortField>("active_workload");
  const [sortAsc, setSortAsc] = useState(false);

  const sortedItems = useMemo(() => {
    const copy = [...items];
    copy.sort((a, b) => {
      if (sortField === "name") {
        return sortAsc
          ? a.name.localeCompare(b.name)
          : b.name.localeCompare(a.name);
      }
      const aVal = a[sortField];
      const bVal = b[sortField];
      if (aVal === null && bVal === null) return 0;
      if (aVal === null) return 1;
      if (bVal === null) return -1;
      return sortAsc ? aVal - bVal : bVal - aVal;
    });
    return copy;
  }, [items, sortField, sortAsc]);

  function toggleSort(field: SortField) {
    if (sortField === field) {
      setSortAsc((prev) => !prev);
    } else {
      setSortField(field);
      setSortAsc(field === "name");
    }
  }

  return (
    <section
      aria-labelledby="agent-performance-heading"
      className="overflow-hidden rounded-lg border border-[#E4E7EC] bg-white"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#E4E7EC] px-5 py-4">
        <div>
          <h2
            id="agent-performance-heading"
            className="text-sm font-semibold text-[#17212B]"
          >
            Agent Workload &amp; Performance
          </h2>
          <p className="mt-0.5 text-xs text-[#667085]">
            Active workload is a current snapshot of non-terminal tickets; period metrics reflect your active date range and filters.
          </p>
        </div>
        <span className="inline-flex items-center gap-1.5 rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2.5 py-1 text-xs font-medium text-[#475467]">
          <Users className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
          <span className="tabular-nums">{items.length} agents</span>
        </span>
      </div>

      {loading && items.length === 0 ? (
        <div className="p-5">
          <AnalyticsChartSkeleton heightClass="h-48" />
        </div>
      ) : items.length === 0 ? (
        <div className="p-5">
          <ChartEmptyState
            title="No agent performance records"
            description="No verified active agents matched the selected filter."
          />
        </div>
      ) : (
        <>
          <div className="hidden overflow-x-auto md:block">
            <table className="min-w-full divide-y divide-[#E4E7EC] text-left text-xs">
              <thead className="bg-[#F7F8FA] font-semibold uppercase tracking-wide text-[#667085]">
                <tr>
                  <SortableHeader
                    label="Agent"
                    field="name"
                    activeField={sortField}
                    onSort={toggleSort}
                  />
                  <SortableHeader
                    label="Active Workload"
                    field="active_workload"
                    activeField={sortField}
                    onSort={toggleSort}
                    alignRight
                  />
                  <SortableHeader
                    label="Assigned (Period)"
                    field="tickets_assigned_in_period"
                    activeField={sortField}
                    onSort={toggleSort}
                    alignRight
                  />
                  <SortableHeader
                    label="Resolved (Period)"
                    field="tickets_resolved_in_period"
                    activeField={sortField}
                    onSort={toggleSort}
                    alignRight
                  />
                  <SortableHeader
                    label="Avg First Response"
                    field="average_first_response_seconds"
                    activeField={sortField}
                    onSort={toggleSort}
                    alignRight
                  />
                  <SortableHeader
                    label="Avg Resolution"
                    field="average_resolution_seconds"
                    activeField={sortField}
                    onSort={toggleSort}
                    alignRight
                  />
                  <SortableHeader
                    label="SLA Compliance"
                    field="sla_compliance_rate"
                    activeField={sortField}
                    onSort={toggleSort}
                    alignRight
                  />
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E4E7EC] bg-white">
                {sortedItems.map((agent) => (
                  <tr key={agent.agent_id} className="hover:bg-[#F7F8FA]">
                    <td className="px-5 py-3">
                      <p className="font-semibold text-[#17212B]">{agent.name}</p>
                      <p className="text-[11px] text-[#667085]">{agent.email}</p>
                    </td>
                    <td className="px-4 py-3 text-right font-semibold tabular-nums text-[#17212B]">
                      {agent.active_workload}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-[#475467]">
                      {agent.tickets_assigned_in_period}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-[#475467]">
                      {agent.tickets_resolved_in_period}
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-[#17212B]">
                      <span>
                        {formatDurationSeconds(agent.average_first_response_seconds)}
                      </span>
                      <span className="ml-1 text-[11px] text-[#667085]">
                        (n={agent.first_response_eligible_count})
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right tabular-nums text-[#17212B]">
                      <span>
                        {formatDurationSeconds(agent.average_resolution_seconds)}
                      </span>
                      <span className="ml-1 text-[11px] text-[#667085]">
                        (n={agent.resolution_eligible_count})
                      </span>
                    </td>
                    <td className="px-5 py-3 text-right tabular-nums">
                      <span className="font-semibold text-[#17212B]">
                        {formatComplianceRate(agent.sla_compliance_rate)}
                      </span>
                      <span className="ml-1 text-[11px] text-[#667085]">
                        ({agent.sla_met_count}/{agent.sla_eligible_count})
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <div className="divide-y divide-[#E4E7EC] md:hidden">
            {sortedItems.map((agent) => (
              <article key={agent.agent_id} className="space-y-2 p-4 text-xs">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-semibold text-[#17212B]">{agent.name}</p>
                    <p className="text-[11px] text-[#667085]">{agent.email}</p>
                  </div>
                  <span className="rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2 py-0.5 font-semibold tabular-nums text-[#1F4661]">
                    {agent.active_workload} active
                  </span>
                </div>
                <dl className="grid grid-cols-2 gap-2 pt-1 tabular-nums">
                  <div>
                    <dt className="text-[#667085]">Assigned (period)</dt>
                    <dd className="font-semibold text-[#17212B]">
                      {agent.tickets_assigned_in_period}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#667085]">Resolved (period)</dt>
                    <dd className="font-semibold text-[#17212B]">
                      {agent.tickets_resolved_in_period}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#667085]">Avg First Response</dt>
                    <dd className="font-semibold text-[#17212B]">
                      {formatDurationSeconds(agent.average_first_response_seconds)}{" "}
                      (n={agent.first_response_eligible_count})
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#667085]">SLA Compliance</dt>
                    <dd className="font-semibold text-[#17212B]">
                      {formatComplianceRate(agent.sla_compliance_rate)} (
                      {agent.sla_met_count}/{agent.sla_eligible_count})
                    </dd>
                  </div>
                </dl>
              </article>
            ))}
          </div>
        </>
      )}
    </section>
  );
}

function SortableHeader({
  label,
  field,
  activeField,
  onSort,
  alignRight = false,
}: {
  label: string;
  field: SortField;
  activeField: SortField;
  onSort: (field: SortField) => void;
  alignRight?: boolean;
}) {
  const isActive = activeField === field;
  return (
    <th className={`px-4 py-3 ${alignRight ? "text-right" : ""}`}>
      <button
        type="button"
        onClick={() => onSort(field)}
        className={`inline-flex items-center gap-1 font-semibold uppercase tracking-wide focus:outline-none focus:ring-2 focus:ring-[#285779] ${
          isActive ? "text-[#1F4661]" : "text-[#667085] hover:text-[#17212B]"
        }`}
      >
        <span>{label}</span>
        <ArrowDownUp className="h-3 w-3" aria-hidden="true" />
      </button>
    </th>
  );
}
