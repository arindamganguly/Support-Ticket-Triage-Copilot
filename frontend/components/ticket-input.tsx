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
      className="rounded-lg border border-[#E4E7EC] bg-white p-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2
            id="ticket-input-heading"
            className="text-base font-semibold text-[#17212B]"
          >
            Incoming Support Ticket
          </h2>
          <p className="mt-0.5 text-xs text-[#667085]">
            Paste a customer message or load one of the 30 synthetic samples.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={onOpenSamples}
            disabled={isSubmitting}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-white px-3 py-1.5 text-xs font-medium text-[#17212B] hover:bg-[#F2F4F7] focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-1 disabled:opacity-50"
          >
            <FolderOpen className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Load sample ticket</span>
          </button>
          <button
            type="button"
            onClick={onNewTicket}
            disabled={isSubmitting || (!value && !selectedSampleId)}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E7EC] bg-[#F7F8FA] px-2.5 py-1.5 text-xs font-medium text-[#667085] hover:bg-[#F2F4F7] hover:text-[#17212B] focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-1 disabled:opacity-40"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Clear</span>
          </button>
        </div>
      </div>

      {selectedSampleId && (
        <div className="mt-3 inline-flex items-center gap-1.5 rounded border border-[#E4E7EC] bg-[#F7F8FA] px-2.5 py-1 text-xs text-[#667085]">
          <FileText className="h-3.5 w-3.5 text-[#285779]" aria-hidden="true" />
          <span>
            Loaded sample <strong className="font-semibold text-[#17212B]">{selectedSampleId}</strong>{" "}
            (expected labels stay hidden until evaluation)
          </span>
        </div>
      )}

      <form onSubmit={handleFormSubmit} className="mt-4 space-y-3" noValidate>
        <div>
          <label
            htmlFor="ticket-textarea"
            className="block text-xs font-medium text-[#17212B]"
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
            className="mt-1.5 block w-full resize-y rounded-md border border-[#E4E7EC] bg-white px-3.5 py-2.5 text-sm leading-relaxed text-[#17212B] placeholder:text-[#667085] focus:border-[#285779] focus:outline-none focus:ring-2 focus:ring-[#285779]/20"
          />
          <div className="mt-1.5 flex items-center justify-between gap-2 text-xs">
            <div id="ticket-validation-msg" role="alert" className="min-h-[1rem]">
              {validationError ? (
                <span className="font-medium text-[#B42318]">
                  {validationError}
                </span>
              ) : isOverLimit ? (
                <span className="font-medium text-[#B42318]">
                  Ticket exceeds the {MAX_LENGTH.toLocaleString()}-character limit.
                </span>
              ) : (
                <button
                  type="button"
                  onClick={onLoadPrimaryDemo}
                  disabled={isSubmitting}
                  className="rounded font-medium text-[#285779] hover:text-[#1F4661] hover:underline focus:outline-none focus:ring-2 focus:ring-[#285779]"
                >
                  Try duplicate-charge example
                </button>
              )}
            </div>
            <span
              id="ticket-char-count"
              className={`tabular-nums ${
                isOverLimit ? "font-medium text-[#B42318]" : "text-[#667085]"
              }`}
            >
              {charCount.toLocaleString()} / {MAX_LENGTH.toLocaleString()}
            </span>
          </div>
        </div>

        <div className="flex flex-col gap-2 pt-1 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-xs text-[#667085]">
            Do not paste real customer PII or payment card numbers.
          </p>
          <button
            type="submit"
            disabled={isSubmitting || isOverLimit}
            className="inline-flex w-full items-center justify-center gap-2 rounded-md bg-[#285779] px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-[#1F4661] focus:outline-none focus:ring-2 focus:ring-[#285779] focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60 sm:w-auto"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
                <span>Analyzing Ticket...</span>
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
