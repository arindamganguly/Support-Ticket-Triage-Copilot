"use client";

import { FormEvent } from "react";
import {
  FileText,
  FolderOpen,
  Loader2,
  RotateCcw,
  Sparkles,
} from "lucide-react";

const MAX_LENGTH = 10000;

interface TicketInputProps {
  value: string;
  onChange: (value: string) => void;
  onSubmit: () => void;
  onNewTicket: () => void;
  onOpenSamples: () => void;
  onLoadPrimaryDemo: () => void;
  selectedSampleId: string | null;
  validationError: string | null;
  isSubmitting: boolean;
}

export function TicketInput({
  value,
  onChange,
  onSubmit,
  onNewTicket,
  onOpenSamples,
  onLoadPrimaryDemo,
  selectedSampleId,
  validationError,
  isSubmitting,
}: TicketInputProps) {
  const charCount = value.length;
  const isOverLimit = charCount > MAX_LENGTH;

  function handleFormSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!isSubmitting) {
      onSubmit();
    }
  }

  return (
    <section
      aria-labelledby="ticket-input-heading"
      className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2
            id="ticket-input-heading"
            className="text-base font-semibold text-slate-900"
          >
            Incoming Support Ticket
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">
            Paste a customer message or load one of the 30 synthetic samples.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onOpenSamples}
            disabled={isSubmitting}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-1 disabled:opacity-50"
          >
            <FolderOpen className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Load sample ticket</span>
          </button>
          <button
            type="button"
            onClick={onNewTicket}
            disabled={isSubmitting || (!value && !selectedSampleId)}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-600 hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-1 disabled:opacity-40"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>New Ticket</span>
          </button>
        </div>
      </div>

      {selectedSampleId && (
        <div className="mt-3 inline-flex items-center gap-1.5 rounded-md border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs text-slate-600">
          <FileText className="h-3.5 w-3.5 text-slate-500" aria-hidden="true" />
          <span>
            Loaded sample <strong className="font-semibold">{selectedSampleId}</strong>{" "}
            (expected labels stay hidden until evaluation)
          </span>
        </div>
      )}

      <form onSubmit={handleFormSubmit} className="mt-4 space-y-3" noValidate>
        <div>
          <label
            htmlFor="ticket-textarea"
            className="block text-xs font-medium text-slate-700"
          >
            Ticket text
          </label>
          <textarea
            id="ticket-textarea"
            name="ticket_text"
            rows={8}
            value={value}
            onChange={(e) => onChange(e.target.value)}
            placeholder="Paste customer support ticket text here..."
            aria-invalid={Boolean(validationError || isOverLimit)}
            aria-describedby="ticket-char-count ticket-validation-msg"
            className="mt-1.5 block w-full resize-y rounded-lg border border-slate-300 bg-white px-3.5 py-2.5 text-sm leading-relaxed text-slate-900 placeholder:text-slate-400 focus:border-blue-600 focus:outline-none focus:ring-2 focus:ring-blue-600/20"
          />
          <div className="mt-1.5 flex items-center justify-between gap-2 text-xs">
            <div id="ticket-validation-msg" role="alert" className="min-h-[1rem]">
              {validationError ? (
                <span className="font-medium text-rose-600">
                  {validationError}
                </span>
              ) : isOverLimit ? (
                <span className="font-medium text-rose-600">
                  Ticket exceeds the {MAX_LENGTH.toLocaleString()}-character limit.
                </span>
              ) : (
                <button
                  type="button"
                  onClick={onLoadPrimaryDemo}
                  disabled={isSubmitting}
                  className="text-blue-600 hover:text-blue-700 hover:underline focus:outline-none focus:ring-2 focus:ring-blue-600 rounded"
                >
                  Try duplicate-charge demo ticket
                </button>
              )}
            </div>
            <span
              id="ticket-char-count"
              className={`tabular-nums ${
                isOverLimit ? "font-medium text-rose-600" : "text-slate-500"
              }`}
            >
              {charCount.toLocaleString()} / {MAX_LENGTH.toLocaleString()}
            </span>
          </div>
        </div>

        <div className="flex flex-col gap-2 pt-1 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs text-slate-500">
            Do not paste real customer PII or payment card numbers.
          </p>
          <button
            type="submit"
            disabled={isSubmitting || isOverLimit}
            className="inline-flex w-full items-center justify-center gap-2 rounded-lg bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-blue-700 focus:outline-none focus:ring-2 focus:ring-blue-600 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Analyzing Ticket…</span>
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" aria-hidden="true" />
                <span>Analyze Ticket</span>
              </>
            )}
          </button>
        </div>
      </form>
    </section>
  );
}
