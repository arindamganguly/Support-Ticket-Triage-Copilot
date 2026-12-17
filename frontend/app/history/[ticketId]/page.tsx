"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  BookOpen,
  FileText,
  Loader2,
  SearchX,
  Sparkles,
} from "lucide-react";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { useAuth } from "@/components/auth/AuthProvider";
import { KnowledgeAssistPanel } from "@/components/knowledge-base/KnowledgeAssistPanel";
import { ReplyEditor } from "@/components/reply-editor";
import { SlaOverview } from "@/components/sla/SlaOverview";
import { TicketLifecyclePanel } from "@/components/tickets/TicketLifecyclePanel";
import { TriageResultCard } from "@/components/triage-result-card";
import { InlineAlert } from "@/components/ui/feedback";
import {
  ApiError,
  assistTicketWithKnowledge,
  fetchTicketById,
} from "@/lib/api";
import { KnowledgeAssistResponse, TicketDetailResponse } from "@/lib/types";

export default function TicketDetailPage() {
  return (
    <ProtectedRoute>
      <Suspense fallback={null}>
        <TicketDetailContent />
      </Suspense>
    </ProtectedRoute>
  );
}

function TicketDetailContent() {
  const params = useParams<{ ticketId: string }>();
  const searchParams = useSearchParams();
  const { user } = useAuth();
  const isFromAdmin = searchParams.get("from") === "admin" && user?.role === "admin";
  const isFromMyTickets = searchParams.get("from") === "my-tickets";
  const backHref = isFromAdmin
    ? "/admin/tickets"
    : isFromMyTickets
      ? "/agent/my-tickets"
      : "/history";
  const backLabel = isFromAdmin
    ? "Back to Ticket Management"
    : isFromMyTickets
      ? "Back to My Tickets"
      : "Back to Ticket History";
  const rawTicketId = params?.ticketId;
  const ticketId = Array.isArray(rawTicketId)
    ? decodeURIComponent(rawTicketId[0])
    : rawTicketId
      ? decodeURIComponent(rawTicketId)
      : "";

  const [ticket, setTicket] = useState<TicketDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [slaRefreshToken, setSlaRefreshToken] = useState(0);
  const [knowledgeAssist, setKnowledgeAssist] =
    useState<KnowledgeAssistResponse | null>(null);
  const [kbLoading, setKbLoading] = useState(false);
  const [kbError, setKbError] = useState<string | null>(null);
  const [draftOverride, setDraftOverride] = useState<string | null>(null);

  async function handleGenerateWithSources() {
    if (!ticket || kbLoading) return;
    setKbLoading(true);
    setKbError(null);
    try {
      const assist = await assistTicketWithKnowledge(ticket.ticket_id);
      setKnowledgeAssist(assist);
      if (assist.grounded && !assist.insufficient_information) {
        setDraftOverride(assist.answer);
      }
    } catch (err) {
      setKbError(
        err instanceof Error
          ? err.message
          : "Unable to generate Knowledge Base-assisted reply."
      );
    } finally {
      setKbLoading(false);
    }
  }

  useEffect(() => {
    if (!ticketId) {
      setNotFound(true);
      setLoading(false);
      return;
    }

    let active = true;
    setLoading(true);
    setNotFound(false);
    setError(null);

    fetchTicketById(ticketId)
      .then((data) => {
        if (active) {
          setTicket(data);
        }
      })
      .catch((err) => {
        if (!active) return;
        if (err instanceof ApiError && err.status === 404) {
          setNotFound(true);
        } else {
          setError(
            err instanceof ApiError
              ? err.message
              : "Failed to load saved ticket details."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [ticketId]);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link
          href={backHref}
          className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-semibold text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{backLabel}</span>
        </Link>

        <Link
          href="/dashboard"
          className="rounded text-xs font-medium text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
        >
          Analyze another ticket
        </Link>
      </div>

      {loading ? (
        <div className="rounded-lg border border-[#E4E7EC] bg-white p-8 text-center text-sm text-[#667085]">
          <Loader2
            className="mx-auto h-6 w-6 animate-spin text-[#285779]"
            aria-hidden="true"
          />
          <p className="mt-2">Loading saved ticket record...</p>
        </div>
      ) : notFound ? (
        <section className="rounded-lg border border-[#E4E7EC] bg-white p-10 text-center">
          <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-md border border-[#E4E7EC] bg-[#F7F8FA] text-[#667085]">
            <SearchX className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="mt-4 text-base font-semibold text-[#17212B]">
            Saved ticket not found
          </h1>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-[#667085]">
            No saved record matched ID{" "}
            <span className="font-mono text-xs font-semibold text-[#17212B]">{ticketId}</span>
            . It may not exist in the current database.
          </p>
          <div className="mt-5">
            <Link
              href="/history"
              className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-4 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779]"
            >
              Return to Ticket History
            </Link>
          </div>
        </section>
      ) : error ? (
        <div
          role="alert"
          className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
        >
          <AlertCircle
            className="mt-0.5 h-4 w-4 shrink-0 text-rose-700"
            aria-hidden="true"
          />
          <div>
            <p className="font-semibold">Unable to load ticket</p>
            <p className="mt-0.5 text-xs text-rose-800">{error}</p>
          </div>
        </div>
      ) : ticket ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-start">
          <div className="space-y-6 lg:col-span-5">
            <section
              aria-labelledby="saved-ticket-text-heading"
              className="rounded-lg border border-[#E4E7EC] bg-white p-5"
            >
              <div className="flex items-center gap-2">
                <FileText
                  className="h-4 w-4 text-[#285779]"
                  aria-hidden="true"
                />
                <h1
                  id="saved-ticket-text-heading"
                  className="text-base font-semibold text-[#17212B]"
                >
                  Original Customer Ticket
                </h1>
              </div>
              <p className="mt-1 text-xs text-[#667085]">
                Stored verbatim when this ticket was analyzed.
              </p>
              <div className="mt-4 whitespace-pre-wrap rounded-md border border-[#E4E7EC] bg-[#F7F8FA] p-4 text-sm leading-relaxed text-[#17212B]">
                {ticket.ticket_text}
              </div>
            </section>

            <TicketLifecyclePanel
              ticketId={ticket.ticket_id}
              onStatusUpdated={(updated) => {
                setTicket((prev) =>
                  prev
                    ? {
                        ...prev,
                        status: updated.status,
                        updated_at: updated.updated_at,
                        allowed_next_statuses: updated.allowed_next_statuses,
                      }
                    : prev
                );
                setSlaRefreshToken((token) => token + 1);
              }}
            />

            <SlaOverview
              ticketId={ticket.ticket_id}
              refreshToken={slaRefreshToken}
            />
          </div>

          <div className="space-y-6 lg:col-span-7">
            <TriageResultCard result={ticket} showHistoryLink={false} />

            <section className="rounded-lg border border-[#E4E7EC] bg-white p-4">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-start gap-2.5">
                  <BookOpen
                    className="mt-0.5 h-4 w-4 shrink-0 text-[#285779]"
                    aria-hidden="true"
                  />
                  <div>
                    <h3 className="text-sm font-semibold text-[#17212B]">
                      Knowledge Base Assistance
                    </h3>
                    <p className="text-xs text-[#667085]">
                      Retrieve approved Knowledge Base documents and generate a citation-backed draft reply.
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  disabled={kbLoading}
                  onClick={() => void handleGenerateWithSources()}
                  className="inline-flex items-center gap-1.5 rounded-md bg-[#285779] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] disabled:opacity-60"
                >
                  {kbLoading ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                  ) : (
                    <Sparkles className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  <span>
                    {kbLoading ? "Searching Sources..." : "Generate with Sources"}
                  </span>
                </button>
              </div>
              {kbError && (
                <div className="mt-3">
                  <InlineAlert
                    variant="error"
                    title="Knowledge Base lookup failed"
                    message={kbError}
                  />
                </div>
              )}
            </section>

            {knowledgeAssist && (
              <KnowledgeAssistPanel
                assist={knowledgeAssist}
                onApplyDraft={(draft) => setDraftOverride(draft)}
              />
            )}

            <ReplyEditor initialDraft={draftOverride ?? ticket.draft_reply} />
          </div>
        </div>
      ) : null}
    </div>
  );
}
