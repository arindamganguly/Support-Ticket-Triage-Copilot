"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Eye,
  Loader2,
  RefreshCw,
  ShieldAlert,
  Ticket,
  User,
} from "lucide-react";
import { TopicBadge, UrgencyBadge } from "@/components/urgency-badge";
import { ApiError, fetchAdminTickets } from "@/lib/api";
import { AdminTicketsListResponse } from "@/lib/types";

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

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-200 bg-white px-5 py-4 shadow-xs">
        <div>
          <Link
            href="/admin"
            className="inline-flex items-center gap-1 text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Back to Admin Dashboard</span>
          </Link>
          <h1 className="mt-2 text-xl font-bold tracking-tight text-slate-900">
            All Tickets Oversight
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Review triaged support tickets across all agents and inspect full
            AI classification and draft responses.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadTickets(page, pageSize)}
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
            onClick={() => void loadTickets(page, pageSize)}
            className="rounded-lg border border-red-300 bg-white px-3 py-1 text-xs font-semibold text-red-700 hover:bg-red-100"
          >
            Retry
          </button>
        </div>
      )}

      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-3">
          <div className="flex items-center gap-2 text-xs font-medium text-slate-600">
            <Ticket className="h-4 w-4 text-slate-500" aria-hidden="true" />
            <span>
              {data
                ? `${data.total} total ticket${data.total === 1 ? "" : "s"}`
                : "Loading tickets…"}
            </span>
          </div>

          <label className="flex items-center gap-2 text-xs text-slate-600">
            <span>Rows:</span>
            <select
              value={pageSize}
              onChange={(event) => {
                setPage(1);
                setPageSize(Number(event.target.value));
              }}
              className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs font-medium text-slate-700 focus:border-blue-600 focus:outline-none"
            >
              <option value={10}>10</option>
              <option value={25}>25</option>
              <option value={50}>50</option>
            </select>
          </label>
        </div>

        {loading && !data ? (
          <div className="flex min-h-[220px] items-center justify-center p-8">
            <div className="text-center">
              <Loader2
                className="mx-auto h-6 w-6 animate-spin text-blue-600"
                aria-hidden="true"
              />
              <p className="mt-2 text-sm text-slate-600">
                Loading all tickets…
              </p>
            </div>
          </div>
        ) : data && data.items.length === 0 ? (
          <div className="p-10 text-center">
            <Ticket
              className="mx-auto h-8 w-8 text-slate-400"
              aria-hidden="true"
            />
            <p className="mt-2 text-sm font-medium text-slate-900">
              No triaged tickets yet
            </p>
            <p className="mt-1 text-xs text-slate-600">
              Tickets analyzed in agent workspaces will appear here.
            </p>
          </div>
        ) : data ? (
          <div className="divide-y divide-slate-100">
            {data.items.map((item) => (
              <div
                key={item.ticket_id}
                className="flex flex-col justify-between gap-4 px-5 py-4 hover:bg-slate-50/70 sm:flex-row sm:items-center"
              >
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <TopicBadge topic={item.topic} />
                    <UrgencyBadge urgency={item.urgency} />
                    <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                      Priority {item.priority_score}
                    </span>
                    {item.human_review_required && (
                      <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
                        <ShieldAlert
                          className="h-3 w-3"
                          aria-hidden="true"
                        />
                        <span>Human Review</span>
                      </span>
                    )}
                  </div>

                  <p className="line-clamp-2 text-sm text-slate-800">
                    {item.ticket_preview}
                  </p>

                  <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-500">
                    <span className="inline-flex items-center gap-1">
                      <User className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>
                        {item.owner_name
                          ? `${item.owner_name} (${item.owner_email ?? "no email"})`
                          : "Unassigned / Legacy"}
                      </span>
                    </span>
                    <span className="inline-flex items-center gap-1">
                      <Cpu className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>
                        {item.provider}
                        {item.used_fallback ? " (fallback)" : ""}
                      </span>
                    </span>
                    <span>{formatDate(item.created_at)}</span>
                  </div>
                </div>

                <div className="shrink-0">
                  <Link
                    href={`/history/${encodeURIComponent(item.ticket_id)}?from=admin`}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600"
                  >
                    <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>Inspect</span>
                  </Link>
                </div>
              </div>
            ))}
          </div>
        ) : null}

        {data && data.total_pages > 0 && (
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-200 bg-slate-50 px-5 py-3 text-xs text-slate-600">
            <span>
              Page <strong className="text-slate-900">{data.page}</strong> of{" "}
              <strong className="text-slate-900">{data.total_pages}</strong>
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1 || loading}
                onClick={() => setPage((prev) => Math.max(1, prev - 1))}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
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
                className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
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
