"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import {
  Bell,
  Check,
  CheckCheck,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  RefreshCw,
} from "lucide-react";
import {
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "@/lib/api";
import { NotificationItem } from "@/lib/types";
import { formatSlaTimestamp } from "@/components/sla/SlaDeadline";

export function NotificationList() {
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [markingAll, setMarkingAll] = useState(false);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetchNotifications(page, 15, unreadOnly);
      setItems(response.items);
      setUnreadCount(response.unread_count);
      setTotal(response.total);
      setTotalPages(Math.max(1, response.total_pages));
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to load notifications."
      );
    } finally {
      setLoading(false);
    }
  }, [page, unreadOnly]);

  useEffect(() => {
    void loadNotifications();
  }, [loadNotifications]);

  async function handleMarkRead(id: string) {
    setBusyId(id);
    setError(null);
    try {
      await markNotificationRead(id);
      await loadNotifications();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to mark notification read."
      );
    } finally {
      setBusyId(null);
    }
  }

  async function handleMarkAllRead() {
    setMarkingAll(true);
    setError(null);
    try {
      await markAllNotificationsRead();
      await loadNotifications();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to mark all as read."
      );
    } finally {
      setMarkingAll(false);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#e4e7ec] bg-white px-4 py-3">
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => {
              setUnreadOnly(false);
              setPage(1);
            }}
            className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
              !unreadOnly
                ? "border-[#285779] bg-[#EEF4F8] text-[#1F4661]"
                : "border-[#e4e7ec] bg-white text-[#475467] hover:bg-[#f9fafb]"
            }`}
          >
            All notifications
          </button>
          <button
            type="button"
            onClick={() => {
              setUnreadOnly(true);
              setPage(1);
            }}
            className={`rounded-md border px-3 py-1.5 text-xs font-medium transition-colors ${
              unreadOnly
                ? "border-[#285779] bg-[#EEF4F8] text-[#1F4661]"
                : "border-[#e4e7ec] bg-white text-[#475467] hover:bg-[#f9fafb]"
            }`}
          >
            Unread ({unreadCount})
          </button>
        </div>

        <div className="flex items-center gap-2">
          {unreadCount > 0 && (
            <button
              type="button"
              onClick={() => void handleMarkAllRead()}
              disabled={markingAll}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1f4661] disabled:opacity-50"
            >
              <CheckCheck className="h-3.5 w-3.5" />
              <span>{markingAll ? "Marking..." : "Mark all read"}</span>
            </button>
          )}
          <button
            type="button"
            onClick={() => void loadNotifications()}
            disabled={loading}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#d0d5dd] bg-white px-3 py-1.5 text-xs font-medium text-[#344054] hover:bg-[#f9fafb] disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-md border border-[#FECDCA] bg-[#FEF3F2] px-4 py-3 text-sm text-[#B42318]"
        >
          {error}
        </div>
      )}

      {loading && items.length === 0 ? (
        <div className="space-y-2">
          <div className="h-20 animate-pulse rounded-lg border border-[#e4e7ec] bg-white" />
          <div className="h-20 animate-pulse rounded-lg border border-[#e4e7ec] bg-white" />
        </div>
      ) : items.length === 0 ? (
        <div className="flex flex-col items-center justify-center rounded-lg border border-[#e4e7ec] bg-white px-6 py-12 text-center">
          <Bell className="h-8 w-8 text-[#98a2b3]" />
          <h2 className="mt-3 text-sm font-semibold text-[#17212b]">
            {unreadOnly ? "No unread notifications" : "No notifications yet"}
          </h2>
          <p className="mt-1 max-w-md text-xs text-[#667085]">
            In-app SLA warnings and breach alerts for tickets you oversee appear here automatically.
          </p>
        </div>
      ) : (
        <div className="divide-y divide-[#e4e7ec] overflow-hidden rounded-lg border border-[#e4e7ec] bg-white">
          {items.map((item) => (
            <div
              key={item.id}
              className={`flex flex-col gap-3 px-4 py-4 sm:flex-row sm:items-start sm:justify-between ${
                item.is_read ? "bg-white" : "bg-[#f9fafb]"
              }`}
            >
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  {!item.is_read && (
                    <span className="rounded border border-[#C5D7E5] bg-[#EEF4F8] px-2 py-0.5 text-[11px] font-semibold text-[#1F4661]">
                      Unread
                    </span>
                  )}
                  <span
                    className={`rounded border px-2 py-0.5 text-[11px] font-medium ${
                      item.event_type.includes("BREACHED")
                        ? "border-[#FECDCA] bg-[#FEF3F2] text-[#B42318]"
                        : "border-[#FEDF89] bg-[#FFFAEB] text-[#B54708]"
                    }`}
                  >
                    {item.event_type.replaceAll("_", " ")}
                  </span>
                  <span className="text-xs text-[#667085] tabular-nums">
                    {formatSlaTimestamp(item.created_at)}
                  </span>
                </div>

                <h3 className="mt-1.5 text-sm font-semibold text-[#17212b]">
                  {item.title}
                </h3>
                <p className="mt-1 text-sm text-[#475467]">{item.message}</p>
              </div>

              <div className="flex shrink-0 flex-wrap items-center gap-2">
                {!item.is_read && (
                  <button
                    type="button"
                    onClick={() => void handleMarkRead(item.id)}
                    disabled={busyId === item.id}
                    className="inline-flex items-center gap-1 rounded-md border border-[#d0d5dd] bg-white px-2.5 py-1.5 text-xs font-medium text-[#344054] hover:bg-[#f9fafb] disabled:opacity-50"
                  >
                    <Check className="h-3.5 w-3.5" />
                    <span>{busyId === item.id ? "Saving..." : "Mark as read"}</span>
                  </button>
                )}
                <Link
                  href={`/history/${item.ticket_id}`}
                  className="inline-flex items-center gap-1 rounded-md border border-[#C5D7E5] bg-[#EEF4F8] px-2.5 py-1.5 text-xs font-medium text-[#1F4661] hover:bg-[#dce9f2]"
                >
                  <span>View Ticket</span>
                  <ExternalLink className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>
          ))}
        </div>
      )}

      {total > 0 && totalPages > 1 && (
        <div className="flex items-center justify-between rounded-lg border border-[#e4e7ec] bg-white px-4 py-2.5 text-xs text-[#667085]">
          <span>
            Page {page} of {totalPages} ({total} total)
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 rounded-md border border-[#d0d5dd] bg-white px-2.5 py-1 font-medium text-[#344054] hover:bg-[#f9fafb] disabled:opacity-50"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              <span>Previous</span>
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="inline-flex items-center gap-1 rounded-md border border-[#d0d5dd] bg-white px-2.5 py-1 font-medium text-[#344054] hover:bg-[#f9fafb] disabled:opacity-50"
            >
              <span>Next</span>
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
