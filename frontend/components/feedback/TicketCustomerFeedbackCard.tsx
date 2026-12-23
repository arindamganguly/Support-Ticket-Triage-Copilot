"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Check,
  Copy,
  Link2,
  Loader2,
  MessageSquareHeart,
  RefreshCw,
  ShieldOff,
  Star,
} from "lucide-react";
import { InlineAlert } from "@/components/ui/feedback";
import {
  fetchTicketFeedback,
  generateFeedbackLink,
  revokeFeedbackLink,
} from "@/lib/api";
import {
  FeedbackLinkStatus,
  TicketFeedbackOverviewResponse,
} from "@/lib/types";

interface TicketCustomerFeedbackCardProps {
  ticketId: string;
  ticketStatus?: string;
}

const STATUS_BADGES: Record<
  FeedbackLinkStatus,
  { label: string; style: string }
> = {
  NOT_GENERATED: {
    label: "Not generated",
    style: "border-[#E4E7EC] bg-[#F2F4F7] text-[#475467]",
  },
  ACTIVE: {
    label: "Active",
    style: "border-[#C5D7E5] bg-[#EEF4F8] text-[#1F4661]",
  },
  SUBMITTED: {
    label: "Submitted",
    style: "border-[#ABEFC6] bg-[#ECFDF3] text-[#067647]",
  },
  EXPIRED: {
    label: "Expired",
    style: "border-[#F5D0A9] bg-[#FEF6EE] text-[#B54708]",
  },
  REVOKED: {
    label: "Revoked",
    style: "border-[#FECDCA] bg-[#FEF3F2] text-[#B42318]",
  },
};

const RATING_LABELS: Record<number, string> = {
  1: "Very poor",
  2: "Poor",
  3: "Fair",
  4: "Good",
  5: "Excellent",
};

function formatDate(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

export function TicketCustomerFeedbackCard({
  ticketId,
  ticketStatus,
}: TicketCustomerFeedbackCardProps) {
  const [overview, setOverview] =
    useState<TicketFeedbackOverviewResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [onceUrl, setOnceUrl] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchTicketFeedback(ticketId);
      setOverview(res);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to load customer feedback status."
      );
    } finally {
      setLoading(false);
    }
  }, [ticketId]);

  useEffect(() => {
    setOnceUrl(null);
    void loadOverview();
  }, [loadOverview, ticketStatus]);

  async function handleGenerateLink() {
    if (busy) return;
    setBusy(true);
    setError(null);
    setCopied(false);
    try {
      const res = await generateFeedbackLink(ticketId);
      setOnceUrl(res.feedback_url);
      await loadOverview();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not generate customer feedback link."
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleRevokeLink() {
    if (busy) return;
    setBusy(true);
    setError(null);
    try {
      await revokeFeedbackLink(ticketId);
      setOnceUrl(null);
      await loadOverview();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not revoke active feedback link."
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleCopyUrl() {
    if (!onceUrl) return;
    try {
      await navigator.clipboard.writeText(onceUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      setError("Clipboard copy was blocked by the browser. Copy the URL manually.");
    }
  }

  const badge = overview ? STATUS_BADGES[overview.link_status] : null;

  return (
    <section
      aria-labelledby="customer-feedback-heading"
      className="rounded-lg border border-[#E4E7EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <MessageSquareHeart
            className="h-4 w-4 text-[#285779]"
            aria-hidden="true"
          />
          <h2
            id="customer-feedback-heading"
            className="text-base font-semibold text-[#17212B]"
          >
            Customer Feedback
          </h2>
        </div>

        {badge && (
          <span
            className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-semibold ${badge.style}`}
          >
            {badge.label}
          </span>
        )}
      </div>

      <p className="mt-1 text-xs text-[#667085]">
        Secure single-use satisfaction link for resolved or closed tickets. Customer ratings remain separate from internal AI accuracy metrics.
      </p>

      {error && (
        <div className="mt-3">
          <InlineAlert variant="error" title="Feedback action failed" message={error} />
        </div>
      )}

      {loading ? (
        <div className="mt-4 flex items-center gap-2 text-xs text-[#667085]">
          <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          <span>Loading feedback state...</span>
        </div>
      ) : !overview ? null : (
        <div className="mt-4 space-y-3">
          {overview.feedback ? (
            <div className="rounded-md border border-[#ABEFC6] bg-[#ECFDF3]/60 p-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-1.5">
                  {[1, 2, 3, 4, 5].map((starNum) => (
                    <Star
                      key={starNum}
                      className={`h-4 w-4 ${
                        starNum <= overview.feedback!.rating
                          ? "fill-[#F79009] text-[#F79009]"
                          : "text-[#D0D5DD]"
                      }`}
                      aria-hidden="true"
                    />
                  ))}
                  <span className="ml-1 text-xs font-semibold text-[#17212B]">
                    {overview.feedback.rating}/5 (
                    {RATING_LABELS[overview.feedback.rating] || ""})
                  </span>
                </div>
                <span className="text-[11px] text-[#667085]">
                  Submitted {formatDate(overview.feedback.submitted_at)}
                </span>
              </div>

              {overview.feedback.comment ? (
                <p className="mt-2 whitespace-pre-wrap break-words rounded border border-[#E4E7EC] bg-white p-2.5 text-xs leading-relaxed text-[#17212B]">
                  {overview.feedback.comment}
                </p>
              ) : (
                <p className="mt-1.5 text-xs italic text-[#667085]">
                  No written comment provided.
                </p>
              )}
            </div>
          ) : !overview.eligible_for_feedback ? (
            <p className="rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-3 py-2.5 text-xs text-[#475467]">
              Feedback link generation becomes available once this ticket reaches{" "}
              <strong>Resolved</strong> or <strong>Closed</strong> status.
            </p>
          ) : (
            <div className="space-y-3">
              {overview.token_info && overview.link_status === "ACTIVE" && (
                <p className="text-xs text-[#475467]">
                  Active link expires{" "}
                  <span className="font-medium text-[#17212B]">
                    {formatDate(overview.token_info.expires_at)}
                  </span>
                  . Regenerating will invalidate the prior link.
                </p>
              )}

              {onceUrl && (
                <div className="space-y-2 rounded-md border border-[#C5D7E5] bg-[#EEF4F8] p-3">
                  <p className="text-[11px] font-semibold text-[#1F4661]">
                    Copy now — this raw link is shown only once and is not stored:
                  </p>
                  <div className="flex flex-wrap items-center gap-2">
                    <input
                      type="text"
                      readOnly
                      value={onceUrl}
                      aria-label="Generated customer feedback link"
                      className="min-w-0 flex-1 rounded border border-[#C5D7E5] bg-white px-2.5 py-1.5 font-mono text-xs text-[#17212B]"
                    />
                    <button
                      type="button"
                      onClick={() => void handleCopyUrl()}
                      className="inline-flex items-center gap-1 rounded bg-[#285779] px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-[#1F4661]"
                    >
                      {copied ? (
                        <Check className="h-3.5 w-3.5" aria-hidden="true" />
                      ) : (
                        <Copy className="h-3.5 w-3.5" aria-hidden="true" />
                      )}
                      <span>{copied ? "Copied" : "Copy link"}</span>
                    </button>
                  </div>
                </div>
              )}

              {overview.can_manage_link && (
                <div className="flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => void handleGenerateLink()}
                    className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#1F4661] disabled:opacity-60"
                  >
                    {overview.link_status === "ACTIVE" ? (
                      <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                    ) : (
                      <Link2 className="h-3.5 w-3.5" aria-hidden="true" />
                    )}
                    <span>
                      {overview.link_status === "ACTIVE"
                        ? "Regenerate Link"
                        : "Generate Feedback Link"}
                    </span>
                  </button>

                  {overview.link_status === "ACTIVE" && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void handleRevokeLink()}
                      className="inline-flex items-center gap-1.5 rounded-md border border-[#FECDCA] bg-[#FEF3F2] px-3 py-1.5 text-xs font-semibold text-[#B42318] hover:bg-[#FEE4E2] disabled:opacity-60"
                    >
                      <ShieldOff className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Revoke Link</span>
                    </button>
                  )}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
