"use client";

import { useCallback, useEffect, useState } from "react";
import {
  CheckCircle2,
  Clock,
  Info,
  Loader2,
  RefreshCw,
  Shield,
  User,
} from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import { StatusBadge } from "@/components/urgency-badge";
import {
  ApiError,
  fetchTicketStatusHistory,
  updateTicketStatus,
} from "@/lib/api";
import {
  STATUS_LABELS,
  TicketStatus,
  TicketStatusHistoryResponse,
  UpdateTicketStatusResponse,
} from "@/lib/types";

function formatTimestamp(isoString: string): string {
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
}

function isConfirmationRequired(
  currentStatus: TicketStatus,
  nextStatus: TicketStatus
): boolean {
  if (nextStatus === "closed") return true;
  if (currentStatus === "closed" && nextStatus === "open") return true;
  if (currentStatus === "resolved" && nextStatus === "in_progress") return true;
  return false;
}

function isNoteRequired(
  currentStatus: TicketStatus,
  nextStatus: TicketStatus
): boolean {
  if (nextStatus === "waiting_for_customer") return true;
  if (currentStatus === "closed" && nextStatus === "open") return true;
  return false;
}

function getTransitionActionLabel(
  currentStatus: TicketStatus,
  nextStatus: TicketStatus
): string {
  if (currentStatus === "closed" && nextStatus === "open") {
    return "Reopen Ticket";
  }
  if (currentStatus === "resolved" && nextStatus === "in_progress") {
    return "Reopen to In Progress";
  }
  if (nextStatus === "in_progress") return "Move to In Progress";
  if (nextStatus === "waiting_for_customer") return "Waiting for Customer";
  if (nextStatus === "resolved") return "Mark Resolved";
  if (nextStatus === "closed") return "Close Ticket";
  return STATUS_LABELS[nextStatus];
}

export function TicketLifecyclePanel({
  ticketId,
  onStatusUpdated,
}: {
  ticketId: string;
  onStatusUpdated?: (response: UpdateTicketStatusResponse) => void;
}) {
  const [timeline, setTimeline] = useState<TicketStatusHistoryResponse | null>(
    null
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedNext, setSelectedNext] = useState<TicketStatus | "">("");
  const [note, setNote] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [confirmOpen, setConfirmOpen] = useState(false);

  const loadHistory = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchTicketStatusHistory(ticketId);
      setTimeline(res);
      setSelectedNext(res.allowed_next_statuses[0] ?? "");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : "Failed to load ticket status timeline."
      );
    } finally {
      setLoading(false);
    }
  }, [ticketId]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  useEffect(() => {
    if (!confirmOpen) return;
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape" && !submitting) {
        setConfirmOpen(false);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [confirmOpen, submitting]);

  async function executeStatusUpdate() {
    if (!timeline || !selectedNext || submitting) return;

    setSubmitting(true);
    setSubmitError(null);
    setValidationError(null);

    try {
      const response = await updateTicketStatus(ticketId, {
        newStatus: selectedNext,
        note,
        expectedStatus: timeline.current_status,
      });
      setNote("");
      setConfirmOpen(false);
      setSuccessMessage(response.message);
      await loadHistory();
      onStatusUpdated?.(response);
    } catch (err) {
      setConfirmOpen(false);
      setSubmitError(
        err instanceof ApiError
          ? err.message
          : "Unable to update ticket status."
      );
    } finally {
      setSubmitting(false);
    }
  }

  function handleFormSubmit(event: React.FormEvent) {
    event.preventDefault();
    if (!timeline || !selectedNext || submitting) return;

    setValidationError(null);
    setSubmitError(null);
    setSuccessMessage(null);

    const required = isNoteRequired(timeline.current_status, selectedNext);
    if (required && !note.trim()) {
      setValidationError(
        selectedNext === "waiting_for_customer"
          ? "Enter a short note explaining what information is needed from the customer."
          : "Enter a reason before reopening this closed ticket."
      );
      return;
    }

    if (isConfirmationRequired(timeline.current_status, selectedNext)) {
      setConfirmOpen(true);
      return;
    }

    void executeStatusUpdate();
  }

  const currentStatus = timeline?.current_status;
  const noteRequired =
    currentStatus && selectedNext
      ? isNoteRequired(currentStatus, selectedNext)
      : false;
  const isReopenOrClose =
    currentStatus && selectedNext
      ? isConfirmationRequired(currentStatus, selectedNext)
      : false;

  return (
    <section
      aria-labelledby="ticket-lifecycle-heading"
      className="space-y-5 rounded-lg border border-[#E4E7EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#E4E7EC] pb-4">
        <div>
          <h2
            id="ticket-lifecycle-heading"
            className="text-base font-semibold text-[#17212B]"
          >
            Lifecycle Status &amp; Timeline
          </h2>
          <p className="mt-0.5 text-xs text-[#667085]">
            Update ticket progress and review recorded status transitions.
          </p>
        </div>

        <div className="flex items-center gap-2">
          {timeline && <StatusBadge status={timeline.current_status} />}
          <button
            type="button"
            onClick={() => void loadHistory()}
            disabled={loading}
            aria-label="Refresh status timeline"
            className="inline-flex items-center gap-1 rounded-md border border-[#E4E7EC] bg-white px-2.5 py-1 text-xs font-medium text-[#17212B] hover:bg-[#F2F4F7] disabled:opacity-50"
          >
            <RefreshCw
              className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`}
              aria-hidden="true"
            />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {successMessage && (
        <InlineAlert variant="success" message={successMessage} />
      )}
      {error && <InlineAlert variant="error" message={error} />}
      {submitError && <InlineAlert variant="error" message={submitError} />}

      {loading && !timeline ? (
        <div className="flex items-center gap-2 py-4 text-xs text-[#667085]">
          <Loader2
            className="h-4 w-4 animate-spin text-[#285779]"
            aria-hidden="true"
          />
          <span>Loading lifecycle controls and status history...</span>
        </div>
      ) : timeline ? (
        <>
          {timeline.can_update_status &&
          timeline.allowed_next_statuses.length > 0 ? (
            <form
              onSubmit={handleFormSubmit}
              className="space-y-3 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-4"
              noValidate
            >
              <div>
                <p className="text-xs font-semibold text-[#17212B]">
                  Available status actions
                </p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {timeline.allowed_next_statuses.map((nextOption) => {
                    const active = selectedNext === nextOption;
                    return (
                      <button
                        key={nextOption}
                        type="button"
                        disabled={submitting}
                        onClick={() => {
                          setSelectedNext(nextOption);
                          setValidationError(null);
                          setSubmitError(null);
                        }}
                        className={`rounded-md px-3 py-1.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-[#285779] ${
                          active
                            ? "bg-[#285779] text-white"
                            : "border border-[#E4E7EC] bg-white text-[#17212B] hover:bg-[#F2F4F7]"
                        }`}
                      >
                        {getTransitionActionLabel(
                          timeline.current_status,
                          nextOption
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>

              <div>
                <label
                  htmlFor="status-transition-note"
                  className="block text-xs font-medium text-[#17212B]"
                >
                  {selectedNext === "waiting_for_customer"
                    ? "Information needed note (required)"
                    : timeline.current_status === "closed" &&
                        selectedNext === "open"
                      ? "Reopen reason (required)"
                      : selectedNext === "resolved"
                        ? "Resolution summary (optional)"
                        : "Transition note (optional)"}
                </label>
                <textarea
                  id="status-transition-note"
                  rows={2}
                  maxLength={1000}
                  disabled={submitting}
                  value={note}
                  onChange={(e) => {
                    setNote(e.target.value);
                    if (validationError && e.target.value.trim()) {
                      setValidationError(null);
                    }
                  }}
                  placeholder={
                    selectedNext === "waiting_for_customer"
                      ? "Describe what details or confirmation are needed from the customer (internal log only)..."
                      : timeline.current_status === "closed" &&
                          selectedNext === "open"
                        ? "Explain why this closed ticket is being reopened..."
                        : "Add an optional status note for the timeline..."
                  }
                  className="mt-1.5 block w-full rounded-md border border-[#E4E7EC] bg-white px-3 py-2 text-xs text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
                />
                {selectedNext === "waiting_for_customer" && (
                  <p className="mt-1 text-[11px] text-[#667085]">
                    Recorded in internal ticket history. No automated email is
                    sent to the customer.
                  </p>
                )}
                {validationError && (
                  <p
                    role="alert"
                    className="mt-1 text-xs font-medium text-[#B42318]"
                  >
                    {validationError}
                  </p>
                )}
              </div>

              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={!selectedNext || submitting}
                  className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-50"
                >
                  {submitting ? (
                    <>
                      <Loader2
                        className="h-3.5 w-3.5 animate-spin"
                        aria-hidden="true"
                      />
                      <span>Updating...</span>
                    </>
                  ) : (
                    <>
                      <CheckCircle2
                        className="h-3.5 w-3.5"
                        aria-hidden="true"
                      />
                      <span>
                        {selectedNext
                          ? isReopenOrClose
                            ? `Review & ${getTransitionActionLabel(timeline.current_status, selectedNext)}`
                            : getTransitionActionLabel(
                                timeline.current_status,
                                selectedNext
                              )
                          : "Update Status"}
                      </span>
                    </>
                  )}
                </button>
              </div>
            </form>
          ) : (
            <div className="flex items-start gap-2 rounded-md border border-[#C5D7E5] bg-[#EEF4F8] px-3.5 py-2.5 text-xs text-[#17212B]">
              <Info
                className="mt-0.5 h-4 w-4 shrink-0 text-[#285779]"
                aria-hidden="true"
              />
              <span>
                {!timeline.can_update_status
                  ? "Status updates on this ticket can only be performed by an administrator or the currently assigned agent."
                  : "No further status transitions are available."}
              </span>
            </div>
          )}

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wide text-[#667085]">
              Status Timeline
            </h3>

            {timeline.items.length === 0 ? (
              <div className="mt-2 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-4 text-xs text-[#667085]">
                Current status:{" "}
                <strong className="font-semibold text-[#17212B]">
                  {STATUS_LABELS[timeline.current_status]}
                </strong>
                . No status transitions have been recorded for this ticket yet.
              </div>
            ) : (
              <ol className="mt-3 space-y-3">
                {timeline.items.map((entry) => (
                  <li
                    key={entry.id}
                    className="rounded-md border border-[#E4E7EC] bg-white p-3.5 text-xs"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        {entry.old_status ? (
                          <>
                            <StatusBadge status={entry.old_status} size="sm" />
                            <span
                              className="font-medium text-[#667085]"
                              aria-hidden="true"
                            >
                              to
                            </span>
                            <StatusBadge status={entry.new_status} size="sm" />
                          </>
                        ) : (
                          <>
                            <span className="font-medium text-[#667085]">
                              Initial status
                            </span>
                            <StatusBadge status={entry.new_status} size="sm" />
                          </>
                        )}
                      </div>
                      <span className="inline-flex items-center gap-1 tabular-nums text-[#667085]">
                        <Clock className="h-3 w-3" aria-hidden="true" />
                        <span>{formatTimestamp(entry.created_at)}</span>
                      </span>
                    </div>

                    <div className="mt-2 flex flex-wrap items-center gap-2 text-[#667085]">
                      <span className="inline-flex items-center gap-1 font-medium text-[#17212B]">
                        <User className="h-3.5 w-3.5 text-[#667085]" aria-hidden="true" />
                        <span>{entry.changed_by.name}</span>
                      </span>
                      <span className="rounded border border-[#E4E7EC] bg-[#F7F8FA] px-1.5 py-0.5 text-[10px] font-semibold uppercase text-[#475467]">
                        {entry.changed_by.role}
                      </span>
                    </div>

                    {entry.note && (
                      <p className="mt-2 rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2.5 py-1.5 text-xs leading-relaxed text-[#17212B]">
                        {entry.note}
                      </p>
                    )}
                  </li>
                ))}
              </ol>
            )}
          </div>
        </>
      ) : null}

      {confirmOpen && timeline && selectedNext && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="confirm-status-dialog-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-[#17212B]/40 px-4"
        >
          <div className="w-full max-w-md rounded-lg border border-[#E4E7EC] bg-white p-6 shadow-lg">
            <div className="flex items-start gap-2.5">
              <Shield
                className="mt-0.5 h-5 w-5 shrink-0 text-[#285779]"
                aria-hidden="true"
              />
              <div>
                <h3
                  id="confirm-status-dialog-title"
                  className="text-base font-semibold text-[#17212B]"
                >
                  {selectedNext === "closed"
                    ? "Confirm closing ticket"
                    : "Confirm reopening ticket"}
                </h3>
                <p className="mt-1.5 text-sm text-[#667085]">
                  Change ticket status from{" "}
                  <strong className="text-[#17212B]">
                    {STATUS_LABELS[timeline.current_status]}
                  </strong>{" "}
                  to{" "}
                  <strong className="text-[#17212B]">
                    {STATUS_LABELS[selectedNext]}
                  </strong>
                  . This action is recorded in the ticket timeline.
                </p>
                {note.trim() && (
                  <p className="mt-2 rounded border border-[#E4E7EC] bg-[#F7F8FA] p-2.5 text-xs text-[#17212B]">
                    Note: {note.trim()}
                  </p>
                )}
              </div>
            </div>

            <div className="mt-5 flex items-center justify-end gap-2">
              <button
                type="button"
                disabled={submitting}
                onClick={() => setConfirmOpen(false)}
                className="rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] disabled:opacity-50"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitting || (noteRequired && !note.trim())}
                onClick={() => void executeStatusUpdate()}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] disabled:opacity-50"
              >
                {submitting && (
                  <Loader2
                    className="h-3.5 w-3.5 animate-spin"
                    aria-hidden="true"
                  />
                )}
                <span>Confirm</span>
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
