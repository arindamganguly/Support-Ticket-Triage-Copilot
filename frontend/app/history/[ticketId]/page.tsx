"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState } from "react";
import {
  AlertCircle,
  ArrowLeft,
  FileText,
  Loader2,
  SearchX,
} from "lucide-react";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { useAuth } from "@/components/auth/AuthProvider";
import { ReplyEditor } from "@/components/reply-editor";
import { TriageResultCard } from "@/components/triage-result-card";
import { ApiError, fetchTicketById } from "@/lib/api";
import { TicketDetailResponse } from "@/lib/types";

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
          href={isFromAdmin ? "/admin/tickets" : "/history"}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600"
        >
          <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
          <span>{isFromAdmin ? "Back to All Tickets" : "Back to Ticket History"}</span>
        </Link>

        <Link
          href="/"
          className="text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline focus:outline-none focus:ring-2 focus:ring-blue-600 rounded"
        >
          Analyze another ticket
        </Link>
      </div>

      {loading ? (
        <div className="rounded-xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-600 shadow-xs">
          <Loader2
            className="mx-auto h-6 w-6 animate-spin text-blue-600"
            aria-hidden="true"
          />
          <p className="mt-2">Loading saved ticket record…</p>
        </div>
      ) : notFound ? (
        <section className="rounded-xl border border-slate-200 bg-white p-10 text-center shadow-xs">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-slate-100 text-slate-600">
            <SearchX className="h-5 w-5" aria-hidden="true" />
          </div>
          <h1 className="mt-4 text-base font-semibold text-slate-900">
            Saved ticket not found
          </h1>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-slate-600">
            No saved record matched ID{" "}
            <span className="font-mono text-xs font-semibold">{ticketId}</span>
            . It may not exist in the current database.
          </p>
          <div className="mt-5">
            <Link
              href="/history"
              className="inline-flex items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-600"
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
          <section
            aria-labelledby="saved-ticket-text-heading"
            className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-5"
          >
            <div className="flex items-center gap-2">
              <FileText
                className="h-4 w-4 text-blue-600"
                aria-hidden="true"
              />
              <h1
                id="saved-ticket-text-heading"
                className="text-base font-semibold text-slate-900"
              >
                Original Customer Ticket
              </h1>
            </div>
            <p className="mt-1 text-xs text-slate-500">
              Stored verbatim when this ticket was analyzed.
            </p>
            <div className="mt-4 whitespace-pre-wrap rounded-lg border border-slate-200 bg-slate-50 p-4 text-sm leading-relaxed text-slate-800">
              {ticket.ticket_text}
            </div>
          </section>

          <div className="space-y-6 lg:col-span-7">
            <TriageResultCard result={ticket} showHistoryLink={false} />
            <ReplyEditor initialDraft={ticket.draft_reply} />
          </div>
        </div>
      ) : null}
    </div>
  );
}
