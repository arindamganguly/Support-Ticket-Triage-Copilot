"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import {
  AlertCircle,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Eye,
  History,
  Inbox,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
} from "lucide-react";
import { EmptyState, InlineAlert } from "@/components/ui/feedback";
import {
  STATUS_LABELS,
  TOPIC_LABELS,
  TicketHistoryListResponse,
  TicketStatus,
  TicketTopic,
  TicketUrgency,
  URGENCY_LABELS,
} from "@/lib/types";
import { SlaStatusBadge } from "./sla/SlaStatusBadge";
import { StatusBadge, TopicBadge, UrgencyBadge } from "./urgency-badge";

interface TicketHistoryListProps {
  data: TicketHistoryListResponse | null;
  loading: boolean;
  error: string | null;
  page: number;
  pageSize: number;
  statusFilter: "all" | TicketStatus;
  onPageChange: (nextPage: number) => void;
  onPageSizeChange: (nextSize: number) => void;
  onStatusFilterChange: (nextStatus: "all" | TicketStatus) => void;
  onRetry: () => void;
}

function formatDate(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function shortenId(id: string): string {
  return id.length > 12 ? `${id.slice(0, 8)}...` : id;
}

export function TicketHistoryList({
  data,
  loading,
  error,
  page,
  pageSize,
  statusFilter,
  onPageChange,
  onPageSizeChange,
  onStatusFilterChange,
  onRetry,
}: TicketHistoryListProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [topicFilter, setTopicFilter] = useState<"all" | TicketTopic>("all");
  const [urgencyFilter, setUrgencyFilter] = useState<"all" | TicketUrgency>(
    "all"
  );
  const [sortOrder, setSortOrder] = useState<"newest" | "oldest" | "priority">(
    "newest"
  );

  const items = useMemo(() => data?.items ?? [], [data]);
  const total = data?.total ?? 0;
  const totalPages = data?.total_pages ?? 0;

  const filteredItems = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    const filtered = items.filter((item) => {
      if (topicFilter !== "all" && item.topic !== topicFilter) return false;
      if (urgencyFilter !== "all" && item.urgency !== urgencyFilter)
        return false;
      if (
        query &&
        !item.ticket_id.toLowerCase().includes(query) &&
        !item.ticket_preview.toLowerCase().includes(query)
      ) {
        return false;
      }
      return true;
    });

    if (sortOrder === "oldest") {
      return [...filtered].sort(
        (a, b) =>
          new Date(a.created_at).getTime() - new Date(b.created_at).getTime()
      );
    }
    if (sortOrder === "priority") {
      return [...filtered].sort((a, b) => b.priority_score - a.priority_score);
    }
    return filtered;
  }, [items, searchQuery, topicFilter, urgencyFilter, sortOrder]);

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 rounded-lg border border-[#E4E7EC] bg-white p-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight text-[#17212B]">
            <History className="h-5 w-5 text-[#285779]" aria-hidden="true" />
            <span>Ticket History</span>
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Saved triage records ordered newest first. Opening a record reads
            the stored analysis without calling the model again.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            <label
              htmlFor="history-page-size"
              className="text-xs font-medium text-[#667085]"
            >
              Per page
            </label>
            <select
              id="history-page-size"
              value={pageSize}
              onChange={(e) => onPageSizeChange(Number(e.target.value))}
              disabled={loading}
              className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20 disabled:opacity-60"
            >
              <option value={10}>10</option>
              <option value={20}>20</option>
              <option value={50}>50</option>
            </select>
          </div>

          <button
            type="button"
            onClick={onRetry}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-medium text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-60"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {error && (
        <InlineAlert
          variant="error"
          title="Unable to load ticket history"
          message={error}
          action={
            <button
              type="button"
              onClick={onRetry}
              className="inline-flex shrink-0 items-center justify-center rounded-md border border-[#FECDCA] bg-white px-3 py-1.5 text-xs font-semibold text-[#B42318] hover:bg-[#FEF3F2] focus:outline-none focus:ring-2 focus:ring-[#B42318]"
            >
              Try again
            </button>
          }
        />
      )}

      {loading && !data ? (
        <div className="rounded-lg border border-[#E4E7EC] bg-white p-8 text-center text-sm text-[#667085]">
          <Loader2
            className="mx-auto h-6 w-6 animate-spin text-[#285779]"
            aria-hidden="true"
          />
          <p className="mt-2">Loading saved ticket history...</p>
        </div>
      ) : !error && items.length === 0 ? (
        <EmptyState
          icon={Inbox}
          title={
            statusFilter !== "all"
              ? `No ${STATUS_LABELS[statusFilter]} tickets in your history`
              : "No saved tickets yet"
          }
          description={
            statusFilter !== "all"
              ? "Try switching the status filter back to All statuses to inspect your saved tickets."
              : "Analyze a customer support ticket in the workspace and it will be saved here automatically so you can review its result anytime."
          }
          actions={
            statusFilter !== "all" ? (
              <button
                type="button"
                onClick={() => onStatusFilterChange("all")}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-4 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7]"
              >
                Show all statuses
              </button>
            ) : (
              <Link
                href="/dashboard"
                className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-2"
              >
                <span>Go to Agent Workspace</span>
                <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Link>
            )
          }
        />
      ) : items.length > 0 || statusFilter !== "all" ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#E4E7EC] bg-white px-4 py-3">
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[#667085]"
                aria-hidden="true"
              />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search ID or preview..."
                aria-label="Search ticket history"
                className="w-60 rounded-md border border-[#E4E7EC] bg-white py-1.5 pl-8 pr-3 text-xs text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
              />
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(e) =>
                  onStatusFilterChange(e.target.value as "all" | TicketStatus)
                }
                className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
              >
                <option value="all">All statuses</option>
                {(Object.keys(STATUS_LABELS) as TicketStatus[]).map((sKey) => (
                  <option key={sKey} value={sKey}>
                    {STATUS_LABELS[sKey]}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by category"
                value={topicFilter}
                onChange={(e) =>
                  setTopicFilter(e.target.value as "all" | TicketTopic)
                }
                className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
              >
                <option value="all">All categories</option>
                {(Object.keys(TOPIC_LABELS) as TicketTopic[]).map((topicKey) => (
                  <option key={topicKey} value={topicKey}>
                    {TOPIC_LABELS[topicKey]}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by urgency"
                value={urgencyFilter}
                onChange={(e) =>
                  setUrgencyFilter(e.target.value as "all" | TicketUrgency)
                }
                className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
              >
                <option value="all">All urgencies</option>
                {(Object.keys(URGENCY_LABELS) as TicketUrgency[]).map((uKey) => (
                  <option key={uKey} value={uKey}>
                    {URGENCY_LABELS[uKey]}
                  </option>
                ))}
              </select>

              <select
                aria-label="Sort visible tickets"
                value={sortOrder}
                onChange={(e) =>
                  setSortOrder(
                    e.target.value as "newest" | "oldest" | "priority"
                  )
                }
                className="rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
              >
                <option value="newest">Sort: Newest first</option>
                <option value="oldest">Sort: Oldest first</option>
                <option value="priority">Sort: Highest priority</option>
              </select>
            </div>
          </div>

          {filteredItems.length === 0 ? (
            <EmptyState
              icon={AlertCircle}
              title="No tickets match your current filters"
              description="Clear the search input or reset the category and urgency dropdowns to inspect all records on this page."
              actions={
                <button
                  type="button"
                  onClick={() => {
                    setSearchQuery("");
                    setTopicFilter("all");
                    setUrgencyFilter("all");
                  }}
                  className="inline-flex items-center rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7]"
                >
                  Reset filters
                </button>
              }
            />
          ) : (
            <>
              <div className="hidden overflow-hidden rounded-lg border border-[#E4E7EC] bg-white md:block">
                <div className="overflow-x-auto">
                  <table className="w-full divide-y divide-[#E4E7EC] text-left text-sm">
                    <thead className="bg-[#F7F8FA] text-xs font-semibold uppercase tracking-wide text-[#667085]">
                      <tr>
                        <th scope="col" className="px-4 py-3">
                          Ticket ID &amp; Preview
                        </th>
                        <th scope="col" className="px-4 py-3">
                          Category
                        </th>
                        <th scope="col" className="px-4 py-3">
                          Urgency
                        </th>
                        <th scope="col" className="px-4 py-3">
                          Status
                        </th>
                        <th scope="col" className="px-4 py-3">
                          SLA
                        </th>
                        <th scope="col" className="px-4 py-3">
                          Priority
                        </th>
                        <th scope="col" className="px-4 py-3">
                          Source
                        </th>
                        <th scope="col" className="px-4 py-3">
                          Created
                        </th>
                        <th scope="col" className="px-4 py-3 text-right">
                          Action
                        </th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#E4E7EC] bg-white">
                      {filteredItems.map((item) => (
                        <tr
                          key={item.ticket_id}
                          className="align-top transition-colors hover:bg-[#F7F8FA]"
                        >
                          <td className="max-w-md px-4 py-3.5">
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className="font-mono text-xs font-semibold text-[#17212B]"
                                title={item.ticket_id}
                              >
                                {shortenId(item.ticket_id)}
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
                            <StatusBadge status={item.status ?? "open"} size="sm" />
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5">
                            <div className="space-y-1">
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
                            </div>
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5 text-xs font-semibold tabular-nums text-[#17212B]">
                            {item.priority_score} / 4
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5">
                            {item.used_fallback ? (
                              <span className="inline-flex items-center gap-1 rounded border border-[#FEDF89] bg-[#FFFAEB] px-2 py-0.5 text-xs font-medium text-[#B54708]">
                                <Cpu className="h-3 w-3" aria-hidden="true" />
                                <span>Demo Fallback</span>
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 rounded border border-[#ABEFC6] bg-[#ECFDF3] px-2 py-0.5 text-xs font-medium text-[#067647]">
                                <Cpu className="h-3 w-3" aria-hidden="true" />
                                <span>{item.provider}</span>
                              </span>
                            )}
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5 text-xs tabular-nums text-[#667085]">
                            {formatDate(item.created_at)}
                          </td>
                          <td className="whitespace-nowrap px-4 py-3.5 text-right">
                            <Link
                              href={`/history/${encodeURIComponent(item.ticket_id)}`}
                              className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                            >
                              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                              <span>View</span>
                            </Link>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              <div className="space-y-3 md:hidden">
                {filteredItems.map((item) => (
                  <article
                    key={item.ticket_id}
                    className="rounded-lg border border-[#E4E7EC] bg-white p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span
                        className="font-mono text-xs font-semibold text-[#17212B]"
                        title={item.ticket_id}
                      >
                        {shortenId(item.ticket_id)}
                      </span>
                      <span className="text-xs tabular-nums text-[#667085]">
                        {formatDate(item.created_at)}
                      </span>
                    </div>

                    <p className="mt-2 line-clamp-3 text-sm leading-relaxed text-[#17212B]">
                      {item.ticket_preview}
                    </p>

                    <div className="mt-3 flex flex-wrap items-center gap-1.5">
                      <TopicBadge topic={item.topic} size="sm" />
                      <UrgencyBadge urgency={item.urgency} size="sm" />
                      <StatusBadge status={item.status ?? "open"} size="sm" />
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
                      {item.used_fallback ? (
                        <span className="inline-flex items-center gap-1 rounded border border-[#FEDF89] bg-[#FFFAEB] px-2 py-0.5 text-xs font-medium text-[#B54708]">
                          Demo Fallback
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded border border-[#ABEFC6] bg-[#ECFDF3] px-2 py-0.5 text-xs font-medium text-[#067647]">
                          {item.provider}
                        </span>
                      )}
                      {item.human_review_required && (
                        <span className="inline-flex items-center gap-1 rounded border border-[#FECDCA] bg-[#FEF3F2] px-2 py-0.5 text-xs font-medium text-[#B42318]">
                          Review
                        </span>
                      )}
                    </div>

                    <div className="mt-3 border-t border-[#E4E7EC] pt-2">
                      <Link
                        href={`/history/${encodeURIComponent(item.ticket_id)}`}
                        className="inline-flex w-full items-center justify-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
                      >
                        <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                        <span>View Saved Result</span>
                      </Link>
                    </div>
                  </article>
                ))}
              </div>
            </>
          )}

          <div className="flex flex-col items-center justify-between gap-3 rounded-lg border border-[#E4E7EC] bg-white px-4 py-3 text-xs text-[#667085] sm:flex-row">
            <div>
              Showing{" "}
              <strong className="font-semibold tabular-nums text-[#17212B]">
                {(page - 1) * pageSize + 1}
              </strong>{" "}
              to{" "}
              <strong className="font-semibold tabular-nums text-[#17212B]">
                {Math.min(page * pageSize, total)}
              </strong>{" "}
              of{" "}
              <strong className="font-semibold tabular-nums text-[#17212B]">
                {total}
              </strong>{" "}
              saved {total === 1 ? "ticket" : "tickets"}
            </div>

            {totalPages > 1 && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => onPageChange(page - 1)}
                  disabled={loading || page <= 1}
                  className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 font-medium text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Previous</span>
                </button>
                <span className="px-2 font-medium tabular-nums text-[#17212B]">
                  Page {page} of {totalPages}
                </span>
                <button
                  type="button"
                  onClick={() => onPageChange(page + 1)}
                  disabled={loading || page >= totalPages}
                  className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1.5 font-medium text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <span>Next</span>
                  <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
              </div>
            )}
          </div>
        </>
      ) : null}
    </div>
  );
}
