"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { Bell, CheckCheck, ExternalLink } from "lucide-react";
import {
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from "@/lib/api";
import { NotificationItem } from "@/lib/types";
import { formatSlaTimestamp } from "@/components/sla/SlaDeadline";

export function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const containerRef = useRef<HTMLDivElement | null>(null);

  const loadPreview = useCallback(async () => {
    setLoading(true);
    try {
      const response = await fetchNotifications(1, 6, false);
      setItems(response.items);
      setUnreadCount(response.unread_count);
    } catch {
      // Quietly avoid breaking the header if network temporarily hiccups.
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadPreview();
    const interval = window.setInterval(() => {
      void loadPreview();
    }, 30000);
    return () => window.clearInterval(interval);
  }, [loadPreview]);

  useEffect(() => {
    if (!open) return;
    function handleOutsideClick(event: MouseEvent) {
      if (
        containerRef.current &&
        !containerRef.current.contains(event.target as Node)
      ) {
        setOpen(false);
      }
    }
    function handleEscape(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", handleOutsideClick);
    window.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutsideClick);
      window.removeEventListener("keydown", handleEscape);
    };
  }, [open]);

  async function handleMarkRead(notificationId: string) {
    try {
      await markNotificationRead(notificationId);
      await loadPreview();
    } catch {
      // Handled silently in preview
    }
  }

  async function handleMarkAllRead() {
    try {
      await markAllNotificationsRead();
      await loadPreview();
    } catch {
      // Handled silently in preview
    }
  }

  return (
    <div ref={containerRef} className="relative">
      <button
        type="button"
        onClick={() => {
          const next = !open;
          setOpen(next);
          if (next) void loadPreview();
        }}
        aria-label={`Notifications${unreadCount > 0 ? ` (${unreadCount} unread)` : ""}`}
        aria-expanded={open}
        className="relative inline-flex h-9 items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-2.5 text-xs font-medium text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
      >
        <Bell className="h-4 w-4 text-[#475467]" aria-hidden="true" />
        {unreadCount > 0 && (
          <span className="inline-flex min-w-[18px] items-center justify-center rounded border border-[#FECDCA] bg-[#FEF3F2] px-1 text-[11px] font-semibold text-[#B42318] tabular-nums">
            {unreadCount > 99 ? "99+" : unreadCount}
          </span>
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Recent notifications"
          className="absolute right-0 z-40 mt-2 w-80 max-w-[90vw] rounded-lg border border-[#E4E7EC] bg-white shadow-lg sm:w-96"
        >
          <div className="flex items-center justify-between border-b border-[#E4E7EC] px-3.5 py-2.5">
            <div>
              <p className="text-xs font-semibold text-[#17212B]">
                SLA Notifications
              </p>
              <p className="text-[11px] text-[#667085]">
                {unreadCount} unread
              </p>
            </div>
            {unreadCount > 0 && (
              <button
                type="button"
                onClick={() => void handleMarkAllRead()}
                className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2 py-1 text-[11px] font-medium text-[#285779] hover:bg-[#EEF4F8]"
              >
                <CheckCheck className="h-3.5 w-3.5" />
                <span>Mark all read</span>
              </button>
            )}
          </div>

          <div className="max-h-80 overflow-y-auto divide-y divide-[#E4E7EC]">
            {loading && items.length === 0 ? (
              <div className="p-4 text-center text-xs text-[#667085]">
                Loading notifications...
              </div>
            ) : items.length === 0 ? (
              <div className="p-4 text-center text-xs text-[#667085]">
                No SLA notifications right now.
              </div>
            ) : (
              items.map((item) => (
                <div
                  key={item.id}
                  className={`px-3.5 py-2.5 text-xs ${
                    item.is_read ? "bg-white" : "bg-[#F9FAFB]"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <Link
                      href={`/history/${item.ticket_id}`}
                      onClick={() => {
                        if (!item.is_read) {
                          void handleMarkRead(item.id);
                        }
                        setOpen(false);
                      }}
                      className="font-semibold text-[#17212B] hover:text-[#285779] hover:underline"
                    >
                      {item.title}
                    </Link>
                    {!item.is_read && (
                      <span className="shrink-0 rounded border border-[#C5D7E5] bg-[#EEF4F8] px-1.5 py-0.5 text-[10px] font-semibold text-[#1F4661]">
                        New
                      </span>
                    )}
                  </div>
                  <p className="mt-1 line-clamp-2 text-[#475467]">
                    {item.message}
                  </p>
                  <div className="mt-1.5 flex items-center justify-between text-[11px] text-[#667085]">
                    <span className="tabular-nums">
                      {formatSlaTimestamp(item.created_at)}
                    </span>
                    <div className="flex items-center gap-2">
                      {!item.is_read && (
                        <button
                          type="button"
                          onClick={() => void handleMarkRead(item.id)}
                          className="font-medium text-[#285779] hover:underline"
                        >
                          Mark read
                        </button>
                      )}
                      <Link
                        href={`/history/${item.ticket_id}`}
                        onClick={() => setOpen(false)}
                        className="inline-flex items-center gap-0.5 font-medium text-[#285779] hover:underline"
                      >
                        <span>Open</span>
                        <ExternalLink className="h-3 w-3" />
                      </Link>
                    </div>
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="border-t border-[#E4E7EC] px-3.5 py-2 text-center">
            <Link
              href="/notifications"
              onClick={() => setOpen(false)}
              className="text-xs font-medium text-[#285779] hover:underline"
            >
              View all notifications
            </Link>
          </div>
        </div>
      )}
    </div>
  );
}
