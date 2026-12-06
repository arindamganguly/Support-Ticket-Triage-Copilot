"use client";

import { useState } from "react";
import { AlertCircle, ArrowRight, Inbox } from "lucide-react";
import { ProtectedRoute } from "@/components/auth/ProtectedRoute";
import { ReplyEditor } from "@/components/reply-editor";
import { SampleTicketPicker } from "@/components/sample-ticket-picker";
import { TicketInput } from "@/components/ticket-input";
import { TriageResultCard } from "@/components/triage-result-card";
import { ApiError, triageTicket } from "@/lib/api";
import { SampleTicket, TriageResponse } from "@/lib/types";

const PRIMARY_DEMO_TICKET =
  "I was charged twice for my subscription this morning. I have attached the two transaction IDs. Please refund the duplicate payment.";

export default function TriageWorkspacePage() {
  return (
    <ProtectedRoute>
      <TriageWorkspaceContent />
    </ProtectedRoute>
  );
}

function TriageWorkspaceContent() {
  const [ticketText, setTicketText] = useState("");
  const [selectedSampleId, setSelectedSampleId] = useState<string | null>(null);
  const [validationError, setValidationError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [result, setResult] = useState<TriageResponse | null>(null);
  const [samplesOpen, setSamplesOpen] = useState(false);

  function handleTicketChange(nextValue: string) {
    setTicketText(nextValue);
    if (validationError && nextValue.trim().length > 0) {
      setValidationError(null);
    }
  }

  function handleNewTicket() {
    setTicketText("");
    setSelectedSampleId(null);
    setValidationError(null);
    setApiError(null);
    setResult(null);
  }

  function handleSelectSample(ticket: SampleTicket) {
    setTicketText(ticket.ticket_text);
    setSelectedSampleId(ticket.id);
    setValidationError(null);
    setApiError(null);
    setResult(null);
  }

  function handleLoadPrimaryDemo() {
    setTicketText(PRIMARY_DEMO_TICKET);
    setSelectedSampleId("TKT-001");
    setValidationError(null);
    setApiError(null);
    setResult(null);
  }

  async function handleAnalyze() {
    if (isSubmitting) return;

    const trimmed = ticketText.trim();
    if (!trimmed) {
      setValidationError("Please paste or enter a support ticket before analyzing.");
      return;
    }

    if (trimmed.length > 10000) {
      setValidationError("Ticket text must be 10,000 characters or fewer.");
      return;
    }

    setValidationError(null);
    setApiError(null);
    setIsSubmitting(true);

    try {
      const response = await triageTicket(trimmed);
      setResult(response);
    } catch (err) {
      if (err instanceof ApiError) {
        setApiError(err.message);
      } else {
        setApiError("An unexpected error occurred while analyzing the ticket.");
      }
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12 lg:items-start">
        <div className="space-y-4 lg:col-span-5">
          <TicketInput
            value={ticketText}
            onChange={handleTicketChange}
            onSubmit={handleAnalyze}
            onNewTicket={handleNewTicket}
            onOpenSamples={() => setSamplesOpen(true)}
            onLoadPrimaryDemo={handleLoadPrimaryDemo}
            selectedSampleId={selectedSampleId}
            validationError={validationError}
            isSubmitting={isSubmitting}
          />

          {apiError && (
            <div
              role="alert"
              className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 p-4 text-sm text-rose-900"
            >
              <AlertCircle
                className="mt-0.5 h-4 w-4 shrink-0 text-rose-700"
                aria-hidden="true"
              />
              <div>
                <p className="font-semibold">Analysis failed</p>
                <p className="mt-0.5 text-xs text-rose-800">{apiError}</p>
              </div>
            </div>
          )}
        </div>

        <div className="space-y-6 lg:col-span-7">
          {isSubmitting ? (
            <div className="rounded-xl border border-slate-200 bg-white p-8 shadow-xs">
              <div className="animate-pulse space-y-4">
                <div className="h-5 w-40 rounded bg-slate-200" />
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="h-16 rounded-lg bg-slate-100" />
                  <div className="h-16 rounded-lg bg-slate-100" />
                  <div className="h-16 rounded-lg bg-slate-100" />
                </div>
                <div className="h-24 rounded-lg bg-slate-100" />
                <div className="h-40 rounded-lg bg-slate-100" />
              </div>
            </div>
          ) : result ? (
            <>
              <TriageResultCard result={result} />
              <ReplyEditor initialDraft={result.draft_reply} />
            </>
          ) : (
            <section className="rounded-xl border border-dashed border-slate-300 bg-white p-8 text-center shadow-xs">
              <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-full bg-slate-100 text-slate-600">
                <Inbox className="h-5 w-5" aria-hidden="true" />
              </div>
              <h2 className="mt-4 text-base font-semibold text-slate-900">
                Ready to triage a support ticket
              </h2>
              <p className="mx-auto mt-1.5 max-w-md text-sm text-slate-600">
                Paste a customer message on the left or choose from the sample
                ticket library, then click <strong>Analyze Ticket</strong> to
                generate a structured classification and editable draft reply.
              </p>
              <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
                <button
                  type="button"
                  onClick={handleLoadPrimaryDemo}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600"
                >
                  <span>Load duplicate-charge demo</span>
                  <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </button>
                <button
                  type="button"
                  onClick={() => setSamplesOpen(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-600"
                >
                  <span>Browse all 30 samples</span>
                </button>
              </div>
            </section>
          )}
        </div>
      </div>

      <SampleTicketPicker
        isOpen={samplesOpen}
        onClose={() => setSamplesOpen(false)}
        onSelect={handleSelectSample}
      />
    </div>
  );
}
