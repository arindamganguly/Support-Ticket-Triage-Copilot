"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";
import {
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Eye,
  Loader2,
  RefreshCw,
  Search,
  ShieldAlert,
  Ticket,
  User,
} from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import { TopicBadge, UrgencyBadge } from "@/components/urgency-badge";
import { ApiError, fetchAdminTickets } from "@/lib/api";
import {
  AdminTicketsListResponse,
  TOPIC_LABELS,
  TicketTopic,
  TicketUrgency,
  URGENCY_LABELS,
} from "@/lib/types";

function formatDate(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function AdminTicketsList() {
  const [data, setData] = useState<AdminTicketsListResponse | null>(null);
  const [page, setPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [searchQuery, setSearchQuery] = useState("");
  const [topicFilter, setTopicFilter] = useState<"all" | TicketTopic>("all");
  const [urgencyFilter, setUrgencyFilter] = useState<"all" | TicketUrgency>(
    "all"
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTickets = useCallback(
    async (targetPage: number, targetPageSize: number) => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchAdminTickets(targetPage, targetPageSize);
        setData(res);
      } catch (err) {
        setError(
          err instanceof ApiError
            ? err.message
            : "Failed to load organization ticket list."
        );
      } finally {
        setLoading(false);
      }
    },
    []
  );

  useEffect(() => {
    void loadTickets(page, pageSize);
  }, [page, pageSize, loadTickets]);

  const visibleItems = useMemo(() => {
    const items = data?.items ?? [];
    const query = searchQuery.trim().toLowerCase();
    return items.filter((item) => {
      if (topicFilter !== "all" && item.topic !== topicFilter) return false;
      if (urgencyFilter !== "all" && item.urgency !== urgencyFilter)
        return false;
      if (
        query &&
        !item.ticket_preview.toLowerCase().includes(query) &&
        !(item.owner_email ?? "").toLowerCase().includes(query) &&
        !(item.owner_name ?? "").toLowerCase().includes(query)
      ) {
        return false;
      }
      return true;
    });
  }, [data, searchQuery, topicFilter, urgencyFilter]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-[#E4E7EC] bg-white px-5 py-4">
        <div>
          <Link
            href="/admin"
            className="inline-flex items-center gap-1 text-xs font-medium text-[#285779] hover:text-[#1F4661] hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Back to Admin Dashboard</span>
          </Link>
          <h1 className="mt-2 text-xl font-semibold tracking-tight text-[#17212B]">
            All Tickets Oversight
          </h1>
          <p className="mt-1 text-sm text-[#667085]">
            Review triaged support tickets across all agents and inspect full
            classifications and draft replies.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadTickets(page, pageSize)}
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
          message={error}
          action={
            <button
              type="button"
              onClick={() => void loadTickets(page, pageSize)}
              className="rounded-md border border-[#FECDCA] bg-white px-3 py-1 text-xs font-semibold text-[#B42318] hover:bg-[#FEF3F2]"
            >
              Retry
            </button>
          }
        />
      )}

      <div className="overflow-hidden rounded-lg border border-[#E4E7EC] bg-white">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E4E7EC] px-5 py-3">
          <div className="flex items-center gap-2 text-xs font-medium text-[#667085]">
            <Ticket className="h-4 w-4 text-[#667085]" aria-hidden="true" />
            <span className="tabular-nums">
              {data
                ? `${data.total} total ticket${data.total === 1 ? "" : "s"}`
                : "Loading tickets..."}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <Search
                className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#667085]"
                aria-hidden="true"
              />
              <input
                type="search"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search agent or text..."
                aria-label="Search all tickets"
                className="w-48 rounded-md border border-[#E4E7EC] bg-white py-1 pl-8 pr-2.5 text-xs text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none"
              />
            </div>

            <select
              aria-label="Filter tickets by category"
              value={topicFilter}
              onChange={(e) =>
                setTopicFilter(e.target.value as "all" | TicketTopic)
              }
              className="rounded-md border border-[#E4E7EC] bg-white px-2 py-1 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
            >
              <option value="all">All categories</option>
              {(Object.keys(TOPIC_LABELS) as TicketTopic[]).map((topicKey) => (
                <option key={topicKey} value={topicKey}>
                  {TOPIC_LABELS[topicKey]}
                </option>
              ))}
            </select>

            <select
              aria-label="Filter tickets by urgency"
              value={urgencyFilter}
              onChange={(e) =>
                setUrgencyFilter(e.target.value as "all" | TicketUrgency)
              }
              className="rounded-md border border-[#E4E7EC] bg-white px-2 py-1 text-xs font-medium text-[#17212B] focus:border-[#285779] focus:outline-none"
            >
              <option value="all">All urgencies</option>
              {(Object.keys(URGENCY_LABELS) as TicketUrgency[]).map((uKey) => (
                <option key={uKey} value={uKey}>
                  {URGENCY_LABELS[uKey]}
                </option>
              ))}
            </select>

            <label className="flex items-center gap-2 text-xs text-[#667085]">
              <span>Rows:</span>
              <select
                value={pageSize}
                onChange={(event) => {
                  setPage(1);
                  setPageSize(Number(event.target.value));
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
          <div className="flex min-h-[220px] items-center justify-center p-8">
            <div className="text-center">
              <Loader2
                className="mx-auto h-6 w-6 animate-spin text-[#285779]"
                aria-hidden="true"
              />
              <p className="mt-2 text-sm text-[#667085]">
                Loading all tickets...
              </p>
            </div>
          </div>
        ) : data && data.items.length === 0 ? (
          <div className="p-10 text-center">
            <Ticket
              className="mx-auto h-8 w-8 text-[#667085]"
              aria-hidden="true"
            />
            <p className="mt-2 text-sm font-medium text-[#17212B]">
              No triaged tickets yet
            </p>
            <p className="mt-1 text-xs text-[#667085]">
              Tickets analyzed in agent workspaces will appear here.
            </p>
          </div>
        ) : visibleItems.length === 0 ? (
          <div className="p-10 text-center text-sm text-[#667085]">
            No tickets on this page match your current filter criteria.
          </div>
        ) : data ? (
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-[#E4E7EC] text-left text-sm">
              <thead className="bg-[#F7F8FA] text-xs font-semibold uppercase tracking-wide text-[#667085]">
                <tr>
                  <th className="px-5 py-3">Ticket &amp; Owner</th>
                  <th className="px-4 py-3">Category</th>
                  <th className="px-4 py-3">Urgency</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Source</th>
                  <th className="px-4 py-3">Created</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E4E7EC] bg-white">
                {visibleItems.map((item) => (
                  <tr key={item.ticket_id} className="align-top hover:bg-[#F7F8FA]">
                    <td className="max-w-md px-5 py-3.5">
                      <div className="flex flex-wrap items-center gap-2 text-xs text-[#667085]">
                        <span className="inline-flex items-center gap-1 font-medium text-[#17212B]">
                          <User className="h-3.5 w-3.5 text-[#667085]" aria-hidden="true" />
                          <span>
                            {item.owner_name
                              ? `${item.owner_name} (${item.owner_email ?? "no email"})`
                              : "Unassigned / Legacy"}
                          </span>
                        </span>
                        {item.human_review_required && (
                          <span className="inline-flex items-center gap-1 rounded border border-[#FEDF89] bg-[#FFFAEB] px-2 py-0.5 text-[11px] font-medium text-[#B54708]">
                            <ShieldAlert className="h-3 w-3" aria-hidden="true" />
                            <span>Human Review</span>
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
                    <td className="whitespace-nowrap px-4 py-3.5 text-xs font-semibold tabular-nums text-[#17212B]">
                      {item.priority_score} / 4
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5">
                      <span className="inline-flex items-center gap-1 rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2 py-0.5 text-xs text-[#667085]">
                        <Cpu className="h-3 w-3" aria-hidden="true" />
                        <span>
                          {item.provider}
                          {item.used_fallback ? " (fallback)" : ""}
                        </span>
                      </span>
                    </td>
                    <td className="whitespace-nowrap px-4 py-3.5 text-xs tabular-nums text-[#667085]">
                      {formatDate(item.created_at)}
                    </td>
                    <td className="whitespace-nowrap px-5 py-3.5 text-right">
                      <Link
                        href={`/history/${encodeURIComponent(item.ticket_id)}?from=admin`}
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
        ) : null}

        {data && data.total_pages > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[#E4E7EC] bg-[#F7F8FA] px-5 py-3 text-xs text-[#667085]">
            <span>
              Page <strong className="tabular-nums text-[#17212B]">{data.page}</strong> of{" "}
              <strong className="tabular-nums text-[#17212B]">{data.total_pages}</strong>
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
