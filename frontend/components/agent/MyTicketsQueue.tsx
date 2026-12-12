"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Eye,
  Inbox,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
} from "lucide-react";
import { SlaDeadline } from "@/components/sla/SlaDeadline";
import { SlaStatusBadge } from "@/components/sla/SlaStatusBadge";
import { EmptyState, InlineAlert } from "@/components/ui/feedback";
import {
  StatusBadge,
  TopicBadge,
  UrgencyBadge,
} from "@/components/urgency-badge";
import { ApiError, fetchAgentTickets, fetchAgentWorkload, fetchTicketStatusCounts } from "@/lib/api";
import {
  AgentTicketsListResponse,
  AgentWorkloadItem,
  STATUS_LABELS,
  TicketStatus,
  TicketStatusCountsResponse,
  TicketUrgency,
  URGENCY_LABELS,
} from "@/lib/types";

function formatDate(isoString: string | null): string {
  if (!isoString) return "Not recorded";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function MyTicketsQueue() {
  const [data, setData] = useState<AgentTicketsListResponse | null>(null);
  const [workload, setWorkload] = useState<AgentWorkloadItem | null>(null);
  const [statusCounts, setStatusCounts] = useState<TicketStatusCountsResponse | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [statusFilter, setStatusFilter] = useState<"all" | TicketStatus>("all");
  const [urgencyFilter, setUrgencyFilter] = useState<"all" | TicketUrgency>(
    "all"
  );
  const [searchInput, setSearchInput] = useState("");
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ticketsRes, workloadRes, countsRes] = await Promise.all([
        fetchAgentTickets(page, pageSize, {
          status: statusFilter,
          urgency: urgencyFilter,
          search: searchQuery,
        }),
        fetchAgentWorkload(),
        fetchTicketStatusCounts(),
      ]);
      setData(ticketsRes);
      setWorkload(workloadRes);
      setStatusCounts(countsRes);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to load your assigned tickets."
      );
    } finally {
      setLoading(false);
    }
  }, [page, pageSize, statusFilter, urgencyFilter, searchQuery]);

  useEffect(() => {
    void loadQueue();
  }, [loadQueue]);

  function handleSearchSubmit(event: React.FormEvent) {
    event.preventDefault();
    setPage(1);
    setSearchQuery(searchInput.trim());
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[#E4E7EC] bg-white px-5 py-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight text-[#17212B]">
            My Tickets
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Customer support tickets assigned to your account by an
            administrator.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadQueue()}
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

      {(workload || statusCounts) && (
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <WorkloadMetric
            label="Active Workload"
            value={workload?.active_ticket_count ?? 0}
            highlight
          />
          <WorkloadMetric
            label="Open"
            value={statusCounts?.open ?? workload?.open_count ?? 0}
          />
          <WorkloadMetric
            label="In Progress"
            value={statusCounts?.in_progress ?? workload?.in_progress_count ?? 0}
          />
          <WorkloadMetric
            label="Waiting for Customer"
            value={
              statusCounts?.waiting_for_customer ??
              workload?.waiting_for_customer_count ??
              0
            }
          />
          <WorkloadMetric
            label="Resolved"
            value={statusCounts?.resolved ?? 0}
          />
          <WorkloadMetric
            label="Closed"
            value={statusCounts?.closed ?? 0}
          />
        </div>
      )}

      {error && (
        <InlineAlert
          variant="error"
          message={error}
          action={
            <button
              type="button"
              onClick={() => void loadQueue()}
              className="rounded-md border border-[#FECDCA] bg-white px-3 py-1 text-xs font-semibold text-[#B42318] hover:bg-[#FEF3F2]"
            >
              Retry
            </button>
          }
        />
      )}

      <div className="overflow-hidden rounded-lg border border-[#E4E7EC] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E4E7EC] px-5 py-3">
          <form
            onSubmit={handleSearchSubmit}
            className="flex flex-wrap items-center gap-2"
          >
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#667085]"
                aria-hidden="true"
              />
              <input
                type="search"
                value={searchInput}
                onChange={(e) => {
                  setSearchInput(e.target.value);
                  if (!e.target.value.trim() && searchQuery) {
                    setPage(1);
                    setSearchQuery("");
                  }
                }}
                placeholder="Search ID or message..."
                aria-label="Search assigned tickets"
                className="w-52 rounded-md border border-[#E4E7EC] bg-white py-1.5 pl-8 pr-2.5 text-xs text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none"
              />
            </div>
            <button
              type="submit"
              className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7]"
            >
              Search
            </button>
          </form>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="Filter by status"
              value={statusFilter}
              onChange={(e) => {
                setPage(1);
                setStatusFilter(e.target.value as "all" | TicketStatus);
              }}
              className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
            >
              <option value="all">All statuses</option>
              {(Object.keys(STATUS_LABELS) as TicketStatus[]).map((key) => (
                <option key={key} value={key}>
                  {STATUS_LABELS[key]}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter by urgency"
              value={urgencyFilter}
              onChange={(e) => {
                setPage(1);
                setUrgencyFilter(e.target.value as "all" | TicketUrgency);
              }}
              className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
            >
              <option value="all">All urgencies</option>
              {(Object.keys(URGENCY_LABELS) as TicketUrgency[]).map((key) => (
                <option key={key} value={key}>
                  {URGENCY_LABELS[key]}
                </option>
              ))}
            </select>

            <label className="flex items-center gap-1.5 text-xs text-[#667085]">
              <span>Rows:</span>
              <select
                value={pageSize}
                onChange={(e) => {
                  setPage(1);
                  setPageSize(Number(e.target.value));
                }}
                className="rounded-md border border-[#E4E7EC] bg-white px-2 py-1 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
              >
                <option value={10}>10</option>
                <option value={25}>25</option>
                <option value={50}>50</option>
              </select>
            </label>
          </div>
        </div>

        {loading && !data ? (
          <div className="flex min-h-[200px] items-center justify-center p-8">
            <div className="text-center">
              <Loader2
                className="mx-auto h-6 w-6 animate-spin text-[#285779]"
                aria-hidden="true"
              />
              <p className="mt-2 text-sm text-[#667085]">
                Loading your assigned tickets...
              </p>
            </div>
          </div>
        ) : data && data.items.length === 0 ? (
          <div className="p-6">
            <EmptyState
              icon={Inbox}
              title={
                statusFilter !== "all" ||
                urgencyFilter !== "all" ||
                searchQuery
                  ? "No assigned tickets match these filters"
                  : "No tickets assigned to you yet"
              }
              description={
                statusFilter !== "all" ||
                urgencyFilter !== "all" ||
                searchQuery
                  ? "Clear the search or reset status and urgency filters to inspect your full queue."
                  : "When an administrator assigns a ticket to your account, it will appear here for review."
              }
              actions={
                statusFilter !== "all" ||
                urgencyFilter !== "all" ||
                searchQuery ? (
                  <button
                    type="button"
                    onClick={() => {
                      setStatusFilter("all");
                      setUrgencyFilter("all");
                      setSearchInput("");
                      setSearchQuery("");
                      setPage(1);
                    }}
                    className="rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7]"
                  >
                    Reset filters
                  </button>
                ) : (
                  <Link
                    href="/dashboard"
                    className="rounded-md bg-[#285779] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#1F4661]"
                  >
                    Open Triage Workspace
                  </Link>
                )
              }
            />
          </div>
        ) : data ? (
          <>
            <div className="hidden overflow-x-auto md:block">
              <table className="min-w-full divide-y divide-[#E4E7EC] text-left text-sm">
                <thead className="bg-[#F7F8FA] text-xs font-semibold uppercase tracking-wide text-[#667085]">
                  <tr>
                    <th className="px-5 py-3">Ticket ID &amp; Preview</th>
                    <th className="px-4 py-3">Category</th>
                    <th className="px-4 py-3">Urgency</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">SLA Status</th>
                    <th className="px-4 py-3">Assigned</th>
                    <th className="px-5 py-3 text-right">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E4E7EC] bg-white">
                  {data.items.map((item) => (
                    <tr
                      key={item.ticket_id}
                      className="align-top hover:bg-[#F7F8FA]"
                    >
                      <td className="max-w-md px-5 py-3.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className="font-mono text-xs font-semibold text-[#17212B]"
                            title={item.ticket_id}
                          >
                            {item.ticket_id.slice(0, 8)}...
                          </span>
                          {item.human_review_required && (
                            <span className="inline-flex items-center gap-1 rounded border border-[#FECDCA] bg-[#FEF3F2] px-2 py-0.5 text-[11px] font-medium text-[#B42318]">
                              <ShieldAlert
                                className="h-3 w-3"
                                aria-hidden="true"
                              />
                              <span>Review</span>
                            </span>
                          )}
                        </div>
                        <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-[#667085]">
                          {item.ticket_preview}
                        </p>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <TopicBadge topic={item.topic} size="sm" />
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <UrgencyBadge urgency={item.urgency} size="sm" />
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <StatusBadge status={item.status} size="sm" />
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5">
                        <div className="space-y-1.5">
                          {item.first_response_sla_state && (
                            <div>
                              <SlaStatusBadge
                                state={item.first_response_sla_state}
                                labelPrefix="FR"
                                size="sm"
                              />
                            </div>
                          )}
                          {item.resolution_sla_state && (
                            <div>
                              <SlaStatusBadge
                                state={item.resolution_sla_state}
                                labelPrefix="Res"
                                size="sm"
                              />
                            </div>
                          )}
                          {item.resolution_due_at && (
                            <SlaDeadline
                              dueAt={item.resolution_due_at}
                              state={item.resolution_sla_state}
                              compact
                            />
                          )}
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-xs tabular-nums text-[#667085]">
                        {formatDate(item.assigned_at ?? item.created_at)}
                      </td>
                      <td className="whitespace-nowrap px-5 py-3.5 text-right">
                        <Link
                          href={`/history/${encodeURIComponent(item.ticket_id)}?from=my-tickets`}
                          className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                        >
                          <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                          <span>Inspect</span>
                        </Link>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="divide-y divide-[#E4E7EC] md:hidden">
              {data.items.map((item) => (
                <article key={item.ticket_id} className="space-y-2.5 p-4">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="font-mono font-semibold text-[#17212B]">
                      {item.ticket_id.slice(0, 8)}...
                    </span>
                    <span className="tabular-nums text-[#667085]">
                      {formatDate(item.assigned_at ?? item.created_at)}
                    </span>
                  </div>
                  <p className="line-clamp-2 text-xs leading-relaxed text-[#17212B]">
                    {item.ticket_preview}
                  </p>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <TopicBadge topic={item.topic} size="sm" />
                    <UrgencyBadge urgency={item.urgency} size="sm" />
                    <StatusBadge status={item.status} size="sm" />
                    {item.first_response_sla_state && (
                      <SlaStatusBadge
                        state={item.first_response_sla_state}
                        labelPrefix="FR"
                        size="sm"
                      />
                    )}
                    {item.resolution_sla_state && (
                      <SlaStatusBadge
                        state={item.resolution_sla_state}
                        labelPrefix="Res"
                        size="sm"
                      />
                    )}
                  </div>
                  <Link
                    href={`/history/${encodeURIComponent(item.ticket_id)}?from=my-tickets`}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7]"
                  >
                    <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Inspect Ticket</span>
                  </Link>
                </article>
              ))}
            </div>
          </>
        ) : null}

        {data && data.total_pages > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E4E7EC] bg-[#F7F8FA] px-5 py-3 text-xs text-[#667085]">
            <span>
              Page{" "}
              <strong className="tabular-nums text-[#17212B]">
                {data.page}
              </strong>{" "}
              of{" "}
              <strong className="tabular-nums text-[#17212B]">
                {data.total_pages}
              </strong>
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((prev) => Math.max(1, prev - 1))}
                className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1 font-semibold text-[#17212B] hover:bg-[#F2F4F7] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Previous</span>
              </button>
              <button
                type="button"
                disabled={page >= data.total_pages || loading}
                onClick={() =>
                  setPage((prev) => Math.min(data.total_pages, prev + 1))
                }
                className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1 font-semibold text-[#17212B] hover:bg-[#F2F4F7] disabled:cursor-not-allowed disabled:opacity-50"
              >
                <span>Next</span>
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

function WorkloadMetric({
  label,
  value,
  highlight = false,
}: {
  label: string;
  value: number;
  highlight?: boolean;
}) {
  return (
    <div
      className={
        highlight
          ? "rounded-lg border border-[#C5D7E5] bg-[#EEF4F8] px-4 py-3"
          : "rounded-lg border border-[#E4E7EC] bg-white px-4 py-3"
      }
    >
      <p className="text-[11px] font-semibold uppercase tracking-wide text-[#667085]">
        {label}
      </p>
      <p className="mt-1 text-xl font-semibold tabular-nums text-[#17212B]">
        {value}
      </p>
    </div>
  );
}
