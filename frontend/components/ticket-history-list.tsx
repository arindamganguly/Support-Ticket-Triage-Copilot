"use client";

import Link from "next/link";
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
  ShieldAlert,
} from "lucide-react";
import { TicketHistoryListResponse } from "@/lib/types";
import { TopicBadge, UrgencyBadge } from "./urgency-badge";

interface TicketHistoryListProps {
  data: TicketHistoryListResponse | null;
  loading: boolean;
  error: string | null;
  page: number;
  pageSize: number;
  onPageChange: (nextPage: number) => void;
  onPageSizeChange: (nextSize: number) => void;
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
  return id.length > 12 ? `${id.slice(0, 8)}…` : id;
}

export function TicketHistoryList({
  data,
  loading,
  error,
  page,
  pageSize,
  onPageChange,
  onPageSizeChange,
  onRetry,
}: TicketHistoryListProps) {
  const items = data?.items ?? [];
  const total = data?.total ?? 0;
  const totalPages = data?.total_pages ?? 0;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-xs sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-semibold tracking-tight text-slate-900">
            <History className="h-5 w-5 text-blue-600" aria-hidden="true" />
            <span>Ticket History</span>
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Saved triage analyses ordered newest first. Reopening a record
            displays its stored AI result without calling the model again.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2">
            <label
              htmlFor="history-page-size"
              className="text-xs font-medium text-slate-600"
            >
              Per page
            </label>
            <select
              id="history-page-size"
              value={pageSize}
              onChange={(e) => onPageSizeChange(Number(e.target.value))}
              disabled={loading}
              className="rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20 disabled:opacity-60"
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
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600 disabled:opacity-60"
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
        <div
          role="alert"
          className="flex flex-col gap-3 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900 sm:flex-row sm:items-center sm:justify-between"
        >
          <div className="flex items-start gap-2.5">
            <AlertCircle
              className="mt-0.5 h-4 w-4 shrink-0 text-rose-700"
              aria-hidden="true"
            />
            <div>
              <p className="font-semibold">Unable to load ticket history</p>
              <p className="mt-0.5 text-xs text-rose-800">{error}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onRetry}
            className="inline-flex shrink-0 items-center justify-center rounded-lg border border-rose-300 bg-white px-3 py-1.5 text-xs font-semibold text-rose-800 hover:bg-rose-100 focus:outline-none focus:ring-2 focus:ring-rose-600"
          >
            Try again
          </button>
        </div>
      )}

      {loading && !data ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600 shadow-xs">
          <Loader2
            className="mx-auto h-6 w-6 animate-spin text-blue-600"
            aria-hidden="true"
          />
          <p className="mt-2">Loading saved ticket history…</p>
        </div>
      ) : !error && items.length === 0 ? (
        <section className="rounded-xl border border-dashed border-slate-300 bg-white p-10 text-center shadow-xs">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-slate-100 text-slate-600">
            <Inbox className="h-5 w-5" aria-hidden="true" />
          </div>
          <h2 className="mt-4 text-base font-semibold text-slate-900">
            No saved tickets yet
          </h2>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-slate-600">
            Analyze a customer support ticket in the workspace and it will be
            persisted here automatically so you can revisit its result anytime.
          </p>
          <div className="mt-5">
            <Link
              href="/"
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2"
            >
              <span>Go to Triage Workspace</span>
              <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </section>
      ) : items.length > 0 ? (
        <>
          {/* Desktop table */}
          <div className="hidden overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs md:block">
            <div className="overflow-x-auto">
              <table className="w-full divide-y divide-slate-200 text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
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
                <tbody className="divide-y divide-slate-200 bg-white">
                  {items.map((item) => (
                    <tr
                      key={item.ticket_id}
                      className="align-top transition-colors hover:bg-slate-50/70"
                    >
                      <td className="max-w-md px-4 py-3.5">
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className="font-mono text-xs font-semibold text-slate-700"
                            title={item.ticket_id}
                          >
                            {shortenId(item.ticket_id)}
                          </span>
                          {item.human_review_required && (
                            <span className="inline-flex items-center gap-1 rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-800">
                              <ShieldAlert
                                className="h-3 w-3"
                                aria-hidden="true"
                              />
                              Review
                            </span>
                          )}
                        </div>
                        <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-600">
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
                        {item.used_fallback ? (
                          <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800">
                            <Cpu className="h-3 w-3" aria-hidden="true" />
                            Demo Fallback
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-800">
                            <Cpu className="h-3 w-3" aria-hidden="true" />
                            {item.provider}
                          </span>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-xs text-slate-600">
                        {formatDate(item.created_at)}
                      </td>
                      <td className="whitespace-nowrap px-4 py-3.5 text-right">
                        <Link
                          href={`/history/${encodeURIComponent(item.ticket_id)}`}
                          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600"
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

          {/* Mobile responsive cards */}
          <div className="space-y-3 md:hidden">
            {items.map((item) => (
              <article
                key={item.ticket_id}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span
                    className="font-mono text-xs font-semibold text-slate-700"
                    title={item.ticket_id}
                  >
                    {shortenId(item.ticket_id)}
                  </span>
                  <span className="text-xs text-slate-500">
                    {formatDate(item.created_at)}
                  </span>
                </div>

                <p className="mt-2 line-clamp-3 text-sm leading-relaxed text-slate-700">
                  {item.ticket_preview}
                </p>

                <div className="mt-3 flex flex-wrap items-center gap-1.5">
                  <TopicBadge topic={item.topic} size="sm" />
                  <UrgencyBadge urgency={item.urgency} size="sm" />
                  {item.used_fallback ? (
                    <span className="inline-flex items-center gap-1 rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800">
                      Demo Fallback
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-800">
                      {item.provider}
                    </span>
                  )}
                  {item.human_review_required && (
                    <span className="inline-flex items-center gap-1 rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-xs font-medium text-rose-800">
                      Review
                    </span>
                  )}
                </div>

                <div className="mt-3 pt-2 border-t border-slate-100">
                  <Link
                    href={`/history/${encodeURIComponent(item.ticket_id)}`}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600"
                  >
                    <Eye className="h-3.5 w-3.5" aria-hidden="true" />
                    <span>View Saved Result</span>
                  </Link>
                </div>
              </article>
            ))}
          </div>

          {/* Pagination footer */}
          <div className="flex flex-col items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs text-slate-600 shadow-xs sm:flex-row">
            <div>
              Showing{" "}
              <strong className="font-semibold text-slate-900">
                {(page - 1) * pageSize + 1}
              </strong>
              –
              <strong className="font-semibold text-slate-900">
                {Math.min(page * pageSize, total)}
              </strong>{" "}
              of{" "}
              <strong className="font-semibold text-slate-900">{total}</strong>{" "}
              saved {total === 1 ? "ticket" : "tickets"}
            </div>

            {totalPages > 1 && (
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => onPageChange(page - 1)}
                  disabled={loading || page <= 1}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-medium text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Previous</span>
                </button>
                <span className="px-2 font-medium tabular-nums text-slate-700">
                  Page {page} of {totalPages}
                </span>
                <button
                  type="button"
                  onClick={() => onPageChange(page + 1)}
                  disabled={loading || page >= totalPages}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 font-medium text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600 disabled:cursor-not-allowed disabled:opacity-50"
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
