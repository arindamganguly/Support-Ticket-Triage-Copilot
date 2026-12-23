"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertCircle,
  ArrowDownUp,
  ChevronLeft,
  ChevronRight,
  Clock,
  Loader2,
} from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import { fetchTicketActivity } from "@/lib/api";
import { ActivityCategoryFilter, TicketActivityResponse } from "@/lib/types";

interface TicketActivityTimelineProps {
  ticketId: string;
  refreshToken?: number;
  onSelectGeneration?: (generationId: string) => void;
}

const CATEGORY_TABS: Array<{ value: ActivityCategoryFilter; label: string }> = [
  { value: "all", label: "All activity" },
  { value: "lifecycle", label: "Ticket lifecycle" },
  { value: "assignment", label: "Assignment" },
  { value: "ai", label: "AI activity" },
  { value: "sla", label: "SLA activity" },
  { value: "feedback", label: "Feedback & reviews" },
];

function actorBadgeClass(actorType: string): string {
  switch (actorType) {
    case "ai":
      return "border-[#C5D7E5] bg-[#EEF4F8] text-[#1F4661]";
    case "admin":
      return "border-purple-200 bg-purple-50 text-purple-800";
    case "agent":
      return "border-[#E4E7EC] bg-[#F7F8FA] text-[#17212B]";
    case "customer":
      return "border-emerald-200 bg-emerald-50 text-emerald-800";
    default:
      return "border-amber-200 bg-amber-50 text-amber-800";
  }
}

function formatLocaleTimestamp(iso: string): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  return dt.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

export function TicketActivityTimeline({
  ticketId,
  refreshToken = 0,
  onSelectGeneration,
}: TicketActivityTimelineProps) {
  const [category, setCategory] = useState<ActivityCategoryFilter>("all");
  const [sort, setSort] = useState<"desc" | "asc">("desc");
  const [page, setPage] = useState(1);
  const [data, setData] = useState<TicketActivityResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadTimeline = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchTicketActivity(ticketId, {
        category,
        sort,
        page,
        pageSize: 12,
      });
      setData(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load ticket activity timeline."
      );
    } finally {
      setLoading(false);
    }
  }, [ticketId, category, sort, page]);

  useEffect(() => {
    void loadTimeline();
  }, [loadTimeline, refreshToken]);

  return (
    <section
      aria-labelledby="ticket-activity-timeline-heading"
      className="rounded-lg border border-[#E4E7EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E4E7EC] pb-3">
        <div className="flex items-start gap-2">
          <Activity className="mt-0.5 h-4 w-4 text-[#285779]" aria-hidden="true" />
          <div>
            <h2
              id="ticket-activity-timeline-heading"
              className="text-sm font-semibold text-[#17212B]"
            >
              Unified Ticket Activity Timeline
            </h2>
            <p className="text-xs text-[#667085]">
              Chronological audit log covering lifecycle transitions, assignments, SLA milestones, AI generations, and evaluations.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={() => {
            setSort((prev) => (prev === "desc" ? "asc" : "desc"));
            setPage(1);
          }}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#D0D5DD] bg-white px-2.5 py-1 text-xs font-medium text-[#17212B] hover:bg-[#F7F8FA] focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          <ArrowDownUp className="h-3.5 w-3.5 text-[#667085]" aria-hidden="true" />
          <span>{sort === "desc" ? "Newest first" : "Oldest first"}</span>
        </button>
      </div>

      <div
        role="tablist"
        aria-label="Filter ticket activity"
        className="mt-3 flex flex-wrap gap-1.5"
      >
        {CATEGORY_TABS.map((tab) => {
          const active = category === tab.value;
          return (
            <button
              key={tab.value}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => {
                setCategory(tab.value);
                setPage(1);
              }}
              className={`rounded-md border px-2.5 py-1 text-xs font-medium transition-colors focus:outline-none focus:ring-2 focus:ring-[#285779] ${
                active
                  ? "border-[#285779] bg-[#285779] text-white"
                  : "border-[#E4E7EC] bg-[#F7F8FA] text-[#475467] hover:bg-[#EEF2F6]"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {error && (
        <div className="mt-3">
          <InlineAlert variant="error" title="Timeline unavailable" message={error} />
        </div>
      )}

      {loading ? (
        <div className="mt-4 flex items-center gap-2 text-xs text-[#667085]">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          <span>Loading activity timeline...</span>
        </div>
      ) : !data || data.items.length === 0 ? (
        <div className="mt-4 rounded-md border border-dashed border-[#D0D5DD] bg-[#F7F8FA] px-4 py-6 text-center text-xs text-[#667085]">
          <AlertCircle className="mx-auto mb-1.5 h-4 w-4 text-[#98A2B3]" aria-hidden="true" />
          No activity records match the selected filter.
        </div>
      ) : (
        <>
          <ol className="mt-4 space-y-2.5">
            {data.items.map((item) => (
              <li
                key={item.id}
                className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA]/60 px-3.5 py-2.5 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-[#17212B]">
                      {item.title}
                    </span>
                    <span
                      className={`rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${actorBadgeClass(
                        item.actor_type
                      )}`}
                    >
                      {item.actor_type}
                    </span>
                    {item.actor_name && (
                      <span className="text-[11px] text-[#475467]">
                        {item.actor_name}
                      </span>
                    )}
                    {item.field_change && (
                      <span className="rounded border border-[#D0D5DD] bg-white px-1.5 py-0.5 font-mono text-[10px] text-[#17212B]">
                        {item.field_change}
                      </span>
                    )}
                  </div>
                  <span className="inline-flex items-center gap-1 tabular-nums text-[11px] text-[#667085]">
                    <Clock className="h-3 w-3" aria-hidden="true" />
                    <span>{formatLocaleTimestamp(item.occurred_at)}</span>
                  </span>
                </div>

                <p className="mt-1 text-xs text-[#475467]">{item.description}</p>

                {(item.generation_id || item.ai_output_id) && (
                  <div className="mt-1.5 flex flex-wrap items-center gap-3 text-[11px]">
                    {item.generation_id && onSelectGeneration && (
                      <button
                        type="button"
                        onClick={() => onSelectGeneration(item.generation_id!)}
                        className="font-medium text-[#285779] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
                      >
                        Inspect AI generation details
                      </button>
                    )}
                    {item.ai_output_id && (
                      <a
                        href="#ai-quality-reviews"
                        className="font-medium text-[#285779] hover:underline"
                      >
                        View output &amp; reviews
                      </a>
                    )}
                  </div>
                )}
              </li>
            ))}
          </ol>

          <div className="mt-4 flex items-center justify-between border-t border-[#E4E7EC] pt-3 text-xs text-[#667085]">
            <span>
              Showing page {data.page} of {data.total_pages} ({data.total} event
              {data.total === 1 ? "" : "s"})
            </span>
            <div className="flex items-center gap-1.5">
              <button
                type="button"
                disabled={data.page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="inline-flex items-center gap-1 rounded border border-[#D0D5DD] bg-white px-2.5 py-1 text-xs font-medium text-[#17212B] hover:bg-[#F7F8FA] disabled:opacity-50"
              >
                <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
                <span>Previous</span>
              </button>
              <button
                type="button"
                disabled={data.page >= data.total_pages}
                onClick={() => setPage((p) => Math.min(data.total_pages, p + 1))}
                className="inline-flex items-center gap-1 rounded border border-[#D0D5DD] bg-white px-2.5 py-1 text-xs font-medium text-[#17212B] hover:bg-[#F7F8FA] disabled:opacity-50"
              >
                <span>Next</span>
                <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
