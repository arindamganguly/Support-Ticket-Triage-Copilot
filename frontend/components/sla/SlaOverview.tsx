"use client";

import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, Clock, Info, RefreshCw, ShieldAlert } from "lucide-react";
import { fetchTicketSla, recordTicketFirstResponse } from "@/lib/api";
import { SLATargetStatus, TicketSLAOverviewResponse } from "@/lib/types";
import { SlaDeadline, formatSlaTimestamp } from "./SlaDeadline";
import { SlaStatusBadge } from "./SlaStatusBadge";

const SLA_EVENT_LABELS: Record<string, string> = {
  FIRST_RESPONSE_AT_RISK: "First Response At Risk",
  FIRST_RESPONSE_BREACHED: "First Response Breached",
  FIRST_RESPONSE_MET: "First Response Met",
  RESOLUTION_AT_RISK: "Resolution At Risk",
  RESOLUTION_BREACHED: "Resolution Breached",
  RESOLUTION_MET: "Resolution Met",
  RESOLUTION_REOPENED: "Resolution SLA Reopened",
};

function TargetCard({
  title,
  target,
  completedLabel,
  actionSlot,
}: {
  title: string;
  target: SLATargetStatus;
  completedLabel: string;
  actionSlot?: React.ReactNode;
}) {
  return (
    <div className="rounded-lg border border-[#e4e7ec] bg-[#fcfcfd] p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-[#17212b]">{title}</h3>
        <SlaStatusBadge state={target.state} size="sm" />
      </div>

      <dl className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
        <div>
          <dt className="text-xs font-medium text-[#667085]">Target Deadline</dt>
          <dd className="mt-1">
            <SlaDeadline
              dueAt={target.due_at}
              completedAt={target.completed_at}
              state={target.state}
              minutesRemaining={target.minutes_remaining}
            />
          </dd>
        </div>

        <div>
          <dt className="text-xs font-medium text-[#667085]">{completedLabel}</dt>
          <dd className="mt-1 text-sm font-medium text-[#17212b] tabular-nums">
            {target.completed_at ? formatSlaTimestamp(target.completed_at) : "Pending"}
          </dd>
        </div>
      </dl>

      {actionSlot && <div className="mt-3 pt-3 border-t border-[#e4e7ec]">{actionSlot}</div>}
    </div>
  );
}

export function SlaOverview({
  ticketId,
  refreshToken = 0,
  onFirstResponseRecorded,
}: {
  ticketId: string;
  refreshToken?: number;
  onFirstResponseRecorded?: () => void;
}) {
  const [data, setData] = useState<TicketSLAOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState<string | null>(null);

  const loadSla = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetchTicketSla(ticketId);
      setData(response);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load SLA details.");
    } finally {
      setLoading(false);
    }
  }, [ticketId]);

  useEffect(() => {
    void loadSla();
  }, [loadSla, refreshToken]);

  async function handleConfirmFirstResponse() {
    setSubmitting(true);
    setError(null);
    setFeedback(null);
    try {
      const result = await recordTicketFirstResponse(ticketId);
      setConfirming(false);
      setFeedback(result.message);
      await loadSla();
      onFirstResponseRecorded?.();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Failed to record first response."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="rounded-lg border border-[#e4e7ec] bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#17212b]">
            SLA Targets &amp; Escalation Timeline
          </h2>
          <p className="mt-0.5 text-xs text-[#667085]">
            Deadlines are calculated in UTC from ticket creation based on the urgency policy at creation time.
          </p>
        </div>

        <button
          type="button"
          onClick={() => void loadSla()}
          disabled={loading}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#d0d5dd] bg-white px-2.5 py-1.5 text-xs font-medium text-[#344054] hover:bg-[#f9fafb] disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
          <span>Refresh</span>
        </button>
      </div>

      {error && (
        <div
          role="alert"
          className="mt-3 flex items-start gap-2 rounded-md border border-[#FECDCA] bg-[#FEF3F2] px-3 py-2 text-xs text-[#B42318]"
        >
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {feedback && (
        <div
          role="status"
          className="mt-3 flex items-start gap-2 rounded-md border border-[#ABEFC6] bg-[#ECFDF3] px-3 py-2 text-xs text-[#067647]"
        >
          <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{feedback}</span>
        </div>
      )}

      {loading && !data ? (
        <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
          <div className="h-32 animate-pulse rounded-lg border border-[#e4e7ec] bg-[#f9fafb]" />
          <div className="h-32 animate-pulse rounded-lg border border-[#e4e7ec] bg-[#f9fafb]" />
        </div>
      ) : data ? (
        <>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
            <TargetCard
              title="First Response SLA"
              target={data.first_response}
              completedLabel="First Response Sent"
              actionSlot={
                data.can_record_first_response && !data.first_response.completed_at ? (
                  confirming ? (
                    <div className="space-y-2 rounded-md border border-[#FEDF89] bg-[#FFFAEB] p-3">
                      <p className="text-xs font-medium text-[#17212b]">
                        Confirm that a first response was sent to the customer? This timestamp cannot be overwritten later.
                      </p>
                      <div className="flex flex-wrap items-center gap-2">
                        <button
                          type="button"
                          onClick={() => void handleConfirmFirstResponse()}
                          disabled={submitting}
                          className="rounded-md bg-[#285779] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1f4661] disabled:opacity-50"
                        >
                          {submitting ? "Recording..." : "Confirm First Response"}
                        </button>
                        <button
                          type="button"
                          onClick={() => setConfirming(false)}
                          disabled={submitting}
                          className="rounded-md border border-[#d0d5dd] bg-white px-3 py-1.5 text-xs font-medium text-[#344054] hover:bg-[#f9fafb]"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirming(true)}
                      className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#1f4661]"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      <span>Mark First Response Sent</span>
                    </button>
                  )
                ) : data.first_response.completed_at ? (
                  <p className="text-xs text-[#667085]">
                    First response recorded on{" "}
                    {formatSlaTimestamp(data.first_response.completed_at)}.
                  </p>
                ) : null
              }
            />

            <TargetCard
              title="Resolution SLA"
              target={data.resolution}
              completedLabel="Resolved At"
              actionSlot={
                <p className="flex items-start gap-1.5 text-xs text-[#667085]">
                  <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#285779]" />
                  <span>
                    Elapsed time runs continuously until Resolved (Waiting for Customer does not pause SLA clocks in Version 1).
                  </span>
                </p>
              }
            />
          </div>

          <div className="mt-5 border-t border-[#e4e7ec] pt-4">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
              SLA Audit Events ({data.events.length})
            </h3>
            {data.events.length === 0 ? (
              <div className="mt-2 flex items-center gap-2 rounded-md border border-[#e4e7ec] bg-[#fcfcfd] px-3 py-2.5 text-xs text-[#667085]">
                <Clock className="h-3.5 w-3.5 shrink-0" />
                <span>No SLA warnings, breaches, or completion events recorded yet.</span>
              </div>
            ) : (
              <ul className="mt-2 divide-y divide-[#e4e7ec] rounded-md border border-[#e4e7ec]">
                {data.events.map((ev) => (
                  <li key={ev.id} className="px-3 py-2.5 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-[#17212b]">
                        {SLA_EVENT_LABELS[ev.event_type] ?? ev.event_type}
                      </span>
                      <span className="text-[#667085] tabular-nums">
                        {formatSlaTimestamp(ev.occurred_at)}
                      </span>
                    </div>
                    {ev.details && (
                      <p className="mt-1 text-[#475467]">{ev.details}</p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </>
      ) : null}
    </section>
  );
}
